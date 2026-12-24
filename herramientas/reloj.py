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
    return f"{(d.hour % 12) or 12}:{d.minute:02d}\u00a0{'am' if d.hour < 12 else 'pm'}"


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


def _pc(x):
    return "—" if x is None else f"{x * 100:.0f} %"


def _u(x):
    return ("+" if x > 0 else "−" if x < 0 else "") + f"{abs(x):.2f}".replace(".", ",")


def _ev(x):
    return ("+" if x >= 0 else "−") + f"{abs(x) * 100:.1f} %".replace(".", ",")


def probs(g):
    fin = next((f["p"] for f in g.get("fuentes") or [] if f["n"] == "FINAL"), None)
    if fin and len(fin) == 3:
        return {"l": fin[0], "e": fin[1], "v": fin[2]}
    pl = fin[0] if fin else None if g.get("p_fav") is None else g["p_fav"] if g.get("favorito") == g["local"] else 1 - g["p_fav"]
    return {"l": pl, "v": None if pl is None else 1 - pl}


def acorta(t, g):
    """La apuesta con los nombres cortos y en español."""
    for lado, k in (("l", "local"), ("v", "visita")):
        t = t.replace(g[k], corto(g, lado))
    return _over(t).replace(" -", " −")


def cartel(g, LG, COL, centro, abajo, cls=""):
    cl = tono(COL, g["local"])
    cv = tono(COL, g["visita"], cl)
    E = LG.get("equipos") or {}
    a, b = abajo
    return (f'<div class="m {cls}" style="--l:{cl};--v:{cv}">{logo(E.get(g["local"]), "g l")}{logo(E.get(g["visita"]), "g v")}'
            f'<b class="t">{centro}</b><div class="q"><b>{a}</b><b>{b}</b></div></div>')


def mas_probable(g, m):
    xs = [x for x in g.get("valor") or [] if (x.get("meta") or {}).get("m") == m and x.get("p") is not None]
    return max(xs, key=lambda x: x["p"]) if xs else None


def barra(nom, a, b, clase=""):
    """Dinero o boletos: una sola barra partida en dos."""
    return f'<div class="r"><small>{nom}</small><u class="{clase}"><s style="width:{a}%"></s></u><b>{a} %</b></div>'


def detalle(g, dk):
    h = []
    M = g.get("marcador")
    if M and not g.get("tres") and None not in M:
        h.append(f'<p class="s"><small>Marcador esperado</small><b>{round(M[0])} – {round(M[1])}</b></p>')
    for m, n in (("hcp", "Hándicap"), ("tot", "Total")):
        x = None if m == "hcp" and g.get("tres") else mas_probable(g, m)
        if x:
            h.append(f'<p class="s"><small>{n}</small><b>{escape(acorta(x["apuesta"], g))}<i>{_pc(x["p"])}</i></b></p>')
    x = g.get("mejor")
    if x and x.get("ev") is not None:
        h.append(f'<p class="s"><small>Mejor valor</small><b>{escape(acorta(x["apuesta"], g))}<i class="{"si" if x["ev"] >= 0.03 else ""}">{_ev(x["ev"])}</i></b></p>')
    for mer, n in (("spread", "Hándicap"), ("total", "Total")):
        fs = ((dk or {}).get("mercados") or {}).get(mer) or []
        if len(fs) == 2:
            f = max(fs, key=lambda f: f[2])
            t = str(f[0])
            nom = t.rsplit(" ", 1)[0]
            lado = "l" if nom == dk.get("local") else "v" if nom == dk.get("visita") else None
            t = _over(t) if mer == "total" else f"{corto(g, lado) if lado else nom} {t.rsplit(' ', 1)[-1]}"
            h.append(f'<div class="y"><small>Dinero · {n}</small><b>{escape(t.replace(" -", " −"))}</b>{barra("Dinero", f[2], 0, "o")}{barra("Boletos", f[3], 0)}</div>')
    nov = g.get("novedades") or []
    for c in nov[:3]:
        h.append(f'<p class="s"><small>{_h(datetime.fromisoformat(c["t"]))}</small><b>{escape(c["nombre"])}: {escape(c["a"].lower())}</b></p>')
    bj = [(lado, b) for lado in ("l", "v") for b in (g.get("bajas_graves") or {}).get(lado) or []]
    if bj:
        h.append('<div class="y"><small>Bajas</small>' + "".join(f'<p>{escape(b.split(" (")[0])} <i>{escape(corto(g, lado))}</i></p>' for lado, b in bj[:6]) + "</div>")
    return "".join(h)


def fila(g, rec, LG, COL, dk=None):
    P = probs(g)
    ml = {o["lado"]: o["cuota"] for o in (g.get("tb") or {}).get("op") or [] if o.get("m") == "ml" and o.get("cuota")}
    h = ['<details class="j"><summary>', cartel(g, LG, COL, hora(g), (_pc(P["l"]), _pc(P["v"]))), '<div class="w">']
    for k in ("l", "v"):
        h.append(f'<p><span>{escape(corto(g, k))}</span><i>{am(ml[k]) if k in ml else ""}</i></p>')
    h.append("</div>")
    if "e" in P:
        cuota = f' <i>{am(ml["e"])}</i>' if "e" in ml else ""
        h.append(f'<p class="x">Empate {_pc(P["e"])}{cuota}</p>')
    for x in (rec.get(g["id"]) or {}).get("si") or []:
        h.append(f'<p class="d"><small>Por el dinero</small>{escape(acorta(x["apuesta"], g))}</p>')
    h.append(f'<em class="f"></em></summary><div class="z">{detalle(g, dk)}</div></details>')
    return "".join(h)


# ---------------------------------------------------------------- ayer
def se_dio(meta, res, prorroga=False):
    m, x, (l, v) = meta.get("m"), meta.get("lado"), res
    if m in ("ml", "1x2"):
        if prorroga:
            return x == "e"
        return l > v if x == "l" else v > l if x == "v" else l == v
    if prorroga or m not in ("hcp", "tot"):
        return None
    d = (l - v + meta["linea"]) * (1 if x == "l" else -1) if m == "hcp" else (l + v - meta["linea"]) * (1 if x == "o" else -1)
    return None if d == 0 else d > 0


def ayer(FO, HI, PD, dia_, LG, COL):
    H = {x["id"]: x for x in HI.get("juegos") or [] if x.get("res")}
    cuenta, ligas = {}, {}
    fs = sorted((FO.get("juegos") or {}).values(), key=lambda f: ini(f["g"]))
    for f in fs:
        g = f["g"]
        r = H.get(g["id"])
        filas = []
        if g.get("favorito"):
            lado = "l" if g["favorito"] == g["local"] else "v" if g["favorito"] == g["visita"] else "e"
            filas.append(("Favorito", "Empate" if lado == "e" else corto(g, lado), {"m": "ml", "lado": lado}))
        if g.get("mejor") and g["mejor"].get("meta"):
            filas.append(("Mejor valor", acorta(g["mejor"]["apuesta"], g), g["mejor"]["meta"]))
        for x in (f.get("din") or {}).get("si") or []:
            filas.append(("Por el dinero", acorta(x["apuesta"], g), x))
        t = []
        for n, ap, meta in filas:
            ok = se_dio(meta, r["res"], bool(r.get("prorroga"))) if r else None
            if ok is not None:
                c = cuenta.setdefault(n, [0, 0])
                c[0 if ok else 1] += 1
            t.append(f'<p class="c {"si" if ok else "no" if ok is False else ""}"><span><small>{n}</small>{escape(ap)}</span></p>')
        P = probs(g)
        a, b = r["res"] if r else ("—", "—")
        ligas.setdefault((ORDEN.index(g["deporte"]) if g["deporte"] in ORDEN else 9, g["liga"]), []).append(
            '<details class="j"><summary>' + cartel(g, LG, COL, "Final" if r else hora(g), (a, b), "" if not r or a == b else "gl" if a > b else "gv")
            + f'<div class="w"><p><span>{escape(corto(g, "l"))}</span><i>{_pc(P["l"])}</i></p><p><span>{escape(corto(g, "v"))}</span><i>{_pc(P["v"])}</i></p></div>'
            + f'<em class="f"></em></summary><div class="z">{"".join(t)}</div></details>')
    h = []
    for x in sorted((x for x in (PD.get("hist") or {}).values() if x.get("cat") in CAT and x.get("tipo") != "jugador" and x.get("estado") == "jugado"
                     and x.get("inicio") and dia(x) == dia_ and x.get("resultado") in ("GANADO", "PERDIDO")), key=ini):
        gano = x["resultado"] == "GANADO"
        u = x.get("unidades_tb") if x.get("unidades_tb") is not None else x.get("unidades") or 0
        h.append(f'<div class="k {"" if gano else "p"}"><div><small>{CAT[x["cat"]]} · {"ganado" if gano else "perdido"}</small><b>{escape(_over(x["apuesta"]))}</b><em>{_u(u)} u</em></div>'
                 f'{logo((LG.get("equipos") or {}).get(quien(x, x["apuesta"])), "e", 96)}</div>')
    if cuenta:
        h.append('<div class="v">' + "".join(f'<p><small>{n}</small><b>{cuenta[n][0]}-{cuenta[n][1]}</b></p>' for n in ("Favorito", "Mejor valor", "Por el dinero") if n in cuenta) + "</div>")
    h += [liga_(k[1], js, LG, len(fs) <= ABIERTAS) for k, js in sorted(ligas.items())]
    return "".join(h) or '<p class="n">No hay juegos guardados de ayer.</p>'


def liga_(liga, tarjetas, LG, abierta):
    im = logo((LG.get("ligas") or {}).get(liga), "z_", 56)
    return f'<details class="lg"{" open" if abierta else ""}><summary>{im}<span>{escape(liga)}</span><small>{len(tarjetas)}</small></summary>{"".join(tarjetas)}</details>'


CSS = """@font-face{font-family:A;src:url(../fuentes/archivo-reloj.woff2) format("woff2");font-weight:500 800;font-display:swap}
*{box-sizing:border-box;margin:0;padding:0}
body{background:#000;color:#fff;font:500 15px/1.25 A,-apple-system,system-ui,sans-serif;padding-bottom:30px;-webkit-text-size-adjust:100%;-webkit-tap-highlight-color:transparent}
small,.n{color:#9aa0ab;font-size:12px;font-weight:500}.n{padding:10px 4px}i{font-style:normal}
.a{position:relative;overflow:hidden;padding:9px 9px 11px;background:linear-gradient(180deg,rgba(0,0,0,.3),rgba(0,0,0,.55) 55%,#000),linear-gradient(105deg,var(--l) 54%,#000 54.3% 55.7%,var(--v) 56%)}
.a p{display:flex;justify-content:space-between;align-items:baseline;color:#ff6b2c;font-weight:800;font-size:14px}.a p small{color:#d5d9e0}
.a h1{font-size:23px;line-height:1.02;font-weight:800;margin:7px 0 8px;text-wrap:balance}
.a div{display:flex;align-items:center;gap:6px;font-size:13px;font-weight:700}.a img{width:28px;height:28px;object-fit:contain;filter:drop-shadow(0 1px 2px rgba(0,0,0,.6))}
.i{position:absolute;opacity:0;pointer-events:none}
nav{position:sticky;top:0;z-index:5;display:flex;background:#000;border-bottom:1px solid #2c3039}
nav label{flex:1;text-align:center;padding:9px 0 7px;color:#9aa0ab;font-weight:700;font-size:14px;border-bottom:3px solid transparent}
section{display:none;padding:2px 5px 0}
#p1:checked~nav [for=p1],#p2:checked~nav [for=p2],#p3:checked~nav [for=p3]{color:#fff;border-color:#ff6b2c}
#p1:checked~.s1,#p2:checked~.s2,#p3:checked~.s3{display:block}
h2{font-size:19px;font-weight:800;margin:14px 4px 4px}
.k{display:flex;gap:8px;align-items:center;border-radius:14px;background:linear-gradient(120deg,#12803a,#0a3a1c);padding:9px 10px;margin-top:8px}.k.o{background:linear-gradient(120deg,#b07a10,#3a2804)}.k.p{background:linear-gradient(120deg,#8f1d1d,#3a0d0d)}.k.d_{background:#15181e;border:1px solid rgba(245,185,66,.55)}
.k div{flex:1;min-width:0}.k b{display:block;font-size:16px;line-height:1.15}.k small{color:#e6eae7}.k.d_ small{color:#f5b942}.k em{font-style:normal;font-weight:800;font-size:17px}.k img{width:38px;height:38px;object-fit:contain;flex:none}
summary{list-style:none;cursor:pointer}summary::-webkit-details-marker{display:none}
.lg>summary{display:flex;align-items:center;gap:7px;padding:9px 4px 2px;font-weight:700}.lg>summary span{flex:1;min-width:0}.z_{width:24px;height:24px;object-fit:contain;background:#fff;border-radius:50%;padding:3px;flex:none}
.j{background:#15181e;border-radius:14px;overflow:hidden;margin-top:7px}.j>summary{position:relative;display:block}
.m{position:relative;height:92px;background:linear-gradient(180deg,transparent 45%,rgba(0,0,0,.72)),linear-gradient(105deg,var(--l) 49%,#000 49.3% 50.7%,var(--v) 51%)}
.g{position:absolute;top:7px;width:52px;height:52px;object-fit:contain;filter:drop-shadow(0 1px 3px rgba(0,0,0,.6))}.g.l{left:9px}.g.v{right:9px}
.t{position:absolute;top:7px;left:50%;transform:translateX(-50%);background:rgba(0,0,0,.72);border-radius:7px;padding:2px 5px;font-size:12px;white-space:nowrap}
.q{position:absolute;left:10px;right:10px;bottom:3px;display:flex;justify-content:space-between;font-size:22px;line-height:1.1}.q b{font-weight:800}.gl .q b+b,.gv .q b:first-child{opacity:.6}
.w{display:flex;justify-content:space-between;gap:22px;padding:5px 10px 7px}.w p{min-width:0;flex:1}.w p+p{text-align:right}.w span{display:block;font-weight:700;font-size:14px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.w i,.x i{color:#aab0bb;font-size:13px}.x{padding:0 10px 7px;text-align:center;font-size:13px;color:#cfd3da}
.f{position:absolute;left:50%;top:104px;width:8px;height:8px;margin-left:-4px;border:solid #7b828e;border-width:0 2px 2px 0;transform:rotate(45deg)}.j[open] .f{transform:rotate(225deg);top:108px}
.d{border-top:1px solid #2c3039;color:#f5b942;font-weight:700;padding:5px 10px 7px}.d small{display:block}
.z{border-top:1px solid #2c3039;padding:3px 10px 9px}.s,.y{padding-top:7px}.s small,.y>small{display:block}.s b{display:flex;justify-content:space-between;gap:6px;font-weight:700}.s b i{color:#aab0bb;font-weight:500;white-space:nowrap}.s b i.si{color:#4ade80;font-weight:700}
.y b{font-weight:700}.y>p{font-weight:700}.y p i{color:#aab0bb;font-weight:500;font-size:13px}.r{display:flex;align-items:center;gap:6px;font-size:12px;padding-top:3px}.r small{width:42px}.r u{flex:1;height:6px;border-radius:3px;background:#2c3039;overflow:hidden;text-decoration:none}.r s{display:block;height:100%;background:#8b93a1}.r u.o s{background:#f5b942}.r b{width:32px;text-align:right}
.v{display:flex;gap:5px;margin-top:8px}.v p{flex:1;background:#15181e;border-radius:10px;padding:6px 3px;text-align:center}.v b{display:block;font-size:16px;font-weight:800}.v small{display:block;font-size:10.5px;line-height:1.1;min-height:23px}
.c{display:flex;gap:8px;padding-top:7px;font-weight:700}.c small{display:block}.c:before{content:"·";width:14px;font-weight:800}.c.si:before{content:"✓";color:#4ade80}.c.no:before{content:"✗";color:#f87171}"""


def portada(g, LG, COL, titulo, ahora, abajo):
    cl = tono(COL, g["local"]) if g else "#1a2036"
    cv = tono(COL, g["visita"], cl) if g else "#0d1120"
    E = LG.get("equipos") or {}
    esc = f'<div>{logo(E.get(g["local"]), "e", 72)}{logo(E.get(g["visita"]), "e", 72)}<span>{escape(abajo)}</span></div>' if g else ""
    return f'<header class="a" style="--l:{cl};--v:{cv}"><p>Centro de Mando <small>{_h(ahora)}</small></p><h1>{titulo}</h1>{esc}</header>'


def armar(PD, JA, DIN, ahora, LG=None, COL=None, DK=None, FO=None, HI=None):
    LG, COL, DK = LG or {}, COL or {}, (DK or {}).get("juegos") or {}
    T = JA.get("juegos") or []
    G = sorted((g for g in T if ini(g) > ahora and not g.get("en_juego")), key=ini)
    d0 = ahora.astimezone(CCS).date()
    hoy, man, ay = d0.isoformat(), (d0 + timedelta(days=1)).isoformat(), (d0 - timedelta(days=1)).isoformat()
    ps = picks(PD, G, ahora)
    cuando = lambda x: "" if dia(x) == hoy else "mañana, " if dia(x) == man else f"{dia(x)[8:]}/{dia(x)[5:7]}, "
    porid = {g["id"]: g for g in T}
    rec = DIN.get("rec") or {}
    nh, nm = sum(dia(g) == hoy for g in G), sum(dia(g) == man for g in G)
    dest = (porid.get(ps[0][4].get("juego") or ps[0][4].get("id")) if ps else None) or (G[0] if G else None)
    n = nh or nm
    titulo = f"{len(ps)} pick{'' if len(ps) == 1 else 's'} en TriunfoBet" if ps else f"{'Hoy' if nh else 'Mañana'}: {n} juego{'' if n == 1 else 's'}" if n else "Sin juegos cargados"
    # ---- Picks
    a = []
    for _, cat, ap, c, x in ps:
        a.append(f'<div class="k{" o" if cat == "Dorado" else ""}"><div><small>{cat} · {cuando(x)}{hora(x)}</small><b>{escape(_over(ap))}</b><em>{am(c)}</em></div>'
                 f'{logo((LG.get("equipos") or {}).get(quien(x, ap)), "e", 96)}</div>')
    if not ps:
        a.append('<p class="n">Sin picks en TriunfoBet ahora.</p>')
    din = [(g, x) for g in G for x in (rec.get(g["id"]) or {}).get("si") or []]
    if din:
        a.append("<h2>Por el dinero</h2>")
        for g, x in din[:8]:
            q = g["local"] if x["m"] == "tot" or x["lado"] == "l" else g["visita"]
            a.append(f'<div class="k d_"><div><small>{escape(corto(g, "l"))} – {escape(corto(g, "v"))}</small><b>{escape(acorta(x["apuesta"], g))}</b><small>{cuando(g)}{hora(g)}</small></div>'
                     f'{logo((LG.get("equipos") or {}).get(q), "e", 96)}</div>')
    # ---- Juegos
    b = []
    for d, nom in ((hoy, "Hoy"), (man, "Mañana")):
        xs = [g for g in G if dia(g) == d]
        if not xs:
            continue
        b.append(f"<h2>{nom} <small>{len(xs)} juego{'' if len(xs) == 1 else 's'}</small></h2>")
        ligas = {}
        for g in xs:
            ligas.setdefault((ORDEN.index(g["deporte"]) if g["deporte"] in ORDEN else 9, g["liga"]), []).append(fila(g, rec, LG, COL, DK.get(g["id"])))
        b += [liga_(k[1], js, LG, len(xs) <= ABIERTAS) for k, js in sorted(ligas.items())]
    if not b:
        b.append('<p class="n">No hay juegos cargados para hoy ni mañana.</p>')
    pest = 1 if ps else 2
    abajo = f"{corto(dest, 'l')} – {corto(dest, 'v')} · {hora(dest)}" if dest else ""
    h = ['<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
         '<meta name="disabled-adaptations" content="watch"><meta name="robots" content="noindex"><meta name="theme-color" content="#000000"><title>Centro</title>'
         '<link rel="apple-touch-icon" href="../iconos/icono-180.png">', f"<style>{CSS}</style></head><body>",
         portada(dest, LG, COL, titulo, ahora, abajo), "<main>"]
    for i in (1, 2, 3):
        h.append(f'<input class="i" type="radio" name="p" id="p{i}" autocomplete="off"{" checked" if i == pest else ""}>')
    h.append('<nav><label for="p1">Picks</label><label for="p2">Juegos</label><label for="p3">Ayer</label></nav>')
    h.append(f'<section class="s1">{"".join(a)}</section><section class="s2">{"".join(b)}</section><section class="s3">{ayer(FO or {}, HI or {}, PD, ay, LG, COL)}</section>')
    return "".join(h) + "</main></body></html>\n"


def correr(ahora=None):
    ahora = ahora or datetime.now(timezone.utc)
    ay = (ahora.astimezone(CCS).date() - timedelta(days=1)).isoformat()
    t = armar(leer("pick_dale"), leer("juegos_analisis"), leer("dinero"), ahora, leer("logos"), leer("colores"), leer("dk_splits"),
              leer("dias/" + ay), leer("analisis_historial"))
    os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
    with open(SALIDA, "w", encoding="utf-8") as f:
        f.write(t)
    print(f"reloj: {len(t.encode()) / 1024:.1f} KB")


if __name__ == "__main__":
    correr()
