"""El ciclo completo: leer picks → liquidar lo terminado → revisar paradas → validar → simular → registrar.

El ciclo corre igual en la nube, en una computadora o desde los paneles. En PAUSA sigue leyendo y liquidando, pero no opera.
"""
import json
import time

from . import destino, origen, resultados, simulador, tiempo, validador
from .db import Ocupado
from .red import Lector


class Bot:
    def __init__(self, db, lector=None, pagina=None):
        self.db, self._lector, self.pagina = db, lector, pagina
        self.cfg = db.config()
        self.sim = simulador.Simulador(db, self.cfg)

    def lector(self):
        return self._lector or Lector(self.cfg["origen.base"], self.cfg["bot.reintentos"])

    # ───────── 1. recomendaciones ─────────
    def _guardar_picks(self, L):
        db, ya, nuevas = self.db, tiempo.iso(self.db.reloj()), 0
        vistas = set()
        for r in L.picks:
            vistas.add(r.huella)
            x = db.una("SELECT id, estado FROM recomendaciones WHERE huella = ?", r.huella)
            if not x:
                nuevas += 1
                db.c.execute("INSERT INTO recomendaciones (huella, ref, juego, cat, deporte, liga, local, visita, inicio, sin_hora, mercado, lado, linea, apuesta, "
                             "cuota_origen, casa_origen, p, url_tb, fuente, primero, ultimo, estado) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'NUEVA')",
                             (r.huella, r.ref, r.juego, r.cat, r.deporte, r.liga, r.local, r.visita, r.inicio, int(r.sin_hora), r.mercado, r.lado, r.linea,
                              r.apuesta, r.cuota, r.casa, r.p, r.url_tb, r.fuente, ya, ya))
                db.anotar("info", "pick", f"{origen.NOMBRE_CAT[r.cat]}: {r.apuesta} a {r.cuota or 0:.2f} · {r.visita} @ {r.local}")
            elif x["estado"] in ("NUEVA", "EN_ESPERA", "RETIRADA"):
                db.c.execute("UPDATE recomendaciones SET ultimo = ?, cat = ?, ref = ?, cuota_origen = ?, casa_origen = ?, p = ?, url_tb = ?, inicio = ?, "
                             "estado = CASE estado WHEN 'RETIRADA' THEN 'EN_ESPERA' ELSE estado END WHERE id = ?",
                             (ya, r.cat, r.ref, r.cuota, r.casa, r.p, r.url_tb, r.inicio, x["id"]))
            else:
                db.c.execute("UPDATE recomendaciones SET ultimo = ? WHERE id = ?", (ya, x["id"]))
        for x in db.filas("SELECT id, huella, inicio, motivo FROM recomendaciones WHERE estado IN ('NUEVA', 'EN_ESPERA')"):
            if x["huella"] in vistas:
                continue
            empezo = tiempo.leer(x["inicio"]) <= db.reloj()
            db.c.execute("UPDATE recomendaciones SET estado = ?, motivo = ? WHERE id = ?",
                         ("DESCARTADA" if empezo else "RETIRADA",
                          f"Empezó sin operarse. {x['motivo'] or ''}".strip() if empezo else
                          "El Centro de Mando ya no lo recomienda" + (f" (antes: {x['motivo']})" if x["motivo"] else ""), x["id"]))
        malos = [f"{t}: {m}" for t, m in L.malos]
        for t in malos:
            if t not in (db.leer("malos") or []):
                db.anotar("aviso", "pick", f"No se opera · {t}")
        db.guardar("malos", malos)
        return nuevas

    # ───────── 2. operar ─────────
    def _operar(self, L, cartelera):
        db, n, espera = self.db, 0, 0
        ids = {x["huella"]: x for x in db.filas("SELECT id, huella, motivo FROM recomendaciones WHERE estado IN ('NUEVA', 'EN_ESPERA')")}
        # primero lo que empieza antes; a la misma hora, la categoría más fuerte
        for r in sorted(L.picks, key=lambda r: (r.inicio, origen.ORDEN[r.cat])):
            x = ids.get(r.huella)
            if not x:
                continue
            v = validador.validar(r, cartelera, self.cfg, db.reloj())
            estado, motivo, op = ("DESCARTADA" if v.final else "EN_ESPERA"), v.motivo, None
            if v.ok:
                try:
                    op = self.sim.simular(x["id"], r, v)
                    estado, motivo, n = "SIMULADA", None, n + 1
                except simulador.NoOperar as e:
                    estado, motivo = "EN_ESPERA", str(e)
            espera += estado == "EN_ESPERA"
            if motivo and motivo.split(":")[0] != (x["motivo"] or "").split(":")[0]:   # el mismo freno no se anota en cada vuelta
                db.anotar("info", "espera" if estado == "EN_ESPERA" else "descarte", f"{r.apuesta} · {motivo}")
            db.c.execute("UPDATE recomendaciones SET estado = ?, motivo = ?, revisiones = revisiones + 1, cuota_tb = ?, evento_tb = ?, controles = ?, operacion_id = ? "
                         "WHERE id = ?", (estado, motivo, v.cuota, v.evento.nombre if v.evento else None, json.dumps(v.controles, ensure_ascii=False), op, x["id"]))
        return n, espera

    def _cuota_de(self, p, cartelera):
        from . import mercados, nombres
        e = next((e for e in cartelera.eventos if e.id == p["evento_id"]), None)
        if not e:
            return None
        inv = nombres.puntaje(p["local"], p["visita"], e.local, e.visita)[2]
        return mercados.cuotas(e.crudo, inv).get((p["mercado"], p["lado"], p["linea"]))

    # ───────── ciclo ─────────
    def ciclo(self):
        """Una vuelta completa. Devuelve un resumen; nunca deja la base a medias."""
        db, t0 = self.db, time.time()
        self.cfg = self.sim.cfg = db.config()
        R = {"ok": False, "vistas": 0, "nuevas": 0, "simuladas": 0, "en_espera": 0, "liquidadas": 0, "error": None}
        with db.turno():
            inicio, errores = tiempo.iso(db.reloj()), []
            lector = self.lector()
            L = C = None
            try:
                R["liquidadas"] = resultados.liquidar(self.sim, resultados.Marcadores.leer(lector), self.cfg)
            except Exception as e:  # noqa: BLE001
                errores.append(f"resultados: {e}")
            try:
                L = origen.leer(self.cfg, lector, self.pagina)
                edad = tiempo.minutos(L.generado, db.reloj()) if L.generado else 1e9
                if edad > self.cfg["origen.max_antiguedad_min"]:
                    raise RuntimeError(f"los picks son de hace {edad:.0f} min" if edad < 1e8 else "los picks no traen hora")
                with db.tx():
                    R["vistas"], R["nuevas"] = len(L.picks), self._guardar_picks(L)
            except Exception as e:  # noqa: BLE001
                errores.append(f"picks: {e}")
                L = None
            try:
                C = destino.leer(lector)
                self.sim.anotar_cierre(C, self._cuota_de)
            except Exception as e:  # noqa: BLE001
                errores.append(f"TriunfoBet: {e}")
            est = self.sim.revisar_paradas()
            if L and C:
                R["simuladas"], R["en_espera"] = self._operar(L, C)
                if est["estado"] == simulador.ACTIVO:
                    try:
                        self.sim.combinar(tiempo.dia(db.reloj()))
                    except simulador.NoOperar as e:
                        errores += [] if "límite" in str(e) or "tope" in str(e) else [str(e)]
            R["ok"], R["error"] = not errores, "; ".join(errores) or None
            self._conexion(R)
            db.c.execute("INSERT INTO ciclos (inicio, segundos, ok, vistas, nuevas, simuladas, en_espera, liquidadas, error) VALUES (?,?,?,?,?,?,?,?,?)",
                         (inicio, round(time.time() - t0, 2), int(R["ok"]), R["vistas"], R["nuevas"], R["simuladas"], R["en_espera"], R["liquidadas"], R["error"]))
            db.c.execute("DELETE FROM ciclos WHERE id <= (SELECT MAX(id) FROM ciclos) - 3000")
            db.c.execute("DELETE FROM registro WHERE id <= (SELECT MAX(id) FROM registro) - 20000")
        return R

    def _conexion(self, R):
        """Cuenta los fallos seguidos; avisa al tercero y cuando vuelve. No apaga nada: la vuelta siguiente reintenta sola."""
        n = self.db.leer("fallos", 0)
        if R["ok"]:
            if n >= 3:
                self.db.anotar("info", "conexion", f"Volvió la conexión después de {n} intentos")
            self.db.guardar("fallos", 0)
        else:
            self.db.guardar("fallos", n + 1)
            if n + 1 == 3 or (n == 0 and "no tiene la forma" in R["error"]):
                self.db.anotar("aviso", "conexion", f"Sin datos: {R['error']}. Se sigue intentando")

    def correr(self, parar=lambda: False, dormir=time.sleep):
        """Bucle continuo. Si falla una vuelta, espera más (hasta 30 min) y vuelve a intentar."""
        while not parar():
            try:
                R = self.ciclo()
                print(tiempo.iso(self.db.reloj())[:16], R, flush=True)
            except Ocupado as e:
                print(e, flush=True)
            except Exception as e:  # noqa: BLE001
                self.db.guardar("fallos", self.db.leer("fallos", 0) + 1)
                self.db.anotar("error", "bot", f"{type(e).__name__}: {e}")
                print("ERROR", type(e).__name__, e, flush=True)
            espera = min(self.cfg["bot.intervalo_seg"] * 2 ** min(self.db.leer("fallos", 0), 4), max(1800, self.cfg["bot.intervalo_seg"]))
            hasta = time.time() + espera
            while time.time() < hasta and not parar():
                dormir(min(5, max(0.1, hasta - time.time())))
