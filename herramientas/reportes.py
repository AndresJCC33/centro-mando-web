"""Reporte de lesiones al día (23-dic, pedido de Andrés: «¿hay algo que no estamos viendo?»).

Por qué: el 23-dic TriunfoBet subió a los Jazz de 3.00 a 3.75 entre las 6:35 y las 6:51 pm y parecía +16 % de valor. Era una
noticia: el reporte OFICIAL de la NBA pasó a Jalen Brunson de «en duda» a «disponible» entre las 6:30 y las 6:45. ESPN, la
única fuente que se leía, ni siquiera lo tenía en su lista, y las bajas se refrescaban cada hora.

Qué hace (cada corrida de tb_rapido, ~15 min, gratis):
  1. bajar: reporte oficial de la NBA (PDF, sale cada 15 minutos) y el de ESPN para NFL y NHL.
  2. compara con el anterior y guarda los cambios de los jugadores clave de los juegos próximos en datos/reportes.json.
  3. aplicar: pone los cambios en la tarjeta del juego («novedades») y pone o quita el freno por baja sin esperar la hora.
pin_fresco.py usa esos cambios: si hubo noticia después del último precio de Pinnacle, ese precio ya no sirve y se pide otro.
fundir: jugadores.py mezcla el reporte oficial con el de ESPN (manda el oficial).
"""
import io
import json
import os
import re
import sys
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

DATOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "datos")
SALIDA = os.path.join(DATOS, "reportes.json")
CCS = timezone(timedelta(hours=-4))
URL = "https://ak-static.cms.nba.com/referee/injury/Injury-Report_{:%Y-%m-%d_%I_%M%p}.pdf"
ESTADO = {"out": "Fuera", "doubtful": "Duda (difícil)", "questionable": "Duda", "probable": "Probable", "available": "Disponible"}
NO_JUEGA = {"Fuera", "Fuera (temporada)", "Fuera (PUP)", "Lista de lesionados", "Lesionado (puede volver)", "Suspendido", "Duda (difícil)"}
SI_JUEGA = {"Disponible", "Probable", "Active"}
HORAS_CAMBIO = 24       # se guardan los cambios del último día
HORAS_NOVEDAD = 8       # y en la tarjeta salen los de las últimas horas


def _n(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return "".join(re.findall(r"[a-z0-9]+", s))


def _t(s):
    d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=CCS)


def et(ahora):
    """Hora del Este (el reporte de la NBA se publica con ella): horario de verano del 2.º domingo de marzo al 1.º de noviembre."""
    a = ahora.astimezone(timezone.utc)
    mar = datetime(a.year, 3, 8, 7, tzinfo=timezone.utc)
    mar += timedelta(days=(6 - mar.weekday()) % 7)
    nov = datetime(a.year, 11, 1, 6, tzinfo=timezone.utc)
    nov += timedelta(days=(6 - nov.weekday()) % 7)
    return a.astimezone(timezone(timedelta(hours=-4 if mar <= a < nov else -5)))


def leer(ruta, si_no):
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return si_no


# ---------------------------------------------------------------- reporte oficial de la NBA
def _get(url):
    try:
        return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=20).read()
    except urllib.error.HTTPError:
        return None   # ese cuarto de hora todavía no se publicó (o no hubo)


def leer_pdf(b):
    """{«2026-12-23|knicks»: {«jalenbrunson»: [nombre, estado, motivo]}}. Un equipo que no ha entregado no aparece."""
    import pdfplumber
    out, fecha, equipo = {}, None, None
    with pdfplumber.open(io.BytesIO(b)) as pdf:
        for pag in pdf.pages:
            filas, motivos = {}, []
            for w in pag.extract_words(x_tolerance=1):
                if w["top"] < 60 or w["top"] > pag.height - 62:
                    continue   # título y pie
                x, y = w["x0"], round(w["top"])
                col = "fecha" if x < 110 else "hora" if x < 190 else "partido" if x < 255 else "equipo" if x < 415 else \
                    "jugador" if x < 575 else "estado" if x < 655 else "motivo"
                if col == "motivo":
                    motivos.append((y, w["text"]))
                else:
                    k = next((q for q in filas if abs(q - y) <= 3), y)
                    filas.setdefault(k, {}).setdefault(col, []).append(w["text"])
            ys = sorted(k for k, f in filas.items() if f.get("jugador") or f.get("equipo"))
            for y in sorted(filas):
                f = {k: " ".join(v) for k, v in filas[y].items()}
                if f.get("jugador") == "Player Name" or f.get("equipo") == "Team":
                    continue
                if re.fullmatch(r"\d\d/\d\d/\d{4}", f.get("fecha", "")):
                    m, d, a = f["fecha"].split("/")
                    fecha = f"{a}-{m}-{d}"
                if f.get("equipo"):
                    equipo = _n(f["equipo"].split()[-1])
                mot = " ".join(t for my, t in motivos if min(ys, key=lambda q: abs(q - my), default=y) == y)
                if not fecha or not equipo or "NOT YET SUBMITTED" in mot:
                    continue
                eq = out.setdefault(f"{fecha}|{equipo}", {})
                est = ESTADO.get(f.get("estado", "").lower())
                if f.get("jugador") and est:
                    ap, _, nom = f["jugador"].partition(", ")
                    nom = f"{nom} {ap}".strip()
                    eq[_n(nom)] = [nom, est, re.sub(r"^Injury/Illness\s*-\s*", "", mot).strip(" -")]
    return out


def bajar_nba(ahora, previo=None, pedir=_get):
    """(hora del reporte en Caracas, equipos). Busca el más nuevo de las últimas 3 horas; si es el que ya se tenía, no lo baja."""
    t = et(ahora)
    t = t.replace(minute=t.minute // 15 * 15, second=0, microsecond=0)
    for _ in range(13):
        h = t.astimezone(CCS).isoformat(timespec="minutes")
        if previo == h:
            return h, None
        b = pedir(URL.format(t))
        if b:
            return h, leer_pdf(b)
        t -= timedelta(minutes=15)
    return None, None


# ---------------------------------------------------------------- cambios
def _dia_et(ini):
    return et(_t(ini)).date().isoformat()


def _apodo(nom):
    return _n(str(nom).split()[-1])


def _de_espn(xs):
    return {_n(r["nombre"]): [r["nombre"], r["estado"], r.get("nota") or "", r.get("fecha")] for r in xs or [] if r.get("nombre")}


def comparar(jug, doc, ahora, nba=None, hora_nba=None, espn=None):
    """Actualiza doc (estados y cambios) con lo recién leído. jug = juegos de jugadores.json (traen los jugadores clave)."""
    est, cambios = doc.setdefault("estados", {}), doc.setdefault("cambios", [])
    vivos = set()
    for x in jug:
        dep = x["deporte"]
        if dep not in ("NBA", "NFL", "NHL") or _t(x["inicio"]) < ahora - timedelta(minutes=5):
            continue
        for lado, eq in (("l", x["local"]), ("v", x["visita"])):
            k = f"{dep}|{_dia_et(x['inicio'])}|{_apodo(eq)}"
            vivos.add(k)
            if dep == "NBA":
                if nba is None:
                    continue
                hoy = nba.get(k[4:])
            else:
                hoy = _de_espn((espn or {}).get(dep, {}).get(str(x["tl" if lado == "l" else "tv"]))) if dep in (espn or {}) else None
            if hoy is None:
                continue   # no hay reporte nuevo de ese equipo
            antes = est.get(k)
            est[k] = {q: v[:3] for q, v in hoy.items()}
            claves = {_n(c): c for c in x[lado].get("claves") or []}
            if antes is None:   # 27-dic: el equipo entrega por primera vez. No es un cambio, pero el motor corrió sin saberlo (26-dic: Cunningham, McCollum)
                doc.setdefault("entregas", []).extend(
                    {"t": hora_nba, "juego": f"{dep}|{x['local']}|{x['visita']}|{x['inicio']}", "eq": eq, "nombre": c, "de": "Sin reporte", "a": hoy[q][1]}
                    for q, c in claves.items() if dep == "NBA" and hora_nba and q in hoy and hoy[q][1] not in SI_JUEGA)
                continue
            for q, c in claves.items():
                a, b = (antes.get(q) or [c, None])[1], (hoy.get(q) or [c, None])[1]
                if b is None and dep != "NBA":
                    continue   # en ESPN salir de la lista no dice si juega
                a, b = a or "Sin novedad", b or "Disponible"
                if a == b or (a == "Sin novedad" and b in SI_JUEGA):
                    continue
                t = hora_nba if dep == "NBA" else ahora.astimezone(CCS).isoformat(timespec="minutes")
                cambios.append({"t": t, "juego": f"{dep}|{x['local']}|{x['visita']}|{x['inicio']}", "lado": lado, "eq": eq, "nombre": c, "de": a, "a": b,
                                "motivo": (hoy.get(q) or [0, 0, ""])[2][:120] if dep == "NBA" else "", "fuente": "NBA" if dep == "NBA" else "ESPN"})
    doc["estados"] = {k: v for k, v in est.items() if k in vivos}
    lim = ahora - timedelta(hours=HORAS_CAMBIO)
    doc["cambios"] = [c for c in cambios if _t(c["t"]) >= lim]
    doc["entregas"] = [c for c in doc.get("entregas") or [] if _t(c["t"]) >= lim]
    return doc


def correr(ahora, guardar=True):
    doc = leer(SALIDA, {})
    jug = leer(os.path.join(DATOS, "jugadores.json"), {}).get("juegos") or []
    n0 = len(doc.get("cambios") or [])
    hora, nba, espn = None, None, {}
    try:
        hora, nba = bajar_nba(ahora, doc.get("hora_nba"))
    except Exception as e:  # noqa: BLE001
        print("reporte oficial NBA:", type(e).__name__, e)
    deps = {x["deporte"] for x in jug}
    import jugadores_datos as JD
    for dep in ("NFL", "NHL"):
        if dep in deps:
            try:
                espn[dep] = JD.lesiones(dep)
            except Exception as e:  # noqa: BLE001
                print("lesiones", dep, type(e).__name__)
    comparar(jug, doc, ahora, nba, hora, espn)
    if nba is not None:
        doc["hora_nba"] = hora
        doc["nba"] = nba
    doc["generado"] = ahora.astimezone(CCS).isoformat(timespec="minutes")
    if guardar:
        with open(SALIDA, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    nuevos = doc["cambios"][n0:] if len(doc["cambios"]) > n0 else []
    print(f"reportes: NBA de las {str(doc.get('hora_nba'))[11:16]} ({len(doc.get('nba') or {})} equipos{'' if nba is not None else ', sin cambios'}), ESPN {sorted(espn)}; "
          f"{len(doc['cambios'])} cambios de jugadores clave en 24 h", [f"{c['nombre']}: {c['de']} → {c['a']}" for c in nuevos][:8])
    return doc


# ---------------------------------------------------------------- uso en la página
def _manda_el_reporte(juegos, doc, jug):
    """1-ene-2027: el estado del último reporte manda sobre jugadores.json, sin mirar cuál se escribió después. Ese día el reporte de las
    3:15 sacó a Tatum y a las 3:16 entró una lista que aún lo tenía en duda: se borró el freno y Boston volvió a un parley."""
    idx, est = {(x["deporte"], x["local"], x["visita"]): x for x in jug or []}, doc.get("estados") or {}
    for g in juegos:
        x = idx.get((g.get("deporte"), g.get("local"), g.get("visita")))
        if not x or abs((_t(x["inicio"]) - _t(g["inicio"])).total_seconds()) > 12 * 3600:
            continue
        for lado, eq in (("l", x["local"]), ("v", x["visita"])):
            hoy = est.get(f"{x['deporte']}|{_dia_et(x['inicio'])}|{_apodo(eq)}") or {}
            for c in (x.get(lado) or {}).get("claves") or []:
                e = (hoy.get(_n(c)) or [0, None])[1]
                if e not in NO_JUEGA and e not in SI_JUEGA:
                    continue
                bg = g.setdefault("bajas_graves", {})
                xs = [b for b in bg.get(lado) or [] if not b.startswith(c + " ")]
                if e in NO_JUEGA:
                    if any(b.startswith(c + " ") and b.endswith(": " + e.lower()) for b in bg.get(lado) or []):
                        continue   # ya estaba
                    xs.insert(0, f"{c} (clave): {e.lower()}")
                bg[lado] = xs[:3]
                for o in g.get("valor") or []:
                    if (o.get("meta") or {}).get("lado") == lado:
                        if xs:
                            o["freno_baja"] = xs[0].split(" (")[0]
                        else:
                            o.pop("freno_baja", None)


def aplicar(juegos, ahora, doc=None, hora_jug=None, jug=None):
    """novedades en cada tarjeta y freno por baja al momento. hora_jug = cuándo se armó jugadores.json (sus bajas ya incluyen
    todo lo anterior): solo se corrigen los frenos con los cambios de después. Devuelve cuántas tarjetas tienen novedad."""
    doc = doc if doc is not None else leer(SALIDA, {})
    if hora_jug is None:
        dj = leer(os.path.join(DATOS, "jugadores.json"), {})
        hora_jug, jug = dj.get("generado"), dj.get("juegos") if jug is None else jug
    por = {}
    for c in doc.get("cambios") or []:
        dep, l, v, ini = c["juego"].split("|")[:4]
        por.setdefault((dep, l, v), []).append(c)
    n = 0
    for g in juegos:
        cs = [c for c in por.get((g.get("deporte"), g.get("local"), g.get("visita")), [])
              if _t(c["t"]) >= ahora - timedelta(hours=HORAS_NOVEDAD) and abs((_t(c["juego"].split("|")[3]) - _t(g["inicio"])).total_seconds()) < 12 * 3600]
        g.pop("novedades", None)
        if not cs:
            continue
        ult = {}
        for c in sorted(cs, key=lambda c: c["t"]):   # si cambió dos veces, queda el paso completo: del primer estado al último
            q = (c["lado"], c["nombre"])
            ult[q] = dict(c, de=ult[q]["de"] if q in ult else c["de"])
        cs = [c for c in sorted(ult.values(), key=lambda c: c["t"], reverse=True) if c["de"] != c["a"]]
        if not cs:
            continue
        g["novedades"] = [{k: c[k] for k in ("t", "lado", "eq", "nombre", "de", "a", "motivo", "fuente")} for c in cs[:6]]
        n += 1
        for c in cs:
            if hora_jug and _t(c["t"]) <= _t(hora_jug):
                continue
            bg = g.setdefault("bajas_graves", {})
            xs = [b for b in bg.get(c["lado"]) or [] if not b.startswith(c["nombre"] + " ")]
            if c["a"] in NO_JUEGA:
                xs.insert(0, f"{c['nombre']} (clave): {c['a'].lower()}")
            bg[c["lado"]] = xs[:3]
            for o in g.get("valor") or []:
                if (o.get("meta") or {}).get("lado") == c["lado"]:
                    if xs:
                        o["freno_baja"] = xs[0].split(" (")[0]
                    else:
                        o.pop("freno_baja", None)
    _manda_el_reporte(juegos, doc, jug)
    return n


def ultima(g):
    """Hora de la última novedad de la tarjeta (o None)."""
    xs = [c["t"] for c in g.get("novedades") or []]
    return max((_t(x) for x in xs), default=None)


def fundir(xs, dep, equipo, inicio, doc=None):
    """Reporte de ESPN de un equipo con el oficial de la NBA encima (los de la G League no cuentan)."""
    if dep != "NBA":
        return xs
    doc = doc if doc is not None else leer(SALIDA, {})
    of = (doc.get("nba") or {}).get(f"{_dia_et(inicio)}|{_apodo(equipo)}")
    if of is None:
        return xs
    of = {q: v for q, v in of.items() if not v[2].startswith("G League")}
    hora, out = str(doc.get("hora_nba") or "")[11:16], []
    for r in xs or []:
        v = of.pop(_n(r.get("nombre")), None)
        if not v:
            continue   # 25-dic (Andrés): si la NBA ya publicó el equipo, vale solo su lista; el que no sale en ella está disponible
        out.append(r if v[1] == r["estado"] else _oficial(v, hora, r))
    return out + [_oficial(v, hora) for v in of.values()]


def _oficial(v, hora, r=None):
    en = "active" if v[1] == "Disponible" else v[1]
    nota = f"Reporte oficial de la NBA ({hora}): {v[1].lower()}" + (f" · {v[2]}" if v[2] else "")
    return dict(r or {"id": "", "nombre": v[0], "pos": "", "fecha": None}, estado=v[1], estado_en=en, nota=nota)


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    correr(datetime.now(timezone.utc))
