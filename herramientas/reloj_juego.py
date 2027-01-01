"""La ficha de un juego para el Apple Watch (24-dic, Andrés: «ver más detalles, los % del motor, del mercado… casi lo mismo que la página»).

reloj/j/<juego>.html: una página corta por juego con las mismas pestañas de la página (Resumen, Puntos, Forma, Datos, Mercado y
Jugadores). Se arma desde la «foto» del juego (dias.py): la de ahora para los que faltan, la guardada para los que ya empezaron.
Las pestañas son solo estilos. Las llama reloj.py.
"""
import hashlib
import os
import re
import unicodedata
from datetime import datetime
from html import escape

import beisbol
import reloj as R
import reloj_jugador as U

TBJ = {}   # líneas por jugador de TriunfoBet (datos/tb_jugadores.json), las pone reloj.py

CARPETA = os.path.join(R.RAIZ, "reloj", "j")
FILA = {"Mercado (Pinnacle)": "Mercado", "Mercado (DraftKings)": "DraftKings", "Mercado (TriunfoBet)": "TriunfoBet", "Mercado (≈ por hándicap)": "Mercado (estimado)",
        "Motor 1 (ratings)": "Motor 1 · ratings", "Motor 2 (series)": "Motor 2 · series", "Motor (Poisson)": "Motor", "Motor NCAAB": "Motor", "Motor NHL": "Motor",
        "Motor NCAAF": "Motor", "Motor NBA": "Motor", **{f"Motor {d}": "Motor" for d in beisbol.DEPS}, "Elo de CFBD": "Elo CFBD"}
MK_TB = {"ml": "Ganador", "dnb": "Sin empate", "dc": "Doble oportunidad", "hcp": "Hándicap", "tot": "Total", "ambos": "Ambos marcan"}
OTROS = [("dc", "Doble oportunidad"), ("btts", "Ambos anotan"), ("corners", "Córners"), ("tarjetas", "Tarjetas"), ("tt", "Total por equipo"),
         ("h1tot", "Total 1.ª mitad"), ("h1hcp", "Hándicap 1.ª mitad"), ("p1tot", "Total 1.er periodo"), ("p1ml", "Ganador 1.er periodo")]
CORTO = {"pts": "Puntos", "reb": "Rebotes", "ast": "Asistencias", "tpm": "Triples", "pra": "P+R+A", "pass_yds": "Yardas pase", "pass_td": "TD pase",
         "rush_yds": "Yardas tierra", "rec_yds": "Yardas recep.", "rec": "Recepciones", "sog": "Tiros", "hpts": "Puntos", "sv": "Atajadas", "tiros": "Tiros",
         "arco": "Al arco", "faltas": "Faltas", "k_p": "Ponches", "hits": "Hits", "tb": "Bases", "hrr": "H+C+CI", "runs": "Anotadas", "rbi": "Impulsadas", "outs": "Outs"}
YA_ESTA = re.compile(r"^(Gana |Lo más probable es|Hándicap |Total |Mejor valor esperado|Apuesta con valor|Goles esperados|Marcador más probable|Baja importante)")
MENOS = re.compile(r"puntos en contra|permitid|pérdidas$|\(defensa\)|rival$|^faltas|^amarillas|^rojas|^ponches", re.I)
SIN_BARRA = re.compile(r"^juegos|^liga|portero|descanso", re.I)
NEUTRO = re.compile(r"^ritmo|más de|ambos anotan|total", re.I)
COPA = [("champions", "Champions"), ("europa league", "Europa L."), ("conference league", "Conference"), ("super", "Supercopa"), ("cup", "Copa"), ("copa", "Copa"),
        ("coppa", "Copa"), ("coupe", "Copa"), ("pokal", "Copa")]
KS_MIN, PM_MIN = 1000, 5000      # con menos dinero negociado su precio no dice mucho (igual que en la página)
esc = escape
pc = R._pc


def ficha(id_):
    """Nombre del archivo: «NBA|GSW|DEN|2026-12-25» → «nba-gsw-den-2026-12-25»."""
    t = unicodedata.normalize("NFD", id_).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def nf(x, d=1):
    return f"{x:.{d}f}".replace(".", ",")


def sg(x):
    """Con signo: −3, +6.5."""
    return ("+" if x > 0 else "−" if x < 0 else "") + f"{abs(x):g}"


def miles(n):
    return f"{nf(n / 1e6)} M" if n >= 1e6 else f"{round(n / 1e3)} mil" if n >= 1e4 else f"{nf(n / 1e3)} mil" if n >= 1e3 else str(round(n))


def sec(t, *xs, cls=""):
    c = "".join(x for x in xs if x)
    return f'<div class="b {cls}">{f"<h2>{t}</h2>" if t else ""}{c}</div>' if c else ""


def nota(t):
    return f'<p class="nt">{t}</p>' if t else ""


def pila(partes, cls="", minimo=.17):
    """Una barra partida: [(parte, color, texto)]."""
    return f'<div class="pi {cls}">' + "".join(f'<i style="width:{p * 100:.1f}%;background:{c}">{"" if p < minimo else t if p >= .3 else re.sub("^(sí|no) ", "", t)}</i>' for p, c, t in partes if p > 0) + "</div>"


def pct3(p):
    """[local, empate, visita] → barra; con dos lados, sin empate."""
    p = [p[0], 1 - p[0]] if len(p) == 1 else p
    cs = ("var(--l)", "#2b303a", "var(--v)") if len(p) == 3 else ("var(--l)", "var(--v)")
    return pila([(x, c, pc(x)) for x, c in zip(p, cs)], minimo=.17 if len(p) == 3 else .23)


def tabla(cab, filas, cls=""):
    """filas: listas de celdas ya en HTML; una celda puede ser (html, clase)."""
    c = lambda x, e, i: f'<{e}{" class=" + chr(34) + (("nu " if i else "") + (x[1] if isinstance(x, tuple) else "")).strip() + chr(34) if i or isinstance(x, tuple) else ""}>{x[0] if isinstance(x, tuple) else x}</{e}>'
    h = "<tr>" + "".join(c(x, "th", i) for i, x in enumerate(cab)) + "</tr>" if cab else ""
    return f'<table class="{cls}">{h}{"".join("<tr>" + "".join(c(x, "td", i) for i, x in enumerate(f)) + "</tr>" for f in filas)}</table>'


def num(v):
    m = re.search(r"-?\d+(\.\d+)?", str("" if v is None else v).replace(",", "."))
    return float(m[0]) if m else None


def pipas(t):
    return "".join(f'<i class="g{esc(c)}">{esc(c)}</i>' for c in str(t).split())


def cara(nom, a, b):
    """Cara a cara: el valor de cada equipo a su lado, el nombre arriba y dos barras que salen del medio."""
    if re.match("últimos", str(nom), re.I):
        return f'<div class="cc"><small>{esc(nom)}</small><p><span>{pipas(a)}</span><span>{pipas(b)}</span></p></div>'
    x, y = num(a), num(b)
    ok = x is not None and y is not None and x >= 0 and y >= 0 and not SIN_BARRA.search(nom)
    gana = "" if not ok or x == y or NEUTRO.search(nom) else "l" if (x > y) != bool(MENOS.search(nom)) else "v"
    s = lambda v: "—" if v is None else esc(str(v))
    bar = f'<div class="ba"><u><s style="width:{x / max(x, y) * 100:.0f}%"></s></u><u><s style="width:{y / max(x, y) * 100:.0f}%"></s></u></div>' if ok and max(x, y) > 0 else ""
    return f'<div class="cc en {gana and "w" + gana}"><small>{esc(nom)}</small><p><b>{s(a)}</b><b>{s(b)}</b></p>{bar}</div>'


def clarito(c):
    """Un azul marino casi no se ve en una barra sobre la tarjeta oscura: se aclara lo justo."""
    k = min(.3, max(0, .16 - R._lum(c)) * 3)
    return "#" + "".join(f"{round(x + (255 - x) * k):02x}" for x in R._rgb(c))


# ------------------------------------------------------------ la alineación en la cancha (26-dic), igual que en la página (app.js, filasAli)
SITIO = {"CF": (50, 11), "LF": (17, 24), "RF": (83, 24), "SS": (31, 42), "2B": (69, 42), "3B": (13, 61), "1B": (85, 61), "P": (50, 59), "C": (50, 84), "DH": (85, 88)}


def filas_ali(dep, x):
    """Las filas de un equipo desde su arco (o aro) hacia el centro, o None si se deja en lista (NFL: son 22 y no caben en el reloj)."""
    xs = x.get("c") or x.get("f") or []
    por = lambda *ks: [j for k in ks for j in xs if j[0] == k][:len(ks)]
    if dep == "Fútbol":
        F = any(j[0] == "F" for j in xs)
        def li(p):
            for i, q in ((0, r"(G|GK)$"), (1, r"(RB|LB|CD|CB|D|[LR]WB)"), (2, r"(DM|SW)"), (4, r"AM"), (3, r"(CM|LM|RM|M)")):
                if re.match(q, p):
                    return i
            return 4 if F and re.match(r"CF-[LR]$", p) else 5
        la = lambda p: -2 if re.match(r"(LB|LWB|LM|LF|LW)$", p) else 2 if re.match(r"(RB|RWB|RM|RF|RW)$", p) else -1 if p.endswith("-L") or p == "LCF" else 1 if p.endswith("-R") or p == "RCF" else 0
        fs = [sorted((j for j in xs if li(j[0]) == i), key=lambda j: la(j[0])) for i in range(6)]
        if len(xs) < 10:
            return None
        n = [int(c) for c in re.findall(r"\d", x.get("form") or "")]
        if len(xs) == 11 and sum(n) == 10:   # 29-dic: las filas son las de la formación
            o, ys = xs if x.get("ord") else [j for f in fs for j in f], []
            for k in [1] + n:
                ys, o = ys + [o[:k]], o[k:]
            if not x.get("ord"):   # sin el lugar exacto: por líneas y, dentro de cada una, por lado
                ys = [sorted(f, key=lambda j: la(j[0])) for f in ys]
            return ys
        return [f for f in fs if f]
    if dep == "NHL":
        return [f for f in (por("G"), por("LD", "RD"), por("LW", "C", "RW")) if f] if x.get("c") else None
    if dep in ("NBA", "NCAAB"):
        if len(xs) != 5:
            return None
        o = por("PF", "C", "SF", "SG", "PG")
        o = o if len(o) == 5 else sorted(xs, key=lambda j: "CFG".find(j[0][:1]))
        return [o[:2], o[2:4], o[4:]]
    if beisbol.es(dep) and x.get("c"):
        return [x["c"]]
    return None


PUESTO = {"NBA": {"PG": "Base", "SG": "Escolta", "SF": "Alero", "PF": "Ala-pívot", "C": "Pívot"},
          "NHL": {"G": "Portero", "LD": "Defensa", "RD": "Defensa", "LW": "Ala izquierda", "C": "Centro", "RW": "Ala derecha"},
          **dict.fromkeys(beisbol.DEPS, {"P": "Lanzador", "C": "Receptor", "1B": "Primera base", "2B": "Segunda base", "3B": "Tercera base", "SS": "Campocorto", "LF": "Jardín izquierdo",
                   "CF": "Jardín central", "RF": "Jardín derecho", "DH": "Designado"})}
PUESTO["NCAAB"] = PUESTO["NBA"]


def puesto(dep, p):
    if dep == "Fútbol":
        return next((n for q, n in ((r"(G|GK)$", "Portero"), (r"(RB|LB|CD|CB|D|SW|[LR]WB)(-|$)", "Defensa"), (r"(DM|AM|CM|LM|RM|M)(-|$)", "Medio"), (r"(F|ST|CF|LF|RF|LW|RW|LCF|RCF)(-|$)", "Delantero"))
                     if re.match(q, p)), "")
    return PUESTO.get(dep, {}).get(p, p)


def dorsal(j):
    return re.sub("[^0-9]", "", str(j[3])) if len(j) > 3 and j[3] else ""


def dibujo(dep, F, fondo=""):
    """La cancha solo con camisetas y números (27-dic, Andrés: «no se leen bien las alineaciones, se salen por un lado»): 11 nombres no caben en
    un reloj; van debajo, completos, en la lista."""
    def uno(j, pos=""):
        cam = "M9.8 1.2c.4 5.2-.9 8.7-3.6 10.8V27h19.6V12c-2.7-2.1-4-5.6-3.6-10.8h-3.3c-.5 3.7-5.3 3.7-5.8 0Z" if dep in ("NBA", "NCAAB") else "M11.4 1.8 4 4.9.9 12l5.5 2.7.9-1.7V27h17.4V13l.9 1.7L31.1 12 28 4.9l-7.4-3.1c-1.7 2.7-7.5 2.7-9.2 0Z"
        return f'<p{pos}><svg viewBox="0 0 32 28"><path d="{cam}"/><text x="16" y="20.8">{dorsal(j)}</text></svg></p>'
    if beisbol.es(dep):
        return ('<div class="cp be"><svg class="dm" viewBox="0 0 100 100" preserveAspectRatio="none"><path fill="#14492f" d="M50 92 2 42Q50-20 98 42Z"/><path fill="#5b3a22" d="M50 93 17 59Q50 16 83 59Z"/><path fill="#14492f" stroke="#ffffff70" stroke-width=".6" d="M50 87 28 64 50 41 72 64Z"/></svg>'
                + fondo + "".join(uno(j, f' style="left:{SITIO[j[0]][0]}%;top:{SITIO[j[0]][1]}%"') for f in F for j in f if j[0] in SITIO) + "</div>")
    return f'<div class="cp {"ba_" if dep in ("NBA", "NCAAB") else "ho" if dep == "NHL" else "fu"}">' + fondo + "".join(f'<div>{"".join(map(uno, f))}</div>' for f in F) + "</div>"


def lista(dep, xs, ir=lambda *a: ""):
    """Un jugador por renglón: número, nombre completo y debajo su puesto y su dato. Si el nombre es largo, baja de renglón: nada se corta.
    Al tocarlo se abre su ficha (reloj_jugador.py) si la fuente lo tiene identificado."""
    h = ""
    for j in xs:
        m, n = j[2] if len(j) > 2 else "", dorsal(j)
        m = "" if re.match(r"\d/\d", m or "") else m or ""
        d = [x for x in ("" if j[0] == "SUB" else puesto(dep, j[0]), j[4] if len(j) > 4 else "") if x]
        u = ir(j[1], j[0], n)
        h += (f'<{f'a href="{u}"' if u else "p"} class="ju">{f"<u>{n}</u>" if n else ""}<span>{esc(j[1])}<small>{esc(" · ".join(map(str, d)))}'
              f'{f"""{" · " if d else ""}<i{' class="dud"' if m == "duda" else ""}>{"en duda" if m == "duda" else esc(m)}</i>""" if m else ""}</small></span></{"a" if u else "p"}>')
    return h


class Ficha:
    def __init__(self, f, PD, LG, COL, EV, DIN, d0, estado="", res=None, prorroga=False):
        self.f, self.g, self.PD, self.LG, self.COL, self.EV, self.DIN = f, f["g"], PD, LG, COL, EV, DIN
        self.d0, self.estado, self.res, self.prorroga = d0, estado, res, prorroga
        g = self.g
        self.L, self.V = R.corto(g, "l"), R.corto(g, "v")
        a = R.tono(COL, g["local"])
        self.cl, self.cv = clarito(a), clarito(R.tono(COL, g["visita"], a))
        self.fut = g["deporte"] == "Fútbol"

    def ap(self, t):
        return esc(R.acorta(str(t), self.g))

    def eq(self, n):
        return self.L if n == self.g["local"] else self.V if n == self.g["visita"] else n

    def esc_(self, n, cls="me", px=48):
        return R.logo((self.LG.get("equipos") or {}).get(n), cls, px)

    def cab2(self):
        g = self.g
        ch = " ch" if max(map(len, (self.L + " " + self.V).split())) > 9 or len(self.L + self.V) > 20 else ""
        return f'<p class="c2{ch}"><span>{self.esc_(g["local"])}{esc(self.L)}</span><span>{esc(self.V)}{self.esc_(g["visita"])}</span></p>'

    # ------------------------------------------------------------ Resumen
    def picks(self, cayo=False):
        """Los picks de TriunfoBet de este juego: vivos o terminados (o, aparte, los que se cayeron)."""
        g, h = self.g, []
        xs = [x for x in (self.PD.get("hist") or {}).values() if x.get("juego") == g["id"] and x.get("cat") in R.CAT and x.get("tipo") != "jugador"]
        for x in xs if not cayo else ():
            if x.get("estado") in ("vivo", "jugado") and R.de_tb(x):
                r = {"GANADO": "ganado", "PERDIDO": "perdido", "PUSH": "nulo", "NULO": "nulo"}.get(x.get("resultado"), "")
                c = x["cuota"] if x.get("casa") == "TriunfoBet" else (x.get("en_tb") or x.get("tb") or {}).get("cuota") or x["cuota"]
                ev = x.get("ev") if x.get("casa") == "TriunfoBet" else (x.get("tb") or {}).get("ev")
                h.append(f'<div class="pk{" p" if r == "perdido" else " o" if x["cat"] == "oro" else ""}"><small>{R.CAT[x["cat"]]}{" · " + r if r else ""}</small><b>{self.ap(x["apuesta"])}<em>{R.am(c)}</em></b>'
                         + (f'<small>Prob. {pc(x["p"])}{" · valor " + R._ev(ev) if ev is not None and not r else ""}</small>' if x.get("p") is not None else "") + "</div>")
        caidos = sorted((x for x in xs if x.get("estado") == "retirado" and x.get("primero")), key=lambda x: str(x.get("retirado_t") or ""))
        for x in caidos[-2:] if cayo else ():
            t = str(x.get("retirado_t") or "")
            h.append(f'<div class="ca"><small>Se cayó el {R.CAT[x["cat"]]}{" · " + R._h(datetime.fromisoformat(t)) if t else ""}</small><b>{self.ap(x["apuesta"])} {R.am(x["primero"]["cuota"])}</b>'
                     + (f'<p>{self.ap(x["motivo"][:1].upper() + x["motivo"][1:])}.</p>' if x.get("motivo") else "") + "</div>")
        return "".join(h)

    def lo_que_dijo(self):
        """Ya terminó: qué se dio de lo que decía el Centro."""
        if not self.res:
            return ""
        h = ""
        for nom, ap, meta in R.lecturas(self.f):
            ok = R.se_dio(meta, self.res, self.prorroga)
            h += f'<p class="c {"si" if ok else "no" if ok is False else ""}"><span><small>{nom}</small>{esc(ap)}</span></p>'
        return sec("Lo que decía", h)

    def fichas(self):
        g, h = self.g, []
        fi = lambda v, t, c="": h.append(f'<p{c}><b>{v}</b><small>{t}</small></p>')
        if g.get("p_fav") is not None:
            fi(pc(g["p_fav"]), "Empate" if g["favorito"] == "Empate" else "Gana " + esc(self.eq(g["favorito"])))
        val = g.get("valor") or []
        for m in ("hcp", "tot"):
            xs = [] if g.get("tres") else [x for x in val if (x.get("meta") or {}).get("m") == m and x.get("p") is not None]
            if xs:
                x = max(xs, key=lambda x: x["p"])
                fi(pc(x["p"]), ("Cubre " if m == "hcp" else "") + self.ap(x["apuesta"]))
            elif m == "hcp" and (g.get("hcp") or {}).get("tramos"):
                T = g["hcp"]["tramos"]
                pl, pp = sum(t["p"] for t in T if t["c"] in ("l", "vc")), sum(t["p"] for t in T if t["c"] == "push")
                pv, ln = 1 - pl - pp, g["hcp"]["linea"]
                fi(pc(max(pl, pv)), f'Cubre {esc(self.L)} {sg(ln)} (motor)' if pl >= pv else f'Cubre {esc(self.V)} {sg(-ln)} (motor)')
            elif m == "tot" and (g.get("total") or {}).get("linea"):
                t = g["total"]
                o = t["over"] >= t["under"]
                fi(pc(t["over"] if o else t["under"]), f'{"Más" if o else "Menos"} de {t["linea"]} (motor)')
        x = g.get("extras") or {}
        if g.get("tres") and x.get("o25") is not None:
            o, a = x["o25"] >= .5, x["ambos"] >= .5
            fi(pc(x["o25"] if o else 1 - x["o25"]), f'{"Más" if o else "Menos"} de 2.5 goles')
            fi(pc(x["ambos"] if a else 1 - x["ambos"]), "Ambos anotan" if a else "No anotan ambos")
        m = g.get("mejor")
        if m and m.get("ev") is not None:
            fi(R._ev(m["ev"]), f'Mejor valor: {self.ap(m["apuesta"])} {R.am(m["cuota"])}, {esc(m["casa"])}', ' class="si"' if m["ev"] >= .03 else "")
        return f'<div class="fs">{"".join(h)}</div>' if h else ""

    def quien_gana(self):
        g = self.g
        filas, final = [], None
        for x in g.get("fuentes") or []:
            if x["n"] == "FINAL":
                final = x["p"]
            else:
                filas.append((FILA.get(x["n"], x["n"]), x["p"]))
        for k, n, mn in (("kalshi", "Kalshi", KS_MIN), ("poly", "Polymarket", PM_MIN)):
            x = g.get(k) or {}
            if x.get("p") and ((x.get("vol") or 0) >= mn or beisbol.es(g.get("deporte"))):
                filas.append((n, x["p"]))
        if (g.get("espn") or {}).get("p"):
            filas.append(("ESPN", g["espn"]["p"]))
        lad = "" if g.get("tres") else " lad"     # con empate la barra necesita todo el ancho
        h = "".join(f'<div class="fq{lad}"><small>{esc(n)}</small>{pct3(p)}</div>' for n, p in filas)
        if final:
            h += f'<div class="fq fi_{lad}"><small>FINAL</small>{pct3(final)}</div>'
        pr = self.f.get("pr") or {}
        ls = [x for x in pr.get("lados") or [] if x.get("mov") is not None]
        mv = ""
        if ls:
            t = max(ls, key=lambda x: x["mov"])
            mv = "Pinnacle casi no se ha movido." if t["mov"] < .015 else f'Pinnacle subió a {esc(self.eq(t["nombre"]))}: {pc(t["p_apertura"])} → {pc(t["p"])}.'
        return sec("¿Quién gana?", self.cab2(), h, nota(mv))

    def triunfobet(self):
        tb = self.g.get("tb") or {}
        filas, gr = [], None
        for o in tb.get("op") or []:
            if o["m"] != gr:
                gr = o["m"]
                filas.append([(MK_TB.get(gr, gr), "gr"), "", ""])
            sirve = not o.get("viejo") and o.get("ev") is not None and o["ev"] >= .03 and o.get("cmp") != "≤"
            v = "—" if o.get("ev") is None else "por conf." if o.get("viejo") else (o["cmp"] + " " if o.get("cmp") in ("≥", "≤", "≈") else "") + R._ev(o["ev"])
            t = re.sub(r" gana$| \(sin empate\)$", "", o["apuesta"]) if o["m"] in ("ml", "dnb") else o["apuesta"]
            filas.append([self.ap(t), f'<b>{R.am(o["cuota"])}</b>', (v, "si" if sirve else "te")])
        if not filas:
            return "" if self.estado else sec("En TriunfoBet", nota("No está en TriunfoBet."))
        act = str(tb.get("act") or "")
        return sec("En TriunfoBet", tabla(["", "Cuota", "Valor"], filas), nota("Cuotas de las " + R._h(datetime.fromisoformat(act))) if len(act) > 12 else "")

    def valor(self):
        g = self.g
        if g.get("sin_pinnacle") or not g.get("valor"):
            return ""
        filas = [[f'{self.ap(x["apuesta"])}<small>{esc(x["casa"])}</small>', f'<b>{R.am(x["cuota"])}</b>', (R._ev(x["ev"]), "si" if x["ev"] >= .03 else "te")] for x in g["valor"] if x.get("ev") is not None]
        return sec("Valor en todas las casas", tabla(["", "Cuota", "Valor"], filas))

    def alineacion(self):
        r = self.f.get("la")
        if not r or not (r.get("alineacion") or r.get("sp_local")):
            return ""
        h = nota(f'Abridores: {esc(str(r.get("sp_local")))} ({esc(self.L)}) y {esc(str(r.get("sp_visita")))} ({esc(self.V)}).') if r.get("sp_local") else ""
        for k, n in (("local", self.L), ("visita", self.V)):
            v = (r.get("alineacion") or {}).get(k)
            if v:
                poco = v.get("habituales") is not None and v["habituales"] <= 5
                h += f'<p class="{"mal" if poco else ""}">{esc(n)}: {str(v["habituales"]) + " de 9 titulares" if v.get("habituales") is not None else "alineación publicada"}</p>'
                if poco and v.get("faltan"):
                    h += nota("No juegan: " + esc(", ".join(v["faltan"])) + ".")
        return sec("Alineación oficial", h)

    def descanso(self):
        g, D = self.g, self.f.get("dsc") or {}
        if g["deporte"] not in ("NBA", "NHL", "NFL"):
            return ""
        h = ""
        for k, n in (("local", self.L), ("visita", self.V)):
            r = D.get(f'{g["deporte"]}|{g[k]}')
            if not r:
                continue
            d = r["dias"] - 1
            t = "segundo día seguido" if r.get("seguidos") else f'{d} día{"" if d == 1 else "s"} de descanso'
            h += (f'<div class="li">{self.esc_(g[k])}<p><b>{esc(n)}</b><span class="{"mal" if r.get("seguidos") else ""}">{t}</span>'
                  + (f'<span class="{"mal" if (r.get("en_4") or 0) >= 3 else ""}">{str(r["en_4"]) + " juegos en 4 noches" if (r.get("en_4") or 0) >= 3 else str(r["en_7"]) + " juegos en 7 días"}</span>' if r.get("en_7") is not None and g["deporte"] != "NFL" else "") + "</p></div>")
        return sec("Descanso", h)

    def arbitros(self):
        r = next(iter((self.f.get("arb") or {}).values()), None)
        if not r or not r.get("cuadrilla"):
            return ""
        d = lambda x: "—" if x is None else ("+" if x > 0 else "−" if x < 0 else "") + nf(abs(x))
        fila = lambda n, x: [esc(n), pc(x.get("over")), d(x.get("dif"))]
        filas = [fila(c["nombre"], c) for c in r["cuadrilla"]]
        if (r.get("juntos") or {}).get("n"):
            filas.append([("<b>Los tres juntos</b>", ""), pc(r["juntos"].get("over")), d(r["juntos"].get("dif"))])
        return sec("Árbitros", tabla(["", "Over", "vs línea"], filas))

    def prediccion(self):
        g = self.g
        k, p = g.get("kalshi") or {}, g.get("poly") or {}
        if not k.get("p") and not p.get("p"):
            return ""
        cols = [(n, x, u) for n, x, u in (("Kalshi", k, ""), ("Polym.", p, "$")) if x.get("p")]
        noms = [self.L, "Empate", self.V] if len(cols[0][1]["p"]) == 3 else [self.L, self.V]
        filas = [[esc(n), *(pc(x["p"][i]) if len(x["p"]) == len(noms) else "—" for _, x, _ in cols)] for i, n in enumerate(noms)]
        filas.append(["Negociado", *((u + miles(x.get("vol") or 0), "te") for _, x, u in cols)])
        filas.append(["Últimas 24 h", *((u + miles(x.get("vol24") or 0), "te") for _, x, u in cols)])
        return sec("Kalshi y Polymarket" if len(cols) == 2 else "Dinero en " + ("Kalshi" if k.get("p") else "Polymarket"), tabla(["", *(n for n, _, _ in cols)], filas))

    def novedades(self):
        h = "".join(f'<p class="nv"><small>{R._h(datetime.fromisoformat(c["t"]))} · {esc(self.eq(c["eq"]))}</small><b>{esc(c["nombre"])}</b><span>{esc(R.EST.get(c["de"], c["de"].lower()))} → {esc(R.EST.get(c["a"], c["a"].lower()))}</span></p>'
                    for c in self.g.get("novedades") or [])
        return sec("Novedades", h)

    def pocas(self):
        g = self.g
        bj = [(k, b) for k in ("l", "v") for b in (g.get("bajas_graves") or {}).get(k) or []]
        h = "".join(f'<li class="mal">Baja en {esc(self.L if k == "l" else self.V)}: {esc(b)}</li>' for k, b in bj)
        h += "".join(f"<li>{self.ap(t)}</li>" for t in g.get("pocas") or [] if not YA_ESTA.match(t))
        return f"<ul>{h}</ul>" if h else ""

    def resumen(self):
        din = ""
        for x in (self.f.get("din") or {}).get("si") or []:
            din += f'<div class="pk dd"><small>Por el dinero</small><b>{self.ap(x["apuesta"])}</b></div>'
        return "".join((self.picks(), din, self.lo_que_dijo(), self.fichas(), self.quien_gana(), self.novedades(), self.picks(True), self.pocas() and sec("Para tener en cuenta", self.pocas()), self.triunfobet(), self.valor(),
                        self.alineacion(), self.descanso(), self.arbitros(), self.prediccion()))

    # ------------------------------------------------------------ Puntos
    def histograma(self, hist, linea):
        paso = hist[1][0] - hist[0][0] if len(hist) > 1 else 1
        if paso == 1:
            hist = [[x - .5, p] for x, p in hist]
        a, b, mx = hist[0][0], hist[-1][0] + paso, max(p for _, p in hist)
        sx = lambda x: (x - a) / (b - a) * 160
        w = 160 / len(hist)
        r = "".join(f'<rect x="{sx(x) + .4:.1f}" y="{58 - p / mx * 56:.1f}" width="{max(.8, w - .8):.1f}" height="{p / mx * 56:.1f}" fill="{"#2f9e63" if linea is None or x + paso / 2 > linea else "#c2574b"}"/>' for x, p in hist)
        if linea is not None:
            r += f'<path d="M{sx(linea):.1f} 0V58" stroke="#fff" stroke-width="1.2" stroke-dasharray="3 2"/>'
        ms = [(a, "start"), ((a + b) / 2, "middle"), (b, "end")] if linea is None else [(a, "start"), (linea, "middle"), (b, "end")]
        r += "".join(f'<text x="{sx(x):.1f}" y="70" text-anchor="{an}">{x if x == linea else round(x):g}</text>' for x, an in ms if an != "middle" or 22 < sx(x) < 138)
        return f'<svg class="hi" viewBox="0 0 160 73" aria-hidden="true">{r}</svg>'

    def puntos(self):
        g, h = self.g, ""
        M = g.get("marcador")
        if M and not g.get("tres") and None not in M:
            h += sec("Marcador medio", f'<p class="mm"><span>{self.esc_(g["local"], "e", 72)}<b>{round(M[0])}</b></span><span><b>{round(M[1])}</b>{self.esc_(g["visita"], "e", 72)}</span></p>',
                     nota(f'Total esperado {nf(g["total_esp"])}') if g.get("total_esp") else "")
        x = g.get("extras") or {}
        if g.get("tres") and x.get("o25") is not None:
            sn = lambda n, p: f'<div class="fq"><small>{n}</small>{pila([(p, "#2f9e63", "sí " + pc(p)), (1 - p, "#c2574b", "no " + pc(1 - p))])}</div>'
            h += sec("Goles", f'<p class="mm ch"><span>{self.esc_(g["local"], "e", 72)}<b>{nf(x["xg"][0], 2)}</b></span><span><b>{nf(x["xg"][1], 2)}</b>{self.esc_(g["visita"], "e", 72)}</span></p>' + nota("Goles esperados") if x.get("xg") else "",
                     sn("Más de 1.5", x["o15"]), sn("Más de 2.5", x["o25"]), sn("Más de 3.5", x["o35"]), sn("Ambos anotan", x["ambos"]))
            h += sec("Marcadores más probables", '<div class="mc">' + "".join(f'<p><b>{esc(a.replace("-", " – "))}</b><small>{pc(p)}</small></p>' for a, p in x.get("marcadores") or []) + "</div>")
        if (g.get("hcp") or {}).get("tramos"):
            c = {"l": "var(--l)", "v": "var(--v)", "lc": "color-mix(in srgb,var(--l) 50%,#15171c)", "vc": "color-mix(in srgb,var(--v) 50%,#15171c)", "push": "#5b616c"}
            T = g["hcp"]["tramos"]
            cod = g.get("cod") or ["", ""]
            nom = lambda t: esc(re.sub(rf"^({re.escape(cod[0])}|{re.escape(cod[1])}) ", lambda m: (self.L if m[1] == cod[0] else self.V) + " ", t))
            h += sec(f'Hándicap {esc(self.L)} {sg(g["hcp"]["linea"])}', pila([(t["p"], c.get(t["c"], "#5b616c"), pc(t["p"])) for t in T], "al"),
                     '<ul class="ly">' + "".join(f'<li style="--c:{c.get(t["c"], "#5b616c")}">{nom(t["n"])}<b>{pc(t["p"])}</b></li>' for t in T) + "</ul>")
        t = g.get("total") or {}
        un = {"NHL": "goles", "Fútbol": "goles", **dict.fromkeys(beisbol.DEPS, "carreras")}.get(g["deporte"], "puntos")
        if t.get("hist"):
            h += sec(f'Total según el motor', self.histograma(t["hist"], t.get("linea")),
                     f'<p class="ou"><b>Menos {pc(t["under"])}</b><b>Más {pc(t["over"])}</b></p>' if t.get("linea") and t.get("over") is not None else "", nota(f'Línea {t["linea"]} {un}') if t.get("linea") else "")
        elif g.get("goles"):
            h += sec("Goles totales", self.histograma(g["goles"], 2.5), f'<p class="ou"><b>0 a 2: {pc(1 - x["o25"])}</b><b>3 o más: {pc(x["o25"])}</b></p>' if x.get("o25") is not None else "")
        c = next(iter((self.f.get("cl") or {}).values()), None)
        if c:
            h += sec("Clima", nota("Estadio techado, el clima no cuenta.") if c.get("techado") else
                     f'<div class="fs"><p><b>{round(c["temp"])} °C</b><small>{esc(c.get("cielo") or "temperatura")}</small></p><p><b>{c["lluvia_p"]} %</b><small>lluvia</small></p><p><b>{round(c["viento"])} km/h</b><small>viento</small></p></div>',
                     "" if c.get("techado") else "".join(nota(esc(n)) for n in c.get("notas") or []))
        return h

    # ------------------------------------------------------------ Forma
    def tab(self, k):
        T = self.f.get("tab") or {}
        i = ((T.get("juegos") or {}).get(self.g["id"]) or {}).get(k)
        return (T.get("equipos") or {}).get(i)

    def llegan(self):
        a, b = self.tab("l"), self.tab("v")
        if not a and not b:
            return ""
        fut, nhl = self.fut, self.g["deporte"] == "NHL"

        def parte(t):
            try:
                n = [int(x) for x in str(t or "").split("-")]
            except ValueError:
                return None
            if len(n) < 2 or not sum(n):
                return None
            e = n[1] if fut else n[2] if len(n) > 2 else 0
            return (n[0] + (e / 3 if fut else 0 if nhl else e / 2)) / sum(n)
        racha = lambda t: None if not t else {"G": 1, "P": -1}.get(t[0], 0) * int(t[1:] or 0)
        d1 = lambda x: None if x is None else ("+" if x > 0 else "−" if x < 0 else "") + nf(abs(x))
        frac = lambda x: None if not x or not x[1] else x[0] / x[1]
        F = [("Récord", lambda e, k: e.get("rec"), lambda e, k: parte(e.get("rec"))),
             ("Casa / Visita", lambda e, k: e.get("casa" if k == "l" else "fuera"), lambda e, k: parte(e.get("casa" if k == "l" else "fuera"))),
             ("Últimos 10", lambda e, k: e.get("u10"), lambda e, k: parte(e.get("u10"))),
             ("Racha", lambda e, k: e.get("racha"), lambda e, k: racha(e.get("racha")))]
        F += [("Goles por partido", lambda e, k: None if e.get("pf") is None else nf(e["pf"]), lambda e, k: e.get("pf")),
              ("Goles en contra", lambda e, k: None if e.get("pc") is None else nf(e["pc"]), lambda e, k: None if e.get("pc") is None else -e["pc"]),
              ("Más de 2.5", lambda e, k: e.get("m25") and pc(frac(e["m25"])), None), ("Ambos marcan", lambda e, k: e.get("ambos") and pc(frac(e["ambos"])), None),
              ("Arco en cero", lambda e, k: e.get("cero") and pc(frac(e["cero"])), lambda e, k: frac(e.get("cero")))] if fut else \
             [("Diferencia por juego", lambda e, k: d1(e.get("dif")), lambda e, k: e.get("dif")), ("Contra la línea", lambda e, k: e.get("linea"), lambda e, k: parte(e.get("linea"))),
              ("Altas y bajas", lambda e, k: e.get("altas"), None)]
        h = ""
        for n, ver, val in F:
            x, y = a and ver(a, "l"), b and ver(b, "v")
            if x is None and y is None:
                continue
            p, q = (a and val(a, "l"), b and val(b, "v")) if val else (None, None)
            g = "" if p is None or q is None or p == q else "l" if p > q else "v"
            h += f'<div class="cc en {g and "w" + g}"><small>{n}</small><p><b>{esc(str(x or "—"))}</b><b>{esc(str(y or "—"))}</b></p></div>'
        T = self.f["tab"]["tablas"]
        pos = lambda e: "" if not e else f'{e["pos"]}.º {esc(re.sub("^(Conferencia|División) ", "", (T.get(e["tabla"]) or {}).get("nombre") or ""))}'
        return sec("Cómo llegan", self.cab2(), f'<p class="c2 ps"><small>{pos(a)}</small><small>{pos(b)}</small></p>', h)

    def posiciones(self):
        fs = [(k, e) for k, e in (("l", self.tab("l")), ("v", self.tab("v"))) if e]
        h = ""
        for tk in dict.fromkeys(e["tabla"] for _, e in fs):
            T = self.f["tab"]["tablas"].get(tk)
            if not T:
                continue
            mios = {e["pos"] - 1: k for k, e in fs if e["tabla"] == tk}
            N, cab = len(T["filas"]), T["cab"]
            cs = [i for i, c in enumerate(cab) if c != "Racha"][:2] if not self.fut else [i for i, c in enumerate(cab) if c in ("PJ", "Pts", "PTS")][:2] or [0, len(cab) - 1]
            cerca = lambda i: N <= 8 or any(abs(m - i) <= 2 or (m < 2 and i < 5) or (m > N - 3 and i > N - 6) for m in mios)
            filas, salto = "", False
            for i, f in enumerate(T["filas"]):
                if not cerca(i):
                    if filas and not salto:
                        filas += '<tr class="sa"><td colspan="4">⋯</td></tr>'
                    salto = True
                    continue
                salto = False
                filas += (f'<tr{" class=yo style=--c:var(--" + mios[i] + ")" if i in mios else ""}><td class="z{esc(f[2] or "")}">{i + 1}</td><td>{esc(f[0])}</td>'
                          + "".join(f'<td class="nu">{esc(re.sub(r"^-(?=[0-9]+$)", "−", str(f[3 + c])))}</td>' for c in cs) + "</tr>")
            filas = re.sub(r'<tr class="sa">.{0,40}</tr>$', "", filas)
            h += (nota(esc(T.get("nombre") or "")) if T.get("nombre") else "") + f'<table class="po"><tr><th></th><th></th>{"".join(f"<th class=nu>{esc(cab[c])}</th>" for c in cs)}</tr>{filas}</table>'
        return sec("Posiciones", h)

    def ultimos(self):
        fo, h = self.g.get("forma") or {}, ""
        for k, n in (("l", self.g["local"]), ("v", self.g["visita"])):
            xs = fo.get(k) or []
            if not xs:
                continue
            r = [x["r"] for x in xs]
            res = f'{r.count("G")}G {str(r.count("E")) + "E " if "E" in r else ""}{r.count("P")}P'
            filas = "".join(f'<tr><td>{x["f"][8:10]}/{x["f"][5:7]}</td><td><small class="cf">{"casa" if x["casa"] else "fuera"}</small>{esc(R.corto({**self.g, "local": x["rival"], "cod": None}, "l"))}</td><td class="nu">{esc(x["m"])}</td><td><i class="g{x["r"]}">{x["r"]}</i></td></tr>' for x in xs)
            h += f'<p class="eq">{self.esc_(n)}<b>{esc(self.eq(n))}</b><small>{res}</small></p><table class="ul">{filas}</table>'
        return sec("Últimos 5", h)

    def directos(self):
        h2 = (self.g.get("forma") or {}).get("h2h") or []
        if not h2:
            return ""
        n = {k: sum(x["g"] == k for x in h2) for k in "abe"}
        filas = ""
        for x in h2:
            la = x["la"] if x.get("la") is not None else x["local"] == self.g["local"]
            m = x["m"].split("-")
            m = m if la else m[::-1]
            filas += f'<tr><td>{x["f"][8:10]}/{x["f"][5:7]}/{x["f"][2:4]}</td><td class="nu">{esc(" – ".join(m))}</td><td class="nu wr">{esc(self.L if x["g"] == "a" else self.V if x["g"] == "b" else "Empate")}</td></tr>'
        return sec("Entre ellos", self.cab2(), f'<p class="c2 gr_"><b>{n["a"]}</b>{"<small>E " + str(n["e"]) + "</small>" if n["e"] or self.g.get("tres") else ""}<b>{n["b"]}</b></p>', f'<table class="ul">{filas}</table>')

    def proximos(self):
        h, DS = "", ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
        for k, n in (("l", self.g["local"]), ("v", self.g["visita"])):
            px = (self.tab(k) or {}).get("prox") or []
            if not px:
                continue
            filas = ""
            for x in px:
                f = str(x["f"])
                co = next((c for r, c in COPA if r in str(x.get("liga") or "").lower()), None)
                rp = x.get("rpct")
                filas += (f'<tr><td>{DS[datetime.fromisoformat(f[:10]).weekday()]} {int(f[8:10])}</td><td><small class="cf">{"neutral" if x.get("neutral") else "casa" if x.get("casa") else "fuera"}</small>{esc(x["rival"])}</td>'
                          f'<td class="nu {"" if rp is None or co else "mal" if rp >= .6 else "si" if rp <= .4 else ""}">{esc(co or x.get("rec") or "—")}</td></tr>')
            h += f'<p class="eq">{self.esc_(n)}<b>{esc(self.eq(n))}</b></p><table class="ul">{filas}</table>'
        return sec("Próximos 5", h)

    def forma(self):
        ra = "".join(f'<li class="{"bien" if r["signo"] > 0 else "mal"}">{esc(self.eq(r["eq"]))}: {r["n"]} {esc(r["tipo"])}</li>' for r in self.g.get("rachas") or [])
        return "".join((self.llegan(), sec("Rachas", f"<ul>{ra}</ul>") if ra else "", self.ultimos(), self.directos(), self.posiciones(), self.proximos()))

    # ------------------------------------------------------------ Datos
    def estad(self):
        e = self.g.get("estad") or {}
        a, b = e.get("l") or {}, e.get("v") or {}
        if not a and not b:
            return ""
        n1 = lambda x: "—" if x is None else nf(x)
        par = lambda o, k, c: "—" if o.get(k) is None and o.get(c) is None else f"{n1(o.get(k))} / {n1(o.get(c))}"
        h = "" if e.get("misma_liga", True) else cara("Liga", a.get("liga") or "sin datos", b.get("liga") or "sin datos")
        h += "".join(cara(n, par(a, k, c), par(b, k, c)) for n, k, c in (("Goles", "gf", "gc"), ("Tiros al arco", "arco", "arco_c"), ("Tiros", "tiros", "tiros_c"), ("Córners", "corners", "corners_c"), ("Faltas", "faltas", "faltas_c"), ("Amarillas", "amarillas", "amarillas_c")))
        r = sec("Últimos 10 de liga", self.cab2(), nota("A favor / en contra, por partido"), h)
        ln = "".join(cara(n, pc(a.get(k)), pc(b.get(k))) for n, k in (("Más de 1.5 goles", "o15"), ("Más de 2.5 goles", "o25"), ("Más de 3.5 goles", "o35"), ("Ambos anotan", "ambos"), ("Más de 9.5 córners", "c95"), ("Más de 4.5 amarillas", "t45"))
                     if a.get(k) is not None or b.get(k) is not None)
        r += sec("Pasaron la línea", ln)
        py = e.get("proy") or {}
        r += sec("Proyección", "".join(f'<div class="cc en"><small>{n}: {nf(sum(py[k]))}</small><p><b>{nf(py[k][0])}</b><b>{nf(py[k][1])}</b></p></div>' for k, n in (("goles", "Goles"), ("arco", "Tiros al arco"), ("tiros", "Tiros"), ("corners", "Córners"), ("faltas", "Faltas"), ("amarillas", "Amarillas")) if py.get(k)))
        return r

    def datos(self):
        g, h = self.g, self.estad()
        cod = g.get("cod") or ["", ""]
        es = lambda t, i: t in (g["visita"] if i else g["local"], cod[i])
        for d in g.get("datos") or []:
            cab, F = d["cab"], d["filas"]
            if len(cab) == 3 and not cab[0] and es(cab[1], 0) and es(cab[2], 1):
                t = re.sub(r" en casa y .* fuera \(promedios por partido\)$", " en casa, rival fuera", d["t"])
                h += sec(self.ap(re.sub(r" \(temporada\)$", "", t)), self.cab2(), "".join(cara(*f[:3]) for f in F))
            elif len(cab) == 5 and cab[1].startswith("ataque ") and cab[3].startswith("defensa "):
                i = cod.index(cab[1][7:]) if cab[1][7:] in cod else 0
                n = [self.L, self.V]
                q = ""
                for nom, a, pa, b, pb in F:
                    x, y = num(pa), num(pb)
                    m = "" if x is None or y is None or x == y else "l" if x < y else "v"
                    bar = f'<div class="ba"><u><s style="width:{max(4, (33 - x) / 32 * 100):.0f}%"></s></u><u><s style="width:{max(4, (33 - y) / 32 * 100):.0f}%"></s></u></div>' if x is not None and y is not None else ""
                    pu = lambda z: f" <small>{z:.0f}.º</small>" if z is not None else ""
                    q += f'<div class="cc {m and "w" + m}"><small>{esc(nom)}</small><p><b>{esc(str(a))}{pu(x)}</b><b>{esc(str(b))}{pu(y)}</b></p>{bar}</div>'
                inv = f' style="--l:var(--{"vl"[i == 0]}0);--v:var(--{"lv"[i == 0]}0)"'
                h += f'<div class="b"{inv}><h2>Ataque {esc(n[i])}, defensa {esc(n[1 - i])}</h2>{q}</div>'
            else:
                k = next((i for i, c in enumerate(cod) if c and d["t"].startswith(f"Jugadores de {c}")), None)
                t = esc(n_) if (n_ := ["Jugadores de " + self.L, "Jugadores de " + self.V][k] if k is not None else re.sub(r" \(.*\)$", "", d["t"])) else ""
                corta = lambda v: re.sub(r"^(\S)\S* (.+)$", r"\1. \2", str(v)) if k is not None else self.ap(v)
                filas = [[esc(corta(f[0])) if k is not None else corta(f[0]), *("—" if v is None else esc(str(v)) for v in f[1:])] for f in F]
                if len(cab) > 3 or sum(map(len, cab[1:])) > 13:
                    h += sec(t, "".join(f'<div class="jr"><b>{f[0]}</b><p>{"".join(f"<span>{v} <small>{self.ap(n)}</small></span>" for v, n in zip(f[1:], cab[1:]))}</p></div>' for f in filas))
                else:
                    h += sec(t, tabla([self.ap(c) for c in cab], filas))
        return h

    # ------------------------------------------------------------ Mercado
    def lado_dk(self, d, s):
        t = re.sub(r"\s[+−-]?\d+(\.\d+)?$", "", str(s))
        ult = lambda x: re.sub(r"[^a-z0-9áéíóúñ ]", "", str(x or "").lower()).split()[-1:]
        return "l" if t == d.get("local") or ult(t) == ult(d.get("local")) else "v" if t == d.get("visita") or ult(t) == ult(d.get("visita")) else None

    def sel_dk(self, d, s):
        s = str(s)
        if re.match("Over |Under ", s):
            return esc(R._over(s))
        k = self.lado_dk(d, s)
        m = re.search(r"\s([+−-]?\d+(\.\d+)?)$", s)
        return esc((self.L if k == "l" else self.V) + (" " + m[1].replace("-", "−") if m else "")) if k else esc(s)

    def pares(self, k):
        """Los dos lados de un mercado: [(etiqueta, % dinero, % boletos)] con el local (o el Más) primero, o None."""
        d = self.f.get("dk") or {}
        F = [x for x in (d.get("mercados") or {}).get(k) or [] if len(x) > 3]
        lado = lambda x: ("l" if str(x[0]).startswith("Over") else "v") if k == "total" else self.lado_dk(d, x[0])
        if len(F) > 2 and any(abs(sum(x[i] for x in F) - 100) > 4 for i in (2, 3)):   # la NHL trae dos mercados de ganador: vale el primero
            F = F[:2] if abs(F[0][2] + F[1][2] - 100) <= 2 else []
        if len(F) == 2:
            F = F[::-1] if lado(F[0]) == "v" else F
            return [(self.sel_dk(d, x[0]), x[2], x[3]) for x in F]
        s = {q: [x for x in F if lado(x) == q] for q in "lv"}
        if not s["l"] or not s["v"]:
            return None
        nom = ("Más", "Menos") if k == "total" else (esc(self.L), esc(self.V))
        return [(n, sum(x[2] for x in s[q]), sum(x[3] for x in s[q])) for n, q in zip(nom, "lv")]

    def recomendado(self):
        r, d = self.f.get("din") or {}, self.f.get("dk")
        if not r and not d:
            return ""
        if r.get("si"):
            h = "".join(f'<div class="pk dd"><small>Por el dinero</small><b>{self.ap(x["apuesta"])}</b><p>{x["din"]} % del dinero con {x["bol"]} % de los boletos. La línea pasó de {esc(str(x["de"]))} a {esc(str(x["a"]))}.</p></div>' for x in r["si"])
            v = ((self.DIN.get("resumen") or {}).get("vivo") or {}).get("todo") or {}
            return h + nota("En prueba" + (f': {v["g"]}-{v["p"]} ({R._u(v["u"])} u) desde el 24‑dic' if v.get("g", 0) + v.get("p", 0) else ", se cuenta desde el 24‑dic") + ".")
        return ""

    def reparto(self):
        """(texto del público, ¿ya se puede leer?) con el mercado de ganador o, si aún está casi vacío, el de hándicap."""
        d = self.f.get("dk") or {}
        for k in ("ml", "spread"):
            F = self.pares(k)
            if not F or any(v >= 97 for x in F for v in x[1:]):
                continue
            x = max(F, key=lambda y: y[1])
            q, a, b = f"<b>{x[0]}</b>", x[1], x[2]
            if a < 55 and 45 <= b <= 55:
                return "Muy repartido entre los dos.", True
            if b >= 50:
                return f"La mayoría va con {q}: {a} % del dinero y {b} % de los boletos.", True
            return f"Hay más dinero con {q} ({a} %), pero solo {b} % de los boletos: ahí apuestan más fuerte.", True
        return ("Todavía hay muy pocas apuestas.", False) if d.get("mercados") else ("", False)

    def claro(self):
        """26-dic (Andrés: «no entiendo mucho»): lo que dice el mercado, en tres frases."""
        j, r, f = self.mk() or {}, self.f.get("din") or {}, []
        nom, P, P0 = {"l": self.L, "v": self.V, "e": "Empate"}, j.get("p") or {}, j.get("p0") or {}
        k = j.get("hacia")
        if k and (j.get("dp") or 0) >= .015 and P.get(k) is not None and P0.get(k) is not None:
            f.append(("Cuota", f"Se movió hacia <b>{esc(nom[k])}</b>: abrió en {pc(P0[k])} y {"cerró" if self.res or self.estado else "va"} en {pc(P[k])}."))
        elif P:
            f.append(("Cuota", "Casi no se ha movido desde que abrió." if P0 or j.get("apertura_propia") else "No hay apertura para comparar."))
        t, ya = self.reparto()
        if t:
            f.append(("Público", t))
            n = r.get("no")
            f.append(("Señal", f'Sí, hacia <b>{self.ap(r["si"][0]["apuesta"])}</b> (en prueba).' if r.get("si") else "Todavía no se puede leer." if not ya else
                      f'No. El dinero va con {self.ap(n["apuesta"])}, pero la línea no lo sigue.' if n else "Ninguna en este juego."))
        elif f and self.g.get("tres") and not re.search(r"· Premier League$|^(Champions|Europa) League$", self.g["liga"]):
            f.append(("Público", "DraftKings no publica el reparto de esta liga."))
        return sec("En pocas palabras", "".join(f'<p class="ep"><small>{a}</small>{b}</p>' for a, b in f))

    def mk(self):
        """El movimiento de DraftKings (ESPN); en fútbol, si esa liga no lo trae, el de Pinnacle. Igual en la página (mercadoPin)."""
        pr, g = self.f.get("pr") or {}, self.g
        if self.f.get("mk") or not g.get("tres") or not pr:
            return self.f.get("mk")
        q = {x.get("clave"): x for x in pr.get("lados") or []}
        X = {k: q.get(n) or {} for k, n in (("l", g["local"]), ("e", "Draw"), ("v", g["visita"]))}
        if any(x.get("p") is None for x in X.values()):
            return None
        p, p0 = {k: x["p"] for k, x in X.items()}, {k: x["p_apertura"] for k, x in X.items() if x.get("p_apertura") is not None}
        k = max(p, key=lambda y: p[y] - p0[y]) if len(p0) == 3 else None
        return {"p": p, "p0": p0 if k else None, "hacia": k, "dp": p[k] - p0[k] if k else 0, "casa": "Pinnacle", "tot": (pr.get("tot") or {}).get("linea")}

    def fuentes(self):
        """Fútbol: la probabilidad que da cada mercado. Igual en la página (fuentesMer)."""
        g, pr, F = self.g, self.f.get("pr") or {}, []
        if not g.get("tres"):
            return ""
        q, ks = {x.get("clave"): x for x in pr.get("lados") or []}, (g["local"], "Draw", g["visita"])
        def pon(n, xs):
            if len(xs) == 3 and None not in xs:
                F.append([n, *(pc(x) for x in xs)])
        pon("Pinnacle abrió", [(q.get(k) or {}).get("p_apertura") for k in ks])
        pon("<b>Pinnacle</b>", [(q.get(k) or {}).get("p") for k in ks])
        n = (q.get(g["local"]) or {}).get("casas")
        pon(f"{n} casas" if n else "Casas", [((pr.get("cons") or {}).get("ml") or {}).get(k) for k in ks])
        pon("Betfair", [(pr.get("bf") or {}).get(k) for k in ks])
        pon("Kalshi", (g.get("kalshi") or {}).get("p") or [])
        pon("Polymarket", (g.get("poly") or {}).get("p") or [])
        c = [next((o["cuota"] for o in (g.get("tb") or {}).get("op") or [] if o["m"] == "ml" and o["lado"] == k), None) for k in "lev"]
        if all(c):
            s = sum(1 / x for x in c)
            pon("TriunfoBet", [1 / x / s for x in c])
        return sec("Cada mercado", tabla(["", "Local", "Emp.", "Visita"], F, "fm")) if len(F) > 1 else ""

    def movimiento(self):
        j = self.mk()
        if not j:
            return ""
        nom = {"l": self.L, "v": self.V, "e": "Empate"}
        filas = []
        fl = lambda a, b: "→" if a is None or b is None else "↑" if b - a >= .015 else "↓" if b - a <= -.015 else "="
        P, P0 = j.get("p") or {}, j.get("p0") or {}
        for k in ("l", "e", "v"):
            if P.get(k) is not None:
                f = fl(P0.get(k), P[k])
                filas.append([esc(nom[k]), pc(P0[k]) if P0.get(k) is not None else "—", (f"<b>{pc(P[k])}</b> {f if f != '→' else ''}", "si" if f == "↑" else "mal" if f == "↓" else "")])
        if j.get("hcp") is not None:
            filas.append(["Hándicap", sg(j["hcp0"]) if j.get("hcp0") is not None else "—", f'<b>{sg(j["hcp"]) if j["hcp"] else "pick"}</b>'])
        if j.get("tot") is not None:
            filas.append(["Total", f'{j["tot0"]:g}' if j.get("tot0") is not None else "—", f'<b>{j["tot"]:g}</b> {"↑" if j.get("total") == "sube" else "↓" if j.get("total") == "baja" else "="}'])
        if j.get("ml"):
            for k, i in (("l", 0), ("v", 1)):
                filas.append([f"Cuota {esc(nom[k])}", R.am(j["ml0"][i]) if j.get("ml0") else "—", f'<b>{R.am(j["ml"][i])}</b>'])
        nt = nota("Cambió el favorito desde la apertura.") if j.get("volteo") else ""
        if j.get("reciente") and j.get("d3h"):
            nt += nota(f'En 3 horas se movió {round(abs(j["d3h"]) * 100)} pts hacia {esc(self.L if j["d3h"] > 0 else self.V)}.')
        return sec("Cuotas: antes y ahora", tabla(["", "Abrió", "Ahora"], filas), nt, nota("El % es la probabilidad de ganar que da la cuota. Líneas de " + esc(str(j.get("casa") or "DraftKings").replace("Draft Kings", "DraftKings"))))

    def dinero(self):
        d = self.f.get("dk") or {}
        h, pocas = "", []
        for k, n in (("ml", "Ganador"), ("spread", "Hándicap"), ("total", "Total")):
            F = self.pares(k)
            if not F:
                continue
            if any(v >= 97 for x in F for v in x[1:]):   # casi todo de un lado: aún no hay volumen, la barra confunde
                pocas.append(n.lower())
                continue
            c = ("#2f9e63", "#c2574b") if k == "total" else ("var(--l)", "var(--v)")
            a, b = F
            h += (f'<div class="dk"><h3>{n}</h3><p class="c2"><span>{a[0]}</span><span>{b[0]}</span></p>'
                  + "".join(f'<div class="fq lad"><small>{t}</small>{pila([(a[i] / 100, c[0], str(a[i]) + " %"), (b[i] / 100, c[1], str(b[i]) + " %")], minimo=.23)}</div>' for t, i in (("Dinero", 1), ("Boletos", 2))) + "</div>")
        if pocas and h:
            h += nota(f"Pocas apuestas todavía en {' y '.join(pocas)}.")
        return sec("Qué apuesta la gente", h, nota("Boletos: cuántas apuestas. Dinero: cuánta plata. En DraftKings.") if h else "")

    def otros(self):
        m, h = self.g.get("mk_extra") or {}, ""
        for k, n in OTROS:
            if not m.get(k):
                continue
            filas = []
            for x in m[k]:
                s = re.sub(r" \((1\.er periodo|1\.ª mitad)\)$", "", str(x["sel"]))
                filas.append([f'{self.ap(s)}<small>{esc(re.sub(r"[.]ag$", "", str(x.get("casa") or "")))}</small>', pc(x.get("p")), f'<b>{R.am(x["mejor"]) if x.get("mejor") else "—"}</b>', ("—" if x.get("ev") is None else R._ev(x["ev"]), "si" if (x.get("ev") or 0) >= .03 else "te")])
            h += f'<details class="pl"><summary>{n}</summary>{tabla(["", "Prob.", "Cuota", "Valor"], filas, "ot")}</details>'
        return sec("Otros mercados", h)

    def mercado(self):
        return "".join((self.recomendado(), self.claro(), self.movimiento(), self.fuentes(), self.dinero(), self.otros()))

    # ------------------------------------------------------------ Jugadores
    def ir_a(self, k):
        """nombre → dirección de su ficha: el número viene en la alineación o en sus líneas."""
        jg, x = self.f.get("jg") or {}, (self.f.get("ali") or {}).get(k) or {}
        dep = self.g["deporte"]
        ruta = dep.lower() if beisbol.es(dep) else jg.get("ruta") or "/".join((re.search(r'data-e="([^"]+)/scoreboard/', R.vivo(self.g, self.EV) or "") or ["", ""])[1].split("/"))
        ids = {U.nn(p["jugador"]): p["pid"] for p in (jg.get(k) or {}).get("props") or [] if p.get("pid")}
        ids.update({U.nn(j[1]): j[6] for q in ("f", "c", "c2") for j in x.get(q) or [] if len(j) > 6 and j[6]})
        tb = {U.nn(n): v for n, v in (TBJ.get(self.g["id"]) or {}).get(k) or []}
        eq, col = (self.L, self.cl) if k == "l" else (self.V, self.cv)

        def ir(n, pos="", num=""):
            i = ids.get(U.nn(n))
            p = "" if re.match(r"\d|SUB$|Abridor$", pos or "") else puesto(dep, pos)
            return U.enlace(ruta=ruta, id=i, nombre=n, equipo=eq, puesto=p, dorsal=num, color=col, lineas=",".join(f"{q}:{v[0]}" for q, v in (tb.get(U.nn(n)) or {}).items())) if i else ""
        return ir

    def alineacion_de(self, k):
        x, dep = (self.f.get("ali") or {}).get(k), self.g["deporte"]
        if not x:
            return ""
        est = {"oficial": "Oficial", "esperada": "Esperada"}.get(x["est"], "Probable" + ("" if x.get("ult") else f', últimos {x.get("n", 5)}'))
        if x["est"] == "oficial" and x.get("t"):
            est += " a las " + R._h(datetime.fromisoformat(x["t"]))
        F, xs = filas_ali(dep, x), x["f"]
        form = x.get("form") or ("-".join(str(len(q)) for q in F[1:]) if dep == "Fútbol" and len(F or ()) > 2 else "")
        h = f'<p class="es{" si" if x["est"] == "oficial" else ""}">{est}{" · " + esc(form) if form else ""}</p>'
        if F:
            h += dibujo(dep, F, self.esc_(self.g["local"], "lf", 160))
            xs = (x["f"] if dep in ("NBA", "NCAAB") else [q for f in F for q in f]) + ([y for y in x["f"] if not re.match(r"(Portero|1\.ª línea|1\.er par)$", y[0])] if dep == "NHL" else [])
        ir = self.ir_a(k)
        h += lista(dep, xs, ir)
        if x.get("f2"):
            h += f'<details class="pl"><summary>{esc(x["f2"][0])}</summary>{lista(dep, x["f2"][1], ir)}</details>'
        if x.get("falta"):
            h += f'<p class="nt">No salen: {esc(", ".join(x["falta"]))}</p>'
        return sec("Alineación", h)

    def bajas_de(self, k):
        j = (self.f.get("jg") or {}).get(k) or {}
        bs = j.get("bajas") or []
        if not bs and not j.get("partidos"):
            return ""
        fu, me = [b for b in bs if b["sev"] != "baja"], [b for b in bs if b["sev"] == "baja"]
        ir = self.ir_a(k)
        nom = lambda b: f'<a class="bjn" href="{u}">{esc(b["nombre"])}</a>' if (u := ir(b["nombre"], b["pos"])) else esc(b["nombre"])  # noqa: E731
        fila = lambda b: f'<p class="bj {b["sev"]}"><b>{nom(b)}</b><small>{esc(b["pos"] or "")}</small><span>{esc(b["estado"])}</span>{"<small>" + esc(b["impacto"]) + "</small>" if b.get("impacto") else ""}</p>'
        h = "".join(map(fila, fu[:6])) or nota("Sin bajas importantes.")
        resto = fu[6:] + me
        if resto:
            h += f'<details class="pl"><summary>{len(resto)} menor{"" if len(resto) == 1 else "es"}</summary>{"".join(map(fila, resto[:8]))}</details>'
        return sec("Bajas", h)

    def lineas_de(self, k):
        j, h, ir = self.f.get("jg") or {}, "", self.ir_a(k)
        for p in (j.get(k) or {}).get("props") or []:
            filas = []
            for s in p["stats"]:
                if not s.get("lineas"):
                    continue
                c = min(s["lineas"], key=lambda x: abs(x["p_mas"] - .5))
                mas = c["p_mas"] >= .5
                pr = nf(s["media"], 0) if "yds" in s["k"] else nf(s["media"])
                filas.append([f'{esc(CORTO.get(s["k"], s.get("nombre") or s["k"]))}<small>{" · ".join("—" if v is None else f"{v:g}" for v in s.get("ult5") or [])}</small>', pr,
                              f'<b>{"Más" if mas else "Menos"} {nf(c["linea"])}</b><small>{pc(c["p_mas"] if mas else 1 - c["p_mas"])}, justa {R.am(c["justa_mas"] if mas else c["justa_menos"])}</small>'])
            if filas:
                h += f'<details class="pl"><summary>{esc(p["jugador"])}</summary>{tabla(["Últimos 5", "Proy.", "Línea"], filas, "pj")}{f'<a class="bjn" href="{u}">Temporada y últimos juegos</a>' if (u := ir(p["jugador"], p["pos"])) else ""}</details>'
        return sec("Líneas", h)

    def jugadores(self):
        """Un equipo a la vez (27-dic): arriba se elige y debajo van su alineación, sus bajas y sus líneas."""
        r = "".join(f'<div class="b"><p class="ti dud">{esc(t)}</p></div>' for t in (self.f.get("ali") or {}).get("ojo") or [])
        c = {k: self.alineacion_de(k) + self.bajas_de(k) + self.lineas_de(k) for k in "lv"}
        if not (c["l"] or c["v"]):
            return r
        n = {"l": (self.g["local"], self.L), "v": (self.g["visita"], self.V)}
        u = "l" if c["l"] else "v"
        r += "".join(f'<input class="i" type="radio" name="q" id="q-{k}" autocomplete="off"{" checked" if k == u else ""}>' for k in "lv")
        r += '<div class="eqs">' + "".join(f'<label for="q-{k}">{self.esc_(n[k][0])}<b>{esc(n[k][1])}</b></label>' for k in "lv") + "</div>"
        return r + "".join(f'<div class="q_{k}" style="--c:var(--{k}0)">{c[k] or sec("", nota("Todavía no hay alineación."))}</div>' for k in "lv")

    # ------------------------------------------------------------ la página
    def html(self, V, hora, hecha=0):
        g = self.g
        un = {"NHL": "Goles", "Fútbol": "Goles", **dict.fromkeys(beisbol.DEPS, "Carreras")}.get(g["deporte"], "Puntos")
        ps = [(k, n, c) for k, n, c in (("res", "Resumen", self.resumen()), ("mer", "Mercado", self.mercado()), ("gol", un, self.puntos()), ("for", "Forma", self.forma()),
                                       ("est", "Datos", self.datos()), ("jug", "Jugadores", self.jugadores())) if c]
        nav = f'<nav class="tb{" n4" if len(ps) in (2, 4) else ""}">' + "".join(f'<label for="t-{k}">{n}</label>' for k, n, _ in ps) + "</nav>"
        P = R.probs(g)
        if self.res:
            a, b = self.res
            c = R.cartel(g, self.LG, self.COL, "Final", self.res, "" if a == b else "gl" if a > b else "gv")
        elif self.estado:
            c = R.cartel(g, self.LG, self.COL, "En juego" if self.estado == "vivo" else R.hora(g), ("–", "–"))
        else:
            c = R.cartel(g, self.LG, self.COL, R.hora(g), (pc(P["l"]), pc(P["v"])))
        d = R.vivo(g, self.EV) if not self.res else ""
        ev = f'<div class="ve{"" if self.estado == "vivo" else " vx"}">{R.en_curso(g, self.PD, True)}</div>' if d else ""
        h = (f'<!DOCTYPE html><html lang="es"{"" if self.res else f' data-g="{hecha}"'}><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="disabled-adaptations" content="watch">'
             f'<meta name="robots" content="noindex"><meta name="theme-color" content="#000000"><title>{esc(self.L)} – {esc(self.V)}</title><link rel="stylesheet" href="../v.css?v={V}"></head>'
             f'<body class="f_" style="--l:{self.cl};--v:{self.cv};--l0:{self.cl};--v0:{self.cv}">{R.SIMB}')
        h += "".join(f'<input class="i" type="radio" name="t" id="t-{k}" autocomplete="off"{" checked" if i == 0 else ""}>' for i, (k, _, _) in enumerate(ps))
        h += (f'<main><p class="ar"><a class="vo" href="../">‹ Volver</a><small>{R.nom_dia(R.dia(g), self.d0)}</small></p><div class="j{" vv" if self.estado == "vivo" and not self.res else ""}"{d}>{c}<div class="w"><p>{R.nombre(g, "l")}<small>Local</small></p><p>{R.nombre(g, "v")}<small>Visitante</small></p></div>{ev}</div>{nav}')
        # quién anotó, tarjetas y estadísticas: lo trae v.js de datos/detalle cuando el juego ya empezó (26-dic)
        ev_ = re.search(r'data-e="([^"]+)"', R.vivo(g, self.EV))
        ev_ = ev_.group(1).replace("/scoreboard/", "/") if ev_ else ""
        dt = f'<div id="dt" data-d="{esc(ev_.replace("/", "-"))}" data-i="{int(datetime.fromisoformat(g["inicio"]).timestamp())}"></div>' if ev_ and not g.get("sin_hora") else ""
        h += "".join(f'<section class="t-{k}">{dt if i == 0 else ""}{c}</section>' for i, (k, _, c) in enumerate(ps))
        t = str(self.f.get("t") or "")
        cu = ("Como estaba a las " + R._h(datetime.fromisoformat(t))) if self.estado and t else "Actualizado " + hora
        return h + f'{nav}<footer><a class="vo" href="../">‹ Volver</a><small>{cu}</small></footer></main><script src="../v.js?v={V}"></script></body></html>\n'


CSS = """
.f_ main{padding:0 5px}.f_ section{padding:0}.f_ .j{margin-top:0}
.ar{display:flex;justify-content:space-between;align-items:center;padding-right:6px}.ar small{font-size:12px;font-weight:700;color:#d5d9e0}
.vo{display:inline-block;color:#ff6b2c;font-weight:700;font-size:13px;text-decoration:none;padding:7px 14px 7px 5px}.f_ .ar:has(+.vv) .vo{padding:4px 14px 4px 5px}
.tb{position:static;display:flex;flex-wrap:wrap;gap:5px;margin:7px 0 0;border:0}
.f_ .tb label{padding:9px 0;letter-spacing:-.1px;flex:1 1 calc(33.33% - 4px);border:2px solid transparent;border-radius:11px;background:#1b1f27;color:#c9ced7;font-size:11.5px;font-weight:700;line-height:1.1;text-align:center}
.f_ .tb.n4 label{flex-basis:calc(50% - 3px)}.f_ .w p{display:block;line-height:1.15}.f_ .w small{display:block}
.cp{border-radius:10px;margin:2px 0 4px;padding:8px 3px;display:grid;grid-template-columns:minmax(0,1fr);gap:7px;overflow:hidden;background:repeating-linear-gradient(180deg,#11402a 0 37px,#0e3824 37px 74px)}.cp.ba_{background:#46301e}.cp.ho{background:#17354a}.cp>div{display:flex;justify-content:space-evenly;position:relative}.cp{position:relative}.lf{position:absolute;left:50%;top:50%;width:62%;height:78%;object-fit:contain;transform:translate(-50%,-50%);opacity:.2}
.cp p{flex:0 1 36px;min-width:0}.cp p svg{display:block;width:100%;height:auto}.cp path{fill:var(--c);stroke:#ffffffcc;stroke-width:1.4}.cp text{font-weight:800;font-size:14.5px;fill:#fff;text-anchor:middle;paint-order:stroke;stroke:rgba(0,0,0,.6);stroke-width:2.6px}
.be{position:relative;height:168px;padding:0;background:#0c2b1c}.be .dm{position:absolute;inset:0;width:100%;height:100%}.be .dm path{stroke-width:.6}.be .dm path:first-child{fill:#14492f;stroke:none}.be .dm path:nth-child(2){fill:#5b3a22;stroke:none}.be .dm path:nth-child(3){fill:#14492f;stroke:#ffffff70}.be p{position:absolute;width:34px;transform:translate(-50%,-50%)}
.ju{display:flex;align-items:center;gap:8px;padding:5px 0;border-top:1px solid #262b34;font-size:14.5px;font-weight:700;line-height:1.12}.es+.ju,.cp+.ju,summary+.ju{border:0}.ju u{flex:none;width:28px;padding:4px 0;border-radius:7px;background:var(--c);text-align:center;text-decoration:none;font-size:14.5px;font-weight:800;text-shadow:0 0 2px #000,0 1px 2px rgba(0,0,0,.8);box-shadow:inset 0 0 0 1px #ffffff40}.ju span{flex:1;min-width:0;overflow-wrap:anywhere}.ju small{display:block;padding-top:1px;font-size:12px;font-weight:500;color:#b3b9c4}.ju i{font-style:normal}
.eqs{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:5px;margin-top:7px}.eqs label{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:3px;min-height:52px;padding:5px 3px;border:2px solid transparent;border-radius:12px;background:#1b1f27;color:#c9ced7;font-size:12px;line-height:1.05;text-align:center}.eqs b{max-width:100%;overflow-wrap:anywhere}.eqs .me{width:24px;height:24px}
#q-l:checked~.eqs [for=q-l],#q-v:checked~.eqs [for=q-v]{border-color:#ff6b2c;background:#33251d;color:#fff}#q-l:checked~.q_v,#q-v:checked~.q_l{display:none}
.cf{display:inline!important;margin-right:4px}
#dt .g1{display:flex;align-items:center;gap:6px;padding:5px 0;border-top:1px solid #262b34;font-size:12.5px;line-height:1.15}#dt h2+.g1{border:0;padding-top:0}#dt .g1 small{flex:none;color:#a3a9b4;font-size:11px;min-width:24px}#dt .g1 span{flex:1;min-width:0;font-weight:700}#dt .g1 em{display:block;font-style:normal;font-weight:400;font-size:11px;color:#a3a9b4}#dt .g1 b{flex:none}
#dt .g1.v{flex-direction:row-reverse;text-align:right}#dt i{flex:none;width:8px;height:12px;border-radius:1.5px;background:#f5c518}#dt i.r{background:#e5383b}#dt i.l{background:var(--l)}#dt i.v{background:var(--v)}
#dt .e1{padding:5px 0 4px;font-size:12.5px;line-height:1.1}#dt .e1 p{display:flex;justify-content:space-between;gap:6px}#dt .e1 span{color:#c9ced7;font-size:11.5px}#dt .e1 div{display:flex;gap:2px;margin-top:3px;height:4px}#dt .e1 u{display:block;border-radius:2px;background:var(--l);min-width:2px}#dt .e1 u+u{background:var(--v)}
#t-res:checked~main [for=t-res],#t-mer:checked~main [for=t-mer],#t-gol:checked~main [for=t-gol],#t-for:checked~main [for=t-for],#t-est:checked~main [for=t-est],#t-jug:checked~main [for=t-jug]{border-color:#ff6b2c;background:#33251d;color:#fff}
#t-res:checked~main .t-res,#t-mer:checked~main .t-mer,#t-gol:checked~main .t-gol,#t-for:checked~main .t-for,#t-est:checked~main .t-est,#t-jug:checked~main .t-jug{display:block}
.b{background:#15181e;border-radius:14px;padding:8px 9px 9px;margin-top:6px}.b h2{font-size:15px;line-height:1.1;margin:0 0 6px}.b h3{margin:8px 0 0;font-size:12px}
.nt{color:#a3a9b4;font-size:11.5px;padding-top:6px}.ep{font-size:13px;line-height:1.28;padding:6px 0;border-top:1px solid #262b34}.b h2+.ep{border:0;padding-top:0}.ep small{display:block;color:#ff9a66;font-weight:700;font-size:11.5px;margin-bottom:1px}.ti{font-weight:700;font-size:14px;line-height:1.15}.mal{color:#ff9a8f!important}.si,.bien{color:#4ade80!important}.te{color:#b3b9c4}
.f_ ul{list-style:none;font-size:12px}.f_ li{padding:4px 0;border-top:1px solid #262b34}.f_ li:first-child{border:0;padding-top:0}
.me{width:18px;height:18px;flex:none}.c2{display:flex;justify-content:space-between;gap:8px;font-weight:700;font-size:12px;line-height:1.15}.c2 span{display:flex;align-items:center;gap:5px;min-width:0}.c2.ch{font-size:11px}.c2.ch .me{width:17px;height:17px}.c2 span+span{text-align:right}.ps{padding-top:2px}
.fs{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:5px;margin-top:7px}.fs p{background:#15181e;border-radius:12px;padding:5px 8px 6px}.b .fs p{background:#0d0f13}.fs b{display:block;font-size:17.5px;line-height:1.1}.fs small{display:block;line-height:1.15;overflow-wrap:anywhere}.fs .si{background:#103a22}.fs .si small{color:#c9efd6!important}.fs p:last-child:nth-child(odd){grid-column:1/3}
.fq{padding-top:6px}.fq small{display:block;padding-bottom:2px}.pi{display:flex;height:19px;border-radius:6px;overflow:hidden;background:#2c3039}.pi i{display:flex;align-items:center;justify-content:center;font-size:11.5px;font-weight:700;white-space:nowrap;text-shadow:0 0 3px rgba(0,0,0,.85),0 1px 1px rgba(0,0,0,.7);border-left:1px solid #15181e}.pi i:first-child{border:0}.pi.al{height:25px}
.fi_{border-top:1px solid #2c3039;margin-top:8px}.fi_ small{color:#ff6b2c;font-weight:800}.fi_ .pi{height:25px}.fi_ .pi i{font-size:14px}
table{width:100%;border-collapse:collapse;font-size:12px}td.nu{font-size:11.5px}th{color:#a3a9b4;font-size:10.5px;font-weight:500;text-align:left;padding:0 0 3px}td{border-top:1px solid #262b34;padding:4px 0;line-height:1.15;vertical-align:top}td:first-child,.ul td:nth-child(2),.po td:nth-child(2){overflow-wrap:anywhere}td small{display:block}th.nu,td.nu{text-align:right;padding-left:6px;white-space:nowrap}td.gr{color:#ff6b2c;font-weight:700;font-size:10.5px;border-top-color:#3a404c;padding-bottom:1px}td.gr~td{border-top-color:#3a404c}
.pk{border-radius:14px;background:linear-gradient(120deg,#12803a,#0a3a1c);padding:8px 10px;margin-top:7px}.pk b{display:flex;justify-content:space-between;gap:6px;font-size:15.5px;line-height:1.12}.pk small{color:#e6eae7;display:block}.pk.o{background:linear-gradient(120deg,#b07a10,#3a2804)}.pk.p{background:linear-gradient(120deg,#8f1d1d,#3a0d0d)}.pk.dd{background:#15181e;border:1px solid rgba(245,185,66,.55)}.pk.dd small{color:#f5b942}.pk p,.ca p{font-size:11.5px;line-height:1.2;color:#cdd2da;padding-top:3px}
.ca{border-radius:14px;background:#15181e;border-left:3px solid #7b828e;padding:7px 10px;margin-top:7px}.ca small{display:block}
.c{display:flex;gap:8px;padding-top:6px;font-weight:700}.c small{display:block}.c:before{content:"·";width:14px;font-weight:800}.c.si,.c.no{color:#fff!important}.c.si:before{content:"✓";color:#4ade80}.c.no:before{content:"✗";color:#f87171}
.nv{padding:4px 0}.nv small,.nv b,.nv span{display:block}.nv span{font-size:12px;color:#cdd2da}
.li{display:flex;gap:8px;padding:4px 0}.li p{flex:1}.li b,.li span{display:block}.li span{font-size:12px;color:#cdd2da}
.mm{display:flex;justify-content:space-between;gap:10px}.mm.ch b{font-size:16.5px}.mm.ch img{width:28px;height:28px}.mm span{display:flex;align-items:center;gap:8px}.mm span{gap:6px}.mm b{font-size:19px}.mm img{width:32px;height:32px}
.mc{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:5px}.mc p{background:#0d0f13;border-radius:10px;text-align:center;padding:5px 0}.mc b,.mc small{display:block}
.ly{padding-top:6px}.f_ .ly li{display:flex;gap:7px;border:0;padding:3px 0;font-size:11.5px;line-height:1.15}.ly li:before{content:"";width:9px;height:9px;border-radius:3px;background:var(--c);flex:none;margin-top:3px}.ly b{margin-left:auto;white-space:nowrap}
.hi,.se{display:block;width:100%}.hi text{fill:#b3b9c4;font-size:10px}.ou{display:flex;justify-content:space-between;font-size:12px;padding-top:4px}.ou b{color:#f0988e}.ou b+b{color:#6bd69b}
.cc{padding:5px 0 0}.cc small{display:block;text-align:center;line-height:1.1}.cc p{display:flex;justify-content:space-between;gap:8px}.cc p b{font-weight:500;color:#c4c9d2;font-size:13px}.cc p b small{display:inline;font-size:11px}.cc.wl p b:first-child,.cc.wv p b+b{font-weight:800;color:#fff}.ba{display:flex;gap:3px;padding-top:2px}.ba u{flex:1;height:5px;border-radius:3px;background:#262b34;display:flex;text-decoration:none;overflow:hidden}.ba u:first-child{justify-content:flex-end}.ba s{display:block;border-radius:3px;background:var(--l)}.ba u+u s{background:var(--v)}
.gG,.gP,.gE{display:inline-block;width:15px;height:15px;border-radius:5px;font-size:10px;font-weight:800;line-height:15px;text-align:center;margin:0 1px;background:#5b616c}.gG{background:#1f8a4c}.gP{background:#a83a33}
.eq{display:flex;align-items:center;gap:6px;padding-top:9px}.b h2+.eq{padding-top:0}.eq small{margin-left:auto;font-size:11.5px}.ul td{padding:4px 0;font-size:11.5px}.ul td:first-child{color:#a3a9b4;white-space:nowrap;padding-right:6px}.ul td:last-child{text-align:right;padding-left:5px}.ul td.wr{white-space:normal}
.gr_{padding:4px 0 6px}.gr_ b{font-size:19px}
.po td{padding:4px 0}.po td:first-child{width:22px;color:#a3a9b4;border-left:3px solid transparent;padding-left:4px}.po .zb{border-left-color:#3b82f6}.po .zr{border-left-color:#f59e0b}.po .yo td{background:color-mix(in srgb,var(--c) 38%,#15181e);font-weight:800;color:#fff}.sa td{text-align:center;color:#7b828e;padding:0}
.dk+.dk{border-top:1px solid #2c3039;margin-top:10px}.dk .c2{font-size:11.5px;padding-top:2px}
.pl{border-top:1px solid #262b34}.pl:first-of-type{border:0}.pl summary{padding:8px 16px 8px 0;font-weight:700;font-size:13px;position:relative}.pl summary:after{content:"";position:absolute;right:3px;top:13px;width:6px;height:6px;border:solid #7b828e;border-width:0 2px 2px 0;transform:rotate(45deg)}.pl[open] summary:after{transform:rotate(225deg);top:17px}.pl table{margin-bottom:6px}
.bj{padding:5px 0 5px 8px;border-left:3px solid #7b828e;margin-top:6px}.bj.alta{border-color:#ef4444}.bj.media{border-color:#f59e0b}.bj b,.bj span{display:block}.bj b{display:inline;margin-right:5px}.bj span{font-size:12px;color:#dfe3e9}
.al{display:flex;align-items:baseline;gap:7px;border-top:1px solid #262b34;padding:4px 0;font-size:12.5px;line-height:1.2}.al small{flex:0 0 43px;color:#a3a9b4;font-size:10.5px;font-weight:700}.al b{font-weight:600;flex:1;min-width:0}.al i{font-style:normal;font-size:10.5px;color:#a3a9b4}.al i.dud,.dud{color:#ffc24d!important}.es{font-size:11.5px;font-weight:700;color:#c9ced7;padding-bottom:4px}
.jr{border-top:1px solid #262b34;padding:6px 0}h2+.jr{border:0;padding-top:0}.jr b{font-weight:700}.jr p{display:flex;flex-wrap:wrap;gap:1px 11px;font-size:12px}.jr span{white-space:nowrap}
.ot{font-size:11px}.ot th.nu,.ot td.nu{padding-left:5px}.pj small{white-space:normal}.pj td.nu:last-child{white-space:normal}
footer .vo{padding:12px}
.lad{display:flex;align-items:center;gap:6px;padding-top:4px}.lad small{width:53px;flex:none;padding:0;line-height:1.05}.lad .pi i{font-size:11px}.fi_.lad .pi i{font-size:13px}.lad .pi{flex:1;min-width:0}.fi_.lad{padding-top:7px}
.en{display:grid;grid-template-columns:auto minmax(0,1fr) auto;align-items:center;column-gap:7px}.en p{display:contents}.en small{grid-area:1/2;overflow-wrap:anywhere}.en p b:first-child{grid-area:1/1}.en p b+b{grid-area:1/3}.en .ba{grid-column:1/4}
"""


def version(css, js):
    return hashlib.md5((css + js).encode()).hexdigest()[:8]


def escribir(fichas, V, hora, hecha=0):
    """Escribe las fichas y borra las que ya no se enlazan."""
    os.makedirs(CARPETA, exist_ok=True)
    hechas, mal, n = set(), [], 0
    for f in fichas:
        a = ficha(f.g["id"]) + ".html"
        try:
            t = f.html(V, hora, hecha)
        except Exception as e:   # un dato raro en un juego no puede dejar sin página a los demás
            mal.append(f'{f.g["id"]}: {type(e).__name__} {e}')
            continue
        with open(os.path.join(CARPETA, a), "w", encoding="utf-8") as h:
            h.write(t)
        hechas.add(a)
        n += len(t.encode())
    for a in os.listdir(CARPETA):
        if a.endswith(".html") and a not in hechas:
            os.remove(os.path.join(CARPETA, a))
    print(f"fichas del reloj: {len(hechas)} ({n / 1024 / max(1, len(hechas)):.1f} KB cada una)" + ("".join("\n  FALLÓ " + m for m in mal)))
    return {a[:-5] for a in hechas}
