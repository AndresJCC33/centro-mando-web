"""Marcadores finales y liquidación. El resultado se calcula aquí y se compara con el que da el Centro de Mando: si no
coinciden, la operación queda abierta y se avisa, en vez de pagar algo dudoso."""
from datetime import timedelta

from . import nombres, simulador, tiempo

IGUAL = {"GANADO": "GANADA", "PERDIDO": "PERDIDA", "PUSH": "DEVUELTA", "NULO": "ANULADA"}
MIN_JUEGO = {"Fútbol": 105, "NBA": 120, "NCAAB": 105, "NHL": 130, "NFL": 160, "NCAAF": 165, "LVBP": 120, "LIDOM": 120, "LMP": 100, "MLB": 120}   # antes no puede haber terminado


class Marcadores:
    """marcador(pierna) → (goles local, goles visita, prórroga, fuente) o None."""

    def __init__(self, historial=None, espn=None, lvbp=None, picks=None):
        self.por_id = {x["id"]: x for x in (historial or {}).get("juegos") or [] if x.get("res")}
        self.espn = [x for x in (espn or {}).values() if x.get("gl") is not None and x.get("gv") is not None]
        self.lvbp = [x for x in (lvbp or {}).values() if x.get("final")]
        self.picks = (picks or {}).get("hist") or {}

    @classmethod
    def leer(cls, lector):
        g = lambda f: lector.json(f"datos/{f}.json", obligatorio=False)  # noqa: E731
        return cls(g("analisis_historial"), g("resultados"), g("lvbp_abridores"), g("pick_dale"))

    def _por_nombres(self, p, xs, margen_h):
        ini, hay = tiempo.leer(p["inicio"]), []
        for x in xs:
            d = tiempo.leer(x.get("inicio"))
            if not d or abs((d - ini).total_seconds()) > margen_h * 3600:
                continue
            bajo, _, inv = nombres.puntaje(p["local"], p["visita"], x["local"], x["visita"])
            if bajo >= 0.85:
                hay.append((x, inv))
        return hay[0] if len(hay) == 1 else (None, False)   # dos juegos posibles (doble cartelera): no se adivina

    def marcador(self, p):
        x = self.por_id.get(p["juego"])
        if x:
            return (*x["res"][:2], bool(x.get("prorroga")), "historial")
        if p["deporte"] in ("LVBP", "LIDOM", "LMP"):
            x, inv = self._por_nombres(p, self.lvbp, 14 if p["sin_hora"] else 3)
            if x:
                v, l = x["final"]
                return (v, l, False, p["deporte"]) if inv else (l, v, False, p["deporte"])
        x, inv = self._por_nombres(p, [e for e in self.espn if e.get("deporte") == p["deporte"]], 14 if p["sin_hora"] else 3)
        if x:
            pro = p["deporte"] == "Fútbol" and any(k in str(x.get("detalle", "")).upper() for k in ("AET", "PEN"))
            a, b = (x["gv"], x["gl"]) if inv else (x["gl"], x["gv"])
            return a, b, pro, "ESPN"
        return None

    def segun_centro(self, p, ref):
        """Lo que dice el Centro de Mando de esa misma apuesta, si la siguió."""
        h = self.picks.get(ref) or {}
        return IGUAL.get(h.get("resultado"))


def liquidar(sim, M, cfg):
    db, n = sim.db, 0
    ahora = db.reloj()
    dudas = set(db.leer("dudas", []))
    for p in db.filas("SELECT p.*, r.ref FROM piernas p JOIN operaciones o ON o.id = p.operacion_id LEFT JOIN recomendaciones r ON r.id = p.recomendacion_id "
                      "WHERE p.estado = 'ABIERTA' ORDER BY p.inicio"):
        ini = tiempo.leer(p["inicio"])
        if ahora < ini + timedelta(minutes=0 if p["sin_hora"] else MIN_JUEGO.get(p["deporte"], 120)):
            continue
        m = M.marcador(p)
        if m:
            gl, gv, pro, fuente = m
            est = simulador.calificar(p, gl, gv, pro)
            otro = M.segun_centro(p, p["ref"]) if p["ref"] else None
            if otro and otro != est:
                if p["id"] not in dudas:
                    dudas.add(p["id"])
                    db.anotar("aviso", "resultado", f"{p['apuesta']} ({gv}-{gl}): aquí da {est} y en el Centro de Mando {otro}. Queda abierta para revisarla")
                continue
            dudas.discard(p["id"])
            sim.calificar_pierna(p["id"], est, f"{gv}-{gl}" + (" (prórroga)" if pro else ""), fuente)
            n += 1
        elif ahora > ini + timedelta(hours=cfg["simulador.anular_sin_resultado_h"]):
            sim.calificar_pierna(p["id"], "ANULADA", "", "sin marcador")
            n += 1
    db.guardar("dudas", sorted(dudas))
    return n
