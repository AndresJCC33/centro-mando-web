"""Cuotas de TriunfoBet (casa venezolana donde apuesta el usuario) → datos/triunfobet.json y, en cada juego del
análisis, la cuota de TriunfoBet por mercado con su valor contra el precio justo (Pinnacle; en la LVBP, el motor).

Solo LEE: las cuotas públicas del sportsbook de TriunfoBet (plataforma Altenar, la misma API que usa su página para
mostrar la cartelera sin iniciar sesión). No entra a la cuenta, no apuesta y no cambia los picks: los picks siguen
saliendo del precio contra Pinnacle en todas las casas; TriunfoBet se muestra al lado.

Uso:  python herramientas/triunfobet.py          (baja, guarda y muestra un resumen)
      python herramientas/triunfobet.py ver      (resumen de lo ya guardado, sin bajar)
"""
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(__file__))
import beisbol  # noqa: E402
from emparejar import norm, parecido  # noqa: E402

DATOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "datos")
SALIDA = os.path.join(DATOS, "triunfobet.json")
API = "https://sb2frontend-altenar2.biahosted.com/api/widget"
Q = "culture=es-ES&timezoneOffset=240&deviceType=1&numFormat=en-GB&countryCode=VE&integration=triunfobet"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120 Safari/537.36"}
# deporte de Altenar → deporte de la página (para unir) y horas hacia adelante que se guardan
DEPORTES = {66: ("Fútbol", 54), 67: ("Baloncesto", 54), 70: ("Hockey", 54), 75: ("Fútbol americano", 8 * 24 + 6),
            76: ("Béisbol", 54)}
# deporte de la página → deporte de TriunfoBet y torneos (palabras del nombre) donde buscar el juego
BUSCAR = {"NBA": ("Baloncesto", ("NBA",)), "NCAAB": ("Baloncesto", ("NCAAB",)), "NHL": ("Hockey", ("NHL",)),
          "NFL": ("Fútbol americano", ("NFL",)), "NCAAF": ("Fútbol americano", ("NCAA",)),
          **{d: ("Béisbol", ()) for d in beisbol.DEPS}, "Fútbol": ("Fútbol", ())}   # béisbol: el torneo cambia de nombre en enero; mandan los equipos


def _j(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
        return json.loads(r.read().decode("utf-8", "ignore"))


def _linea(m, o):
    sv = m.get("sv")
    if sv not in (None, ""):
        try:
            return float(str(sv).replace(",", "."))
        except ValueError:
            pass
    x = re.search(r"\(([+-]?\d+(?:[.,]\d+)?)\)|([+-]?\d+(?:[.,]\d+)?)\s*$", o.get("name", ""))
    return float((x.group(1) or x.group(2)).replace(",", ".")) if x else None


def _mercados(ev, mk, od, dep):
    """Mercados de un evento en forma corta. ml: [local, empate|None, visita]; hcp: [{linea (del local), l, v}];
    tot: [{linea, o, u}]; en fútbol también dnb [l, v], dc [1X, 12, X2] y ambos [sí, no]."""
    r = {"hcp": [], "tot": []}
    for mid in ev.get("marketIds") or []:
        m = mk.get(mid)
        if not m:
            continue
        nom, tid = (m.get("name") or "").lower(), m.get("typeId")
        os_ = [od[i] for i in m.get("oddIds") or [] if i in od and od[i].get("oddStatus", 0) == 0 and od[i].get("price")]
        if not os_:
            continue
        por = {o.get("typeId"): round(float(o["price"]), 3) for o in os_}
        # partes del juego (mitad, cuarto, periodo, entrada…) fuera; «incl. extra innings» es el juego completo
        tiempo = any(k in nom.replace("extra innings", "") for k in ("mitad", "cuarto", "periodo", "tiempo", "entrada", "inning", "set "))
        if tiempo:
            continue
        if dep == "Fútbol":
            if tid == 1 and {1, 2, 3} <= set(por):
                r["ml"] = [por[1], por[2], por[3]]
            elif tid == 18 and {12, 13} <= set(por):
                r["tot"].append({"linea": _linea(m, os_[0]), "o": por[12], "u": por[13]})
            elif tid == 11 and {1, 3} <= set(por):
                r["dnb"] = [por[1], por[3]]
            elif tid == 10 and {9, 10, 11} <= set(por):
                r["dc"] = [por[9], por[10], por[11]]
            elif tid == 29 and {74, 76} <= set(por):
                r["ambos"] = [por[74], por[76]]
            continue
        # EE. UU. y béisbol: solo el juego completo con prórroga (en hockey, «1x2» y «Total» son del tiempo regular)
        incl = "incl" in nom or dep == "Béisbol"
        if dep == "Hockey" and tid == 1 and {1, 2, 3} <= set(por):
            r["ml3"] = [por[1], por[2], por[3]]   # a 60 minutos, con empate (estudio_ligas.py)
            continue
        if nom.startswith("ganador") and incl and {1, 3} <= set(por):
            r["ml"] = [por[1], None, por[3]]
        elif ("ndicap" in nom or "run line" in nom) and incl and {1714, 1715} <= set(por):
            ol = next(o for o in os_ if o.get("typeId") == 1714)
            r["hcp"].append({"linea": _linea(m, ol), "l": por[1714], "v": por[1715]})
        elif nom.startswith("total") and incl and {12, 13} <= set(por):
            r["tot"].append({"linea": _linea(m, os_[0]), "o": por[12], "u": por[13]})
    if not r["hcp"]:
        r.pop("hcp")
    if not r["tot"]:
        r.pop("tot")
    return r


def bajar(guardar=True, deportes=None):
    ahora = datetime.now(timezone.utc)
    eventos, resumen = [], {}
    for sid, (dep, horas) in DEPORTES.items():
        if deportes and sid not in deportes:
            continue
        try:
            d = _j(f"{API}/GetEvents?{Q}&eventCount=0&sportId={sid}&period=0")
        except Exception as e:  # noqa: BLE001
            resumen[dep] = f"error {type(e).__name__}"
            continue
        champs = {c["id"]: c.get("name", "") for c in (d.get("availableChamps") or []) + (d.get("champs") or [])}
        cats = {c["id"]: c.get("name", "") for c in d.get("categories") or []}
        comp = {c["id"]: c.get("name", "") for c in d.get("competitors") or []}
        mk = {m["id"]: m for m in d.get("markets") or []}
        od = {o["id"]: o for o in d.get("odds") or []}
        n = 0
        for ev in d.get("events") or []:
            try:
                ini = datetime.fromisoformat(ev["startDate"].replace("Z", "+00:00"))
            except (KeyError, ValueError):
                continue
            if ev.get("status", 0) != 0 or not ahora < ini < ahora + timedelta(hours=horas):
                continue
            nombre = ev.get("name") or ""
            partes = re.split(r"\s+vs\.?\s+|\s+-\s+", nombre, maxsplit=1)
            ids = ev.get("competitorIds") or []
            if len(partes) == 2:
                local, visita = partes
            elif len(ids) == 2 and ids[0] in comp:
                local, visita = comp[ids[0]], comp.get(ids[1], "")
            else:
                continue
            m = _mercados(ev, mk, od, dep)
            if not m:
                continue
            eventos.append({"id": ev["id"], "dep": dep, "sid": sid, "cat": ev.get("catId"), "champ": ev.get("champId"),
                            "torneo": champs.get(ev.get("champId"), ""),
                            "pais": cats.get(ev.get("catId"), ""), "inicio": ini.isoformat(timespec="minutes"),
                            "local": local.strip(), "visita": visita.strip(), **m})
            n += 1
        resumen[dep] = n
    doc = {"generado": datetime.now(timezone(timedelta(hours=-4))).isoformat(timespec="minutes"),
           "fuente": "TriunfoBet (Altenar, cuotas públicas)", "resumen": resumen, "eventos": eventos}
    if eventos and guardar:
        with open(SALIDA, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    return doc


PAGINA_TB = "https://triunfobet.com/altenar"


def enlace(e):
    """Enlace al partido en la página de apuestas de TriunfoBet (19-dic: para abrirlo directo desde el aviso)."""
    if not e or not e.get("id"):
        return PAGINA_TB
    if e.get("sid") and e.get("cat") and e.get("champ"):
        return f"{PAGINA_TB}#/sport/{e['sid']}/category/{e['cat']}/championship/{e['champ']}/event/{e['id']}"
    return f"{PAGINA_TB}#/event/{e['id']}"


def cargar():
    try:
        return json.load(open(SALIDA, encoding="utf-8"))
    except (OSError, ValueError):
        return {"eventos": []}


# ───────────────────────── unir con el análisis ─────────────────────────
ALIAS = {"wolves": "wolverhampton wanderers", "qpr": "queens park rangers", "man utd": "manchester united",
         "man city": "manchester city", "spurs": "tottenham hotspur", "psg": "paris saint germain",
         "west brom": "west bromwich albion", "sheff utd": "sheffield united", "sheff wed": "sheffield wednesday",
         "loyala": "loyola", "southern methodist": "smu", "mississippi rebels": "ole miss rebels", "north carolina state": "nc state"}
COMUNES = {"state", "university", "college", "saint", "north", "northern", "south", "southern", "east", "eastern", "west",
           "western", "central", "city", "united", "real", "sporting", "athletic", "atletico", "club", "deportivo", "union",
           "national", "international", "county", "town", "rovers", "wanderers", "albion", "athletics", "unidos"}


def _alias(n):
    t = n.lower()
    for a, b in ALIAS.items():
        t = re.sub(rf"\b{a}\b", b, t)
    return t


def _sin_ciudad(n):
    """«LA Lakers», «OKC Thunder», «NY Rangers» → el apodo (TriunfoBet abrevia la ciudad en EE. UU.)."""
    t = n.split()
    return " ".join(t[1:]) if len(t) >= 2 and re.fullmatch(r"[A-Z]{2,4}", t[0]) else n


def _simil(a, b, uni=False):
    """Parecido entre un nombre de TriunfoBet (a) y uno nuestro (b): nombre entero, sin la sigla de ciudad, con alias
    («Wolves», «QPR») o compartiendo una palabra propia de 5 letras o más («College of Charleston» / «Charleston Cougars»)."""
    # 25-dic (auditoría): en la universitaria «LSU» no es una ciudad y el apodo se repite (Tigers): LSU–Louisiana tomó las cuotas de
    # Louisiana Tech–Jackson State. Ahí ni se quita la sigla ni cuenta que solo compartan el apodo
    s = max(parecido(a, b), 0 if uni else parecido(_sin_ciudad(a), b), parecido(_alias(a), b))
    if s < 0.8:
        ta = {w for w in re.findall(r"[a-z]+", norm(_alias(a))) if len(w) >= 5 and w not in COMUNES}
        tb = {w for w in re.findall(r"[a-z]+", norm(b)) if len(w) >= 5 and w not in COMUNES}
        if uni:
            fin = lambda t: (re.findall(r"[a-z]+", norm(t)) or [""])[-1]  # noqa: E731
            if fin(a) == fin(b):
                ta.discard(fin(a))
        if ta & tb:
            s = 0.8
    return s


def buscar(j, eventos):
    """El evento de TriunfoBet de un juego del análisis: deporte y hora (±3 h) y los dos equipos parecidos."""
    dep_tb, torneos = BUSCAR.get(j.get("deporte"), (None, ()))
    if not dep_tb:
        return None, False
    try:
        ini = datetime.fromisoformat(j["inicio"])
    except (KeyError, ValueError):
        return None, False
    mejor, puntos, inv_m = None, 0.0, False
    uni = j.get("deporte") in ("NCAAB", "NCAAF")
    if beisbol.es(j.get("deporte")):   # 1-ene: Tigres, Leones y Águilas hay en varias ligas; doble juego: el de hora más cercana
        xs = [(abs((datetime.fromisoformat(e["inicio"]) - ini).total_seconds()), i, inv) for i, e in enumerate(eventos) if e["dep"] == dep_tb
              for inv, (a, b) in ((False, (e["local"], e["visita"])), (True, (e["visita"], e["local"]))) if beisbol.mismo(a, j["local"]) and beisbol.mismo(b, j["visita"])]
        xs = [x for x in xs if x[0] <= 3 * 3600]
        return (eventos[min(xs)[1]], min(xs)[2]) if xs else (None, False)
    for e in eventos:
        if e["dep"] != dep_tb or (torneos and not any(t.lower() in (e["torneo"] + " " + e["pais"]).lower() for t in torneos)):
            continue
        if abs((datetime.fromisoformat(e["inicio"]) - ini).total_seconds()) > 3 * 3600:
            continue
        for inv, (a, b) in ((False, (e["local"], e["visita"])), (True, (e["visita"], e["local"]))):
            pa, pb = (_simil(a, j["local"], uni), _simil(b, j["visita"], uni))
            s = min(pa, pb)
            if s < 0.72 and max(pa, pb) >= 0.9 and s >= 0.45:   # un lado igual, el otro solo parecido
                s = 0.72
            if s > puntos:
                mejor, puntos, inv_m = e, s, inv
    return (mejor, inv_m) if puntos >= 0.72 else (None, False)


def btts_pinnacle(j):
    """Probabilidad justa de «Ambos marcan: sí» según Pinnacle (mercados_extra), o None."""
    b = ((j or {}).get("mk_extra") or {}).get("btts") or []
    si = next((f for f in b if isinstance(f, dict) and f.get("si") and f.get("p")), None)
    return si["p"] if si else None


def _p_justas(j, pre=None):
    """Probabilidades justas: ml del FINAL (Pinnacle; en la LVBP, el motor), las de Pinnacle por mercado y línea de la
    lista de valor y de precios.json (pre: el partido de Pinnacle) y, en la LVBP, el total según el motor."""
    fin = next((f["p"] for f in j.get("fuentes") or [] if f.get("n") == "FINAL"), None)
    P = {}
    if j.get("sin_pinnacle"):   # 22-dic: supercopas; sin el precio de Pinnacle no se calcula valor (ni sale pick)
        return P
    if beisbol.es(j.get("deporte")) and not j.get("abr"):   # 21-dic: sin abridores publicados no se calcula valor
        return P
    if pre:
        t, h = pre.get("tot") or {}, pre.get("hcp") or {}
        if t.get("linea") is not None and t.get("p_over") is not None:
            P[("tot", "o", t["linea"])], P[("tot", "u", t["linea"])] = t["p_over"], 1 - t["p_over"]
        if h.get("linea") is not None and h.get("p_local") is not None:
            P[("hcp", "l", h["linea"])], P[("hcp", "v", h["linea"])] = h["p_local"], 1 - h["p_local"]
    ex = j.get("extras") or {}
    if j.get("tres") and j.get("goles") and ex.get("fuente") in ("Pinnacle", "ligas"):
        # fútbol: goles esperados según Pinnacle (reparto de goles del análisis) para líneas sin precio de Pinnacle
        tg = sum(p for _, p in j["goles"])
        if tg > 0:
            P["_goles"] = [(k, p / tg) for k, p in j["goles"]]
        if ex.get("ambos") is not None:
            P[("ambos", "si", None)], P[("ambos", "no", None)] = ex["ambos"], 1 - ex["ambos"]
    # 19-dic: «Ambos marcan» de Pinnacle sin margen (mercados_extra, a 3 h o menos del juego): precio justo exacto
    p_si = btts_pinnacle(j)
    if p_si is not None:
        P[("ambos", "si", None)], P[("ambos", "no", None)] = p_si, 1 - p_si
        P["_ambos_pin"] = True
    if beisbol.es(j.get("deporte")):
        hist = (j.get("total") or {}).get("hist") or []
        tot_p = sum(p for _, p in hist)
        if tot_p > 0:
            P["_hist"] = [(v, p / tot_p) for v, p in hist]
    if fin:
        if len(fin) == 3:
            P[("ml", "l", None)], P[("ml", "e", None)], P[("ml", "v", None)] = fin
        elif len(fin) == 1:
            pl = fin[0]   # en los juegos de dos lados FINAL guarda la del local
            P[("ml", "l", None)], P[("ml", "v", None)] = pl, 1 - pl
    for x in j.get("valor") or []:
        me = x.get("meta") or {}
        m = {"1x2": "ml"}.get(me.get("m"), me.get("m"))
        if m in ("hcp", "tot") and x.get("p") is not None:
            P[(m, me.get("lado"), me.get("linea"))] = x["p"]
        elif m == "ml" and x.get("p") is not None and not beisbol.es(j.get("deporte")):
            P[("ml", me.get("lado"), None)] = x["p"]
    return P


def _ev(p, c):
    return round(p * c - 1, 4) if p is not None and c else None


def opciones(j, e, inv, pre=None):
    """Lista de opciones de TriunfoBet para el juego, con valor: «=» misma línea que Pinnacle; «≥»/«≤» línea distinta
    (más o menos favorable que la de Pinnacle: el valor real es por lo menos / a lo sumo ese); None si no hay precio justo."""
    P = _p_justas(j, pre)
    L, V = j["local"], j["visita"]
    sw = (lambda a, b: (b, a)) if inv else (lambda a, b: (a, b))
    ops = []

    def add(m, lado, txt, c, linea=None, p=None, cmp="=", linea_ref=None):
        ops.append({"m": m, "lado": lado, "linea": linea, "apuesta": txt, "cuota": c, "ev": _ev(p, c),
                    "cmp": cmp if p is not None else None, "linea_ref": linea_ref})

    if e.get("ml"):
        a, emp, b = e["ml"]
        cl, cv = sw(a, b)
        three = emp is not None
        add("ml", "l", L if three else f"{L} gana", cl, p=P.get(("ml", "l", None)))
        if three:
            add("ml", "e", "Empate", emp, p=P.get(("ml", "e", None)))
        add("ml", "v", V if three else f"{V} gana", cv, p=P.get(("ml", "v", None)))
    pl, pe, pv = P.get(("ml", "l", None)), P.get(("ml", "e", None)), P.get(("ml", "v", None))
    if e.get("dnb"):
        cl, cv = sw(*e["dnb"])
        for lado, nom, c, pg in (("l", L, cl, pl), ("v", V, cv, pv)):
            ev = round(pg * c + pe - 1, 4) if None not in (pg, pe) else None
            ops.append({"m": "dnb", "lado": lado, "linea": None, "apuesta": f"{nom} (sin empate)", "cuota": c, "ev": ev,
                        "cmp": "=" if ev is not None else None, "linea_ref": None})
    if e.get("dc"):
        c1x, c12, cx2 = e["dc"]
        if inv:
            c1x, cx2 = cx2, c1x
        for lado, txt, c, p in (("le", f"{L} o empate", c1x, None if None in (pl, pe) else pl + pe),
                                ("lv", f"{L} o {V}", c12, None if None in (pl, pv) else pl + pv),
                                ("ev", f"Empate o {V}", cx2, None if None in (pe, pv) else pe + pv)):
            add("dc", lado, txt, c, p=p)
    if e.get("ambos"):
        cmp_a = "=" if P.get("_ambos_pin") else "≈"
        add("ambos", "si", "Ambos marcan: sí", e["ambos"][0], p=P.get(("ambos", "si", None)), cmp=cmp_a)
        add("ambos", "no", "Ambos marcan: no", e["ambos"][1], p=P.get(("ambos", "no", None)), cmp=cmp_a)
    ref_h = {(k[1], k[2]): p for k, p in P.items() if isinstance(k, tuple) and k[0] == "hcp"}
    for h in e.get("hcp") or []:
        if h["linea"] is None:
            continue
        lin_l = -h["linea"] if inv else h["linea"]          # línea del local de NUESTRO juego
        cl, cv = sw(h["l"], h["v"])
        for lado, nom, c, mi in (("l", L, cl, lin_l), ("v", V, cv, -lin_l)):
            p, cmp, ref = None, None, None
            refs = [(ln, pp) for (ld, ln), pp in ref_h.items() if ld == lado and ln is not None]
            if refs:
                ln, pp = min(refs, key=lambda t: abs(t[0] - lin_l))
                ref = ln if lado == "l" else -ln
                p = pp
                # más puntos a favor del lado = mejor apuesta
                cmp = "=" if abs(ln - lin_l) < 1e-9 else ("≥" if mi > ref else "≤")
            ops.append({"m": "hcp", "lado": lado, "linea": lin_l, "apuesta": f"{nom} {mi:+g}", "cuota": c,
                        "ev": _ev(p, c), "cmp": cmp if p is not None else None, "linea_ref": ref})
    ref_t = {(k[1], k[2]): p for k, p in P.items() if isinstance(k, tuple) and k[0] == "tot"}
    hist = P.get("_hist")
    goles = P.get("_goles")
    for t in e.get("tot") or []:
        if t["linea"] is None:
            continue
        for lado, nom, c in (("o", "Over", t["o"]), ("u", "Under", t["u"])):
            p, cmp, ref = None, None, None
            refs = [(ln, pp) for (ld, ln), pp in ref_t.items() if ld == lado and ln is not None]
            exacta = next((pp for ln, pp in refs if abs(ln - t["linea"]) < 1e-9), None)
            if hist and not refs:   # LVBP: el total del motor a esa misma línea
                po = sum(pp for v, pp in hist if v > t["linea"])
                p, cmp, ref = (po if lado == "o" else 1 - po), "=", t["linea"]
            elif goles and exacta is None:   # fútbol: estimado con los goles esperados según Pinnacle
                po = sum(pp for k, pp in goles if k > t["linea"])
                p, cmp, ref = (po if lado == "o" else 1 - po), "≈", None
            elif refs:
                ref, p = min(refs, key=lambda x: abs(x[0] - t["linea"]))
                if abs(ref - t["linea"]) < 1e-9:
                    cmp = "="
                else:   # over: línea más baja es mejor; under: más alta
                    mejor = t["linea"] < ref if lado == "o" else t["linea"] > ref
                    cmp = "≥" if mejor else "≤"
            ops.append({"m": "tot", "lado": lado, "linea": t["linea"], "apuesta": f"{nom} {t['linea']:g}", "cuota": c,
                        "ev": _ev(p, c), "cmp": cmp if p is not None else None, "linea_ref": ref})
    return ops


def sin_margen2(a, b):
    """Probabilidad justa de dos lados por el método de potencia (como en Precios y Mercado)."""
    x, y = 1 / a, 1 / b
    if x + y <= 1:
        return x / (x + y)
    lo, hi = 1.0, 10.0
    for _ in range(60):
        k = (lo + hi) / 2
        lo, hi = (k, hi) if x ** k + y ** k > 1 else (lo, k)
    return x ** k


def anotar(juegos, doc=None, precio_de=None, guardar=False):
    """Pone j['tb'] en cada juego que está en TriunfoBet. precio_de(j) → el partido de Pinnacle en precios.json (o
    None). Devuelve cuántos."""
    doc = doc or cargar()
    evs = doc.get("eventos") or []
    n, usados = 0, set()
    for j in juegos:
        j.pop("tb", None)
        if j.get("en_juego"):
            continue
        e, inv = buscar(j, evs)
        if not e:
            continue
        pre = None
        if precio_de:
            try:
                pre = precio_de(j)
            except Exception:  # noqa: BLE001
                pre = None
        usados.add(e["id"])
        j["tb"] = {"evento": f"{e['local']} vs. {e['visita']}", "torneo": e.get("torneo", ""), "act": doc.get("generado"), "url": enlace(e),
                   "ref": "motor" if beisbol.es(j.get("deporte")) else None if j.get("sin_pinnacle") else "Pinnacle", "op": opciones(j, e, inv, pre)}
        if beisbol.es(j.get("deporte")) and e.get("ml"):
            # sin Pinnacle, el mercado de la LVBP es TriunfoBet sin su margen: va en «¿Quién gana?» y en el historial
            # del motor (motor contra mercado), sin tocar la probabilidad FINAL (sigue siendo la del motor)
            a, _, b = e["ml"]
            cl, cv = (b, a) if inv else (a, b)
            fu = [f for f in j.get("fuentes") or [] if not f["n"].startswith("Mercado")]
            j["fuentes"] = [{"n": "Mercado (TriunfoBet)", "p": [round(sin_margen2(cl, cv), 4)]}] + fu
        n += 1
    if guardar and usados:
        # se guardan solo los eventos de juegos del análisis (la cartelera completa pesa ~0,5 MB por corrida)
        with open(SALIDA, "w", encoding="utf-8") as f:
            json.dump(dict(doc, eventos=[e for e in evs if e["id"] in usados]), f, ensure_ascii=False, separators=(",", ":"))
    return n


def _k(m, lado, linea):
    return (m, lado, round(linea, 2) if m in ("hcp", "tot") and linea is not None else None)


def a_valor(j):
    """19-dic (revisión de umbrales): TriunfoBet entra como una casa más en la lista de valor. Si en la misma apuesta (mismo
    mercado, lado y línea, y con precio de Pinnacle) paga más que la mejor casa de The Odds API, la opción pasa a ser la de
    TriunfoBet: así un pick sale también cuando la única casa con valor es TriunfoBet. Devuelve cuántas opciones cambió."""
    tb = j.get("tb") or {}
    if tb.get("ref") != "Pinnacle":
        return 0
    ops = {_k(o["m"], o["lado"], o.get("linea")): o for o in tb.get("op") or []
           if o.get("cmp") == "=" and o.get("cuota") and o["m"] in ("ml", "hcp", "tot")}
    n = 0
    for x in j.get("valor") or []:
        if x.get("tb") and x.get("otra"):   # corrida anterior: vuelve la mejor de las otras casas antes de comparar
            x.update(x.pop("otra"))
            x.pop("tb", None)
            x.pop("conf", None)
        me = x.get("meta") or {}
        if not x.get("mercado_ok") or x.get("p") is None or not x.get("cuota"):
            continue
        m = "ml" if me.get("m") == "1x2" else me.get("m")
        o = ops.get(_k(m, me.get("lado"), me.get("linea")))
        if o and o["cuota"] > x["cuota"] + 1e-9:
            x["otra"] = {"casa": x.get("casa"), "cuota": x["cuota"], "ev": x.get("ev")}
            x.update(casa="TriunfoBet", cuota=o["cuota"], ev=round(x["p"] * o["cuota"] - 1, 4), tb=True)
            n += 1
    if n:
        j["valor"].sort(key=lambda x: -(x.get("ev") if x.get("ev") is not None else -9))
    return n


def extras_pinnacle(j):
    """Empate no válido y doble oportunidad de TriunfoBet (fútbol) con su precio justo sacado del 1X2 de Pinnacle sin margen.
    En el empate no válido el valor cuenta la devolución si hay empate: (1 − p_empate) × (p × cuota − 1)."""
    tb = j.get("tb") or {}
    if not j.get("tres"):
        return []
    out = _ambos_pinnacle(j, tb)
    if tb.get("ref") != "Pinnacle":
        return out
    P = {}
    for x in j.get("valor") or []:
        me = x.get("meta") or {}
        if me.get("m") == "1x2" and x.get("mercado_ok") and x.get("p"):
            P[me.get("lado")] = x["p"]
    if set(P) != {"l", "e", "v"}:
        return out
    s = sum(P.values())
    P = {k: v / s for k, v in P.items()}
    justa = {("dnb", "l"): P["l"] / (P["l"] + P["v"]), ("dnb", "v"): P["v"] / (P["l"] + P["v"]),
             ("dc", "le"): P["l"] + P["e"], ("dc", "ev"): P["e"] + P["v"], ("dc", "lv"): P["l"] + P["v"]}
    for o in tb.get("op") or []:
        p = justa.get((o["m"], o["lado"]))
        c = o.get("cuota")
        if not p or not c:
            continue
        ev = (1 - P["e"]) * (p * c - 1) if o["m"] == "dnb" else p * c - 1
        out.append({"apuesta": o["apuesta"], "casa": "TriunfoBet", "cuota": c, "p": round(p, 4), "ev": round(ev, 4),
                    "meta": {"m": o["m"], "lado": o["lado"]}, "mercado_ok": True, "tb": True})
    return out


def _ambos_pinnacle(j, tb):
    """19-dic: «Ambos marcan» contra el precio justo de Pinnacle: la mejor cuota entre las otras casas (mercados_extra)
    y TriunfoBet; se queda la que paga más (si empatan, TriunfoBet)."""
    p_si = btts_pinnacle(j)
    if p_si is None:
        return []
    pj = {"si": p_si, "no": 1 - p_si}
    mejor = {}
    for f in (j.get("mk_extra") or {}).get("btts") or []:
        if isinstance(f, dict) and f.get("mejor") and f.get("casa"):
            mejor["si" if f.get("si") else "no"] = (f["mejor"], f["casa"], False)
    for o in tb.get("op") or []:
        if o.get("m") == "ambos" and o.get("cuota") and (o["lado"] not in mejor or o["cuota"] >= mejor[o["lado"]][0]):
            mejor[o["lado"]] = (o["cuota"], "TriunfoBet", True)
    out = []
    for lado, (c, casa, es_tb) in mejor.items():
        x = {"apuesta": f"Ambos marcan: {'sí' if lado == 'si' else 'no'}", "casa": casa, "cuota": c, "p": round(pj[lado], 4),
             "ev": round(pj[lado] * c - 1, 4), "meta": {"m": "ambos", "lado": lado}, "mercado_ok": True}
        if es_tb:
            x["tb"] = True
        out.append(x)
    return out


def para_pick(j, meta):
    """La opción de TriunfoBet que corresponde a la apuesta de un pick (mismo mercado y lado; línea más cercana)."""
    tb = (j or {}).get("tb") or {}
    m = {"1x2": "ml"}.get((meta or {}).get("m"), (meta or {}).get("m"))
    lado, linea = (meta or {}).get("lado"), (meta or {}).get("linea")
    xs = [o for o in tb.get("op") or [] if o["m"] == m and o["lado"] == lado]
    if not xs:
        return None
    if m in ("hcp", "tot") and linea is not None:
        xs.sort(key=lambda o: abs((o["linea"] or 0) - linea))
    o = dict(xs[0])
    o["misma_linea"] = m not in ("hcp", "tot") or linea is None or abs((o["linea"] or 0) - linea) < 1e-9
    return o


if __name__ == "__main__":
    doc = cargar() if sys.argv[1:2] == ["ver"] else bajar()
    print("TriunfoBet:", doc.get("resumen"), "| eventos guardados:", len(doc.get("eventos") or []))
    import collections
    c = collections.Counter((e["dep"], e["torneo"]) for e in doc.get("eventos") or [])
    for (d, t), k in sorted(c.items(), key=lambda x: -x[1])[:40]:
        print(f"  {d:18} {t:40} {k}")
    for d in ("Béisbol", "Baloncesto", "Hockey", "Fútbol americano"):
        for e in [e for e in doc.get("eventos") or [] if e["dep"] == d][:4]:
            print("  ej.", d, "|", e["torneo"], "|", e["local"], "vs", e["visita"], e["inicio"], {k: e[k] for k in ("ml", "hcp", "tot") if k in e})
    try:
        aj = json.load(open(os.path.join(DATOS, "juegos_analisis.json"), encoding="utf-8"))["juegos"]
        n = anotar(aj, doc)
        print("juegos del análisis con TriunfoBet:", n, "de", len(aj))
        import collections as C
        tot, con = C.Counter(j["deporte"] for j in aj), C.Counter(j["deporte"] for j in aj if j.get("tb"))
        print("  por deporte (con/total):", {d: f"{con[d]}/{tot[d]}" for d in tot})
        for j in aj:
            if not j.get("tb") and not j.get("en_juego"):
                print("  SIN unir:", j["deporte"], "|", j["liga"], "|", j["local"], "vs", j["visita"], j["inicio"])
        for d in ("NBA", "NCAAB", "NHL", "NFL", *beisbol.DEPS, "Fútbol"):
            x = next((j for j in aj if j.get("tb") and j["deporte"] == d), None)
            if x:
                print("  EJ", d, x["local"], "vs", x["visita"], "→", x["tb"]["evento"])
                for o in x["tb"]["op"][:10]:
                    print("     ", o)
    except (OSError, KeyError, ValueError) as e:
        print("sin análisis para unir:", e)
