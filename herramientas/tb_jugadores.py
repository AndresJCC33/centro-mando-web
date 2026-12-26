"""Líneas por jugador de TriunfoBet (26-dic, pedido de Andrés) → datos/tb_jugadores.json.

Las cuotas públicas de «Especiales por jugador» de cada juego de NBA y NFL (la misma fuente de triunfobet.py, sin iniciar sesión). Se
leen hasta que el juego empieza y ahí se quedan: la última lectura es la línea con la que cerró. La página las enseña en Jugadores
antes del juego y, en vivo y al final, contra lo que hizo cada jugador. No tocan los picks.
{generado, juegos: {id: {t, l: [[jugador, {k: [línea, más, menos]}]], v: […]}}}; se guardan 4 días.
Uso: python herramientas/tb_jugadores.py
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import triunfobet as TB  # noqa: E402

SALIDA = os.path.join(TB.DATOS, "tb_jugadores.json")
CCS = timezone(timedelta(hours=-4))
# mercado de TriunfoBet (más/menos del juego completo, con prórroga) → nuestra clave
TIPOS = {"NBA": {768: "pts", 772: "reb", 770: "ast", 774: "tpm", 30072: "pra"},
         "NFL": {759: "pass_yds", 761: "pass_td", 764: "rush_yds", 765: "rec_yds", 767: "rec"}}
MAS, MENOS = 2501, 2502
HORAS = {"NBA": 24, "NFL": 48}


def leer_detalle(d, dep, inv=False):
    """{l: [[jugador, {k: [línea, más, menos]}]], v: […]} de la respuesta de un juego; inv: TriunfoBet los tiene al revés."""
    od = {o["id"]: o for o in d.get("odds") or []}
    eq = [c["id"] for c in d.get("competitors") or []]
    out = {"l": {}, "v": {}}
    for m in d.get("childMarkets") or []:
        k, n = TIPOS[dep].get(m.get("typeId")), (m.get("childName") or "").strip()
        if not k or not n or m.get("competitorId") not in eq[:2]:
            continue
        ids = [i for g in m.get("desktopOddIds") or m.get("mobileOddIds") or [] for i in (g if isinstance(g, list) else [g])]
        por = {}   # línea → {más, menos}
        for o in (od[i] for i in ids if i in od):
            if o.get("oddStatus", 0) == 0 and o.get("price") and o.get("typeId") in (MAS, MENOS):
                try:
                    por.setdefault(float(o.get("sv") or str(m.get("sv")).split("|")[0]), {})[o["typeId"]] = round(float(o["price"]), 3)
                except ValueError:
                    continue
        dos = [(abs(1 / p[MAS] - 1 / p[MENOS]), li, p) for li, p in por.items() if len(p) == 2]
        if dos:   # la línea principal: la más pareja
            _, li, p = min(dos, key=lambda x: x[:2])
            lado = "lv"[(eq.index(m["competitorId"]) == 1) != inv]
            out[lado].setdefault(n, {})[k] = [li, p[MAS], p[MENOS]]
    return {s: [[n, st] for n, st in x.items()] for s, x in out.items()}


def correr(ahora=None, bajar=None):
    ahora = ahora or datetime.now(timezone.utc)
    bajar = bajar or (lambda e: TB._j(f"{TB.API}/GetEventDetails?{TB.Q}&eventId={e}"))
    try:
        with open(SALIDA, encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError):
        doc = {"juegos": {}}
    J = {i: x for i, x in doc["juegos"].items() if datetime.fromisoformat(x["ini"]) > ahora - timedelta(days=4)}
    ev = TB.cargar()["eventos"]
    n = mal = 0
    for g in json.load(open(os.path.join(TB.DATOS, "juegos_analisis.json"), encoding="utf-8"))["juegos"]:
        dep = g.get("deporte")
        if dep not in TIPOS or g.get("sin_hora"):
            continue
        falta = datetime.fromisoformat(g["inicio"]) - ahora
        if not timedelta(minutes=1) < falta < timedelta(hours=HORAS[dep]):
            continue
        ant = J.get(g["id"])
        # a menos de 3 horas, en cada corrida; antes, cada hora
        if ant and falta > timedelta(hours=3) and ahora - datetime.fromisoformat(ant["t"]) < timedelta(minutes=55):
            continue
        e, inv = TB.buscar(g, ev)
        if not e:
            continue
        try:
            x = leer_detalle(bajar(e["id"]), dep, inv)
        except Exception as z:  # noqa: BLE001  se queda la lectura anterior
            mal += 1
            print("TriunfoBet jugadores:", g["id"], type(z).__name__)
            if mal >= 3:
                break
            continue
        if x["l"] or x["v"]:
            J[g["id"]] = {"t": ahora.astimezone(CCS).isoformat(timespec="minutes"), "ini": g["inicio"], **x}
            n += 1
    with open(SALIDA, "w", encoding="utf-8") as f:
        json.dump({"generado": ahora.astimezone(CCS).isoformat(timespec="minutes"), "juegos": J}, f, ensure_ascii=False, separators=(",", ":"))
    print(f"TriunfoBet jugadores: {n} juegos leídos, {len(J)} guardados")
    return J


if __name__ == "__main__":
    correr()
