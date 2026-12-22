"""Simulador de apuestas con créditos virtuales: saldo, límites, paradas, registro y liquidación.

Los créditos no son dinero: no se compran, no se retiran y no salen de esta base de datos.
"""
from . import mercados, tiempo

ABIERTA, FINALES = "ABIERTA", ("GANADA", "PERDIDA", "DEVUELTA", "ANULADA")
ACTIVO, PAUSADO, PAUSA_DIA, DETENIDO = "ACTIVO", "PAUSADO", "PAUSA_DIA", "DETENIDO"


class NoOperar(RuntimeError):
    """Un límite impide esta operación (no es un error del programa)."""


class Simulador:
    def __init__(self, db, cfg=None):
        self.db, self.cfg = db, cfg or db.config()
        if db.leer("ronda") is None:
            self.reiniciar("Primera ronda")

    # ───────── saldo ─────────
    @property
    def ronda(self):
        return self.db.leer("ronda", 0)

    def saldo(self):
        """Créditos libres (los que están en operaciones abiertas ya se descontaron)."""
        return round(self.db.valor("SELECT saldo FROM movimientos WHERE ronda = ? ORDER BY id DESC LIMIT 1", self.ronda) or 0.0, 2)

    def en_juego(self):
        return round(self.db.valor("SELECT COALESCE(SUM(monto), 0) FROM operaciones WHERE estado = 'ABIERTA' AND ronda = ?", self.ronda), 2)

    def total(self):
        return round(self.saldo() + self.en_juego(), 2)

    def _mover(self, tipo, monto, op=None):
        s = round(self.saldo() + monto, 2)
        if s < 0:
            raise NoOperar("No alcanzan los créditos")
        self.db.c.execute("INSERT INTO movimientos (ronda, cuando, tipo, operacion_id, monto, saldo) VALUES (?, ?, ?, ?, ?, ?)",
                          (self.ronda, tiempo.iso(self.db.reloj()), tipo, op, round(monto, 2), s))

    def reiniciar(self, nota="Reinicio pedido", creditos=None):
        """Empieza una ronda nueva con el saldo inicial. El historial anterior se conserva; no se puede con operaciones abiertas."""
        if self.db.valor("SELECT COUNT(*) FROM operaciones WHERE estado = 'ABIERTA'"):
            raise NoOperar("Hay operaciones abiertas: espera a que terminen para empezar otra ronda")
        if creditos is not None:
            self.cfg.update(self.db.cambiar_config({"simulador.creditos_iniciales": creditos}))
        with self.db.tx():
            n = (self.db.leer("ronda") or 0) + 1
            ini = float(self.cfg["simulador.creditos_iniciales"])
            self.db.guardar("ronda", n)
            self.db.guardar("bot", {"estado": ACTIVO, "motivo": "", "desde": tiempo.iso(self.db.reloj())})
            self._referencias(ini)
            self._mover("INICIO", ini)
            self.db.anotar("info", "ronda", f"Ronda {n}: {ini:g} créditos virtuales. {nota}")

    # ───────── estado del bot ─────────
    def _referencias(self, total):
        """Desde dónde se cuentan la caída y la racha (al reanudar, se empieza a contar otra vez)."""
        self.db.guardar("maximo", total)
        self.db.guardar("racha_desde", self.db.valor("SELECT COALESCE(MAX(id), 0) FROM operaciones"))

    def estado(self):
        b = self.db.leer("bot", {"estado": ACTIVO, "motivo": ""})
        if b["estado"] == PAUSA_DIA and b.get("dia") != tiempo.dia(self.db.reloj()):
            b = self.poner(ACTIVO, "Empezó otro día")
        return b

    def poner(self, estado, motivo=""):
        b = {"estado": estado, "motivo": motivo, "desde": tiempo.iso(self.db.reloj()), "dia": tiempo.dia(self.db.reloj())}
        with self.db.tx():
            self.db.guardar("bot", b)
            self.db.anotar("aviso" if estado in (PAUSA_DIA, DETENIDO) else "info", "bot", f"{estado}: {motivo}" if motivo else estado)
        return b

    def pausar(self, motivo="Pausado a mano"):
        return self.poner(PAUSADO, motivo)

    def reanudar(self):
        self._referencias(self.total())
        if self.db.leer("bot", {}).get("estado") == PAUSA_DIA:
            self.db.guardar("perdida_perdonada", {"dia": tiempo.dia(self.db.reloj()), "neto": self.neto_dia()})
        return self.poner(ACTIVO, "Reanudado a mano")

    def neto_dia(self, dia=None):
        """Resultado de lo que se liquidó en el día."""
        dia = dia or tiempo.dia(self.db.reloj())
        return round(self.db.valor("SELECT COALESCE(SUM(neto), 0) FROM operaciones WHERE ronda = ? AND estado <> 'ABIERTA' AND substr(liquidada, 1, 10) = ?",
                                   self.ronda, dia), 2)

    def racha_perdidas(self):
        n = 0
        for f in self.db.filas("SELECT estado FROM operaciones WHERE ronda = ? AND id > ? AND estado IN ('GANADA', 'PERDIDA') ORDER BY liquidada DESC, id DESC",
                               self.ronda, self.db.leer("racha_desde", 0)):
            if f["estado"] == "GANADA":
                break
            n += 1
        return n

    def revisar_paradas(self):
        """Condiciones de parada. Devuelve el estado que queda."""
        b, c = self.estado(), self.cfg
        total = self.total()
        maximo = max(self.db.leer("maximo", total), total)
        self.db.guardar("maximo", maximo)
        if b["estado"] != ACTIVO:
            return b
        lim = c["paradas.saldo_minimo"]
        if lim and total < lim:
            return self.poner(DETENIDO, f"El saldo ({total:g}) bajó del mínimo de {lim:g} créditos")
        lim = c["paradas.caida_maxima_pct"]
        if lim and maximo > 0 and (maximo - total) / maximo * 100 >= lim - 1e-9:
            return self.poner(DETENIDO, f"El saldo cayó {(maximo - total) / maximo:.0%} desde su máximo de {maximo:g}")
        lim, n = c["paradas.racha_perdidas"], self.racha_perdidas()
        if lim and n >= lim:   # la cuenta vuelve a cero: mañana opera otra vez
            self.db.guardar("racha_desde", self.db.valor("SELECT COALESCE(MAX(id), 0) FROM operaciones"))
            return self.poner(PAUSA_DIA, f"{n} pérdidas seguidas")
        lim = c["paradas.perdida_dia"]
        if lim:
            per = self.db.leer("perdida_perdonada") or {}
            neto = self.neto_dia() - (per.get("neto", 0) if per.get("dia") == tiempo.dia(self.db.reloj()) else 0)
            if neto <= -lim + 1e-9:
                return self.poner(PAUSA_DIA, f"El día va en {neto:+g} créditos (límite {lim:g})")
        return b

    # ───────── montos y límites ─────────
    def monto(self, p, cuota):
        c, total = self.cfg, self.total()
        if c["simulador.modo_monto"] == "fijo":
            m = c["simulador.monto_fijo"]
        elif c["simulador.modo_monto"] == "porcentaje":
            m = total * c["simulador.monto_porcentaje"] / 100
        else:
            k = (p * cuota - 1) / (cuota - 1) if p else 0
            m = total * max(0.0, k) * c["simulador.kelly_fraccion"]
        return int(min(m, c["simulador.monto_maximo"]) * 100) / 100   # siempre hacia abajo

    def _limites(self, monto, juegos):
        c, dia = self.cfg, tiempo.dia(self.db.reloj())
        b = self.estado()
        if b["estado"] != ACTIVO:
            raise NoOperar(f"el bot está {b['estado']}: {b['motivo']}")
        if monto < 1:
            raise NoOperar("el monto queda en menos de 1 crédito")
        n, usado = self.db.c.execute("SELECT COUNT(*), COALESCE(SUM(monto), 0) FROM operaciones WHERE ronda = ? AND dia = ?", (self.ronda, dia)).fetchone()
        if n >= c["limites.operaciones_dia"]:
            raise NoOperar(f"límite de {c['limites.operaciones_dia']} operaciones por día")
        if usado + monto > c["limites.creditos_dia"] + 1e-9:
            raise NoOperar(f"límite de {c['limites.creditos_dia']:g} créditos por día")
        if self.en_juego() + monto > self.total() * c["limites.exposicion_pct"] / 100 + 1e-9:
            raise NoOperar(f"ya hay {self.en_juego():g} créditos en juego (tope {c['limites.exposicion_pct']:g} % del saldo)")
        if monto > self.saldo() + 1e-9:
            raise NoOperar("no alcanzan los créditos")
        for j in juegos:
            k = self.db.valor("SELECT COUNT(*) FROM piernas p JOIN operaciones o ON o.id = p.operacion_id WHERE p.juego = ? AND o.tipo = 'simple'", j)
            if k >= c["limites.por_evento"]:
                raise NoOperar("ya hay una operación en ese partido")

    # ───────── registrar ─────────
    def _registrar(self, clave, tipo, monto, cuota, apuesta, piernas, nota=""):
        db, ya = self.db, tiempo.iso(self.db.reloj())
        op = db.c.execute("INSERT INTO operaciones (clave, ronda, tipo, creada, dia, monto, cuota, apuesta, nota) VALUES (?,?,?,?,?,?,?,?,?)",
                          (clave, self.ronda, tipo, ya, tiempo.dia(db.reloj()), monto, cuota, apuesta, nota)).lastrowid
        for x in piernas:
            db.c.execute(f"INSERT INTO piernas (operacion_id, {', '.join(x)}) VALUES (?{', ?' * len(x)})", (op, *x.values()))
        self._mover("APUESTA", -monto, op)
        return op

    def simular(self, rec_id, r, v):
        """Registra una operación simple ya validada. Todo o nada, y nunca dos veces la misma."""
        clave = "s|" + r.huella
        with self.db.tx():
            if self.db.valor("SELECT 1 FROM operaciones WHERE clave = ?", clave):
                raise NoOperar("esa apuesta ya se simuló")
            m = self.monto(r.p, v.cuota)
            self._limites(m, [r.juego])
            op = self._registrar(clave, "simple", m, v.cuota, r.apuesta, [dict(
                recomendacion_id=rec_id, cat=r.cat, juego=r.juego, deporte=r.deporte, liga=r.liga, local=r.local, visita=r.visita, inicio=r.inicio,
                sin_hora=int(r.sin_hora), mercado=r.mercado, lado=r.lado, linea=r.linea, apuesta=r.apuesta, cuota=v.cuota, cuota_cierre=v.cuota,
                p=r.p, evento_id=v.evento.id, evento_tb=v.evento.nombre, url=v.evento.url)])
            self.db.anotar("info", "operacion", f"#{op} {r.apuesta} a {v.cuota:.2f} por {m:g} créditos · {r.visita} @ {r.local}")
        return op

    def combinar(self, dia):
        """Una combinada virtual por día con las simples abiertas de ese día (partidos distintos), en orden de valor."""
        c = self.cfg
        if not c["combinadas.activas"]:
            return None
        n, ya = c["combinadas.patas"], tiempo.iso(self.db.reloj())
        ps = self.db.filas("SELECT p.* FROM piernas p JOIN operaciones o ON o.id = p.operacion_id WHERE o.tipo = 'simple' AND o.estado = 'ABIERTA' "
                           "AND o.ronda = ? AND substr(p.inicio, 1, 10) = ? AND p.inicio > ? AND p.sin_hora = 0 ORDER BY p.p * p.cuota DESC", self.ronda, dia, ya)
        vistos, elegidas = set(), []
        for p in ps:
            if p["juego"] not in vistos and len(elegidas) < n:
                vistos.add(p["juego"])
                elegidas.append(p)
        if len(elegidas) < n or self.db.valor("SELECT 1 FROM operaciones WHERE clave = ?", f"c|{dia}"):
            return None
        cuota = 1.0
        for p in elegidas:
            cuota *= p["cuota"]
        with self.db.tx():
            m = c["combinadas.monto"]
            self._limites(m, [])
            quita = ("id", "operacion_id", "estado", "marcador", "origen_resultado")
            op = self._registrar(f"c|{dia}", "combinada", m, round(cuota, 3), " + ".join(p["apuesta"] for p in elegidas),
                                 [{k: x for k, x in p.items() if k not in quita} for p in elegidas])
            self.db.anotar("info", "operacion", f"#{op} combinada de {n} a {cuota:.2f} por {m:g} créditos")
        return op

    # ───────── liquidar ─────────
    def calificar_pierna(self, pid, estado, marcador="", fuente=""):
        if estado not in FINALES:
            raise ValueError(estado)
        with self.db.tx():
            p = self.db.una("SELECT * FROM piernas WHERE id = ?", pid)
            if not p or p["estado"] != ABIERTA:
                return None
            self.db.c.execute("UPDATE piernas SET estado = ?, marcador = ?, origen_resultado = ? WHERE id = ?", (estado, marcador, fuente, pid))
            return self._cerrar(p["operacion_id"])

    def _cerrar(self, op_id):
        """Cierra la operación si ya se sabe su resultado. Las selecciones devueltas o anuladas no cuentan para el pago."""
        o = self.db.una("SELECT * FROM operaciones WHERE id = ?", op_id)
        ps = self.db.filas("SELECT estado, cuota FROM piernas WHERE operacion_id = ?", op_id)
        if o["estado"] != ABIERTA:
            return None
        est = [p["estado"] for p in ps]
        if "PERDIDA" in est:
            fin, pago = "PERDIDA", 0.0
        elif ABIERTA in est:
            return None
        elif "GANADA" in est:
            cuota = 1.0
            for p in ps:
                cuota *= p["cuota"] if p["estado"] == "GANADA" else 1.0
            fin, pago = "GANADA", int(o["monto"] * cuota * 100 + 1e-6) / 100
        else:
            fin, pago = ("ANULADA" if set(est) == {"ANULADA"} else "DEVUELTA"), o["monto"]
        neto = round(pago - o["monto"], 2)
        self.db.c.execute("UPDATE operaciones SET estado = ?, pago = ?, neto = ?, liquidada = ? WHERE id = ? AND estado = 'ABIERTA'",
                          (fin, pago, neto, tiempo.iso(self.db.reloj()), op_id))
        if o["ronda"] == self.ronda and pago:
            self._mover("PAGO" if fin == "GANADA" else "DEVOLUCION", pago, op_id)
        self.db.anotar("info", "resultado", f"#{op_id} {o['apuesta']}: {fin} ({neto:+g})")
        return fin

    def anotar_cierre(self, cartelera, buscar_cuota):
        """Mientras el partido no empiece, guarda la última cuota vista: sirve para saber si se entró a buen precio."""
        ya = self.db.reloj()
        for p in self.db.filas("SELECT * FROM piernas WHERE estado = 'ABIERTA'"):
            if tiempo.leer(p["inicio"]) > ya:
                c = buscar_cuota(p, cartelera)
                if c and c != p["cuota_cierre"]:
                    self.db.c.execute("UPDATE piernas SET cuota_cierre = ? WHERE id = ?", (c, p["id"]))


def calificar(p, gl, gv, prorroga=False):
    return mercados.calificar(p["mercado"], p["lado"], p["linea"], gl, gv, prorroga)
