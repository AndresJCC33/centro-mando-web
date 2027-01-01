"""Estudio sin picks (1-ene-2027): ligas que TriunfoBet ofrece, Pinnacle también, y la página no sigue → datos/estudio_ligas.json.

Hockey de Suecia, Finlandia y la AHL, y baloncesto de Australia. El 1-ene, de 33 juegos, los tres mejores daban de +2 a +3,5 %: parecido a lo
que ya seguimos. Aquí se anota lo que pague 2 % o más y qué precio le da Pinnacle en la última lectura antes del juego: si TriunfoBet de verdad
va atrasado, el valor se mantiene al cierre. Con ~100 anotadas se decide si entran. Cuesta 1 crédito por liga, tres veces al día.
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import precios as P  # noqa: E402
import triunfobet as TB  # noqa: E402

SALIDA = os.path.join(TB.DATOS, "estudio_ligas.json")
CCS = timezone(timedelta(hours=-4))
LIGAS = {"icehockey_sweden_hockey_league": ("SHL", "Hockey"), "icehockey_liiga": ("Liiga", "Hockey"), "icehockey_sweden_allsvenskan": ("HockeyAllsvenskan", "Hockey"),
         "icehockey_ahl": ("AHL", "Hockey"), "basketball_nbl": ("NBL", "Baloncesto")}
CADA_H, EV_MIN, EV_MAX = 7.5, 0.02, 0.15


def evento(e, eventos, dep):
    """(evento de TriunfoBet, al revés) de un partido de The Odds API, por hora y los dos nombres."""
    ini, mejor = datetime.fromisoformat(e["commence_time"].replace("Z", "+00:00")), (0, None, False)
    for x in eventos:
        if x["dep"] != dep or abs((datetime.fromisoformat(x["inicio"]) - ini).total_seconds()) > 3 * 3600:
            continue
        for inv, (a, b) in ((False, (x["local"], x["visita"])), (True, (x["visita"], x["local"]))):
            s = min(TB._simil(a, e["home_team"]), TB._simil(b, e["away_team"]))
            if s > mejor[0]:
                mejor = (s, x, inv)
    return mejor[1:] if mejor[0] >= 0.72 else (None, False)


def correr(ahora=None, pedir=None, eventos=None):
    ahora = ahora or datetime.now(timezone.utc)
    try:
        with open(SALIDA, encoding="utf-8") as f:
            E = json.load(f)
    except (OSError, ValueError):
        E = {"filas": {}, "vistos": 0}
    if E.get("generado") and ahora - datetime.fromisoformat(E["generado"]) < timedelta(hours=CADA_H):
        return None
    eventos = eventos if eventos is not None else TB.cargar()["eventos"]
    t, llave = ahora.astimezone(CCS).isoformat(timespec="minutes"), None
    if pedir is None:
        llave = P.clave_odds()
    for k, (liga, dep) in LIGAS.items():
        try:   # el hockey europeo viene a 60 minutos, con empate; el baloncesto, a dos vías
            xs = pedir(k) if pedir else P.api(f"/sports/{k}/odds", llave, bookmakers="pinnacle", markets="h2h", oddsFormat="decimal")[0]
        except Exception as z:  # noqa: BLE001
            print("estudio:", k, type(z).__name__)
            continue
        for e in xs:
            o = {y["name"]: y["price"] for b in e.get("bookmakers") or [] for m in b["markets"] if m["key"] == "h2h" for y in m["outcomes"]}
            tres = "Draw" in o
            if set(o) - {"Draw"} != {e["home_team"], e["away_team"]} or datetime.fromisoformat(e["commence_time"].replace("Z", "+00:00")) <= ahora:
                continue
            pj = P.sin_margen({n: 1 / c for n, c in o.items()})
            x, inv = evento(e, eventos, dep)
            q = (x or {}).get("ml3" if tres else "ml")
            for n, lado in ((e["home_team"], 0), *([("Draw", 1)] if tres else []), (e["away_team"], 2)):
                fid, c = f"{e['id']}|{n}", (q[2 - lado if inv else lado] if q else None)
                f = E["filas"].get(fid)
                if f:
                    f["ultimo"] = {"t": t, "p": round(pj[n], 4), "cuota": c, "ev_toma": round(pj[n] * f["cuota"] - 1, 4)}   # lo que vale al cierre la cuota que se habría tomado
                elif c:
                    E["vistos"] += 1
                    if EV_MIN <= pj[n] * c - 1 <= EV_MAX:
                        E["filas"][fid] = {"liga": liga, "local": e["home_team"], "visita": e["away_team"], "inicio": e["commence_time"], "apuesta": n, "t": t, "cuota": c,
                                           "p": round(pj[n], 4), "ev": round(pj[n] * c - 1, 4)}
    E["generado"] = t
    with open(SALIDA, "w", encoding="utf-8") as f:
        json.dump(E, f, ensure_ascii=False, separators=(",", ":"))
    print(f"estudio de ligas: {E['vistos']} cuotas vistas, {len(E['filas'])} con 2 % o más")
    return E


if __name__ == "__main__":
    correr()
