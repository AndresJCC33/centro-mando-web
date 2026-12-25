"""Versión para el Apple Watch (24-dic, pregunta de Andrés: «¿puedo ver la página desde el reloj?»).

El reloj abre páginas desde Mensajes o Mail, pero la página completa baja más de 6 MB de datos. Esta es una sola página de pocos
KB, ya armada: los picks que se juegan en TriunfoBet, los juegos y lo de ayer, con filtro por liga. Usa los mismos archivos que la página.
Las pestañas y el filtro son solo estilos; el único programa (JS) trae de ESPN el marcador de los juegos que ya empezaron.
24-dic, 19:00: rehecha para un Series 11 (187 × 223 y 208 × 248 puntos). El reloj no baja letras de páginas: todo tiene que verse
bien también con la letra del sistema.

Escribe reloj/index.html y r/index.html (la dirección corta, la misma página). Uso: python herramientas/reloj.py   (lo corre tb_rapido.yml, cada ~15 min)
"""
import json
import os
import re
import sys
import unicodedata
from datetime import datetime, timedelta, timezone
from html import escape

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATOS = os.path.join(RAIZ, "datos")
SALIDAS = [os.path.join(RAIZ, d, "index.html") for d in ("reloj", "r")]
CCS = timezone(timedelta(hours=-4))
ABIERTAS = 10     # en «Todas», con más juegos que estos en un día, cada liga sale como un botón que la filtra
DOS = ("Trail Blazers", "Blue Jackets", "Maple Leafs", "Golden Knights", "Red Wings")
ORDEN = ["NFL", "NBA", "LVBP", "Fútbol", "NCAAF", "NHL", "NCAAB"]
DOBLES = {"Green Wave", "Tar Heels", "Fighting Illini", "Thundering Herd", "Golden Gophers", "Black Knights", "Blue Devils", "Fighting Irish",
          "Nittany Lions", "Crimson Tide", "Red Raiders", "Yellow Jackets", "Horned Frogs", "Scarlet Knights", "Sun Devils", "Demon Deacons",
          "Golden Bears", "Golden Eagles", "Golden Flashes", "Golden Hurricane", "Golden Panthers", "Golden Griffins", "Golden Lions",
          "Golden Grizzlies", "Blue Raiders", "Blue Demons", "Blue Hens", "Blue Hose", "Red Wolves", "Red Storm", "Red Flash", "Red Foxes",
          "Big Green", "Big Red", "Mean Green", "Ragin' Cajuns", "Ragin Cajuns", "Rainbow Warriors", "Fighting Hawks", "Fighting Camels",
          "Screaming Eagles", "Runnin' Bulldogs", "Delta Devils", "Mountain Hawks", "Black Bears", "River Hawks", "Great Danes",
          "Purple Eagles", "Purple Aces", "Wolf Pack"}     # apodos de dos palabras: «Tulane Green Wave» → «Tulane»
ICONO = {"NFL": "nfl", "NBA": "nba", "NHL": "nhl", "NCAAF": "ncaaf", "NCAAB": "ncaab", "LVBP": "lvbp"}
SEMANA = ("NFL", "NCAAF")     # una jornada por semana: al filtrarlas salen también los días que siguen, como en la página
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
    if g["deporte"] in ("NCAAB", "NCAAF"):
        w = n.split()
        if len(w) > 2 and " ".join(w[-2:]) in DOBLES:
            return " ".join(w[:-2])
        return " ".join(w[:-1]) if len(w) > 1 else n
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


def J_igual(a, b):
    n = lambda t: unicodedata.normalize("NFD", str(t)).encode("ascii", "ignore").decode().lower().split()
    return n(a) == n(b)


def quien(x, ap):
    """El equipo del pick (por su nombre en la apuesta); en un total, el local."""
    return x["visita"] if str(ap).startswith(x.get("visita") or "\0") else x.get("local")


def _over(t):
    t = re.sub(r"^Alta (?=\d)", "Más de ", re.sub(r"^Baja (?=\d)", "Menos de ", t))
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
    return "—" if x is None else f"{x * 100:.0f}\u00a0%"


def _u(x):
    return ("+" if x > 0 else "−" if x < 0 else "") + f"{abs(x):.2f}".replace(".", ",")


def _ev(x):
    x = round(x, 3) + 0.0
    return ("+" if x >= 0 else "−") + f"{abs(x) * 100:.1f}\u00a0%".replace(".", ",")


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


EST = {"Duda": "en duda", "Duda (difícil)": "casi seguro fuera", "Disponible": "juega", "Active": "juega"}


DS = ["", "Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]


def nom_dia(d, d0):
    """El nombre de un día (AAAA-MM-DD) visto desde d0."""
    n = (datetime.fromisoformat(d).date() - d0).days
    return {0: "Hoy", 1: "Mañana", -1: "Ayer"}.get(n) or f"{DS[datetime.fromisoformat(d).isoweekday()]} {int(d[8:])}"


def cuando(x, d0):
    d = dia(x)
    n = nom_dia(d, d0)
    return hora(x) if n == "Hoy" else f"{'mañana' if n == 'Mañana' else n[:3]} {hora(x)}"


def ir(id_, FI, cls, ancla=""):
    """Abre la tarjeta: un enlace a la ficha del juego si existe (reloj/j/), o una caja si no."""
    from reloj_juego import ficha
    f = ficha(id_ or "")
    return ("a", f'<a class="{cls}" href="../reloj/j/{f}.html{ancla}"') if f in FI else ("div", f'<div class="{cls}"')


def vivo(g, EV):
    """Lo que necesita el programa del marcador: el evento de ESPN, si allá va con la localía al revés y cuándo empieza."""
    e = EV.get((g["local"], g["visita"], dia(g)))
    if not e or g.get("sin_hora"):
        return ""
    return f' data-e="{e[0]}" data-t="{int(ini(g).timestamp())}"' + (' data-i="1"' if e[1] else "")


def eventos(EN):
    """{(local, visita, día de Caracas): (ruta/scoreboard/id, invertido)} de datos/espn_enlaces.json."""
    out = {}
    for i, v in EN.items():
        try:
            d = datetime.fromisoformat(v["inicio"].replace("Z", "+00:00")).astimezone(CCS).date().isoformat()
            out[(v["n_local"], v["n_visita"], d)] = (f'{v["ruta"]}/scoreboard/{i}', bool(v.get("invertido")))
        except (KeyError, ValueError):
            continue
    return out


def nombre(g, lado):
    """El nombre bajo el cartel; una palabra larga (Timberwolves, Commanders) va un punto más chica para que no se parta."""
    n = corto(g, lado)
    return f'<span{" class=" + chr(34) + "la" + chr(34) if max(map(len, n.split())) > 10 else ""}>{escape(n)}</span>'


def tarjeta(g, LG, COL, EV, FI, din=(), estado="", res=None):
    """Un juego. estado: «» por jugar, «vivo» ya empezó (el marcador lo trae el programa), «fin» con su resultado."""
    P = probs(g)
    ml = {o["lado"]: o["cuota"] for o in (g.get("tb") or {}).get("op") or [] if o.get("m") == "ml" and o.get("cuota")}
    pie = {k: _pc(P[k]) if estado else am(ml[k]) if k in ml else "" for k in ("l", "v")}
    if estado == "fin":
        c = cartel(g, LG, COL, "Final", res, "" if res[0] == res[1] else "gl" if res[0] > res[1] else "gv")
    else:
        c = cartel(g, LG, COL, "En juego" if estado == "vivo" else hora(g), ("–", "–") if estado else (_pc(P["l"]), _pc(P["v"])))
    e, a = ir(g["id"], FI, "j vv" if estado == "vivo" else "j")
    h = [a, "" if estado == "fin" else vivo(g, EV), ">", c, '<div class="w">']
    h += [f'<p>{nombre(g, k)}<i>{pie[k]}</i></p>' for k in ("l", "v")]
    h.append("</div>")
    if "e" in P and not estado:
        h.append(f'<p class="x">Empate {_pc(P["e"])}{" <i>" + am(ml["e"]) + "</i>" if "e" in ml else ""}</p>')
    for x in din:
        h.append(f'<p class="d"><small>Por el dinero</small>{escape(acorta(x["apuesta"], g))}</p>')
    return "".join(h) + f"</{e}>"


def pick(x, ap, cuota, cat, LG, EV, FI, cuando_="", u=None, estado=""):
    """La tarjeta de un pick. u: unidades (ya terminó). estado «vivo»: el programa pone el marcador y cómo va."""
    q = quien(x, ap)
    gana = u is not None and u > 0
    m = x.get("meta") or (x.get("mejor") or {}).get("meta") or {}
    p = x.get("p") if x.get("p") is not None else (x.get("mejor") or {}).get("p")
    tb = x.get("tb") or {}
    ev = None if p is None else tb["ev"] if x.get("casa") != "TriunfoBet" and tb.get("ev") is not None else p * cuota - 1
    e, a = ir(x.get("juego") or x.get("id"), FI, f'k{" p" if u is not None and not gana else " o" if cat == "Dorado" else ""}{" vv" if estado else ""}')
    return "".join([a, "" if u is not None else vivo(x, EV) + f' data-m="{m.get("m", "")}" data-s="{m.get("lado", "")}" data-n="{m.get("linea") if m.get("linea") is not None else ""}"',
                    f'><p class="kt"><b>{cat}</b><span class="t">{cuando_}</span></p><div class="kb"><b>{escape(acorta(ap, x))}</b>{logo((LG.get("equipos") or {}).get(q), "e", 96)}</div>',
                    f'<p class="kc"><em>{am(cuota) if u is None else _u(u) + " u"}</em><span class="rs">{escape(corto(x, "l"))} – {escape(corto(x, "v"))}</span></p>',
                    f'<p class="kp"><span>Prob. {_pc(p)}</span><span>Valor {_ev(ev)}</span></p>' if p is not None and u is None else "", f"</{e}>"])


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


def bloque(k, liga, tarjetas, LG, muchos, solo=False):
    """Una liga. En «Todas» lleva su nombre (o, si el día viene cargado, es un botón que la filtra); al filtrar sobra, salvo en fútbol."""
    varias = k == "Fútbol"
    n = escape(liga.split(" · ")[-1] if varias else liga)
    if muchos:
        cab = f'<label class="ir" for="f-{CL(k)}" data-l="">{icono(k, LG, liga)}<span>{n}</span><small>{len(tarjetas)}</small></label>' + (f'<h3 class="so" data-l="{CL(k)}">{icono(k, LG, liga)}{n}</h3>' if varias else "")
    else:
        cab = "" if solo else f'<h3{"" if varias else " data-l=" + chr(34) * 2}>{icono(k, LG, liga)}{n}</h3>'
    return f'<div class="bl{" gr" if muchos else ""}" data-l="{CL(k)}">{cab}{"".join(tarjetas)}</div>'


def CL(k):
    """Clave corta de un deporte para los estilos: «Fútbol» → «futbol»."""
    return re.sub(r"[^a-z0-9]", "", k.lower().replace("ú", "u").replace("ó", "o"))


BALON = ('<svg class="ic" viewBox="0 0 34 34" aria-hidden="true"><circle cx="17" cy="17" r="14" fill="#fff"/><path fill="#15181e" d="M17 11l5.7 4.1-2.2 6.7h-7L11.300 15.100z'
         'M17 3l3.200 2.600L17 7.800l-3.200-2.200zM3.500 14l3.600-.4 1 3.600-3 2.200a14 14 0 0 1-1.600-5.400zM30.500 14l-3.600-.4-1 3.600 3 2.200a14 14 0 0 0 1.600-5.400zM9 28.500l.8-3.800 3.700.2 1 3.700-2 1.700zM25 28.500l-.8-3.800-3.700.2-1 3.700 2 1.700z"/></svg>')


def icono(k, LG, liga=None):
    if k in ICONO:
        return f'<img class="ic" src="../iconos/ligas/{ICONO[k]}.png" alt="">'
    if k == "Fútbol" and liga is None:
        return BALON
    u = (LG.get("ligas_osc") or {}).get(liga or k)
    return logo(u, "ic", 68) if u else logo((LG.get("ligas") or {}).get(liga or k), "ic cl", 68) or (BALON if k == "Fútbol" else "")


def chips(ks, n, LG, hay=()):
    """El filtro: un botón por liga con cuántos hay en esta pestaña."""
    if len(ks) < 2:
        return ""
    si = {k for k in ks if n.get(k) or k in hay}
    ks = [*(k for k in ks if k in si), *(k for k in ks if k not in si)]     # las que no tienen nada aquí solo salen si están elegidas
    return ('<div class="fi"><label for="f-todas">Todas</label>'
            + "".join(f'<label for="f-{CL(k)}"{"" if k in si else " class=" + chr(34) + "ce" + chr(34)} aria-label="{escape(k)}">{icono(k, LG)}<b>{escape(k)}</b><small>{n.get(k) or ""}</small></label>' for k in ks) + "</div>")


def por_liga(js, LG, haz, muchos=None):
    """Agrupa por deporte y liga y arma los bloques."""
    ligas = {}
    for g in js:
        ligas.setdefault((orden(g["deporte"]), g["liga"], g["deporte"]), []).append(haz(g))
    muchos = len(js) > ABIERTAS if muchos is None else muchos
    return "".join(bloque(k[2], k[1], t, LG, muchos) for k, t in sorted(ligas.items()))


def orden(k):
    return ORDEN.index(k) if k in ORDEN else 9


def claves(js):
    return " ".join(sorted({CL(g["deporte"]) for g in js}))


def titulo(t, js):
    return f'<h2 data-l="{claves(js)}">{t}</h2>'


CORTA = {"Favorito": "Favorito", "Mejor valor": "Valor", "Por el dinero": "Dinero"}


def lecturas(f):
    """Lo que decía la foto de un juego: [(nombre, apuesta, mercado)], para ver si se dio."""
    g, filas = f["g"], []
    if g.get("favorito"):
        lado = "l" if g["favorito"] == g["local"] else "v" if g["favorito"] == g["visita"] else "e"
        filas.append(("Favorito", "Empate" if lado == "e" else corto(g, lado), {"m": "ml", "lado": lado}))
    if g.get("mejor") and g["mejor"].get("meta"):
        filas.append(("Mejor valor", acorta(g["mejor"]["apuesta"], g), g["mejor"]["meta"]))
    return filas + [("Por el dinero", acorta(x["apuesta"], g), x) for x in (f.get("din") or {}).get("si") or []]


def ayer(FO, HI, PD, dia_, LG, COL, FI):
    """(html, juegos por deporte) de lo que decía el Centro y cómo quedó."""
    H = {x["id"]: x for x in HI.get("juegos") or [] if x.get("res")}
    cuenta, n = {}, {}
    fs = {f["g"]["id"]: f for f in sorted((FO.get("juegos") or {}).values(), key=lambda f: ini(f["g"]))}

    def una(g):
        f, r = fs[g["id"]], H.get(g["id"])
        t = []
        for nom, ap, meta in lecturas(f):
            ok = se_dio(meta, r["res"], bool(r.get("prorroga"))) if r else None
            if ok is not None:
                for k in ("todas", g["deporte"]):
                    cuenta.setdefault(k, {}).setdefault(nom, [0, 0])[0 if ok else 1] += 1
            if ok is not None:
                t.append(f'<span class="{"si" if ok else "no"}">{CORTA[nom]}</span>')
        P = probs(g)
        a, b = r["res"] if r else ("—", "—")
        e, ini_ = ir(g["id"], FI, "j")
        return (ini_ + ">" + cartel(g, LG, COL, "Final" if r else hora(g), (a, b), "" if not r or a == b else "gl" if a > b else "gv")
                + f'<div class="w"><p>{nombre(g, "l")}<i>{_pc(P["l"])}</i></p><p>{nombre(g, "v")}<i>{_pc(P["v"])}</i></p></div>'
                + (f'<p class="ok">{"".join(t)}</p>' if t else "") + f"</{e}>")

    js = [f["g"] for f in fs.values()]
    for g in js:
        n[g["deporte"]] = n.get(g["deporte"], 0) + 1
    juegos = por_liga(js, LG, una)
    h = [terminados(PD, dia_, LG, FI)]
    for k in ["todas", *sorted(n, key=orden)]:
        c = cuenta.get(k)
        if c:
            h.append(f'<div class="v{"" if k == "todas" else " so"}" data-l="{"" if k == "todas" else CL(k)}">'
                     + "".join(f'<p><small>{x}</small><b>{c[x][0]}-{c[x][1]}</b></p>' for x in ("Favorito", "Mejor valor", "Por el dinero") if x in c) + "</div>")
    return "".join(h) + (juegos or '<p class="n">No hay juegos guardados de ayer.</p>'), n


def de_tb(x):
    from avisar import jugable_tb
    return bool(x.get("en_tb") or x.get("unidades_tb") is not None or jugable_tb(x))


def terminados(PD, dia_, LG, FI):
    """Los picks de TriunfoBet de un día que ya tienen resultado."""
    h = []
    for x in sorted((x for x in (PD.get("hist") or {}).values() if x.get("cat") in CAT and x.get("tipo") != "jugador" and x.get("estado") == "jugado"
                     and x.get("inicio") and dia(x) == dia_ and x.get("resultado") in ("GANADO", "PERDIDO") and de_tb(x)), key=ini):
        gano = x["resultado"] == "GANADO"
        u = x.get("unidades_tb") if x.get("unidades_tb") is not None else x.get("unidades") or 0
        h.append(f'<div data-l="{CL(x["deporte"])}">' + pick(x, x["apuesta"], x.get("cuota") or 2, CAT[x["cat"]], LG, {}, FI, "Ganado" if gano else "Perdido", u) + "</div>")
    return "".join(h)


CSS = """@font-face{font-family:A;src:url(../fuentes/archivo-reloj.woff2) format("woff2");font-weight:500 800;font-display:swap}
*{box-sizing:border-box;margin:0;padding:0}
body{background:#000;color:#fff;font:500 13px/1.25 A,-apple-system,system-ui,sans-serif;font-stretch:condensed;padding-bottom:34px;-webkit-text-size-adjust:100%;-webkit-tap-highlight-color:transparent}
small{font-size:10.5px;font-weight:500;color:#a3a9b4}i{font-style:normal}b,em{font-weight:800;font-style:normal}img{object-fit:contain}
a{color:inherit;text-decoration:none}summary{list-style:none;display:block}summary::-webkit-details-marker{display:none}
.i{position:absolute;opacity:0;pointer-events:none}
footer{text-align:center;color:#ff6b2c;font-weight:800;font-size:12px;padding:16px 8px 0}footer small{display:block}
nav{position:sticky;top:0;z-index:5;display:flex;background:#000;border-bottom:1px solid #2c3039}
nav label{flex:1;text-align:center;padding:8px 0 7px;color:#a3a9b4;font-weight:700;font-size:13px;line-height:1.2;border-bottom:3px solid transparent}
section{display:none;padding:0 5px}
#p1:checked~nav [for=p1],#p2:checked~nav [for=p2],#p3:checked~nav [for=p3]{color:#fff;border-color:#ff6b2c}
#p1:checked~.s1,#p2:checked~.s2,#p3:checked~.s3{display:block}
.fi{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:5px;margin-top:6px}
.fi label{position:relative;height:40px;border-radius:11px;background:#1b1f27;display:flex;flex-direction:column;align-items:center;justify-content:center;font-weight:700;font-size:11.5px;border:2px solid transparent}.fi b{font-size:10.5px;line-height:1.1;font-weight:700}
.fi small{position:absolute;right:3px;top:1px;font-size:10.5px;font-weight:700;color:#d5d9e0}.fi .ce{display:none}
.ic{width:24px;height:24px;flex:none}.cl{background:#fff;border-radius:50%;padding:3px}.fi .ic{width:22px;height:22px;margin-right:12px}.fi svg.ic{margin-right:8px}
h2{font-size:16px;font-weight:800;margin:10px 5px 0}h3{display:flex;align-items:center;gap:7px;font-size:12px;font-weight:700;margin:9px 5px 0}h3 .ic{width:20px;height:20px;padding:0}
.n{color:#a3a9b4;font-size:12px;padding:12px 6px 2px}
.ir{display:flex;align-items:center;gap:8px;min-height:40px;background:#1b1f27;border-radius:12px;padding:5px 10px;margin-top:6px;font-weight:700}.ir span{flex:1;min-width:0}.ir small{font-size:12px}
.so,.gr>.j{display:none}
.k{display:block;padding:7px 10px 8px;border-radius:14px;background:linear-gradient(120deg,#12803a,#0a3a1c);margin-top:7px;overflow:hidden}.k.o{background:linear-gradient(120deg,#b07a10,#3a2804)}.k.p{background:linear-gradient(120deg,#8f1d1d,#3a0d0d)}
.kp{display:flex;justify-content:space-between;gap:8px;font-size:11.5px;color:#e8ece9;border-top:1px solid rgba(255,255,255,.18);margin-top:5px;padding-top:5px}.kt{display:flex;justify-content:space-between;gap:6px;font-size:11.5px;color:#e8ece9}.kt span{white-space:nowrap}
.kb{display:flex;align-items:center;gap:8px;margin:3px 0 2px}.kb>b{flex:1;min-width:0;font-size:18.5px;line-height:1.08}.kb img{width:38px;height:38px;flex:none;filter:drop-shadow(0 1px 3px rgba(0,0,0,.5))}
.kc{display:flex;justify-content:space-between;align-items:baseline;gap:8px}.kc em{font-size:20px;line-height:1.1;white-space:nowrap}.kc span{font-size:10.5px;color:#e8ece9;text-align:right}.kc .rs{white-space:pre-line}.vv .kc span{font-size:12px;line-height:1.15;font-weight:700;color:#fff}
.dn{border-radius:14px;background:#15181e;border:1px solid rgba(245,185,66,.55);display:flex;align-items:center;gap:8px;padding:5px 9px;margin-top:6px}.dn p{flex:1;min-width:0}.dn b{display:block;font-size:15px;line-height:1.12}.dn small{display:block}.dn img{width:32px;height:32px;flex:none}
.j{display:block;background:#15181e;border-radius:14px;overflow:hidden;margin-top:6px}
.m{position:relative;height:68px;background:linear-gradient(180deg,transparent 40%,rgba(0,0,0,.74)),linear-gradient(105deg,var(--l) 49%,#000 49.3% 50.7%,var(--v) 51%)}
.g{position:absolute;top:4px;width:39px;height:39px;filter:drop-shadow(0 1px 3px rgba(0,0,0,.6))}.g.l{left:9px}.g.v{right:9px;margin:0}
.m .t{position:absolute;top:6px;left:50%;transform:translateX(-50%);background:rgba(0,0,0,.75);border-radius:7px;padding:2px 5px;font-size:10.5px;white-space:nowrap}.j.vv .t{background:#d3212c}.k.vv .kt .t{font-weight:800}
.q{position:absolute;left:10px;right:10px;bottom:2px;display:flex;justify-content:space-between;font-size:19px;line-height:1.1}.gl .q b+b,.gv .q b:first-child{opacity:.6}
.w{display:flex;justify-content:space-between;gap:8px;padding:4px 9px 6px}.w p{min-width:0;display:flex;flex-wrap:wrap;align-items:baseline;gap:0 5px}.w p+p{text-align:right;justify-content:flex-end}.w span{display:block;font-weight:700;font-size:12px;line-height:1.12;overflow-wrap:anywhere}.w .la{font-size:11px}
.w i,.x i{color:#b3b9c4;font-size:12px}.x{padding:0 10px 7px;text-align:center;font-size:11.5px;color:#cfd3da}
.d{border-top:1px solid #2c3039;color:#f5b942;font-weight:700;padding:5px 10px 7px}.d small{display:block}
.ok{display:flex;gap:4px 10px;flex-wrap:wrap;padding:0 10px 8px;font-size:11.5px;color:#cfd3da}.ok span:before{content:"✓ ";color:#4ade80;font-weight:800}.ok .no:before{content:"✗ ";color:#f87171}
.v{gap:5px;margin-top:7px}.v:not(.so){display:flex}.v p{flex:1;background:#15181e;border-radius:12px;padding:6px 3px;text-align:center}.v b{display:block;font-size:15px}.v small{display:block;font-size:11px;line-height:1.1;min-height:0}
.c{display:flex;gap:8px;padding-top:7px;font-weight:700}.c small{display:block}.c:before{content:"·";width:14px;font-weight:800}.c.si:before{content:"✓";color:#4ade80}.c.no:before{content:"✗";color:#f87171}
@media(min-width:200px){.m{height:74px}.g{width:44px;height:44px}.fi label{height:43px}.fi .ic{width:24px;height:24px}}"""

# El único programa de la página: recuerda pestaña y liga mientras está abierta, trae de ESPN el marcador de lo que ya empezó
# (3 KB por juego, cada minuto, solo de las tarjetas a la vista) y vuelve a cargar si pasaron más de 15 minutos dormida.
JS = """(function(){var D=document,T0=Date.now(),B='https://site.api.espn.com/apis/site/v2/sports/';
function L(k){try{return sessionStorage.getItem(k)}catch(e){}}function S(k,v){try{sessionStorage.setItem(k,v)}catch(e){}}
['p','f','t'].forEach(function(k){var e=L(k)&&D.getElementById(L(k));if(e&&e.name==k)e.checked=true});
if(location.hash){var hh=D.getElementById('t-'+location.hash.slice(1));if(hh)hh.checked=true}
D.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('.vo');if(a&&D.referrer.indexOf(location.origin)==0&&history.length>1){e.preventDefault();history.back()}});
D.addEventListener('change',function(e){if(e.target.className=='i'){S(e.target.name,e.target.id);var b=e.target.name=='t'&&D.querySelector('.tb');if(b)scrollTo(0,Math.min(scrollY,b.offsetTop-4));else scrollTo(0,0);vivo()}});
function reloj(s,d){var n=s.period||0,c=s.displayClock||'',t=s.type||{};if(t.name=='STATUS_HALFTIME')return'Medio';if(d[0]=='soccer')return c||'En juego';
if(d[0]=='hockey')return(n>3?'TE':'P'+n)+' '+c;if(d[1]=='mens-college-basketball')return(n>2?'TE':n+'T')+' '+c;return(n>4?'TE':'C'+n)+' '+c}
function va(n,l,v){var m=n.dataset.m,s=n.dataset.s,x=parseFloat(n.dataset.n);if(m=='ml'||m=='1x2')return s=='l'?l-v:s=='v'?v-l:l==v?1:-1;
if(m=='hcp')return(l-v+x)*(s=='l'?1:-1);if(m=='tot')return(l+v-x)*(s=='o'?1:-1);return null}
function pinta(n,j){var c=(j.competitions||[])[0]||{},s=c.status||j.status||{},t=s.type||{},l,v;if(!t.state||t.state=='pre')return;
(c.competitors||[]).forEach(function(q){if((q.homeAway=='home')!=!!n.dataset.i)l=+q.score;else v=+q.score});if(isNaN(l)||isNaN(v))return;
var f=t.state=='post',ok=f&&t.completed,h=f?(ok?'Final':'Suspendido'):reloj(s,n.dataset.e.split('/'));n.fin=f;n.classList.toggle('vv',!f);n.querySelector('.t').textContent=h;
if(n.classList.contains('j')){var q=n.querySelectorAll('.q b');q[0].textContent=l;q[1].textContent=v;if(ok&&l!=v)n.querySelector('.m').classList.add(l>v?'gl':'gv')}
else{var g=va(n,l,v),r=l+' – '+v+'\\n';if(ok&&g!==null)r+=g>0?'ganado':g<0?'perdido':'nulo';else if(!f&&g!==null)r+=n.dataset.m=='tot'?'van '+(l+v):g>0?'va ganando':g<0?'va perdiendo':'empatado';n.querySelector('.rs').textContent=r;if(ok&&g<0)n.classList.add('p');n.classList.add('vv')}}
function vivo(){if(D.hidden)return;var a=Date.now()/1e3,E={};[].forEach.call(D.querySelectorAll('[data-e]'),function(n){var t=a-n.dataset.t;if(!n.fin&&t>0&&t<21600&&n.offsetParent)(E[n.dataset.e]=E[n.dataset.e]||[]).push(n)});
Object.keys(E).slice(0,20).forEach(function(e){fetch(B+e).then(function(r){return r.json()}).then(function(j){E[e].forEach(function(n){pinta(n,j)})}).catch(function(){})})}
D.addEventListener('visibilitychange',function(){if(!D.hidden){if(Date.now()-T0>9e5)location.reload();else vivo()}});vivo();setInterval(vivo,6e4)})()"""


def armar(PD, JA, DIN, ahora, LG=None, COL=None, FO=None, HI=None, FH=None, EN=None, FI=()):
    """FO y FH: las fotos de ayer y de hoy (datos/dias), de donde salen los juegos que ya empezaron."""
    LG, COL, HI, EV = LG or {}, COL or {}, HI or {}, eventos(EN or {})
    T = JA.get("juegos") or []
    G = sorted((g for g in T if ini(g) > ahora and not g.get("en_juego")), key=ini)
    d0 = ahora.astimezone(CCS).date()
    hoy, man, ay = d0.isoformat(), (d0 + timedelta(days=1)).isoformat(), (d0 - timedelta(days=1)).isoformat()
    RES = {x["id"]: x["res"] for x in HI.get("juegos") or [] if x.get("res")}
    fotos = {f["g"]["id"]: f for F in (FO, FH) for f in ((F or {}).get("juegos") or {}).values()}
    ya = sorted((f["g"] for f in fotos.values() if ini(f["g"]) <= ahora), key=ini)
    envivo = [g for g in ya if g["id"] not in RES and ini(g) > ahora - timedelta(hours=5)]
    fin = [g for g in ya if g["id"] in RES and dia(g) == hoy]
    nom = lambda d: nom_dia(d, d0)
    cu = lambda x: cuando(x, d0)
    rec = DIN.get("rec") or {}
    cont = lambda js: {k: sum(g["deporte"] == k for g in js) for k in {g["deporte"] for g in js}}

    # ---- Picks
    ps = picks(PD, G, ahora)
    vivos = sorted((x for x in (PD.get("hist") or {}).values() if x.get("cat") in CAT and x.get("tipo") != "jugador" and x.get("estado") in ("vivo", "jugado")
                    and x.get("resultado") == "PENDIENTE" and x.get("inicio") and not x.get("sin_hora") and ahora - timedelta(hours=5) < ini(x) <= ahora and de_tb(x)), key=ini)
    din = [(g, x) for g in G if dia(g) <= man or g["deporte"] in SEMANA for x in (rec.get(g["id"]) or {}).get("si") or []]
    a = []
    for x in vivos:
        c = x["cuota"] if x.get("casa") == "TriunfoBet" else (x.get("en_tb") or x.get("tb") or {}).get("cuota") or x["cuota"]
        a.append(f'<div data-l="{CL(x["deporte"])}">{pick(x, x["apuesta"], c, CAT[x["cat"]], LG, EV, FI, "En juego", estado="vivo")}</div>')
    for _, cat, ap, c, x in ps:
        a.append(f'<div data-l="{CL(x["deporte"])}">{pick(x, ap, c, cat, LG, EV, FI, cu(x))}</div>')
    np = {}
    for x in [*vivos, *(p[4] for p in ps)]:
        np[x["deporte"]] = np.get(x["deporte"], 0) + 1

    # ---- Juegos
    haz = lambda g: tarjeta(g, LG, COL, EV, FI, (rec.get(g["id"]) or {}).get("si") or [])
    b = []
    if envivo:
        b.append(titulo("En juego", envivo) + por_liga(envivo, LG, lambda g: tarjeta(g, LG, COL, EV, FI, estado="vivo"), False))
    prox = [g for g in G if dia(g) <= man]
    for d in (hoy, man):
        xs = [g for g in prox if dia(g) == d]
        if xs:
            b.append(titulo(nom(d), xs) + por_liga(xs, LG, haz))
        if d == hoy and fin:
            b.append(titulo("Terminados", fin) + por_liga(fin, LG, lambda g: tarjeta(g, LG, COL, EV, FI, estado="fin", res=RES[g["id"]])))
    sem = [g for g in G if dia(g) > man and g["deporte"] in SEMANA and dia(g) <= (d0 + timedelta(days=7)).isoformat()]
    for k in SEMANA:
        for d in sorted({dia(g) for g in sem if g["deporte"] == k}):
            xs = [g for g in sem if g["deporte"] == k and dia(g) == d]
            b.append(f'<div class="so" data-l="{CL(k)}"><h2>{nom(d)}</h2>{"".join(haz(g) for g in xs)}</div>')
    nj = cont([*envivo, *prox, *fin, *sem])
    hy, ny = ayer(FO or {}, HI, PD, ay, LG, COL, FI)
    ks = sorted({*np, *nj, *ny}, key=lambda k: (orden(k), k))

    if not np:
        a.append('<p class="n" data-l="">Sin picks en TriunfoBet ahora.</p>')
    a += [f'<p class="n so" data-l="{CL(k)}">Sin picks de {escape(k)} en TriunfoBet ahora.</p>' for k in ks if not np.get(k)]
    t = terminados(PD, hoy, LG, FI)
    if din:
        a.append(titulo("Por el dinero", [g for g, _ in din]))
        for g, x in din:
            q = g["local"] if x["m"] == "tot" or x["lado"] == "l" else g["visita"]
            e, ab = ir(g["id"], FI, "dn", "#mer")
            a.append(f'<div data-l="{CL(g["deporte"])}">{ab}><p><small>{escape(corto(g, "l"))} – {escape(corto(g, "v"))}</small><b>{escape(acorta(x["apuesta"], g))}</b><small>{cu(g)}</small></p>'
                     f'{logo((LG.get("equipos") or {}).get(q), "e", 96)}</{e}></div>')
    if t:
        cl = " ".join(sorted(set(re.findall(r'<div data-l="([a-z0-9]+)"', t))))
        a.append(f'<h2 data-l="{cl}">Terminados hoy</h2>{t}')
    if not b:
        b.append('<p class="n">No hay juegos cargados para hoy ni mañana.</p>')
    b += [f'<p class="n so" data-l="{CL(k)}">No hay juegos de {escape(k)} hoy ni mañana.</p>' for k in ks if not nj.get(k)]
    if ny:
        hy += "".join(f'<p class="n so" data-l="{CL(k)}">No hay juegos guardados de {escape(k)} de ayer.</p>' for k in ks if not ny.get(k))

    # ---- la página
    est = []
    for k in ks:
        c = CL(k)
        est.append(f'#f-{c}:checked~main [for=f-{c}]{{border-color:#ff6b2c;background:#33251d}}#f-{c}:checked~main .ce[for=f-{c}]{{display:flex}}#f-{c}:checked~main [data-l]:not([data-l~={c}]){{display:none}}'
                   f'#f-{c}:checked~main .so[data-l~={c}]{{display:block}}#f-{c}:checked~main h3.so[data-l~={c}],#f-{c}:checked~main .v[data-l~={c}]{{display:flex}}#f-{c}:checked~main .gr[data-l~={c}]>.j{{display:block}}')
    est.append("#f-todas:checked~main [for=f-todas]{border-color:#ff6b2c;background:#33251d}")
    pest = 1 if np else 2
    h = ['<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
         '<meta name="disabled-adaptations" content="watch"><meta name="robots" content="noindex"><meta name="theme-color" content="#000000"><title>Centro</title>'
         '<link rel="apple-touch-icon" href="../iconos/icono-180.png">', f"<style>{CSS}\n{''.join(est)}</style></head><body>",
         '<input class="i" type="radio" name="f" id="f-todas" autocomplete="off" checked>',
         *(f'<input class="i" type="radio" name="f" id="f-{CL(k)}" autocomplete="off">' for k in ks),
         "<main>"]
    h += [f'<input class="i" type="radio" name="p" id="p{i}" autocomplete="off"{" checked" if i == pest else ""}>' for i in (1, 2, 3)]
    h.append(f'<nav><label for="p1">Picks{" " + str(sum(np.values())) if np else ""}</label><label for="p2">Juegos</label><label for="p3">Ayer</label></nav>')
    h.append(f'<section class="s1">{chips(ks, np, LG, {g["deporte"] for g, _ in din})}{"".join(a)}</section><section class="s2">{chips(ks, nj, LG)}{"".join(b)}</section>'
             f'<section class="s3">{chips(ks, ny, LG)}{hy}</section>')
    return "".join(h) + f"<footer>Centro de Mando<small>Actualizado {_h(ahora)}</small></footer></main><script>{JS}</script></body></html>\n"


def correr(ahora=None):
    import dias
    import reloj_juego as J
    ahora = ahora or datetime.now(timezone.utc)
    d0 = ahora.astimezone(CCS).date()
    ay, hoy, man, fin = (str(d0 + timedelta(days=n)) for n in (-1, 0, 1, 7))
    D = {n: leer(n) for n in dias.FUENTES}
    PD, LG, COL, HI, EN = (leer(n) for n in ("pick_dale", "logos", "colores", "analisis_historial", "espn_enlaces"))
    FO, FH, EV = leer("dias/" + ay), leer("dias/" + hoy), eventos(EN)
    H = {x["id"]: x for x in HI.get("juegos") or [] if x.get("res")}
    fs = []
    for g in D["juegos_analisis"].get("juegos") or []:
        if ini(g) > ahora and not g.get("en_juego") and (dia(g) <= man or g["deporte"] in SEMANA and dia(g) <= fin):
            fs.append(J.Ficha(dias.foto(g, D), PD, LG, COL, EV, D["dinero"], d0))
    for f in [*(FO.get("juegos") or {}).values(), *(FH.get("juegos") or {}).values()]:
        if ini(f["g"]) <= ahora:
            r = H.get(f["g"]["id"]) or {}
            fs.append(J.Ficha(f, PD, LG, COL, EV, D["dinero"], d0, "vivo" if ini(f["g"]) > ahora - timedelta(hours=5) else "pasado", r.get("res"), bool(r.get("prorroga"))))
    try:
        import vivo_enlaces
        vivo_enlaces.escribir([*(D["juegos_analisis"].get("juegos") or []), *(f["g"] for f in [*(FO.get("juegos") or {}).values(), *(FH.get("juegos") or {}).values()])], EN, ahora)
    except Exception as e:   # sin marcador en vivo la página sigue igual
        print("marcador en vivo:", type(e).__name__, e)
    css = CSS + J.CSS
    V = J.version(css, JS)
    FI = J.escribir(fs, V, _h(ahora))
    for n, t in (("v.css", css), ("v.js", JS + "\n")):
        with open(os.path.join(RAIZ, "reloj", n), "w", encoding="utf-8") as f:
            f.write(t)
    t = armar(PD, D["juegos_analisis"], D["dinero"], ahora, LG, COL, FO, HI, FH, EN, FI)
    for s in SALIDAS:
        os.makedirs(os.path.dirname(s), exist_ok=True)
        with open(s, "w", encoding="utf-8") as f:
            f.write(t)
    print(f"reloj: {len(t.encode()) / 1024:.1f} KB")


if __name__ == "__main__":
    correr()
