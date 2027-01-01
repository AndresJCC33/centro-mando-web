"""Parley recomendado del Radar (1-ene-2027, pedido de Andrés): un ticket de 2 o 3 juegos con las cuotas de TriunfoBet.

NO es un pick: no avisa, no va al historial ni al rendimiento. Solo se guardan los tickets de hoy (y los de ayer que sigan en juego).

Cómo se elige cada juego
- Ganador, sin empate, doble oportunidad, hándicap, altas y bajas o ambos marcan, con la misma línea en Pinnacle: de ahí sale la probabilidad.
- El motor tiene que estar de acuerdo: no darle más de 6 puntos menos que el mercado.
- TriunfoBet no puede pagar más de 4,5 % por debajo del precio justo (en un parley el margen de cada juego se multiplica).
- Sin bajas importantes de ese lado (la misma regla de los picks). Una sola apuesta por juego. NCAAB no entra (está en prueba).
Medido en 2.576 juegos propios (26-nov a 1-ene): los favoritos de 65 a 92 % ganaron lo que decía el mercado (76 %), y cuando el motor
estaba de acuerdo un poco más, sin que se pueda asegurar. O sea: la probabilidad del ticket es buena, pero no hay ventaja probada.

En altas, bajas y hándicap el motor NO suma puntos: en esos mismos juegos acertó cerca de la mitad aunque decía 60 % (NBA altas y bajas 48 % de 182,
NCAAB 51 % de 903). Solo se usa para no ir en contra de él; entre ellas se elige la que TriunfoBet paga mejor.

En «Todos», un ticket nuevo no lleva juegos de otro que ya empezó ese día (Andrés, 17:31: se veía el mismo juego en cuatro tickets).
El ticket no cambia en cada corrida: se cambia solo si un juego deja de cumplir o si aparece otro bastante mejor con tiempo de sobra.
"""
import itertools
import json
import os
from datetime import datetime, timedelta, timezone

import beisbol

DATOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "datos")
CARACAS = timezone(timedelta(hours=-4))
GRUPOS = {"Básquet": ("NBA",), "NBA": ("NBA",), "Béisbol": ("LVBP", "LIDOM", "LMP", "MLB"), "LVBP": ("LVBP",), "LIDOM": ("LIDOM",),
          "LMP": ("LMP",), "MLB": ("MLB",), "Fútbol": ("Fútbol",), "Americano": ("NFL", "NCAAF"), "NFL": ("NFL",), "NCAAF": ("NCAAF",), "NHL": ("NHL",)}
FUERA = {"NCAAB"}
EV_JUEGO, DIF_MOTOR, EV_TICKET = -0.045, 0.06, -0.08
# tipo: (probabilidad de cada juego, cuota total, probabilidad mínima del ticket, cuántos juegos)
TIPOS = {"probable": ((0.70, 0.89), (1.35, 1.95), 0.55, (2, 3)), "paga": ((0.50, 0.80), (2.50, 6.00), 0.18, (3,)),
         "mixto": ((0.47, 0.80), (2.00, 4.50), 0.22, (2, 3))}
OTRAS = ("tot", "hcp", "ambos")   # el mixto lleva al menos una de estas
LINEA_CERCA = 1.0                # cuánto puede diferir la línea del motor de la de TriunfoBet
MEJOR_POR = 0.02         # otro ticket tiene que ser así de mejor para reemplazar al que ya se mostró
MARGEN_CAMBIO = 45       # minutos: con menos tiempo ya no se cambia por uno mejor
CUOTA_VIEJA = 40         # minutos sin leer TriunfoBet
DIAS = 4


def _ini(s):
    d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=CARACAS)


def _p_otras(g, m, lado, linea):
    ex = g.get("extras") or {}
    if m == "ambos":
        p = ex.get("ambos")
        return None if p is None else p if lado == "si" else 1 - p
    if m == "tot":
        t = g.get("total") or {}
        p = ex.get(f"o{int(linea * 10)}") if g.get("tres") and linea else None
        if p is None and t.get("linea") is not None and t.get("over") is not None and abs(t["linea"] - linea) <= (0 if g.get("tres") else LINEA_CERCA):
            p = t["over"] / ((t["over"] + t["under"]) or 1)
        return None if p is None else p if lado == "o" else 1 - p
    h = g.get("hcp") or {}
    if not h.get("tramos") or h.get("linea") is None or linea is None or abs(h["linea"] - linea) > LINEA_CERCA or h["linea"] * linea < 0:
        return None
    s = lambda c: sum(x["p"] for x in h["tramos"] if x["c"] in c)  # noqa: E731
    l, v = s(("l", "vc")), s(("v", "lc"))     # la línea es la del local: cubre si gana por más o pierde por menos
    return (l if lado == "l" else v) / (l + v) if l + v else None


def _p_motor(g, m, lado, linea=None):
    """Lo que le dan los motores (promedio si hay varios) a esa misma apuesta."""
    if m in OTRAS:
        return _p_otras(g, m, lado, linea)
    P = [f["p"] for f in g.get("fuentes") or [] if str(f.get("n")).startswith("Motor") and f.get("p") and f["p"][0] is not None]
    if not P:
        return None
    if g.get("tres"):
        P = [p for p in P if len(p) == 3]
        if not P:
            return None
        l, e, v = (sum(p[i] for p in P) / len(P) for i in range(3))
        if m == "dnb":
            return (l if lado == "l" else v) / (l + v)
        return {"l": l, "e": e, "v": v, "le": l + e, "ev": e + v, "lv": l + v}[lado]
    l = sum(p[0] for p in P) / len(P)
    return l if lado == "l" else 1 - l if lado == "v" else None


def opciones(g, ahora):
    """Las apuestas de un juego que pueden ir en un parley, con su probabilidad y lo que vale meterlas."""
    tb = g.get("tb") or {}
    if g["deporte"] in FUERA or g.get("sin_hora") or g.get("en_juego") or not tb.get("op") or _ini(g["inicio"]) <= ahora:
        return []
    if not tb.get("act") or ahora - _ini(tb["act"]) > timedelta(minutes=CUOTA_VIEJA):
        return []
    out = []
    for o in tb["op"]:
        if o.get("m") not in ("ml", "dnb", "dc", *OTRAS) or (g["deporte"] == "NHL" and o["m"] == "tot") or o.get("lado") == "e" or o.get("cmp") != "=" or o.get("viejo") or o.get("ev") is None:
            continue
        if any((g.get("bajas_graves") or {}).get(k) for k in "lv" if k in o["lado"] and o["lado"] != "lv"):
            continue
        p = (1 + o["ev"]) / o["cuota"]
        mot = _p_motor(g, o["m"], o["lado"], o.get("linea"))
        if mot is None and beisbol.es(g["deporte"]) and o["m"] not in ("hcp", "ambos"):
            mot = p      # en la LVBP, LIDOM y LMP el precio justo ya es el del motor
        if mot is None or not 0 < p < 1:
            continue
        dif = 0 if o["m"] in OTRAS else max(-DIF_MOTOR, min(DIF_MOTOR, mot - p))
        out.append({"juego": g["id"], "deporte": g["deporte"], "liga": g["liga"], "inicio": g["inicio"], "local": g["local"], "visita": g["visita"],
                    "meta": {"m": o["m"], "lado": o["lado"], **({"linea": o["linea"]} if o["m"] in ("tot", "hcp") else {})}, "apuesta": o["apuesta"], "cuota": o["cuota"], "p": round(p, 4), "mot": round(mot, 4),
                    "ev": o["ev"], "_s": o["ev"] + 0.25 * dif, "_act": tb["act"]})
    return out


def _sirve(x, tipo, holgura=0.0):
    lo, hi = TIPOS[tipo][0]
    if x["meta"]["m"] not in OTRAS:
        lo = max(lo, 0.50)
    return lo - holgura * 2 <= x["p"] <= hi + holgura * 2 and x["ev"] >= EV_JUEGO - holgura and x["mot"] >= x["p"] - DIF_MOTOR - holgura and x["mot"] >= 0.5


def _total(xs):
    c = p = 1.0
    for x in xs:
        c, p = c * x["cuota"], p * x["p"]
    return c, p


def armar(ops, tipo, evitar=()):
    """El mejor ticket de ese tipo, o None si no hay uno que cumpla."""
    _, (c0, c1), pmin, tam = TIPOS[tipo]
    xs = sorted((x for x in ops if _sirve(x, tipo)), key=lambda x: (-x["_s"], x["juego"], x["apuesta"]))[:36]
    mejor = None
    for n in tam:
        for k in itertools.combinations(xs, n):
            if len({x["juego"] for x in k}) < n or (tipo == "mixto" and not any(x["meta"]["m"] in OTRAS for x in k)):
                continue
            c, p = _total(k)
            if not c0 <= c <= c1 or p < pmin or c * p - 1 < EV_TICKET:
                continue
            s = sum(x["_s"] for x in k) - 0.03 * sum(x["juego"] in evitar for x in k)
            if mejor is None or s > mejor[0] + 1e-9:
                mejor = (s, k)
    return mejor


def _ticket(tipo, xs, t, desde=None):
    c, p = _total(xs)
    return {"tipo": tipo, "desde": desde or t, "act": min(x["_act"] for x in xs),   # la hora de las cuotas, no la de la corrida
            "cuota": round(c, 3), "p": round(p, 4), "ev": round(c * p - 1, 4),
            "juegos": [{k: v for k, v in x.items() if k[0] != "_"} for x in sorted(xs, key=lambda x: (x["inicio"], x["juego"]))]}


def _baja(tk, frenos):
    """Por qué salió el ticket anterior, si fue por una baja: «Boston Celtics: no juega Jayson Tatum»."""
    for x in tk["juegos"]:
        for k, eq in (("l", "local"), ("v", "visita")):
            b = (frenos.get(x["juego"]) or {}).get(k) if k in x["meta"]["lado"] and x["meta"]["lado"] != "lv" else None
            if b:
                return f"{x[eq]}: {b[0].split(' (')[0]} no está"
    return None


def _vigente(tk, por_id, ahora):
    """El ticket que ya se mostró, con las cuotas de ahora; None si algún juego dejó de cumplir."""
    xs = []
    for x in tk["juegos"]:
        y = next((o for o in por_id.get(x["juego"], []) if o["meta"] == x["meta"]), None)
        if y is None and timedelta(0) < _ini(x["inicio"]) - ahora <= timedelta(minutes=20):
            y = dict(x, _s=-1, _act=tk["act"])   # a punto de empezar TriunfoBet a veces quita la cuota: se queda con la última
        elif y is None or not _sirve(y, tk["tipo"], 0.02):
            return None
        xs.append(y)
    return sum(x["_s"] for x in xs), xs


def calcular(juegos, previo, ahora, res=None):
    """{'dias': {dia: {grupo: [tickets]}}, 'empezados': [...]} a partir de los juegos con cuota de TriunfoBet."""
    import pick_dale
    t = ahora.astimezone(CARACAS).isoformat(timespec="minutes")
    hoy = ahora.astimezone(CARACAS).date()
    ops = [o for g in juegos for o in opciones(g, ahora)]
    hay_cuotas = bool(ops)
    frenos = {g["id"]: g.get("bajas_graves") or {} for g in juegos}
    empezados = [k for k in (previo.get("empezados") or []) if k["dia"] >= str(hoy - timedelta(days=1))]
    ya = {(k["dia"], k["tipo"], k["desde"]) for k in empezados}
    dias = {}
    for i in range(DIAS):
        dia = str(hoy + timedelta(days=i))
        del_dia = [o for o in ops if str(_ini(o["inicio"]).astimezone(CARACAS).date()) == dia]
        for grupo in ("Todos", *GRUPOS):
            xs = [o for o in del_dia if grupo == "Todos" or o["deporte"] in GRUPOS[grupo]]
            nuevos = [o for o in xs if _ini(o["inicio"]) - ahora > timedelta(minutes=10)]
            por_id = {}
            for o in xs:
                por_id.setdefault(o["juego"], []).append(o)
            antes = {k["tipo"]: k for k in ((previo.get("dias") or {}).get(dia) or {}).get(grupo) or []}
            lista, usados = [], {x["juego"] for k in empezados if k["dia"] == dia for x in k["juegos"]} if grupo == "Todos" else set()
            for tipo in TIPOS:
                v = antes.get(tipo)
                arranco = v and min(_ini(x["inicio"]) for x in v["juegos"]) <= ahora
                if arranco:
                    if grupo == "Todos" and (dia, tipo, v["desde"]) not in ya:
                        empezados.append(dict(v, dia=dia))
                        ya.add((dia, tipo, v["desde"]))
                        usados |= {x["juego"] for x in v["juegos"]}
                    v = None
                if v and not hay_cuotas:   # TriunfoBet no respondió: se deja el que estaba, con su hora
                    lista.append(v)
                    usados |= {x["juego"] for x in v["juegos"]}
                    continue
                baja = _baja(v, frenos) if v else None      # manda sobre todo, aunque falten minutos para el juego
                sigue = _vigente(v, por_id, ahora) if v and not baja else None
                mejor = armar(nuevos, tipo, usados)
                if sigue and mejor and mejor[0] > sigue[0] + MEJOR_POR and min(_ini(x["inicio"]) for x in v["juegos"]) - ahora > timedelta(minutes=MARGEN_CAMBIO):
                    sigue = None
                if sigue:
                    lista.append({**_ticket(tipo, sigue[1], t, v["desde"]), **({"cambio": v["cambio"]} if v.get("cambio") else {})})
                elif mejor:
                    lista.append({**_ticket(tipo, mejor[1], t), **({"cambio": baja} if baja else {})})
                if sigue or mejor:
                    usados |= {x["juego"] for x in lista[-1]["juegos"]}
            if lista:
                dias.setdefault(dia, {})[grupo] = lista
    for k in empezados:   # cómo quedó cada juego del ticket: solo para seguirlo ese día
        for x in k["juegos"]:
            r = (res or {}).get(x["juego"])
            x.pop("r", None)
            if r:
                x["r"] = {"GANADO": "G", "PERDIDO": "P"}.get(pick_dale._calificar(x["meta"], *r), "N")
                x["marcador"] = f"{r[0]}-{r[1]}"
    return {"generado": t, "dias": dias, "empezados": sorted(empezados, key=lambda k: (k["dia"], k["desde"]))[-6:]}


def correr(ahora=None, datos=DATOS, res=None):
    ahora = ahora or datetime.now(timezone.utc)
    leer = lambda f, d: json.load(open(os.path.join(datos, f), encoding="utf-8")) if os.path.exists(os.path.join(datos, f)) else d  # noqa: E731
    try:
        previo = leer("parley.json", {})
    except ValueError:
        previo = {}
    out = calcular(leer("juegos_analisis.json", {"juegos": []})["juegos"], previo, ahora, res)
    with open(os.path.join(datos, "parley.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))
    for dia, gs in out["dias"].items():
        for k in gs.get("Todos", []):
            print(f"parley {dia} {k['tipo']}: {' + '.join(x['apuesta'] for x in k['juegos'])} = {k['cuota']:.2f}, sale {k['p']:.0%}")
    return out


if __name__ == "__main__":
    import pick_dale as _D
    correr(res=_D.resultados()[0])
