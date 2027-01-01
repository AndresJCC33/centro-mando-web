"""Otros mercados de fútbol (informativos): doble oportunidad, ambos anotan, córners y tarjetas (alta/baja).

Una sola llamada por partido, cuando faltan 3 horas o menos (/events/{id}/odds: cuesta 1 crédito por mercado que
devuelve; con 4 mercados, ~4 créditos por partido, ~4.000 al mes con el calendario actual). Precio justo: Pinnacle sin
margen; se compara con la mejor casa blanda (MyBookie, 1xBet, William Hill…). No hace picks.
Salida: datos/mercados_extra.json = {"generado", "partidos": {id_evento: {...}}}
"""
import json
import os
from datetime import datetime, timedelta, timezone

import precios as P

SALIDA = os.path.join(P.DATOS, "mercados_extra.json")
MERCADOS = "double_chance,btts,alternate_totals_corners,alternate_totals_cards"
# 7-dic: NFL y NHL. Pinnacle (región eu) da el precio justo; las casas que los tienen son de EE. UU. (región us):
# se piden las dos regiones (cuesta mercados × 2). NBA queda fuera: Pinnacle no da mitades ni cuartos.
EEUU = {"NFL": "team_totals,totals_h1,spreads_h1", "NHL": "totals_p1,h2h_p1", "NBA": "team_totals"}
# 1-ene-2027: con 10 casas por nombre cuesta como una región (antes eu + us: el doble)
CASAS_EEUU = "pinnacle,draftkings,fanduel,betmgm,betrivers,caesars,bovada,coolbet,circasports,betus"
HORAS = 3.0
TOPE_DIA = 250          # créditos por día como máximo para esto
LINEAS = 3              # líneas de córners y tarjetas que se guardan (las más parejas según Pinnacle)


def _justas(outs):
    inv = {o: 1 / d for o, d in outs.items() if d and d > 1}
    return P.sin_margen(inv) if len(inv) == len(outs) and len(inv) >= 2 else None


def _fila(sel, p, ofertas, pin_dec):
    mejor = max(ofertas, default=None, key=lambda x: x[0])
    f = {"sel": sel, "p": round(p, 4), "justa": round(1 / p, 3), "pin": pin_dec}
    if mejor:
        f.update(mejor=mejor[0], casa=mejor[1], ev=round(p * mejor[0] - 1, 4), casas=len(ofertas))
    return f


def analizar(ev, local, visita, p1x2=None):
    """p1x2: (local, empate, visita) de Pinnacle sin margen (de precios.json): la doble oportunidad se valora con ella
    (sus tres opciones se solapan y suman 2, no 1)."""
    libros = ev.get("bookmakers", [])
    pin = next((b for b in libros if b["key"] == P.SHARP), None)
    if not pin:
        return None
    blandas = [b for b in libros if b["key"] not in P.NO_BLANDAS]
    sal = {}

    def mk(b, key):
        return next((m for m in b.get("markets", []) if m["key"] == key), None)
    # doble oportunidad y ambos anotan: un solo grupo de resultados
    for key, nombre in (("double_chance", "dc"), ("btts", "btts")):
        m = mk(pin, key)
        if not m:
            continue
        if key == "double_chance":
            if not p1x2:
                continue
            pl_, pe_, pv_ = p1x2
            pj = {}
            for o in m["outcomes"]:
                n = o["name"]
                pj[n] = (pl_ + pe_) if (local in n and "Draw" in n) else (pv_ + pe_) if (visita in n and "Draw" in n) else (pl_ + pv_)
        else:
            pj = _justas({o["name"]: o["price"] for o in m["outcomes"]})
        if not pj:
            continue
        filas = []
        for o in m["outcomes"]:
            ofertas = [(x["price"], b["title"]) for b in blandas if (mb := mk(b, key)) for x in mb["outcomes"] if x["name"] == o["name"]]
            n = o["name"]
            if key == "double_chance":
                con_l, con_v, con_e = local in n, visita in n, "Draw" in n
                sel = f"{local} o empate (1X)" if con_l and con_e else f"{visita} o empate (X2)" if con_v and con_e else f"{local} o {visita} (12)"
            else:
                sel = "Ambos anotan: sí" if n.lower() == "yes" else "Ambos anotan: no"
            if key == "double_chance":
                combo = "1X" if "(1X)" in sel else "X2" if "(X2)" in sel else "12"
                filas.append(dict(_fila(sel, pj[n], ofertas, o["price"]), k="dc", combo=combo))
            else:
                filas.append(dict(_fila(sel, pj[n], ofertas, o["price"]), k="btts", si=n.lower() == "yes"))
        sal[nombre] = filas
    # córners y tarjetas: alta/baja por línea
    for key, nombre, unidad in (("alternate_totals_corners", "corners", "córners"), ("alternate_totals_cards", "tarjetas", "tarjetas")):
        m = mk(pin, key)
        if not m:
            continue
        por_linea = {}
        for o in m["outcomes"]:
            por_linea.setdefault(o.get("point"), {})[o["name"]] = o["price"]
        cand = []
        for ln, d in por_linea.items():
            if ln is None or "Over" not in d or "Under" not in d:
                continue
            pj = _justas(d)
            if pj:
                cand.append((abs(pj["Over"] - 0.5), ln, pj, d))
        filas = []
        for _, ln, pj, d in sorted(cand)[:LINEAS]:
            for lado, txt in (("Over", "Más de"), ("Under", "Menos de")):
                ofertas = [(x["price"], b["title"]) for b in blandas if (mb := mk(b, key))
                           for x in mb["outcomes"] if x["name"] == lado and x.get("point") == ln]
                filas.append(dict(_fila(f"{txt} {ln:g} {unidad}", pj[lado], ofertas, d[lado]), linea=ln, k=nombre, lado=lado[0].lower()))
        if filas:
            sal[nombre] = sorted(filas, key=lambda f: (f["linea"], f["sel"]))
    return sal or None


def analizar_eeuu(ev, local, visita):
    """Total por equipo, total y hándicap de 1.ª mitad (NFL), total y ganador del 1.er periodo (NHL)."""
    libros = ev.get("bookmakers", [])
    pin = next((b for b in libros if b["key"] == P.SHARP), None)
    if not pin:
        return None
    blandas = [b for b in libros if b["key"] not in P.NO_BLANDAS]

    def mk(b, key):
        return next((m for m in b.get("markets", []) if m["key"] == key), None)
    sal = {}
    # totales (1.ª mitad / 1.er periodo): alta/baja por línea
    for key, nombre, txt in (("totals_h1", "h1tot", "1.ª mitad"), ("totals_p1", "p1tot", "1.er periodo")):
        m = mk(pin, key)
        if not m:
            continue
        por = {}
        for o in m["outcomes"]:
            por.setdefault(o.get("point"), {})[o["name"]] = o["price"]
        filas = []
        for ln, d in por.items():
            if ln is None or "Over" not in d or "Under" not in d:
                continue
            pj = _justas(d)
            for lado, t in (("Over", "Más de"), ("Under", "Menos de")):
                ofertas = [(x["price"], b["title"]) for b in blandas if (mb := mk(b, key)) for x in mb["outcomes"]
                           if x["name"] == lado and x.get("point") == ln]
                filas.append(dict(_fila(f"{t} {ln:g} ({txt})", pj[lado], ofertas, d[lado]), linea=ln, k=nombre, lado=lado[0].lower()))
        if filas:
            sal[nombre] = filas
    # total por equipo
    m = mk(pin, "team_totals")
    if m:
        por = {}
        for o in m["outcomes"]:
            por.setdefault((o.get("description"), o.get("point")), {})[o["name"]] = o["price"]
        filas = []
        for (eq, ln), d in por.items():
            if ln is None or "Over" not in d or "Under" not in d:
                continue
            pj = _justas(d)
            for lado, t in (("Over", "más de"), ("Under", "menos de")):
                ofertas = [(x["price"], b["title"]) for b in blandas if (mb := mk(b, "team_totals")) for x in mb["outcomes"]
                           if x["name"] == lado and x.get("point") == ln and x.get("description") == eq]
                filas.append(dict(_fila(f"{eq}: {t} {ln:g}", pj[lado], ofertas, d[lado]), linea=ln, k="tt", eq=eq, lado=lado[0].lower()))
        if filas:
            sal["tt"] = filas
    # hándicap de 1.ª mitad y ganador del 1.er periodo
    for key, nombre, txt in (("spreads_h1", "h1hcp", "1.ª mitad"), ("h2h_p1", "p1ml", "1.er periodo")):
        m = mk(pin, key)
        if not m:
            continue
        pj = _justas({(o["name"], o.get("point")): o["price"] for o in m["outcomes"]})
        if not pj:
            continue
        filas = []
        for o in m["outcomes"]:
            n, pt = o["name"], o.get("point")
            ofertas = [(x["price"], b["title"]) for b in blandas if (mb := mk(b, key)) for x in mb["outcomes"]
                       if x["name"] == n and x.get("point") == pt]
            sel = ("Empate" if n == "Draw" else n) + (f" {pt:+g}" if pt is not None else "") + f" ({txt})"
            filas.append(dict(_fila(sel, pj[(n, pt)], ofertas, o["price"]), k=nombre, eq=n, punto=pt))
        sal[nombre] = filas
    return sal or None


HIST = os.path.join(P.DATOS, "mercados_extra_hist.json")
EV_MIN = 0.03


def registrar(ps):
    """Prueba en vivo sin dinero: cada opción con 3 % o más de valor contra Pinnacle queda registrada a la cuota de la
    foto; analisis_juego.py la califica con el resultado. Así se sabrá si estos mercados sirven como pick."""
    h = P.leer(HIST, {"filas": {}})
    filas = h.setdefault("filas", {})
    for ev_id, v in ps.items():
        for k, xs in (v.get("mercados") or {}).items():
            for f in xs:
                if f.get("ev") is None or f["ev"] < EV_MIN or f["ev"] > 0.25 or not f.get("mejor"):
                    continue
                fid = f"{ev_id}|{k}|{f['sel']}"
                if fid in filas:
                    continue
                filas[fid] = dict(f, id=fid, evento=ev_id, deporte=v.get("deporte") or "Fútbol", local=v["local"],
                                  visita=v["visita"], inicio=v["inicio"], t=v.get("t"), mercado=k, resultado="PENDIENTE")
    with open(HIST, "w", encoding="utf-8") as fh:
        json.dump(h, fh, ensure_ascii=False, separators=(",", ":"))


def correr(clave, ligas, ahora=None):
    ahora = ahora or datetime.now(timezone.utc)
    doc = P.leer(SALIDA, {"partidos": {}})
    ps = {k: v for k, v in doc.get("partidos", {}).items()
          if datetime.fromisoformat(v["inicio"]) > ahora - timedelta(days=2)}
    hoy = ahora.astimezone(P.CARACAS).date().isoformat()
    gastado = doc.get("gastado", {}).get(hoy, 0) if isinstance(doc.get("gastado"), dict) else 0
    restantes = None
    for l in ligas:
        if l.get("deporte") != "Fútbol" and l.get("deporte") not in EEUU:
            continue
        futbol = l.get("deporte") == "Fútbol"
        for p in l.get("partidos", []):
            ini = datetime.fromisoformat(p["inicio"])
            if p.get("id") in ps or not (ahora < ini <= ahora + timedelta(hours=HORAS)):
                continue
            if gastado >= TOPE_DIA:
                print("mercados extra: tope diario alcanzado")
                break
            try:
                ev, info = P.api(f"/sports/{l['clave']}/events/{p['id']}/odds", clave,
                                 **({"regions": P.REGIONES} if futbol else {"bookmakers": CASAS_EEUU}),
                                 markets=MERCADOS if futbol else EEUU[l["deporte"]], oddsFormat="decimal")
            except Exception as e:  # noqa: BLE001
                print("mercados extra:", p.get("local"), type(e).__name__, e)
                continue
            gastado += int(float(info.get("x-requests-last") or 0))
            restantes = info.get("x-requests-remaining")
            ld = {x.get("clave"): x.get("p") for x in p.get("lados", [])}
            p1x2 = (ld.get(p["local"]), ld.get("Draw"), ld.get(p["visita"]))
            a = (analizar(ev, p["local"], p["visita"], p1x2 if None not in p1x2 else None) if futbol
                 else analizar_eeuu(ev, p["local"], p["visita"]))
            ps[p["id"]] = {"local": p["local"], "visita": p["visita"], "inicio": p["inicio"], "deporte": l.get("deporte"),
                           "t": ahora.astimezone(P.CARACAS).isoformat(timespec="minutes"), "mercados": a or {}}
            if restantes is not None and float(restantes) < P.RESERVA_CREDITOS:
                break
    registrar(ps)
    out = {"generado": ahora.astimezone(P.CARACAS).isoformat(timespec="minutes"), "gastado": {hoy: gastado},
           "creditos_restantes": restantes, "partidos": ps}
    with open(SALIDA, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print("mercados extra:", sum(1 for v in ps.values() if v["mercados"]), "partidos con datos | créditos hoy", gastado)
