"""Versión para el Apple Watch (24-dic, pregunta de Andrés: «¿puedo ver la página desde el reloj?»).

El reloj abre páginas desde Mensajes o Mail, pero la página completa baja más de 6 MB de datos. Esta es una sola página de pocos
KB, ya armada y sin programas: los picks que se juegan en TriunfoBet y los juegos del día. Usa los mismos archivos que la página.

Escribe reloj/index.html. Uso: python herramientas/reloj.py   (lo corre tb_rapido.yml, cada ~15 min)
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from html import escape

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATOS = os.path.join(RAIZ, "datos")
SALIDA = os.path.join(RAIZ, "reloj", "index.html")
CCS = timezone(timedelta(hours=-4))
ABIERTAS = 10     # con más juegos que estos, cada liga sale plegada
DOS = ("Trail Blazers", "Blue Jackets", "Maple Leafs", "Golden Knights", "Red Wings")
ORDEN = ["NFL", "NBA", "LVBP", "Fútbol", "NCAAF", "NHL", "NCAAB"]
CAT = {"oro": "Dorado", "dale": "CTF"}


def leer(n):
    try:
        with open(os.path.join(DATOS, n + ".json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def ini(x):
    if x.get("sin_hora"):
        return datetime.fromisoformat(str(x["inicio"])[:10] + "T23:59:00-04:00")
    d = datetime.fromisoformat(str(x["inicio"]).replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=CCS)


def dia(x):
    return str(x["inicio"])[:10] if x.get("sin_hora") else ini(x).astimezone(CCS).date().isoformat()


def hora(x):
    if x.get("sin_hora"):
        return "sin hora"
    return _h(ini(x))


def _h(d):
    d = d.astimezone(CCS)
    return f"{(d.hour % 12) or 12}:{d.minute:02d} {'am' if d.hour < 12 else 'pm'}"


def am(c):
    """Cuota americana, como en la página."""
    return f"+{round((c - 1) * 100)}" if c >= 2 else f"−{round(100 / (c - 1))}"


def corto(g, lado):
    n = g["local"] if lado == "l" else g["visita"]
    if g["deporte"] in ("NBA", "NFL", "NHL"):
        return next((d for d in DOS if n.endswith(d)), n.split()[-1])
    if g["deporte"] in ("NCAAB", "NCAAF") and len(g.get("cod") or []) == 2:
        return g["cod"][0 if lado == "l" else 1]
    return n


def picks(PD, G, ahora):
    """Los mismos que muestra la página: Dorado, CTF y Pick por jugar que se juegan en TriunfoBet."""
    from avisar import jugable_tb
    vivos = [x for x in PD.get("ahora") or [] if x.get("cat") in CAT and x.get("tipo") != "jugador" and ini(x) > ahora]
    oro = {x["juego"] for x in vivos if x["cat"] == "oro" and jugable_tb(x)}
    out = []
    for x in vivos:
        if not jugable_tb(x) or (x["cat"] == "dale" and x["juego"] in oro):
            continue
        c = x["cuota"] if x["casa"] == "TriunfoBet" else (x.get("tb") or {}).get("cuota") or x["cuota"]
        out.append((ini(x), CAT[x["cat"]], x["apuesta"], c, x))
    con = {h.get("juego") for h in (PD.get("hist") or {}).values() if h.get("cat") in CAT} | {x["juego"] for x in vivos}
    for g in G:
        m = g.get("mejor")
        if not g.get("apostar") or not m or g["id"] in con or ini(g) <= ahora:
            continue
        q = m.get("meta") or {}
        o = next((o for o in (g.get("tb") or {}).get("op") or [] if o.get("m") == ("ml" if q.get("m") == "1x2" else q.get("m"))
                  and o.get("lado") == q.get("lado") and o.get("linea") == q.get("linea")), None)
        if jugable_tb({"casa": m.get("casa"), "tb": dict(o, conf=not o.get("viejo")) if o else None}):
            out.append((ini(g), "Pick", m["apuesta"], m["cuota"] if m["casa"] == "TriunfoBet" else o["cuota"], g))
    return sorted(out, key=lambda x: x[0])


def _over(t):
    return t.replace("Over ", "Más de ").replace("Under ", "Menos de ")


def fila(g, rec):
    fin = next((f["p"] for f in g.get("fuentes") or [] if f["n"] == "FINAL"), None)
    if fin and len(fin) == 3:
        P = {"l": fin[0], "e": fin[1], "v": fin[2]}
    else:
        pl = fin[0] if fin else None if g.get("p_fav") is None else g["p_fav"] if g.get("favorito") == g["local"] else 1 - g["p_fav"]
        P = {"l": pl, "v": None if pl is None else 1 - pl}
    ml = {o["lado"]: o["cuota"] for o in (g.get("tb") or {}).get("op") or [] if o.get("m") == "ml" and o.get("cuota")}
    top = max((p for p in P.values() if p is not None), default=None)
    h = [f'<div class="j"><p class="h">{hora(g)}</p>']
    for k in ("l", "v", "e"):
        if k not in P:
            continue
        nom = "Empate" if k == "e" else corto(g, k)
        h.append(f'<p class="e{" f" if P[k] is not None and P[k] == top else ""}"><span>{escape(nom)}</span>'
                 f'<i>{am(ml[k]) if k in ml else ""}</i><b>{"—" if P[k] is None else f"{P[k] * 100:.0f} %"}</b></p>')
    for x in (rec.get(g["id"]) or {}).get("si") or []:
        t = x["apuesta"]
        for lado in ("l", "v"):
            t = t.replace(g["local"] if lado == "l" else g["visita"], corto(g, lado))
        h.append(f'<p class="d">Dinero: {escape(t)}</p>')
    return "".join(h) + "</div>"


CSS = """*{box-sizing:border-box;margin:0;padding:0}
body{background:#000;color:#fff;font:15px/1.25 -apple-system,system-ui,sans-serif;padding:4px 6px 24px;-webkit-text-size-adjust:100%}
h1{font-size:17px;color:#ff6b2c}h2{font-size:16px;margin:14px 0 4px}small,.h,.n{color:#9aa0ab;font-size:12px;font-weight:400}
.p{border:1px solid #22a552;background:#0c2415;border-radius:10px;padding:7px 9px;margin-top:6px}.p b{display:block;font-size:16px}.p em{font-style:normal;color:#4ade80;font-weight:700}
.p.oro{border-color:#f5b942;background:#2a2008}.p.oro em{color:#f5b942}
.j{background:#15181e;border-radius:10px;padding:6px 9px;margin-top:5px}
.e{display:flex;gap:6px;align-items:baseline;color:#b9bec8}.e span{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.e i{font-style:normal;font-size:12px;color:#9aa0ab}.e b{min-width:40px;text-align:right}.e.f{color:#fff}.e.f span{font-weight:700}
.d{color:#f5b942;font-size:13px;margin-top:3px}summary{padding:7px 0;font-weight:700;font-size:15px}summary small{font-weight:400}"""


def armar(PD, JA, DIN, ahora):
    G = [g for g in JA.get("juegos") or [] if ini(g) > ahora and not g.get("en_juego")]
    hoy = ahora.astimezone(CCS).date()
    man = (hoy + timedelta(days=1)).isoformat()
    hoy = hoy.isoformat()
    ps = picks(PD, G, ahora)
    h = ['<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">',
         '<meta name="disabled-adaptations" content="watch"><meta name="robots" content="noindex"><title>Centro</title>',
         '<link rel="apple-touch-icon" href="../iconos/icono-180.png">', f"<style>{CSS}</style></head><body><main>",
         f"<h1>Centro <small>{_h(ahora)}</small></h1>"]
    for _, cat, ap, c, x in ps:
        cuando = "" if dia(x) == hoy else "mañana, " if dia(x) == man else f"{dia(x)[8:]}/{dia(x)[5:7]}, "
        h.append(f'<div class="p{" oro" if cat == "Dorado" else ""}"><small>{cat} · {escape(x["deporte"])}</small><b>{escape(_over(ap))}</b><em>{am(c)}</em> <small>{cuando}{hora(x)}</small></div>')
    if not ps:
        h.append('<p class="n">Sin picks en TriunfoBet ahora.</p>')
    rec = DIN.get("rec") or {}
    hay = 0
    for d, nom in ((hoy, "Hoy"), (man, "Mañana")):
        xs = [g for g in G if dia(g) == d]
        if not xs:
            continue
        hay += 1
        h.append(f"<h2>{nom} <small>{len(xs)} juego{'' if len(xs) == 1 else 's'}</small></h2>")
        ligas = {}
        for g in sorted(xs, key=ini):
            ligas.setdefault((ORDEN.index(g["deporte"]) if g["deporte"] in ORDEN else 9, g["liga"]), []).append(g)
        for (_, liga), js in sorted(ligas.items()):
            ab = " open" if len(xs) <= ABIERTAS else ""
            h.append(f"<details{ab}><summary>{escape(liga)} <small>{len(js)}</small></summary>{''.join(fila(g, rec) for g in js)}</details>")
    if not hay:
        h.append('<p class="n">No hay juegos cargados para hoy ni mañana.</p>')
    return "".join(h) + "</main></body></html>\n"


def correr(ahora=None):
    ahora = ahora or datetime.now(timezone.utc)
    t = armar(leer("pick_dale"), leer("juegos_analisis"), leer("dinero"), ahora)
    os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
    with open(SALIDA, "w", encoding="utf-8") as f:
        f.write(t)
    print(f"reloj: {len(t.encode()) / 1024:.1f} KB")


if __name__ == "__main__":
    correr()
