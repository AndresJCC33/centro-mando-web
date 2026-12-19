"""Prueba (solo lee): pasa partidos de copas UEFA inventados por el análisis de fútbol completo y muestra el motor."""
import os
import sys
from datetime import date
sys.path.insert(0, os.path.dirname(__file__))
import analisis_juego as A  # noqa: E402


def partido(clave, liga, l, v, pl, pe, pv):
    am = lambda p: round((1 / p - 1) * 100) if p < 0.5 else round(-100 / (1 / p - 1))  # noqa: E731
    return {"_clave": clave, "_liga": liga, "local": l, "visita": v, "inicio": "2027-01-21T20:00:00+00:00", "id": None, "tot": None,
            "lados": [{"nombre": l, "clave": l, "p": pl, "casa": "x", "mejor": am(pl)}, {"nombre": "Draw", "clave": "Draw", "p": pe, "casa": "x", "mejor": am(pe)},
                      {"nombre": v, "clave": v, "p": pv, "casa": "x", "mejor": am(pv)}]}


P = [partido("soccer_uefa_champs_league", "Champions League", "Real Madrid", "Manchester City", 0.42, 0.26, 0.32),
     partido("soccer_uefa_champs_league", "Champions League", "Slavia Praha", "Bayern Munich", 0.12, 0.18, 0.70),
     partido("soccer_uefa_europa_league", "Europa League", "Celtic", "Crvena Zvezda", 0.50, 0.26, 0.24),
     partido("soccer_uefa_europa_conference_league", "Conference League", "Shamrock Rovers", "FC Kairat", 0.45, 0.28, 0.27),
     partido("soccer_fa_cup", "Inglaterra · FA Cup", "Arsenal", "Tamworth", 0.93, 0.05, 0.02)]
out = A.futbol(P, date.today())
for g in out:
    print(g["liga"], "|", g["local"], "vs", g["visita"], "|", [(f["n"], f["p"]) for f in g["fuentes"]])
print("avisos:", A.AVISOS[:5])
