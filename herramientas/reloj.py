"""Versión para el Apple Watch (24-dic, pregunta de Andrés: «¿puedo ver la página desde el reloj?»).

El reloj abre páginas desde Mensajes o Mail, pero la página completa baja más de 6 MB de datos. Esta es una sola página de pocos
KB, ya armada: los picks que se juegan en TriunfoBet, los juegos y lo de ayer, con filtro por liga. Usa los mismos archivos que la página.
Las pestañas y el filtro son solo estilos; el único programa (JS) trae el marcador de los juegos que ya empezaron.
24-dic, 23:00 (Andrés): pestaña «En vivo» con todos los juegos en curso. Lleva escondidos los que empiezan en las próximas 3 horas y
el programa los enseña cuando arrancan, sin esperar la próxima corrida.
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
import beisbol  # noqa: E402
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATOS = os.path.join(RAIZ, "datos")
SALIDAS = [os.path.join(RAIZ, d, "index.html") for d in ("reloj", "r")]
CCS = timezone(timedelta(hours=-4))
ABIERTAS = 10     # en «Todas», con más juegos que estos en un día, cada liga sale como un botón que la filtra
DOS = ("Trail Blazers", "Blue Jackets", "Maple Leafs", "Golden Knights", "Red Wings")
ORDEN = ["NFL", "NBA", *beisbol.DEPS, "Fútbol", "NCAAF", "NHL", "NCAAB"]
DOBLES = {"Green Wave", "Tar Heels", "Fighting Illini", "Thundering Herd", "Golden Gophers", "Black Knights", "Blue Devils", "Fighting Irish",
          "Nittany Lions", "Crimson Tide", "Red Raiders", "Yellow Jackets", "Horned Frogs", "Scarlet Knights", "Sun Devils", "Demon Deacons",
          "Golden Bears", "Golden Eagles", "Golden Flashes", "Golden Hurricane", "Golden Panthers", "Golden Griffins", "Golden Lions",
          "Golden Grizzlies", "Blue Raiders", "Blue Demons", "Blue Hens", "Blue Hose", "Red Wolves", "Red Storm", "Red Flash", "Red Foxes",
          "Big Green", "Big Red", "Mean Green", "Ragin' Cajuns", "Ragin Cajuns", "Rainbow Warriors", "Fighting Hawks", "Fighting Camels",
          "Screaming Eagles", "Runnin' Bulldogs", "Delta Devils", "Mountain Hawks", "Black Bears", "River Hawks", "Great Danes",
          "Purple Eagles", "Purple Aces", "Wolf Pack"}     # apodos de dos palabras: «Tulane Green Wave» → «Tulane»
ICONO = {"NFL": "nfl", "NBA": "nba", "NHL": "nhl", "NCAAF": "ncaaf", "NCAAB": "ncaab", **{d: d.lower() for d in beisbol.DEPS}}
# 1-ene (Andrés): arriba por deporte, como en la página; los que tienen varias ligas las abren debajo
FAMILIA = {"Básquet": ("gbas", ("NBA", "NCAAB")), "Béisbol": ("gbei", tuple(beisbol.DEPS)), "Americano": ("game", ("NFL", "NCAAF"))}
FAM_DE = {k: f for f, (_, ks) in FAMILIA.items() for k in ks}
DIB = {"Básquet": "gbas", "Béisbol": "gbei", "Fútbol": "gfut", "Americano": "game", "NHL": "ghoc"}     # los íconos de la página
ORDEN_DEP = ["Básquet", "Béisbol", "Fútbol", "Americano", "NHL"]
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
    if beisbol.es(g["deporte"]):   # «Leones del Caracas» → «Leones»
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


LVBP = {}


def lvbp(g):
    """El juego de la LVBP en statsapi.mlb.com (ESPN no la lleva), o None."""
    if not beisbol.es(g["deporte"]) or g.get("sin_hora"):
        return None
    if not LVBP:
        LVBP.update({k: x for k, x in leer("lvbp_abridores").items() if isinstance(x, dict) and x.get("inicio")} or {"": None})
    if g.get("mlb"):
        return str(g["mlb"])
    return next((k for k, x in LVBP.items() if x and J_igual(x["local"], g["local"]) and J_igual(x["visita"], g["visita"])
                 and abs((ini(x) - ini(g)).total_seconds()) < 8 * 3600), None)


def vivo(g, EV):
    """Lo que necesita el programa del marcador: el evento (ESPN o statsapi), si allá va con la localía al revés y cuándo empieza."""
    k = lvbp(g)
    e = ("mlb/" + k, False) if k else EV.get((g["local"], g["visita"], dia(g)))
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


# 26-dic (Andrés: «no se ve quién es local o visitante»): el local va primero y lleva una casita, como en la página
CASA = '<svg class="cs"><use href="#cs"/></svg>'
SIMB = '<svg width="0" height="0" style="position:absolute"><symbol id="cs" viewBox="0 0 24 24"><path d="M3.5 11.5 12 4l8.5 7.5M6 9.8V20h12V9.8"/></symbol></svg>'
# los mismos dibujos de los botones de la página (index.html)
SIMB_DEP = '<svg width="0" height="0" style="position:absolute"><symbol id="gbas" viewBox="0 0 24 24"><mask id="ic-bas"><path fill="#fff" d="M0 0h24v24H0z"/><g fill="none" stroke="#000" stroke-width="1.55" stroke-linecap="round" transform="rotate(-24 12 12)"><path d="M12 0v24M0 12h24M3.6 3.700C9.3 9 9.3 15 3.6 20.300M20.4 3.700C14.7 9 14.7 15 20.4 20.3"/></g></mask><g mask="url(#ic-bas)" fill="currentColor" stroke="none"><g transform="rotate(-24 12 12)"><circle cx="12" cy="12" r="10.2"/></g></g></symbol><symbol id="gbei" viewBox="0 0 24 24"><mask id="ic-bei"><path fill="#fff" d="M0 0h24v24H0z"/><g fill="none" stroke="#000" stroke-width="1.55" stroke-linecap="round" transform="rotate(24 12 12)"><path d="M5.5 5.2C9.4 9.3 9.4 14.7 5.5 18.8M5.5 5.2l-2-2.1M5.5 18.8l-2 2.1M18.5 5.2C14.6 9.3 14.6 14.7 18.5 18.8M18.5 5.2l2-2.1M18.5 18.8l2 2.1" stroke-width="1.1"/><path d="M6.12 8.39L8.62 7.2M7.06 10.78L9.56 10.38M7.06 13.22L9.56 13.62M6.12 15.61L8.62 16.8M17.88 8.39L15.38 7.2M16.94 10.78L14.44 10.38M16.94 13.22L14.44 13.62M17.88 15.61L15.38 16.8" stroke-width="1.1"/></g></mask><g mask="url(#ic-bei)" fill="currentColor" stroke="none"><g transform="rotate(24 12 12)"><circle cx="12" cy="12" r="10.2"/></g></g></symbol><symbol id="game" viewBox="0 0 24 24"><mask id="ic-ame"><path fill="#fff" d="M0 0h24v24H0z"/><g fill="none" stroke="#000" stroke-width="1.35" stroke-linecap="round" transform="rotate(-42 12 12)"><path d="M8 12h8M9.9 10v4M12 10v4M14.1 10v4M5.4 7.600c1.2 2.8 1.2 6 0 8.800M18.6 7.600c-1.2 2.8-1.2 6 0 8.8"/></g></mask><g mask="url(#ic-ame)" fill="currentColor" stroke="none"><g transform="rotate(-42 12 12)"><path d="M2.3 12C4.8 7.5 8.2 5.9 12 5.900S19.2 7.5 21.7 12C19.2 16.5 15.8 18.1 12 18.100S4.8 16.5 2.3 12Z" stroke="currentColor" stroke-width="1.2"/></g></g></symbol><symbol id="gfut" viewBox="0 0 24 24"><mask id="ic-fut"><path fill="#fff" d="M0 0h24v24H0z"/><g fill="none" stroke="#000" stroke-width="1.55" stroke-linecap="round" ><path d="M12 8.5L15.33 10.92L14.06 14.83L9.94 14.83L8.67 10.92Z" fill="#000"/><path d="M12 8.5L12 5.23M15.33 10.92L18.44 9.91M14.06 14.83L15.98 17.48M9.94 14.83L8.02 17.48M8.67 10.92L5.56 9.91M12 5.23L7.88 1.26M12 5.23L16.12 1.26M18.44 9.91L20.94 4.76M18.44 9.91L23.48 12.6M15.98 17.48L21.64 18.26M15.98 17.48L14.98 23.11M8.02 17.48L9.02 23.11M8.02 17.48L2.36 18.26M5.56 9.91L0.52 12.6M5.56 9.91L3.06 4.76"/></g></mask><g mask="url(#ic-fut)" fill="currentColor" stroke="none"><g ><circle cx="12" cy="12" r="10.2"/></g></g></symbol><symbol id="ghoc" viewBox="0 0 24 24"><g fill="currentColor" stroke="none"><path d="M16.7 2.400h3.900L14.1 16.700a4 4 0 0 1-3.7 2.400H4.500a2 2 0 0 1 0-4h4.700a1.6 1.6 0 0 0 1.5-1Z"/><rect x="14.8" y="16.3" width="7.2" height="3.4" rx="1.3"/></g></symbol></svg>'


def duelo(g):
    """«Hawks ⌂ – Hornets»."""
    return f'{escape(corto(g, "l"))}{CASA} – {escape(corto(g, "v"))}'


def pega(n):
    """La casita no se separa de la última palabra del nombre."""
    w = escape(n).rsplit(" ", 1)
    return " ".join([*w[:-1], f"<bdi>{w[-1]}{CASA}</bdi>"])


def nombre(g, lado):
    """El nombre bajo el cartel; una palabra larga (Timberwolves, Commanders) va un punto más chica para que no se parta."""
    n = corto(g, lado)
    return f'<span{" class=" + chr(34) + "la" + chr(34) if max(map(len, n.split())) > 10 else ""}>{pega(n) if lado == "l" else escape(n)}</span>'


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
                    f'<p class="kc"><em>{am(cuota) if u is None else _u(u) + " u"}</em><span class="rs">{duelo(x)}</span></p>',
                    f'<p class="kp"><span>Prob. {_pc(p)}</span><span>Valor {_ev(ev)}</span></p>' if p is not None and u is None else "", f"</{e}>"])


def apuestas(PD, id_):
    """Los picks de TriunfoBet sin resultado de un juego: [(apuesta, mercado)]."""
    out = {}
    for x in (PD.get("hist") or {}).values():
        if x.get("juego") == id_ and x.get("cat") in CAT and x.get("tipo") != "jugador" and x.get("estado") != "retirado" and x.get("resultado") == "PENDIENTE" and de_tb(x):
            out[x["apuesta"]] = x.get("meta") or {}
    return list(out.items())


def en_curso(g, PD, tabla=False):
    """Lo que va debajo del marcador de un juego en curso. Sale con lo de antes del juego y el programa pone lo de ahora: quién gana
    según ESPN, el balón, la tabla por periodo (solo en la ficha) y cómo va cada pick."""
    P, h = probs(g), ""
    if P["l"] is not None:
        a, b = P["l"] * 100, (1 - P["v"]) * 100
        h += f'<p class="vb"><small>Antes</small><b>{_pc(P["l"])}</b><i style="--a:{a:.0f}%;--b:{b:.0f}%"></i><b>{_pc(P["v"])}</b></p>'
    h += '<p class="vd"></p>' + ('<table class="vt"></table>' if tabla else "")
    for ap, m in apuestas(PD, g["id"]):
        h += (f'<p class="vp" data-m="{m.get("m", "")}" data-s="{m.get("lado", "")}" data-n="{m.get("linea") if m.get("linea") is not None else ""}">'
              f'<span>{escape(acorta(ap, g))}</span><b></b></p>')
    return h


def viva(g, LG, COL, EV, FI, PD, falta=False):
    """La tarjeta de «En vivo». falta: todavía no empieza; va escondida (vx) hasta que el marcador diga que arrancó."""
    c = cartel(g, LG, COL, hora(g) if falta else "En juego", ("–", "–"))
    e, a = ir(g["id"], FI, "j lv" + (" vx" if falta else " vv"))
    cl = tono(COL, g["local"])
    return (f'{a}{vivo(g, EV)} style="--l:{cl};--v:{tono(COL, g["visita"], cl)}">{c}<div class="w"><p>{nombre(g, "l")}</p><p>{nombre(g, "v")}</p></div>'
            f'<div class="ve">{en_curso(g, PD)}</div></{e}>')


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


GRANDES = ["Champions League", "Inglaterra · Premier League", "España · LaLiga", "Italia · Serie A", "Alemania · Bundesliga", "Francia · Ligue 1",
           "Europa League", "Conference League", "España · Copa del Rey", "Inglaterra · FA Cup", "Inglaterra · EFL Cup", "Italia · Coppa Italia",
           "Italia · Supercoppa", "Alemania · DFB-Pokal", "Francia · Coupe de France", "Portugal · Primeira Liga", "Países Bajos · Eredivisie",
           "Inglaterra · Championship", "España · LaLiga 2", "Italia · Serie B", "Alemania · 2. Bundesliga", "Francia · Ligue 2"]


def peso(k, liga):
    """Orden de las ligas dentro de un deporte: en fútbol, primero las grandes."""
    return GRANDES.index(liga) if k == "Fútbol" and liga in GRANDES else len(GRANDES)


def bloque(k, liga, tarjetas, LG, muchos, solo=False, abre=False):
    """Una liga. En «Todas» lleva su nombre (o, si el día viene cargado, es un botón que la filtra); al filtrar sobra, salvo en fútbol."""
    varias, fam = k == "Fútbol", CL(FAM_DE[k]) if k in FAM_DE else ""     # el nombre de la liga también sale con su deporte elegido
    n = escape(liga.split(" · ")[-1] if varias else liga)
    pais = f'<i>{escape(liga.split(" · ")[0])}</i>' if " · " in liga and liga not in GRANDES else ""   # «Pro League» sola no dice de dónde es
    if muchos and varias:   # 26-dic (Andrés): en fútbol cada liga se abre tocándola, en «Todas» y al filtrar; sin bajar por las demás
        return f'<details class="bl lg" data-l="{CL(k)}"><summary class="ir">{icono(k, LG, liga)}<span>{n}{pais}</span><small>{len(tarjetas)}</small></summary>{"".join(tarjetas)}</details>'
    if muchos:
        cab = f'<label class="ir" for="f-{CL(k)}" data-l="{fam}">{icono(k, LG, liga)}<span>{n}</span><small>{len(tarjetas)}</small></label>'
    else:
        cab = "" if solo else f'<h3{"" if varias else f" data-l={chr(34)}{fam}{chr(34)}"}>{icono(k, LG, liga)}{n}</h3>'
    return f'<div class="bl{" gr" if muchos else ""}{" gx" if muchos and abre else ""}" data-l="{CL(k)}">{cab}{"".join(tarjetas)}</div>'


def CL(k):
    """Clave corta de un deporte para los estilos: «Fútbol» → «futbol»."""
    return FAMILIA[k][0] if k in FAMILIA else re.sub(r"[^a-z0-9]", "", k.lower().replace("ú", "u").replace("ó", "o"))


def fams(ks):
    """Los deportes con más de una liga en esta página: {deporte: sus ligas}."""
    f = {n: [k for k in ks if k in x[1]] for n, x in FAMILIA.items()}
    return {n: x for n, x in f.items() if len(x) > 1}


def con_fam(n, ks):
    """El conteo por liga, con la suma de cada deporte."""
    return {**n, **{f: sum(n.get(k) or 0 for k in x) for f, x in fams(ks).items()}}


def minus(k):
    return {"Básquet": "básquet", "Béisbol": "béisbol", "Americano": "fútbol americano", "Fútbol": "fútbol"}.get(k, k)


BALON = ('<svg class="ic" viewBox="0 0 34 34" aria-hidden="true"><circle cx="17" cy="17" r="14" fill="#fff"/><path fill="#15181e" d="M17 11l5.7 4.1-2.2 6.7h-7L11.300 15.100z'
         'M17 3l3.200 2.600L17 7.800l-3.200-2.200zM3.500 14l3.600-.4 1 3.600-3 2.200a14 14 0 0 1-1.600-5.400zM30.500 14l-3.600-.4-1 3.600 3 2.200a14 14 0 0 0 1.600-5.400zM9 28.500l.8-3.800 3.700.2 1 3.700-2 1.700zM25 28.500l-.8-3.800-3.700.2-1 3.700 2 1.700z"/></svg>')


def icono(k, LG, liga=None):
    if k in ICONO:
        return f'<img class="ic" src="../iconos/ligas/{ICONO[k]}.png" alt="">'
    if k == "Fútbol" and liga is None:
        return BALON
    u = (LG.get("ligas_osc") or {}).get(liga or k)
    return logo(u, "ic", 68) if u else logo((LG.get("ligas") or {}).get(liga or k), "ic cl", 68) or (BALON if k == "Fútbol" else "")


def chips(ks, n, LG, hay=(), tenue=False):
    """El filtro: un botón por deporte con cuántos hay en esta pestaña y, debajo del elegido, sus ligas."""
    if len(ks) < 2:
        return ""
    F, n = fams(ks), con_fam(n, ks)
    si = {k for k in ks if n.get(k) or k in hay}
    si |= {f for f, x in F.items() if si & set(x)}

    def boton(k, sub=""):
        cl = " ".join(filter(None, (sub, "ce" if k not in si else "c0" if tenue and not n.get(k) else "")))     # lo que no tiene nada aquí solo sale si está elegido
        cl = f' class="{cl}"' if cl else ""
        ic = f'<svg class="ic" aria-hidden="true"><use href="#{DIB[k]}"/></svg>' if k in DIB and not sub else icono(k, LG)
        return f'<label for="f-{CL(k)}"{cl} aria-label="{escape(k)}">{ic}<b>{escape("Hockey" if k == "NHL" else k)}</b><small>{n.get(k) or ""}</small></label>'
    top = sorted({next((f for f, x in F.items() if k in x), k) for k in ks}, key=lambda k: (k not in si, ORDEN_DEP.index(FAM_DE.get(k, k)) if FAM_DE.get(k, k) in ORDEN_DEP else 9))
    ligas = [boton(k, "sb s-" + CL(f)) for f, x in F.items() for k in sorted(x, key=lambda k: (k not in si, orden(k)))]
    return '<div class="fi"><label for="f-todas">Todos</label>' + "".join([*map(boton, top), *ligas]) + "</div>"


def por_liga(js, LG, haz, muchos=None):
    """Agrupa por deporte y liga y arma los bloques."""
    ligas = {}
    for g in js:
        ligas.setdefault((orden(g["deporte"]), peso(g["deporte"], g["liga"]), g["liga"], g["deporte"]), []).append(haz(g))
    muchos = len(js) > ABIERTAS if muchos is None else muchos
    pocos = {f for f in FAMILIA if sum(FAM_DE.get(g["deporte"]) == f for g in js) <= ABIERTAS + 2}     # al elegir el deporte, sus juegos salen abiertos
    return "".join(bloque(k[3], k[2], t, LG, muchos, abre=FAM_DE.get(k[3]) in pocos) for k, t in sorted(ligas.items()))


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


def con_finales(HI):
    """El historial y, para los juegos que aún no están (o no se califican, como la LVBP sin abridores), el marcador oficial. 27-dic: el
    resultado sale de un solo sitio en todas las pantallas; en «Ayer» quedaban sin final juegos que ya lo tenían en «En vivo»."""
    try:
        import marcadores as M
        marc, enl = leer("marcadores").get("juegos") or {}, leer("vivo_enlaces").get("juegos") or {}
        ya, mas = {x["id"] for x in HI.get("juegos") or [] if x.get("res")}, []
        for i, e in enl.items():
            m = marc.get(e.lstrip("!"))
            r = M.resultado(e.lstrip("!"), m["j"]) if m and i not in ya else None
            if r:
                mas.append({"id": i, "res": [r[1], r[0]] if e[0] == "!" else [r[0], r[1]], "prorroga": r[2]})
        fuera = {x["id"] for x in mas}
        return dict(HI, juegos=[x for x in HI.get("juegos") or [] if x["id"] not in fuera] + mas)
    except Exception as ex:  # noqa: BLE001  sin marcadores, queda el historial
        print("finales:", type(ex).__name__, ex)
        return HI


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
    for f, x in fams(n).items():     # el del deporte: la suma de sus ligas
        for k in x:
            for m, y in (cuenta.get(k) or {}).items():
                z = cuenta.setdefault(f, {}).setdefault(m, [0, 0])
                z[0] += y[0]
                z[1] += y[1]
    for k in ["todas", *sorted(n, key=orden), *fams(n)]:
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
html,body{overflow-x:hidden;overflow-x:clip;max-width:100vw}
body{background:#000;color:#fff;font:500 13px/1.25 A,-apple-system,system-ui,sans-serif;font-stretch:condensed;padding-bottom:34px;-webkit-text-size-adjust:100%;-webkit-tap-highlight-color:transparent}
small{font-size:10.5px;font-weight:500;color:#a3a9b4}i{font-style:normal}b,em{font-weight:800;font-style:normal}img{object-fit:contain}
a{color:inherit;text-decoration:none}summary{list-style:none;display:block}summary::-webkit-details-marker{display:none}
.i{position:absolute;opacity:0;pointer-events:none}
footer{text-align:center;color:#ff6b2c;font-weight:800;font-size:12px;padding:16px 8px 0}footer small{display:block}
nav{position:sticky;top:0;z-index:5;display:flex;background:#000;border-bottom:1px solid #2c3039}
nav label{flex:1;text-align:center;padding:8px 0 7px;color:#a3a9b4;font-weight:700;font-size:13px;line-height:1.2;border-bottom:3px solid transparent}nav.n4_ label{flex:auto;padding:8px 1px 7px;font-size:11.5px;white-space:nowrap}.vn:not(:empty):before{content:"";display:inline-block;width:6px;height:6px;border-radius:50%;background:#ff3b45;margin:0 2px 1px 2px}.vn{font-weight:700}
section{display:none;padding:0 5px}
#p1:checked~nav [for=p1],#p2:checked~nav [for=p2],#p3:checked~nav [for=p3],#p4:checked~nav [for=p4]{color:#fff;border-color:#ff6b2c}
#p1:checked~.s1,#p2:checked~.s2,#p3:checked~.s3,#p4:checked~.s4{display:block}
.fi{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:5px;margin-top:6px}
.fi label{position:relative;height:40px;border-radius:11px;background:#1b1f27;display:flex;flex-direction:column;align-items:center;justify-content:center;font-weight:700;font-size:11.5px;border:2px solid transparent}.fi b{font-size:10.5px;line-height:1.1;font-weight:700}
.fi small{position:absolute;right:3px;top:1px;font-size:10.5px;font-weight:700;color:#d5d9e0}.fi .ce,.fi .sb{display:none}.fi svg.ic{color:#e6e8ec}.fi [for=f-game] b{font-size:9.5px}
.ic{width:24px;height:24px;flex:none}.cl{background:#fff;border-radius:50%;padding:3px}.fi .ic{width:22px;height:22px;margin-right:12px}.fi svg.ic{margin-right:8px}
h2{font-size:16px;font-weight:800;margin:10px 5px 0}h3{display:flex;align-items:center;gap:7px;font-size:12px;font-weight:700;margin:9px 5px 0}h3 .ic{width:20px;height:20px;padding:0}
.n{color:#a3a9b4;font-size:12px;padding:12px 6px 2px}
.ir{display:flex;align-items:center;gap:8px;min-height:40px;background:#1b1f27;border-radius:12px;padding:5px 10px;margin-top:6px;font-weight:700}.ir span{flex:1;min-width:0}.ir small{font-size:12px}
.lg>summary{list-style:none;cursor:pointer}.lg>summary::-webkit-details-marker{display:none}.lg>summary:after{content:"";width:7px;height:7px;border:solid #a3a9b4;border-width:0 2px 2px 0;transform:rotate(45deg);margin:-4px 2px 0 2px}.lg[open]>summary:after{transform:rotate(225deg);margin-top:4px}.lg[open]>summary{background:#33251d}.lg summary i{display:block;font-style:normal;font-weight:500;font-size:11.5px;line-height:1.1;color:#a3a9b4}
.so,.gr>.j{display:none}
.cs{width:.92em;height:.92em;margin-left:3px;vertical-align:-.1em;fill:none;stroke:#8fb8ff;stroke-width:2.8;stroke-linecap:round;stroke-linejoin:round}.lc{color:#a3a9b4;padding:2px 0}.lc .cs{margin:0 2px 0 0}
.dt{display:flex;gap:5px;margin-top:6px}.dt label{flex:1 1 auto;text-align:center;background:#1b1f27;border-radius:11px;padding:8px 1px;font-weight:700;font-size:12.5px;line-height:1.1;white-space:nowrap;border:2px solid transparent}.dt small{margin-left:3px;font-size:10.5px}.fi .c0{opacity:.5}bdi{white-space:nowrap}.dc{display:none}.n label{display:block;margin-top:6px;color:#ff6b2c;font-weight:700}
#d1:checked~section [for=d1],#d2:checked~section [for=d2],#d3:checked~section [for=d3]{border-color:#ff6b2c;background:#33251d;color:#fff}#d1:checked~section .d1_,#d2:checked~section .d2_,#d3:checked~section .d3_{display:block}.dc>h2:first-of-type{margin-top:12px}
label.ir:after{content:"";width:7px;height:7px;border:solid #a3a9b4;border-width:2px 2px 0 0;transform:rotate(45deg);margin:0 3px 0 1px}
.k{display:block;padding:7px 10px 8px;border-radius:14px;background:linear-gradient(120deg,#12803a,#0a3a1c);margin-top:7px;overflow:hidden}.k.o{background:linear-gradient(120deg,#b07a10,#3a2804)}.k.p{background:linear-gradient(120deg,#8f1d1d,#3a0d0d)}
.kp{display:flex;justify-content:space-between;gap:8px;font-size:11.5px;color:#e8ece9;border-top:1px solid rgba(255,255,255,.18);margin-top:5px;padding-top:5px}.kt{display:flex;justify-content:space-between;gap:6px;font-size:11.5px;color:#e8ece9}.kt span{white-space:nowrap}
.kb{display:flex;align-items:center;gap:8px;margin:3px 0 2px}.kb>b{flex:1;min-width:0;font-size:18.5px;line-height:1.08}.kb img{width:38px;height:38px;flex:none;filter:drop-shadow(0 1px 3px rgba(0,0,0,.5))}
.kc{display:flex;justify-content:space-between;align-items:baseline;gap:8px}.kc em{font-size:20px;line-height:1.1;white-space:nowrap}.kc span{font-size:10.5px;color:#e8ece9;text-align:right}.kc .rs{white-space:pre-line}.vv .kc span{font-size:12px;line-height:1.15;font-weight:700;color:#fff}
.dn{border-radius:14px;background:#15181e;border:1px solid rgba(245,185,66,.55);display:flex;align-items:center;gap:8px;padding:5px 9px;margin-top:6px}.dn p{flex:1;min-width:0}.dn b{display:block;font-size:15px;line-height:1.12}.dn small{display:block}.dn img{width:32px;height:32px;flex:none}
.j{display:block;background:#15181e;border-radius:14px;overflow:hidden;margin-top:6px}
.m{position:relative;height:68px;background:linear-gradient(180deg,transparent 40%,rgba(0,0,0,.74)),linear-gradient(105deg,var(--l) 49%,#000 49.3% 50.7%,var(--v) 51%)}
.g{position:absolute;top:4px;width:39px;height:39px;filter:drop-shadow(0 0 1.2px rgba(255,255,255,.75)) drop-shadow(0 1px 3px rgba(0,0,0,.6))}.g.l{left:9px}.g.v{right:9px;margin:0}
.m .t{position:absolute;top:6px;left:50%;transform:translateX(-50%);background:rgba(0,0,0,.75);border-radius:7px;padding:2px 5px;font-size:10.5px;white-space:nowrap}.j.vv .t{background:#d3212c}.j.vv.at .t{background:#2c3039}.k.vv .kt .t{font-weight:800}
.q{position:absolute;left:10px;right:10px;bottom:2px;display:flex;justify-content:space-between;font-size:19px;line-height:1.1}.gl .q b+b,.gv .q b:first-child{opacity:.6}
.w{display:flex;justify-content:space-between;gap:8px;padding:4px 9px 6px}.w p{flex:1 1 0;min-width:0;display:flex;flex-wrap:wrap;align-items:baseline;gap:0 5px}.w p+p{text-align:right;justify-content:flex-end}.w span{display:block;font-weight:700;font-size:12px;line-height:1.12;overflow-wrap:anywhere}.w .la{font-size:11px}
.w i,.x i{color:#b3b9c4;font-size:12px}.x{padding:0 10px 7px;text-align:center;font-size:11.5px;color:#cfd3da}
.d{border-top:1px solid #2c3039;color:#f5b942;font-weight:700;padding:5px 10px 7px}.d small{display:block}
.ok{display:flex;gap:4px 10px;flex-wrap:wrap;padding:0 10px 8px;font-size:11.5px;color:#cfd3da}.ok span:before{content:"✓ ";color:#4ade80;font-weight:800}.ok .no:before{content:"✗ ";color:#f87171}
.v{gap:5px;margin-top:7px}.v:not(.so){display:flex}.v p{flex:1;background:#15181e;border-radius:12px;padding:6px 3px;text-align:center}.v b{display:block;font-size:15px}.v small{display:block;font-size:11px;line-height:1.1;min-height:0}
.c{display:flex;gap:8px;padding-top:7px;font-weight:700}.c small{display:block}.c:before{content:"·";width:14px;font-weight:800}.c.si:before{content:"✓";color:#4ade80}.c.no:before{content:"✗";color:#f87171}
.vx{display:none!important}.lv .w{padding-bottom:2px}.lv .w span{font-size:12.5px}
.ve{padding:0 9px 7px}.vb{display:flex;align-items:center;gap:6px;font-size:12px}.vb small{flex:none}.vb i{flex:1;height:7px;border-radius:4px;box-shadow:inset 0 0 0 1px rgba(255,255,255,.28);background:linear-gradient(90deg,var(--l) var(--a),#59606c var(--a) var(--b),var(--v) var(--b))}
.vd{font-size:11.5px;font-weight:600;color:#cfd3da;padding-top:4px}.vd:empty,.vt:empty{display:none}.dm_{display:inline-flex;margin-right:6px;vertical-align:-3px}.dm_ svg{width:27px;height:17px}.dm_ path{fill:#ffffff14;stroke:#aab1bd;stroke-width:1.4}.dm_ .si{fill:#ffb020;stroke:#fff}.dg svg{display:block;width:100%}.dl_{display:flex;justify-content:space-between;gap:8px;padding:4px 0;border-top:1px solid #2c3039;font-size:12.5px}.vd .dl_ b{color:#fff}.dg+.dl_{margin-top:4px}.cu_{display:flex;justify-content:space-between;padding:6px 0}.cu_ span{display:flex;align-items:center;gap:3px;color:#fff;font-size:14px;font-weight:800;line-height:1}.cu_ .o_{color:#cfd3da;font-size:12px;font-weight:600}.cu_ i{width:10px;height:10px;border-radius:50%;box-shadow:inset 0 0 0 1.5px #6b7280}.cu_ i:first-of-type{margin-left:2px}.cu_ .ll{box-shadow:none;background:#34d399}.cu_ .s_ .ll{background:#ffb020}.cu_ .o_ .ll,.cu_.o_ .ll{background:#f04452}.cu_.s_ .ll{background:#ffb020}.dg svg,.cj svg{border-radius:9px}.cj{padding-top:6px}.cj svg{display:block;width:100%;margin-bottom:4px}.c3{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:6px;padding:3px 0;font-size:12.5px;line-height:1.15}.c3 b:last-child{text-align:right;justify-self:end}.c3 small{color:#aab1bd;font-size:11.5px}.c3 .cu_ i{width:8px;height:8px}.c3 .cu_ i:first-of-type{margin:0}.c3 .cu_{padding:0;justify-content:flex-start;gap:3px}.ju_{padding:4px 0 0;border-top:1px solid #2c3039;margin-top:3px;font-size:12px;color:#cfd3da}.ju_ b{color:#fff}.vd b{color:#ff7a70}
.vp{display:flex;justify-content:space-between;align-items:baseline;gap:8px;border-top:1px solid #2c3039;margin-top:6px;padding-top:5px;font-size:12px;font-weight:700}.vp b{white-space:nowrap;color:#cfd3da}.vp.si b{color:#4ade80}.vp.no b{color:#f87171}
.vt{margin-top:5px;border-collapse:collapse;width:100%;font-size:12px;table-layout:fixed}.vt th:first-child{width:40%}.vt td,.vt th{border-top:1px solid #262b34;padding:3px 0;text-align:center}.vt th{border:0;color:#a3a9b4;font-size:10.5px;font-weight:500;text-align:center}.vt td:first-child{text-align:left;font-weight:700}.vt td:last-child{font-weight:800}
.px{display:flex;justify-content:space-between;align-items:baseline;gap:8px;background:#15181e;border-radius:12px;padding:8px 10px;margin-top:6px;font-size:12px;font-weight:700}.px small{text-align:right;white-space:nowrap}.vh{text-align:center}.cv{background:#3a2a12;color:#ffc861;border-radius:10px;padding:6px 8px;margin:4px 0 6px;font-size:12px;font-weight:700;text-align:center}
.j.vv .m{height:44px;background:linear-gradient(180deg,rgba(0,0,0,.12),rgba(0,0,0,.42)),linear-gradient(105deg,var(--l) 49%,#000 49.3% 50.7%,var(--v) 51%)}.j.vv .g{top:6px;width:32px;height:32px}.j.vv .g.l{left:6px}.j.vv .g.v{right:6px}.j.vv .q{left:42px;right:42px;top:9px;bottom:auto;font-size:23px;text-shadow:0 1px 3px rgba(0,0,0,.75)}.j.vv .t{top:13px;padding:3px 5px}.j.vv.cien .q{font-size:19px;left:35px;right:35px;top:12px}.j.vv.cien .g{width:27px;height:27px;top:9px}.j.vv.cien .g.l{left:5px}.j.vv.cien .g.v{right:5px}.j.vv.cien .t{font-size:10px;padding:3px 3px;letter-spacing:-.2px}.j.vv .w{padding:3px 9px 4px}.f_ .j.vv .w small{display:none}.f_ .j.vv .w span{font-size:12.5px}.vv .ve{padding:0 7px 6px}
.f_ .j.vv:has(.dj_)>.w,.f_ .j.vv:has(.dj_)>.m{display:none}.f_ .j.vv .dj_{padding-top:6px}.ar .in_{background:#d3212c;color:#fff;border-radius:7px;padding:3px 7px;line-height:1.1}.ar .in_.at{background:#2c3039}.dj_{padding-top:0}.vd .dg{display:grid;grid-template-columns:minmax(0,1.2fr) auto;align-items:center;gap:9px}.dg .cv_{display:flex;flex-direction:column;align-items:flex-start;gap:7px;padding:0 3px 0 0;justify-content:center}.dg .cv_ span{gap:4px;font-size:15px;color:#fff;font-weight:800}.dg .cv_ span:before{content:none}.dg .cv_ i{width:13px;height:13px}.dg .cv_ i:first-of-type{margin-left:3px}.dg .mt{width:70px;font-size:12.5px;line-height:1.2;font-weight:700;color:#cfd3da}
.tq{display:flex;align-items:center;gap:7px;height:35px;margin-bottom:4px;padding:0 9px 0 5px;border-radius:9px;background:linear-gradient(90deg,var(--e) 34%,#1f242d 78%)}.tq.l{--e:var(--l)}.tq.v{--e:var(--v)}.tq img{width:28px;height:28px;flex:none;filter:drop-shadow(0 0 1px #fff) drop-shadow(0 1px 2px rgba(0,0,0,.6))}.tq em{font-size:23px;line-height:1;color:#fff;text-shadow:0 0 3px #000,0 1px 3px #000}.tq span{flex:1;min-width:0;text-align:right;line-height:1.05}.tq small{display:block;font-size:11px;font-weight:700;color:#cfd3da}.tq.ba_ small{color:#ffc24d}.vd .tq b{display:block;color:#fff;font-size:14.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.eb{padding-top:5px;font-size:12px}
.lv .dj_,.k .dj_{display:flex;align-items:center;white-space:nowrap}.bq{display:flex;align-items:center;gap:4px;margin-left:auto;min-width:0;color:#fff;overflow:hidden;text-overflow:ellipsis}.bq img{width:18px;height:18px;flex:none}
@media(max-width:199px){.tq{height:31px;margin-bottom:3px}.tq img{width:25px;height:25px}.dg .cv_{gap:4px}.dg .cv_ i{width:12px;height:12px}.f_ .j.vv .dj_{padding-top:4px}}
@media(min-width:200px){nav.n4_ label{font-size:12.5px}.j:not(.vv) .m{height:74px}.j:not(.vv) .g{width:44px;height:44px}.fi label{height:43px}.fi .ic{width:24px;height:24px}}"""

# El único programa de la página: recuerda pestaña y liga mientras está abierta, trae el marcador de lo que ya empezó (ESPN, y
# statsapi.mlb.com para la LVBP; unos 3 KB por juego, cada 20 segundos en «En vivo» y en la ficha, cada minuto en lo demás, solo de las
# tarjetas a la vista; con más de 24 en curso, primero las que se ven en la pantalla y las demás por turnos) y, si la página tiene
# más de 15 minutos de HECHA (no de abierta: el reloj guarda copias viejas, 25-dic), pregunta a r/v.txt si hay otra más nueva y la abre.
# El número de «En vivo» solo cuenta juegos que el marcador confirma.
JS = """(function(){var D=document,BB=['https://site.api.espn.com/apis/site/v2/sports/','https://site.web.api.espn.com/apis/site/v2/sports/'],HB=0,LS={},M='https://statsapi.mlb.com/api/v1/schedule?hydrate=linescore&gamePk=',Z=D.querySelector('.s4'),tic=0,U={},G=+D.documentElement.dataset.g||0,TV=0,CT=0;
//CAMPOS//
function L(k){try{return sessionStorage.getItem(k)}catch(e){}}function S(k,v){try{sessionStorage.setItem(k,v)}catch(e){}}
function A(x,s){return[].slice.call((x||D).querySelectorAll(s))}function vx(n,si){if(n)n.classList.toggle('vx',si)}
['p','f','t','d'].forEach(function(k){var e=L(k)&&D.getElementById(L(k));if(e&&e.name==k)e.checked=true});
D.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a[href*="u.html#"]'),q=D.querySelector('.i[name=q]:checked');if(a){S('y',location.pathname+' '+scrollY);S('q',location.pathname+' '+(q?q.id:''))}});
(function(){var q=(L('q')||'').split(' '),e=q[0]==location.pathname&&q[1]&&D.getElementById(q[1]);if(e)e.checked=true;S('q','')})();
if(location.hash){var hh=D.getElementById('t-'+location.hash.slice(1));if(hh)hh.checked=true}
D.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('.vo');if(a&&D.referrer.indexOf(location.origin)==0&&history.length>1){e.preventDefault();history.back()}});
D.addEventListener('change',function(e){if(e.target.className=='i'){S(e.target.name,e.target.id);var b=e.target.name=='t'&&D.querySelector('.tb');if(b)scrollTo(0,Math.min(scrollY,b.offsetTop-4));else scrollTo(0,0);cuenta();vivo()}});
function reloj(s,d){var n=s.period||0,c=s.displayClock||'',t=s.type||{};if(t.name=='STATUS_HALFTIME')return'Medio';if(d[0]=='soccer')return c||'En juego';if(c=='0:00'||c=='0.0')c='fin';
if(d[0]=='hockey')return(n>3?'TE':'P'+n)+' '+c;if(d[1]=='mens-college-basketball')return(n>2?'TE':n+'T')+' '+c;return(n>4?'TE':'C'+n)+' '+c}
// por dónde va (periodo × 1000 + minutos): ESPN contesta a ratos con lo de hace 45 min y un marcador no retrocede (27-dic)
var AV={};function avz(s,d){var t=s.type||{},c=String(s.displayClock||''),m=t.name||'',n=(s.period||(m=='STATUS_SECOND_HALF'?2:1))*1e3,p;if(t.state!='in')return t.state=='post'?1e6:-1;if(/HALFTIME|END/.test(m))return n+200;
if(d[0]=='soccer'){p=c.split('+');return n+(parseInt(p[0])||0)+(parseInt(p[1])||0)}p=c.split(':');return n+60-(p[1]?+p[0]+p[1]/60:(parseFloat(c)||0)/60)}
function vieja(e,o){var q=AV[e];if(q&&q[0]<1e6&&o.av<q[0]-3&&Date.now()-q[1]<9e5)return true;if(o.av!=null)AV[e]=[o.av,Date.now()];return false}
function espn(j,e){var d=e.split('/'),c=(j.competitions||[])[0]||{},s=c.status||j.status||{},t=s.type||{},q=c.situation||{},P=(q.lastPlay||{}).probability,o={st:t.state,ok:t.completed,ls:[],av:avz(s,d)},h,a;
(c.competitors||[]).forEach(function(x){if(x.homeAway=='home')h=x;else a=x});if(!h||!a)return o;o.h=+h.score;o.a=+a.score;o.x=reloj(s,d);
if(t.state=='in'){if(P&&P.homeWinPercentage!=null){o.ph=P.homeWinPercentage;o.pa=P.awayWinPercentage}
if(d[0]=='football'&&q.down>0&&t.name!='STATUS_HALFTIME'){o.b=q.possession==h.id?'h':q.possession==a.id?'a':'';o.dn=q.down+'.\u00ba\u00a0y\u00a0'+(/goal/i.test(q.shortDownDistanceText||'')?'gol':q.distance);o.rz=q.isRedZone}}
var x=h.linescores||[],y=a.linescores||[],r=d[0]=='hockey'?3:d[0]=='soccer'||d[1]=='mens-college-basketball'?2:4;
for(var i=0;i<Math.max(x.length,y.length);i++)o.ls.push([i<r?i+1:'TE',(x[i]||{}).value,(y[i]||{}).value]);return o}
function juegoMLB(j){var x=[];j.dates.forEach(function(d){x=x.concat(d.games||[])});var y=x.filter(function(g){return!/postpon/i.test((g.status||{}).detailedState||'')});return y.pop()||x.pop()}
// quién batea: 'h' el local, 'a' el visitante. En el cambio de inning ya cuenta el que viene (29-dic)
function batea(g,q){var t=(q.offense||{}).team,h=((g.teams.home||{}).team||{}).id;return t&&t.id&&h?(t.id==h?'h':'a'):q.inningState=='Middle'||q.inningState!='End'&&!q.isTopInning?'h':'a'}
function mlb(j){var g=juegoMLB(j),q=g.linescore||{},e=/^(Warmup|Pre-Game|Delayed Start)/.test(g.status.detailedState)?'Preview':g.status.abstractGameState,n=q.currentInning,m=q.inningState=='Middle'||q.inningState=='End',t=q.teams||{},h=t.home||{},a=t.away||{};
return{st:e=='Final'?'post':e=='Live'?'in':'pre',ok:!/postpon|suspend|cancel/i.test(g.status.detailedState||''),h:+g.teams.home.score||0,a:+g.teams.away.score||0,x:n?(m?'Fin ':q.isTopInning?'\u25b2 ':'\u25bc ')+n:'En juego',
nt:e=='Live'&&q.outs!=null&&!m?q.outs+(q.outs==1?' out':' outs'):'',ls:h.hits==null?[]:[['H',h.hits,a.hits],['E',h.errors,a.errors]],dj:e=='Live'&&(q.offense||{}).batter?{m:m,b:m?[]:[q.offense.first,q.offense.second,q.offense.third],o:q.outs||0,c:(q.balls||0)+'-'+(q.strikes||0),q:(g.venue||{}).name,t:q.offense.batter,p:(q.defense||{}).pitcher,k:batea(g,q)}:0}}
// LVBP: el diamante con las bases (27-dic). En las tarjetas va chiquito; en la ficha, grande y con quién batea y quién lanza
function ro(x,y,r,si){return'<path d="M'+x+' '+(y-r)+'l'+r+' '+r+'-'+r+' '+r+'-'+r+'-'+r+'z"'+(si?' class="si"':'')+'/>'}
function apeAli(n){var w=String(n||'').replace(/ (Jr\\.?|Sr\\.?|II|III|IV)$/,'').split(' ');return w.length>1?w.slice(1).join(' '):w[0]}
function color(n,k){return getComputedStyle(n.querySelector('.m')).getPropertyValue(k).trim()}function escudo(n){return(n.querySelector('.m img.l')||{}).src||''}
// NBA y universitario: la cancha del local con los tiros del cuarto, solo en la ficha del juego y cada 20 s
function cancha(n,e){var E=n.querySelector('.ve'),t=E&&E.querySelector('.vt');if(!t||D.hidden||Date.now()-CT<19e3)return;CT=Date.now();pe(e.replace('scoreboard/','summary?event=')).then(function(j){
var o=deCancha({inv:!!n.dataset.i,liga:e.split('/')[1]},j),c=E.querySelector('.cj'),f=!n.classList.contains('vv'),X;if(!o)return;if(!c){c=D.createElement('div');c.className='cj';E.insertBefore(c,t)}
var N=A(n,'.w span').map(function(x){return x.textContent});c.innerHTML=dibujoCancha(o,{cl:color(n,'--l'),cv:color(n,'--v'),nl:'',logo:escudo(n),fin:f,chico:true});X=f?o.tiros:o.tiros.filter(function(x){return x.q==o.per});
function fi(a,m,b){var p=D.createElement('p');p.className='c3';[a,m,b].forEach(function(x,i){var q=D.createElement(i==1?'small':'b');if(x&&x.nodeType)q.appendChild(x);else q.textContent=x;p.appendChild(q)});c.appendChild(p)}
function de(k,tr){var y=X.filter(function(x){return x.k==k&&(!tr||/triple/.test(x.t))});return y.filter(function(x){return x.ok}).length+' de '+y.length}
if(f){fi(de('l'),'Tiros',de('v'));fi(de('l',1),'Triples',de('v',1));return}
if(o.F.l&&o.F.v&&o.F.l.f!=null&&!o.uni){var pf=['l','v'].map(function(k){var s=D.createElement('span'),i,y;s.className='cu_ '+(o.F[k].bono?'o_':'s_');s.setAttribute('role','img');s.setAttribute('aria-label',o.F[k].f+' faltas');for(i=0;i<5;i++){y=D.createElement('i');if(i<o.F[k].f)y.className='ll';s.appendChild(y)}return s});fi(pf[0],'Faltas',pf[1])}
o.jug.slice(0,1).forEach(function(q){var p=D.createElement('p'),b=D.createElement('b');p.className='ju_';b.textContent=q.n?apeAli(q.n):N[q.k=='l'?0:1];p.appendChild(b);p.appendChild(D.createTextNode(' '+q.t));c.appendChild(p)});
// quiénes están jugando: a un toque, para que la ficha no salga cargada
if(o.cinco){var g=D.createElement('details'),h=D.createElement('summary'),y=c;g.className='pl';g.open=n.ab5;h.textContent='En cancha';g.appendChild(h);g.addEventListener('toggle',function(){n.ab5=g.open});y.appendChild(g);c=g;o.cinco.l.forEach(function(a,i){var b=o.cinco.v[i];fi(apeAli(a.n)+' '+a.p,'',apeAli(b.n)+' '+b.p)})}}).catch(function(){CT=0})}
function ape(p){return p?p.fullName.split(' ').slice(1).join(' ')||p.fullName:''}
// 29-dic (Andrés: «no se logra ver qué equipo está lanzando o bateando»): cada nombre va con el escudo y el color de su equipo, y todo lo de
// ahora cabe en una pantalla: una fila por equipo (carreras y quién batea o lanza) y debajo el cuadro con la cuenta al lado
function img(n,k){var x=n.querySelector('.m img.'+k),y=D.createElement('img');y.alt='';if(x)y.src=x.src;return y}
function fila(n,k,a,b,si){var p=D.createElement('p'),c=D.createElement('em'),q=D.createElement('span'),r=D.createElement('b'),x=D.createElement('small');p.className='tq '+k+(si?' ba_':'');p.appendChild(img(n,k));c.textContent=A(n,'.q b')[k=='l'?0:1].textContent;p.appendChild(c);
x.textContent=a;r.textContent=b;q.appendChild(x);q.appendChild(r);p.appendChild(q);return p}
function dia(d,J,big,n){d.textContent='';var b=J.b,w=D.createElement(big?'div':'span'),ba=(J.k=='h')!=!!n.dataset.i?'l':'v',e;w.className=big?'dg':'dm_';
if(!big){e=D.createElement('span');e.className='bq';e.appendChild(img(n,ba));e.appendChild(D.createTextNode((J.m?'viene ':'')+ape(J.t)));if(!J.m){w.innerHTML='<svg viewBox="0 0 34 21">'+ro(17,6.5,5.6,b[1])+ro(9,14,5.6,b[2])+ro(25,14,5.6,b[0])+'</svg>';d.appendChild(w);d.appendChild(D.createTextNode(J.o+(J.o==1?' out':' outs')))}d.appendChild(e);return}
w.innerHTML=dibujoEstadio({bas:[0,1,2].map(function(i){return ape(b[i])}),c:color(n,'--l'),pq:J.q,logo:'',chico:true});w.firstChild.setAttribute('viewBox','86 114 188 102');['l','v'].forEach(function(k){var t=k==ba;d.appendChild(fila(n,k,t?(J.m?'Viene':'Batea'):'Lanza',ape(t?J.t:J.p),t))});d.appendChild(w);
var u=D.createElement('div'),B=J.c.split('-');u.className='cu_ cv_';if(J.m){u.className='cv_ mt';u.textContent='Cambio de inning'}else[['B',+B[0],3,'b_','bolas'],['S',+B[1],2,'s_','strikes'],['O',J.o,2,'o_','outs']].forEach(function(x){var e=D.createElement('span'),k;e.className=x[3];e.textContent=x[0];e.setAttribute('role','img');e.setAttribute('aria-label',x[1]+' '+x[4]);for(k=0;k<x[2];k++){var y=D.createElement('i');if(k<x[1])y.className='ll';e.appendChild(y)}u.appendChild(e)});w.appendChild(u);

e=['1.\u00aa','2.\u00aa','3.\u00aa'].map(function(x,i){return b[i]?x+'\u00a0'+ape(b[i]):''}).filter(Boolean).join(' \u00b7 ');if(e){var p=D.createElement('p');p.className='eb';p.textContent='En base: '+e;d.appendChild(p)}}
function va(n,l,v){var m=n.dataset.m,s=n.dataset.s,x=parseFloat(n.dataset.n);if(m=='ml'||m=='1x2')return s=='l'?l-v:s=='v'?v-l:l==v?1:-1;
if(m=='hcp')return(l-v+x)*(s=='l'?1:-1);if(m=='tot')return(l+v-x)*(s=='o'?1:-1);return null}
function como(n,l,v,f,ok){var g=va(n,l,v);if(g===null||f&&!ok)return'';if(f)return g>0?'ganado':g<0?'perdido':'nulo';return n.dataset.m=='tot'?'van '+(l+v):g>0?'va ganando':g<0?'va perdiendo':'empatado'}
function pc(x){return Math.round(x*100)+'\u00a0%'}
function pinta(n,o){var z=Z&&Z.contains(n),i=!!n.dataset.i,l=i?o.a:o.h,v=i?o.h:o.a;if(o.st=='pre'){if(z)vx(n,true);else{var t0=n.querySelector('.t');if(t0&&t0.textContent=='En juego')t0.textContent='Por empezar'}}if(!o.st||o.st=='pre'||isNaN(l)||isNaN(v))return;
var f=o.st=='post',ok=f&&o.ok;n.fin=ok;n.si=!f;n.classList.toggle('at',!!o.at);n.classList.toggle('vv',!f);n.classList.toggle('cien',l>99||v>99);vx(n,false);n.querySelector('.t').textContent=f?(ok?'Final':'Suspendido'):o.x;
if(n.classList.contains('j')){var q=n.querySelectorAll('.q b');q[0].textContent=l;q[1].textContent=v;if(ok&&l!=v)n.querySelector('.m').classList.add(l>v?'gl':'gv');debajo(n,o,i,l,v,f,ok)}
else{var g=va(n,l,v),r=como(n,l,v,f,ok);n.querySelector('.rs').textContent=l+' \u2013 '+v+'\\n'+r;if(ok&&g<0)n.classList.add('p');n.classList.add('vv')}
if(z&&f&&!n.closest('.vf')){var w=D.createElement('div');w.dataset.l=n.closest('.bl').dataset.l;w.appendChild(n);Z.querySelector('.vf').appendChild(w)}}
function debajo(n,o,i,l,v,f,ok){var E=n.querySelector('.ve');if(!E)return;vx(E,false);var b=E.querySelector('.vb'),d=E.querySelector('.vd'),t=E.querySelector('.vt'),N=A(n,'.w span').map(function(x){return x.textContent});
if(b){vx(b,f||o.ph==null&&b.firstChild.textContent!='Ahora');if(o.ph!=null){var p=i?o.pa:o.ph,q=i?o.ph:o.pa,c=b.children;c[0].textContent='Ahora';c[1].textContent=pc(p);c[3].textContent=pc(q);c[2].style.setProperty('--a',p*100+'%');c[2].style.setProperty('--b',100-q*100+'%')}}
d.classList.toggle('dj_',!f&&!!o.dj);if(t){var y=D.querySelector('.ar small');if(y.dia==null)y.dia=y.textContent;y.className=!f&&o.dj?'in_'+(o.at?' at':''):'';y.textContent=!f&&o.dj?o.x.replace('Fin ','Fin del ')+(/\\d/.test(o.x)?'.\u00ba':''):y.dia}if(!f&&o.dj)dia(d,o.dj,!!t,n);else d.textContent=f?'':o.nt||(o.dn?(o.b?'Bal\u00f3n '+N[(o.b=='h')==i?1:0]+', ':'')+o.dn:'');if(!f&&o.rz&&o.dn){var r=D.createElement('b');r.textContent=' \u00b7 zona roja';d.appendChild(r)}
if(t&&o.ls.length){t.textContent='';[['',0],[N[0],i?2:1],[N[1],i?1:2]].forEach(function(x,k){var R=t.insertRow(),K=function(y){var e=D.createElement(k?'td':'th');e.textContent=y==null?'\u2013':y;R.appendChild(e)};K(x[0]);o.ls.forEach(function(y){K(y[x[1]])});K(k?k==1?l:v:o.nt==null?'T':'C')})}
A(E,'.vp').forEach(function(x){var g=va(x,l,v);x.lastChild.textContent=como(x,l,v,f,ok);var c=f||x.dataset.m!='tot'?0:x.dataset.s=='o'?1:-1;x.classList.toggle('si',g>0&&c>=0);x.classList.toggle('no',g<0&&c<=0)})}
// una consulta colgada se corta a los 8 s; si ESPN no responde, sale el respaldo de marcadores.py (26-dic)
var VT={},RP,RT=0;function pide(u){var c=new AbortController(),t=setTimeout(function(){c.abort()},8e3);return fetch(u,{signal:c.signal,cache:u.indexOf('gamePk=')>0?'no-store':'default'}).then(function(r){if(!r.ok)throw 0;return r.json()}).finally(function(){clearTimeout(t)})}
function pe(p){var h=HB;return pide(BB[h]+p).catch(function(){return pide(BB[1-h]+p).then(function(j){HB=1-h;return j})})}
// varios juegos de una liga, en un solo pedido; el que no venga en la lista se pide solo
function lee(e,t,C){var q=e.split('/scoreboard/'),r=q[0],d,k;if(!(C[r]>1))return pe(e);d=new Date(t*1e3).toLocaleDateString('en-CA',{timeZone:'America/New_York'}).split('-').join('');k=r+d;
if(!LS[k]||Date.now()-LS[k].t>8e3)LS[k]={t:Date.now(),p:pe(r+'/scoreboard?dates='+d+'&limit=300'+(/college-football/.test(r)?'&groups=80':/mens-college/.test(r)?'&groups=50':''))};
return LS[k].p.then(function(j){return(j.events||[]).filter(function(x){return x.id==q[1]})[0]||pe(e)})}
function resp(){if(!RP||Date.now()-RT>6e4){RT=Date.now();RP=pide(location.pathname.replace(/\\/(r|reloj)\\/.*$/,'/datos/marcadores.json')+'?'+Math.floor(RT/6e4))}return RP}
function edad(){return G?Date.now()/1e3-G:0}
function nuevo(){if(edad()<900||D.hidden||Date.now()-TV<6e4)return;TV=Date.now();var p=location.pathname;
fetch(p.replace(/\\/(r|reloj)\\/.*$/,'/r/v.txt')+'?'+TV,{cache:'no-store'}).then(function(r){if(!r.ok)throw 0;return r.text()}).then(function(t){t=+t;var n=(L('n')||'').split(' ');
if(t>G+60&&!(n[0]==t&&TV-n[1]<3e5)){S('n',t+' '+TV);S('y',p+' '+scrollY);var u=p+'?'+t;if(p.indexOf('/j/')<0)location.replace(u+location.hash);else fetch(u,{cache:'no-store'}).then(function(r){location.replace(r.ok?u+location.hash:p.replace(/\\/(r|reloj)\\/.*$/,'/r/?'+t))})}else copia(5400)}).catch(function(){copia(2700)})}
function copia(s){var e=D.querySelector('.cv');if(edad()<s){if(e)e.remove();return}if(e)return;var d=new Date(G*1e3),h=new Date();e=D.createElement('p');e.className='cv';
e.textContent='Datos de '+(d.toDateString()==h.toDateString()?'las ':d.toDateString()==new Date(h-864e5).toDateString()?'ayer, ':d.getDate()+'/'+(d.getMonth()+1)+', ')+(d.getHours()%12||12)+':'+('0'+d.getMinutes()).slice(-2)+(d.getHours()<12?' am':' pm');
e.onclick=function(){location.replace(location.pathname+'?'+Date.now()+location.hash)};var m=D.querySelector('main');m.insertBefore(e,m.firstChild)}
function cuenta(){if(!Z)return;var F=D.querySelector('.i[name=f]:checked').id.slice(2),n=0,m=0,G={},P={},ter=[],a=Date.now()/1e3,vj=edad()>2400;
A(Z,'.bl').forEach(function(b){if(vj)A(b,'.lv:not(.vx)').forEach(function(x){if(!x.si)vx(x,true)});var q=A(b,'.lv:not(.vx)'),k=q.filter(function(x){return x.si}).length,c=b.dataset.l;vx(b,!q.length);n+=k;if(k){P[c]=1;c.split(' ').forEach(function(x){G[x]=(G[x]||0)+k})}if(F=='todas'||(' '+c+' ').indexOf(' '+F+' ')>=0)m+=q.length});
A(Z,'.vf>div').forEach(function(d){ter.push(d.dataset.l)});var h=Z.querySelector('.vf h2');vx(h,!ter.length);h.dataset.l=ter.join(' ');
A(Z,'.fi label').forEach(function(x){var c=x.htmlFor.slice(2),s=x.querySelector('small');if(s){s.textContent=G[c]||'';x.classList.toggle('ce',!G[c])}});
vx(Z.querySelector('.fi'),F=='todas'&&Object.keys(P).length<2);vx(Z.querySelector('.vm'),m>0);vx(Z.querySelector('.vh'),!m);A(Z,'.px').forEach(function(x){vx(x,x.dataset.t<a)});D.querySelector('.vn').textContent=n||''}
function vivo(){if(D.hidden)return;var a=Date.now()/1e3,E={};A(D,'[data-e]').forEach(function(n){var t=a-n.dataset.t;if(!n.fin&&t>0&&t<21600&&(n.offsetParent||Z&&Z.contains(n)&&(!n.ya||D.getElementById('p4').checked)))(E[n.dataset.e]=E[n.dataset.e]||[]).push(n)});
var K=Object.keys(E),H=innerHeight,W={};K.forEach(function(e){W[e]=(U[e]||0)-(E[e].some(function(n){var r=n.offsetParent&&n.getBoundingClientRect();return r&&r.bottom>-H&&r.top<2*H})?1e13:0)});
var C={};K.forEach(function(e){var r=e.split('/scoreboard/')[0];C[r]=(C[r]||0)+1});K.sort(function(x,y){return W[x]-W[y]}).slice(0,tic?24:90).forEach(function(e){U[e]=Date.now();var b=e.slice(0,4)=='mlb/';(b?pide(M+e.slice(4)):lee(e,+E[e][0].dataset.t,C)).then(function(j){var o=b?mlb(j):espn(j,e);if(vieja(e,o))throw 0;VT[e]=Date.now()/1e3;E[e].forEach(function(n){n.ya=1;pinta(n,o);if(o.st!='pre'&&/^basketball/.test(e))cancha(n,e)});cuenta();
var h=Z&&Z.querySelector('.vh'),d=new Date();if(h)h.textContent=D.querySelector('.vn').textContent?'Marcador de las '+(d.getHours()%12||12)+':'+('0'+d.getMinutes()).slice(-2)+':'+('0'+d.getSeconds()).slice(-2):''}).catch(function(){resp().then(function(R){var m=(R.juegos||{})[e.replace('scoreboard/','')];if(!m||VT[e]>=m.t)return;var o=b?mlb(m.j):espn(m.j,e),d=new Date(m.t*1e3);if(o.st!='post'&&(o.st!='in'||Date.now()/1e3-m.t>2400)||vieja(e,o))return;
o.at=o.st=='in';VT[e]=m.t;E[e].forEach(function(n){n.ya=1;pinta(n,o)});cuenta()}).catch(function(){})})})}
D.addEventListener('visibilitychange',function(){if(!D.hidden){vivo();nuevo()}});['pageshow','focus','touchstart'].forEach(function(x){addEventListener(x,nuevo,{passive:true})});
var y=(L('y')||'').split(' ');if(y[1]>0&&y[0]==location.pathname)setTimeout(function(){scrollTo(0,+y[1])},60);S('y','');
var K=A(D,'.lg'),ab=(L('o')||'').split(',');K.forEach(function(d,i){d.k=(d.closest('section')||{}).className+i;if(ab.indexOf(d.k)>=0)d.open=true;d.addEventListener('toggle',function(){S('o',K.filter(function(x){return x.open}).map(function(x){return x.k}).join(','))})});cuenta();vivo();nuevo();
// ficha de un juego que ya empezó: quién anotó, tarjetas y estadísticas (datos/detalle, 26-dic)
var X=D.getElementById('dt'),XT=0;function N(p,t,c,x){var n=D.createElement(t);if(c)n.className=c;if(x!=null)n.textContent=x;p.appendChild(n);return n}
function deta(){if(!X||D.hidden||X.fin||Date.now()/1e3<+X.dataset.i||Date.now()-XT<12e4)return;XT=Date.now();
pide('../../datos/detalle/'+X.dataset.d+'.json?'+Math.floor(XT/6e4)).then(function(o){var w=o.w,b=/^mlb/.test(X.dataset.d),k;X.textContent='';X.fin=o.fin;
function caja(t){var s=N(X,'div','b');N(s,'h2','',t);return s}
if(w.an.length){k=caja(b?'Carreras':/^soccer|^hockey/.test(X.dataset.d)?'Goles':'Anotaciones');w.an.forEach(function(a){var p=N(k,'p','g1 '+a[1]),n;N(p,'small','',a[0]);N(p,'i',a[1]);n=N(p,'span','',a[2]);if(a[3])N(n,'em','',a[3]);if(a[4]&&a[4][0]!=null)N(p,'b','',a[4][0]+'–'+a[4][1])})}
if(w.jug.length){k=caja(b?'Lanzadores':'Los que más anotaron');w.jug.forEach(function(a){var p=N(k,'p','g1 '),n;if(a[2])N(p,'i',a[2]);n=N(p,'span','',b?a[1]:a[0]);N(n,'em','',b?a[0]:a[1])})}
if(w.est.length){k=caja('Estadísticas');w.est.forEach(function(a){var e=N(k,'div','e1'),p=N(e,'p',''),x=parseFloat(a[1])||0,y=parseFloat(a[2])||0,q;N(p,'b','',a[1]);N(p,'span','',a[0]);N(p,'b','',a[2]);if(x+y>0){q=N(e,'div','');N(q,'u','').style.flex=x+' 1 0';N(q,'u','').style.flex=y+' 1 0'}})}
if(w.tar.length){k=caja('Tarjetas');w.tar.forEach(function(a){var p=N(k,'p','g1 '+a[1]);N(p,'small','',a[0]);N(p,'i',a[2]);N(p,'span','',a[3])})}
if(!o.fin&&X.firstChild){var d=new Date(o.t*1e3);N(X,'p','nt','Goles y estadísticas hasta las '+(d.getHours()%12||12)+':'+('0'+d.getMinutes()).slice(-2))}}).catch(function(){})}deta();D.addEventListener('visibilitychange',deta);
setInterval(function(){tic++;nuevo();deta();var p=D.getElementById('p4');if(tic%3==0||!Z||p&&p.checked)vivo()},2e4);if(!Z&&D.querySelector('[data-e^="mlb/"]'))setTimeout(function(){setInterval(vivo,2e4)},1e4)})()"""


def js():
    """El programa del reloj con los dibujos en vivo (estadio y cancha), que se copian de app.js para que haya una sola versión."""
    with open(os.path.join(RAIZ, "app.js"), encoding="utf-8") as f:
        t = f.read()
    return JS.replace("//CAMPOS//", t[t.index("  // <campos en vivo>"):t.index("  // </campos en vivo>")])


def armar(PD, JA, DIN, ahora, LG=None, COL=None, FO=None, HI=None, FH=None, EN=None, FI=()):
    """FO y FH: las fotos de ayer y de hoy (datos/dias), de donde salen los juegos que ya empezaron."""
    LG, COL, HI, EV = LG or {}, COL or {}, HI or {}, eventos(EN or {})
    T = JA.get("juegos") or []
    G = sorted((g for g in T if ini(g) > ahora and not g.get("en_juego")), key=ini)
    d0 = ahora.astimezone(CCS).date()
    hoy, man, ay = d0.isoformat(), (d0 + timedelta(days=1)).isoformat(), (d0 - timedelta(days=1)).isoformat()
    RES = {x["id"]: x["res"] for x in HI.get("juegos") or [] if x.get("res")}
    fotos = {f["g"]["id"]: f for F in (FO, FH) for f in ((F or {}).get("juegos") or {}).values()}
    ya = sorted({**{g["id"]: g for g in T if not g.get("sin_hora")}, **{i: f["g"] for i, f in fotos.items()}}.values(), key=ini)
    ya = [g for g in ya if ini(g) <= ahora]
    envivo = [g for g in ya if g["id"] not in RES and ini(g) > ahora - timedelta(hours=6 if vivo(g, EV) else 2.5)]     # sin marcador no se sabe cuándo acaba
    pronto = [g for g in G if not g.get("sin_hora") and ini(g) < ahora + timedelta(hours=3) and vivo(g, EV)]     # arrancan antes de la próxima corrida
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
    prox = [g for g in G if dia(g) <= man]
    D1, D2 = ([g for g in prox if dia(g) == d] for d in (hoy, man))
    b1 = por_liga(D1, LG, haz) if D1 else ""
    if fin:
        b1 += titulo("Terminados", fin) + por_liga(fin, LG, lambda g: tarjeta(g, LG, COL, EV, FI, estado="fin", res=RES[g["id"]]))
    b2 = por_liga(D2, LG, haz) if D2 else ""
    sem = [g for g in G if dia(g) > man and g["deporte"] in SEMANA and dia(g) <= (d0 + timedelta(days=7)).isoformat()]
    b3 = ""
    for k in SEMANA:
        for d in sorted({dia(g) for g in sem if g["deporte"] == k}):
            xs = [g for g in sem if g["deporte"] == k and dia(g) == d]
            b3 += f'<div class="so" data-l="{CL(k)}"><h2>{nom(d)}</h2>{"".join(haz(g) for g in xs)}</div>'
    nj, nv, n1, n2, n3 = cont([*prox, *fin, *sem]), cont(envivo), cont([*D1, *fin]), cont(D2), cont(sem)
    hy, ny = ayer(FO or {}, HI, PD, ay, LG, COL, FI)
    ks = sorted({*np, *nj, *ny, *nv}, key=lambda k: (orden(k), k))
    kf, cf = [*ks, *fams(ks)], lambda n: con_fam(n, ks)
    m1, m2, m3 = cf(n1), cf(n2), cf(n3)

    if not np:
        a.append('<p class="n" data-l="">Sin picks en TriunfoBet ahora.</p>')
    a += [f'<p class="n so" data-l="{CL(k)}">Sin picks de {escape(minus(k))} en TriunfoBet ahora.</p>' for k in kf if not cf(np).get(k)]
    t = terminados(PD, hoy, LG, FI)
    if din:
        a.append(titulo("Por el dinero", [g for g, _ in din]))
        for g, x in din:
            q = g["local"] if x["m"] == "tot" or x["lado"] == "l" else g["visita"]
            e, ab = ir(g["id"], FI, "dn", "#mer")
            a.append(f'<div data-l="{CL(g["deporte"])}">{ab}><p><small>{duelo(g)}</small><b>{escape(acorta(x["apuesta"], g))}</b><small>{cu(g)}</small></p>'
                     f'{logo((LG.get("equipos") or {}).get(q), "e", 96)}</{e}></div>')
    if t:
        cl = " ".join(sorted(set(re.findall(r'<div data-l="([a-z0-9]+)"', t))))
        a.append(f'<h2 data-l="{cl}">Terminados hoy</h2>{t}')
    otro = lambda n, d, t: f' <label for="d{d}">Ver {t} ({n})</label>' if n else ""
    b1 = b1 or f'<p class="n" data-l="">No quedan juegos hoy.{otro(len(D2), 2, "mañana")}</p>'
    b2 = b2 or f'<p class="n" data-l="">Todavía no hay cuotas para mañana.{otro(len(D1), 1, "hoy")}</p>'
    b1 += "".join(f'<p class="n so" data-l="{CL(k)}">No hay juegos de {escape(minus(k))} hoy.{otro(m2.get(k), 2, "mañana") or otro(m3.get(k), 3, "la semana")}</p>' for k in kf if not m1.get(k))
    b2 += "".join(f'<p class="n so" data-l="{CL(k)}">Todavía no hay cuotas de {escape(minus(k))} para mañana.{otro(m1.get(k), 1, "hoy") or otro(m3.get(k), 3, "la semana")}</p>' for k in kf if not m2.get(k))
    cs_ = " ".join(CL(k) for k in SEMANA if n3.get(k))
    s2 = (f'<div class="dt"><label for="d1">Hoy<small>{len(D1) or ""}</small></label><label for="d2">Mañana<small>{len(D2) or ""}</small></label>'
          + (f'<label for="d3" class="so" data-l="{cs_}">Semana</label>' if cs_ else "") + "</div>"
          + f'<div class="dc d1_">{chips(ks, n1, LG, set(nj), True)}{b1}</div><div class="dc d2_">{chips(ks, n2, LG, set(nj), True)}{b2}</div>'
          + (f'<div class="dc d3_">{chips(ks, n3, LG)}{b3}<p class="n" data-l="">Elige NFL o NCAAF para ver su semana.</p></div>' if cs_ else ""))
    if ny:
        hy += "".join(f'<p class="n so" data-l="{CL(k)}">No hay juegos guardados de {escape(minus(k))} de ayer.</p>' for k in kf if not cf(ny).get(k))

    # ---- En vivo: los que van y, escondidos, los que están por empezar; si no hay nada, los próximos
    faltan = {g["id"] for g in pronto}
    v = por_liga([*envivo, *pronto], LG, lambda g: viva(g, LG, COL, EV, FI, PD, g["id"] in faltan), False)
    px, vistos = "", set()
    for i, g in enumerate(g for g in G if not g.get("sin_hora")):
        if i < 3 or g["deporte"] not in vistos:
            px += (f'<p class="px{"" if i < 3 else " so"}" data-l="{CL(g["deporte"])}" data-t="{int(ini(g).timestamp())}"><span>{duelo(g)}</span>'
                   f'<small>{cu(g)}</small></p>')
        vistos.add(g["deporte"])
    s4 = (f'{chips(ks, nv, LG)}<div class="vm{" vx" if envivo else ""}"><p class="n">Nada en vivo ahora.{" Lo próximo:" if px else ""}</p>{px}</div>{v}'
          f'<div class="vf"><h2 class="vx">Recién terminados</h2></div><p class="n vh"></p>')

    # ---- la página
    est = []
    for k in kf:
        c = CL(k)
        s = f"#f-{c}:checked~main "
        est.append(f'{s}[for=f-{c}]{{border-color:#ff6b2c;background:#33251d}}{s}[for=f-{c}] svg.ic{{color:#ff6b2c}}{s}.ce[for=f-{c}]{{display:flex}}{s}[data-l]:not([data-l~={c}]){{display:none}}'
                   f'{s}.so[data-l~={c}]{{display:block}}{s}h3.so[data-l~={c}],{s}.px[data-l~={c}],{s}.v[data-l~={c}]{{display:flex}}{s}.{"gx" if k in FAMILIA else "gr"}[data-l~={c}]>.j{{display:block}}')
    for f, x in fams(ks).items():
        g_ = CL(f)
        # elegido el deporte (o una de sus ligas) quedan él y sus ligas; «Todos» devuelve los demás
        for c in map(CL, [f, *x]):
            s = f"#f-{c}:checked~main .fi "
            est.append(f"{s}label:not([for=f-todas]):not([for=f-{g_}]):not(.s-{g_}){{display:none}}{s}.s-{g_}:not(.ce),{s}[for=f-{g_}],{s}.s-{g_}[for=f-{c}]{{display:flex}}{s}[for=f-{g_}]{{border-color:#ff6b2c}}{s}[for=f-{g_}] svg{{color:#ff6b2c}}")
    est.append("#f-todas:checked~main [for=f-todas]{border-color:#ff6b2c;background:#33251d}")
    pest = 1 if np else 2
    h = [f'<!DOCTYPE html><html lang="es" data-g="{int(ahora.timestamp())}"><head>'
         '<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
         '<meta name="disabled-adaptations" content="watch"><meta name="robots" content="noindex"><meta name="theme-color" content="#000000"><title>Centro</title>'
         '<link rel="apple-touch-icon" href="../iconos/icono-180.png">', f"<style>{CSS}\n{''.join(est)}</style></head><body>{SIMB}{SIMB_DEP}",
         '<input class="i" type="radio" name="f" id="f-todas" autocomplete="off" checked>',
         *(f'<input class="i" type="radio" name="f" id="f-{CL(k)}" autocomplete="off">' for k in kf),
         "<main>"]
    h += [f'<input class="i" type="radio" name="p" id="p{i}" autocomplete="off"{" checked" if i == pest else ""}>' for i in (1, 4, 2, 3)]
    h += [f'<input class="i" type="radio" name="d" id="d{i}" autocomplete="off"{" checked" if i == (1 if D1 or not D2 else 2) else ""}>' for i in (1, 2, 3)[:3 if cs_ else 2]]
    h.append(f'<nav class="n4_"><label for="p1">Picks{" " + str(sum(np.values())) if np else ""}</label><label for="p4">En vivo<b class="vn"></b></label><label for="p2">Juegos</label><label for="p3">Ayer</label></nav>')
    h.append(f'<section class="s1">{chips(ks, np, LG, {g["deporte"] for g, _ in din})}{"".join(a)}</section><section class="s4">{s4}</section><section class="s2">{s2}</section>'
             f'<section class="s3">{chips(ks, ny, LG)}{hy}</section>')
    # cada cosa de una liga lleva también la marca de su deporte (menos los avisos de «no hay», que son de una sola)
    marca = {CL(k): CL(f) for f, x in fams(ks).items() for k in x}
    con = lambda m: m[0] if m[1] else f'data-l="{" ".join(dict.fromkeys([*m[2].split(), *(marca[c] for c in m[2].split() if c in marca)]))}"'  # noqa: E731
    return re.sub(r'(<p class="n so" |<div class="v so" )?data-l="([a-z0-9 ]+)"', con, "".join(h)) + f"<footer>Centro de Mando<small class=lc>{CASA} local</small><small>Actualizado {_h(ahora)}</small></footer></main><script>{JS}</script></body></html>\n"


def correr(ahora=None):
    import dias
    import reloj_juego as J
    import reloj_jugador as U
    ahora = ahora or datetime.now(timezone.utc)
    d0 = ahora.astimezone(CCS).date()
    ay, hoy, man, fin = (str(d0 + timedelta(days=n)) for n in (-1, 0, 1, 7))
    D = {n: leer(n) for n in dias.FUENTES}
    PD, LG, COL, HI, EN = (leer(n) for n in ("pick_dale", "logos", "colores", "analisis_historial", "espn_enlaces"))
    HI = con_finales(HI)
    J.TBJ = leer("tb_jugadores").get("juegos") or {}
    FO, FH, EV = leer("dias/" + ay), leer("dias/" + hoy), eventos(EN)
    H = {x["id"]: x for x in HI.get("juegos") or [] if x.get("res")}
    fs = []
    for g in D["juegos_analisis"].get("juegos") or []:
        if ini(g) > ahora and not g.get("en_juego") and (dia(g) <= man or g["deporte"] in SEMANA and dia(g) <= fin):
            fs.append(J.Ficha(dias.foto(g, D), PD, LG, COL, EV, D["dinero"], d0))
    con = {f["g"]["id"] for F in (FO, FH) for f in (F.get("juegos") or {}).values()}
    sin = [dias.foto(g, D) for g in D["juegos_analisis"].get("juegos") or [] if g["id"] not in con and not g.get("sin_hora") and ini(g) <= ahora]
    for f in [*(FO.get("juegos") or {}).values(), *(FH.get("juegos") or {}).values(), *sin]:
        if ini(f["g"]) <= ahora:
            r = H.get(f["g"]["id"]) or {}
            fs.append(J.Ficha(f, PD, LG, COL, EV, D["dinero"], d0, "vivo" if ini(f["g"]) > ahora - timedelta(hours=6) else "pasado", r.get("res"), bool(r.get("prorroga"))))
    try:
        import vivo_enlaces
        vivo_enlaces.escribir([*(D["juegos_analisis"].get("juegos") or []), *(f["g"] for f in [*(FO.get("juegos") or {}).values(), *(FH.get("juegos") or {}).values()])], EN, ahora)
    except Exception as e:   # sin marcador en vivo la página sigue igual
        print("marcador en vivo:", type(e).__name__, e)
    css = CSS + J.CSS + U.CSS
    V = J.version(css, js() + U.js())
    FI = J.escribir(fs, V, _h(ahora), int(ahora.timestamp()))
    for n, t in (("v.css", css), ("v.js", js() + "\n")):
        with open(os.path.join(RAIZ, "reloj", n), "w", encoding="utf-8") as f:
            f.write(t)
    U.escribir(V, SIMB)
    t = armar(PD, D["juegos_analisis"], D["dinero"], ahora, LG, COL, FO, HI, FH, EN, FI)
    for s in SALIDAS:
        os.makedirs(os.path.dirname(s), exist_ok=True)
        with open(s, "w", encoding="utf-8") as f:
            f.write(t)
    with open(os.path.join(RAIZ, "r", "v.txt"), "w", encoding="utf-8") as f:   # la hora de la última página: el reloj la pregunta para no quedarse con una copia
        f.write(str(int(ahora.timestamp())))
    print(f"reloj: {len(t.encode()) / 1024:.1f} KB")


if __name__ == "__main__":
    correr()
