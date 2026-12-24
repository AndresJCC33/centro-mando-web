"""Versión para el Apple Watch (24-dic, pregunta de Andrés: «¿puedo ver la página desde el reloj?»).

El reloj abre páginas desde Mensajes o Mail, pero la página completa baja más de 6 MB de datos. Esta es una sola página de pocos
KB, ya armada y sin programas: los picks que se juegan en TriunfoBet y los juegos del día. Usa los mismos archivos que la página.

Escribe reloj/index.html. Uso: python herramientas/reloj.py   (lo corre tb_rapido.yml, cada ~15 min)
"""
import json
import os
import re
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
    if g["deporte"] == "LVBP":   # «Leones del Caracas» → «Leones»
        return "La Guaira" if "La Guaira" in n else n.split()[0]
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


def quien(x, ap):
    """El equipo del pick (por su nombre en la apuesta); en un total, el local."""
    return x["visita"] if str(ap).startswith(x.get("visita") or "\0") else x.get("local")


def _over(t):
    return t.replace("Over ", "Más de ").replace("Under ", "Menos de ")


def _rgb(h):
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def _lum(h):
    r, g, b = _rgb(h)
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255


def tono(COL, n, rival=None):
    """El color del equipo, con la misma regla de la página: ni casi negro, ni casi blanco, ni igual al del rival."""
    cs = [c for c in COL.get(n) or [] if re.fullmatch(r"#[0-9a-fA-F]{6}", str(c))]
    if not cs:
        return "#3a3f4a"
    for c in cs:
        if 0.05 < _lum(c) < 0.86 and (not rival or sum((a - b) ** 2 for a, b in zip(_rgb(c), _rgb(rival))) ** 0.5 > 90):
            return c
    return "#59606c"


def logo(u, cls, px=112):
    """Escudo de ESPN en tamaño chico (el original pesa mucho para el reloj); si no carga, el original; si tampoco, nada."""
    if not u:
        return ""
    q = u.split("espncdn.com", 1)
    chico = f"{q[0]}espncdn.com/combiner/i?img={q[1]}&w={px}&h={px}" if len(q) == 2 and q[1].startswith("/i/") else u
    return (f'<img class="{cls}" src="{escape(chico)}" alt="" loading="lazy" '
            f"onerror=\"this.onerror=function(){{this.remove()}};this.src='{escape(u)}'\">")


def fila(g, rec, LG=None, COL=None):
    LG, COL = LG or {}, COL or {}
    fin = next((f["p"] for f in g.get("fuentes") or [] if f["n"] == "FINAL"), None)
    if fin and len(fin) == 3:
        P = {"l": fin[0], "e": fin[1], "v": fin[2]}
    else:
        pl = fin[0] if fin else None if g.get("p_fav") is None else g["p_fav"] if g.get("favorito") == g["local"] else 1 - g["p_fav"]
        P = {"l": pl, "v": None if pl is None else 1 - pl}
    ml = {o["lado"]: o["cuota"] for o in (g.get("tb") or {}).get("op") or [] if o.get("m") == "ml" and o.get("cuota")}
    pc = lambda k: "—" if P.get(k) is None else f"{P[k] * 100:.0f} %"
    cl = tono(COL, g["local"])
    cv = tono(COL, g["visita"], cl)
    E = LG.get("equipos") or {}
    h = [f'<div class="j"><div class="m" style="--l:{cl};--v:{cv}">{logo(E.get(g["local"]), "g l")}{logo(E.get(g["visita"]), "g v")}<b class="t">{hora(g)}</b>'
         f'<div class="q"><b>{pc("l")}</b><b>{pc("v")}</b></div></div><div class="w">']
    for k in ("l", "v"):
        h.append(f'<p><span>{escape(corto(g, k))}</span><i>{am(ml[k]) if k in ml else ""}</i></p>')
    h.append("</div>")
    if "e" in P:
        h.append(f'<p class="x">Empate {pc("e")}{" <i>" + am(ml["e"]) + "</i>" if "e" in ml else ""}</p>')
    for x in (rec.get(g["id"]) or {}).get("si") or []:
        t = x["apuesta"]
        for lado in ("l", "v"):
            t = t.replace(g["local"] if lado == "l" else g["visita"], corto(g, lado))
        h.append(f'<p class="d"><small>Por el dinero</small>{escape(t)}</p>')
    return "".join(h) + "</div>"


CSS = """@font-face{font-family:A;src:url(../fuentes/archivo-reloj.woff2) format("woff2");font-weight:500 800;font-display:swap}
*{box-sizing:border-box;margin:0;padding:0}
body{background:#000;color:#fff;font:500 15px/1.25 A,-apple-system,system-ui,sans-serif;padding:8px 5px 28px;-webkit-text-size-adjust:100%}
h1{font-size:18px;font-weight:800;color:#ff6b2c;padding:0 4px}h1 small{float:right;padding-top:4px}
h2{font-size:19px;font-weight:800;margin:16px 4px 6px}small,.n{color:#9aa0ab;font-size:12px;font-weight:500}.n{padding:4px}
.k{display:flex;gap:8px;align-items:center;border-radius:14px;background:linear-gradient(120deg,#12803a,#0a3a1c);padding:9px 10px;margin-top:7px}.k.o{background:linear-gradient(120deg,#b07a10,#3a2804)}
.k div{flex:1;min-width:0}.k b{display:block;font-size:16px;line-height:1.15}.k small{color:#e6eae7}.k em{font-style:normal;font-weight:800;font-size:17px}.k img{width:38px;height:38px;object-fit:contain;flex:none}
.j{background:#15181e;border-radius:14px;overflow:hidden;margin-top:7px}
.m{position:relative;height:92px;background:linear-gradient(180deg,transparent 45%,rgba(0,0,0,.72)),linear-gradient(105deg,var(--l) 49%,#000 49.3% 50.7%,var(--v) 51%)}
.g{position:absolute;top:7px;width:52px;height:52px;object-fit:contain;filter:drop-shadow(0 1px 3px rgba(0,0,0,.6))}.g.l{left:9px}.g.v{right:9px}
.t{position:absolute;top:7px;left:50%;transform:translateX(-50%);background:rgba(0,0,0,.72);border-radius:7px;padding:2px 5px;font-size:12px;white-space:nowrap}
.q{position:absolute;left:10px;right:10px;bottom:3px;display:flex;justify-content:space-between;font-size:22px;line-height:1.1}.q b{font-weight:800}
.w{display:flex;justify-content:space-between;gap:8px;padding:5px 10px 7px}.w p{min-width:0;flex:1}.w p+p{text-align:right}.w span{display:block;font-weight:700;font-size:14px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.w i,.x i{font-style:normal;color:#aab0bb;font-size:13px}.x{padding:0 10px 7px;text-align:center;font-size:13px;color:#cfd3da}
.d{border-top:1px solid #2c3039;color:#f5b942;font-weight:700;padding:5px 10px 7px}.d small{display:block;color:#9aa0ab}
summary{display:flex;align-items:center;gap:7px;padding:8px 4px 1px;font-weight:700;font-size:15px;list-style:none}summary::-webkit-details-marker{display:none}
summary img{width:24px;height:24px;object-fit:contain;background:#fff;border-radius:50%;padding:3px;flex:none}summary span{flex:1;min-width:0}"""


def armar(PD, JA, DIN, ahora, LG=None, COL=None):
    LG, COL = LG or {}, COL or {}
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
        h.append(f'<div class="k{" o" if cat == "Dorado" else ""}"><div><small>{cat} · {cuando}{hora(x)}</small><b>{escape(_over(ap))}</b><em>{am(c)}</em></div>{logo((LG.get("equipos") or {}).get(quien(x, ap)), "e", 96)}</div>')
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
            h.append(f"<details{ab}><summary>{logo((LG.get("ligas") or {}).get(liga), "z", 56)}<span>{escape(liga)}</span><small>{len(js)}</small></summary>{''.join(fila(g, rec, LG, COL) for g in js)}</details>")
    if not hay:
        h.append('<p class="n">No hay juegos cargados para hoy ni mañana.</p>')
    return "".join(h) + "</main></body></html>\n"


def correr(ahora=None):
    ahora = ahora or datetime.now(timezone.utc)
    t = armar(leer("pick_dale"), leer("juegos_analisis"), leer("dinero"), ahora, leer("logos"), leer("colores"))
    os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
    with open(SALIDA, "w", encoding="utf-8") as f:
        f.write(t)
    print(f"reloj: {len(t.encode()) / 1024:.1f} KB")


if __name__ == "__main__":
    correr()
