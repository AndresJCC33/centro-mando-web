"""«Pick Dale» y «Batacazo» → datos/pick_dale.json (lo de ahora y su historial, calificado).

Pick Dale (cuota 1.70 a 4.00, nada de favoritos a -500):
  · precio: una casa paga entre 3 y 6 % más que la probabilidad justa (Pinnacle), el motor no lo contradice, no hay baja grave
    en ese lado y Pinnacle no se ha movido más de 1 punto en contra desde que apareció;
  · viento: NFL al aire libre con viento pronosticado de 10 a 19 mph (16 a 32 km/h) → baja del total
    (backtest 2010-2026, cuota real de cierre: 55,9 % de aciertos, +8,9 % en 953 juegos);
  · jugador: línea «X o más» de DraftKings donde nuestra probabilidad calibrada le saca ≥ 8 %, en estadísticas con
    buena calibración y jugadores sin bajas; solo puntos y P+R+A (en prueba desde el 29-nov).
Batacazo: valor ≥ 3 % con cuota mayor a 4.00 (sin baja grave en ese lado). Apuesta chica: pierde la mayoría de las veces.

Cada pick se guarda con el primer precio en que apareció y el último antes del juego (CLV) y se califica con el resultado.
"""
import glob
import json
import os
from datetime import datetime, timedelta, timezone

DATOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "datos")
PROPS = os.path.join(os.path.dirname(DATOS), "datos_pickdale")
SALIDA = os.path.join(DATOS, "pick_dale.json")
CARACAS = timezone(timedelta(hours=-4))
EV_MIN, C_MIN, C_MAX = 0.03, 1.70, 4.00
EV_MAX_CTF = 0.06          # 29-nov: en el CTF por precio, valor de 3-6 % ganó y de más de 6 % perdió (dato malo, no ventaja)
STATS_JUG = ("pts", "pra")
BATA_CUOTA_MAX, BATA_EV_MAX = 10.0, 0.15   # 29-nov: cuotas de más de 10 o valor de más de 15 % casi siempre son un dato malo  # 29-nov: solo puntos y P+R+A; asistencias, rebotes y triples fueron mal contra DraftKings
EV_JUG = 0.08
VIENTO = (16.1, 32.2)            # km/h = 10 a 19.9 mph
P_VIENTO = 0.559                 # acierto histórico de la baja con ese viento
GRUPO = {"NBA": "NBA", "NCAAB": "NCAAB", "NHL": "NHL", "NFL": "AMER", "NCAAF": "AMER", "Fútbol": "Fútbol", "LVBP": "LVBP"}
CORTO = {"pts": "puntos", "reb": "rebotes", "ast": "asistencias", "tpm": "triples", "pra": "puntos + rebotes + asistencias",
         "sog": "tiros a puerta", "hpts": "puntos", "sv": "atajadas", "pass_yds": "yardas de pase", "rush_yds": "yardas por tierra",
         "rec_yds": "yardas por recepción", "rec": "recepciones", "pass_td": "TD de pase"}


def _leer(ruta, defecto):
    try:
        return json.load(open(ruta, encoding="utf-8"))
    except (OSError, ValueError):
        return defecto


def _ini(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def _empezo(g, ahora):
    ini = _ini(g["inicio"])
    if g.get("sin_hora"):
        ini = ini.replace(hour=23, minute=59)
    return ini <= ahora


def _calificar(meta, gl, gv, prorroga=False):
    m, lado = meta["m"], meta["lado"]
    if prorroga:  # fútbol que se fue a tiempo extra o penales: a los 90' fue empate; totales y hándicap no se pueden calificar
        if m in ("ml", "1x2"):
            return "GANADO" if lado == "e" else "PERDIDO"
        return "NULO"
    if m in ("ml", "1x2"):
        return "GANADO" if {"l": gl > gv, "v": gl < gv, "e": gl == gv}[lado] else "PERDIDO"
    if m == "hcp":
        d = gl - gv + meta["linea"]
        d = d if lado == "l" else -d
    else:
        d = (gl + gv - meta["linea"]) * (1 if lado == "o" else -1)
    return "GANADO" if d > 0 else "PUSH" if d == 0 else "PERDIDO"


def candidatos(ahora):
    JA = _leer(os.path.join(DATOS, "juegos_analisis.json"), {"juegos": []})
    CL = _leer(os.path.join(DATOS, "clima.json"), {"juegos": {}}).get("juegos", {})
    MK = {(j.get("n_local") or j["local"], j.get("n_visita") or j["visita"]): j for j in _leer(os.path.join(DATOS, "mercado.json"), {"juegos": []})["juegos"]}
    out = []
    for g in JA["juegos"]:
        if g.get("en_juego") or _empezo(g, ahora):
            continue
        base = {"juego": g["id"], "deporte": g["deporte"], "liga": g["liga"], "inicio": g["inicio"], "sin_hora": g.get("sin_hora", False),
                "local": g["local"], "visita": g["visita"]}
        bg = g.get("bajas_graves") or {}
        mk = MK.get((g["local"], g["visita"])) or {}
        # ---- precio
        for o in g.get("valor") or []:
            c, ev, m = o.get("cuota"), o.get("ev"), o.get("meta") or {}
            if not c or ev is None or ev < EV_MIN or m.get("m") not in ("ml", "1x2", "hcp", "tot"):
                continue
            lado = m.get("lado")
            if lado in ("l", "v") and bg.get(lado):
                continue   # baja grave en ese lado
            cat = "dale" if C_MIN <= c <= C_MAX and o.get("motor_ok") and ev < EV_MAX_CTF else "bata" if C_MAX < c <= BATA_CUOTA_MAX and ev <= BATA_EV_MAX else None
            if not cat:
                continue
            pq = [f"{o.get('casa') or 'Una casa'} paga {c:.2f}; el precio justo (80 % Pinnacle y 20 % motor) es {1 / o['p']:.2f}: {ev:+.1%} de valor."]
            if o.get("motor_ok"):
                pq.append("El motor está de acuerdo con ese lado.")
            hacia = mk.get("hacia")
            if hacia and lado in ("l", "v"):
                pq.append("El mercado se viene moviendo hacia este lado." if hacia == lado else "Ojo: el mercado se viene moviendo hacia el otro lado.")
            if cat == "bata":
                pq.append(f"Gana {o['p']:.0%} de las veces: apuesta chica.")
            out.append(dict(base, id=f"{g['id']}|{o['apuesta']}", cat=cat, tipo="precio", apuesta=o["apuesta"], casa=o.get("casa"),
                            cuota=c, p=o["p"], ev=ev, meta=m, por_que=pq))
        # ---- viento (NFL)
        cl = CL.get(f"{g['deporte']}|{g['local']}|{g['visita']}|{g['inicio'][:10]}")
        lt = (g.get("total") or {}).get("linea")
        if g["deporte"] == "NFL" and cl and not cl.get("techado") and lt and VIENTO[0] <= cl["viento"] < VIENTO[1]:
            u = next((o for o in g.get("valor") or [] if (o.get("meta") or {}).get("m") == "tot" and o["meta"].get("lado") == "u"), None)
            if u and u["meta"].get("linea") is not None:
                lt = u["meta"]["linea"]   # la línea de la cuota que se toma (con Pinnacle puede no ser la de ESPN)
            c = u["cuota"] if u else 1.91
            casa = (u or {}).get("casa") or "cuota típica"
            if "nflverse" in casa:
                casa = "línea de mercado"
            extra = ["El motor de puntos no lo ve por sí solo: esta ventaja sale del clima, no del motor."] if u and u.get("p", 1) < 0.5 else []
            out.append(dict(base, id=f"{g['id']}|viento", cat="dale", tipo="viento", apuesta=f"Baja {lt:g}", casa=casa,
                            cuota=c, p=P_VIENTO, ev=round(P_VIENTO * c - 1, 4), meta={"m": "tot", "lado": "u", "linea": lt},
                            por_que=[f"Viento pronosticado de {cl['viento'] / 1.609:.0f} mph (ráfagas de {cl['rafagas'] / 1.609:.0f}) en {cl.get('estadio') or 'el estadio'}.",
                                     "Con viento de 10 a 19 mph la baja acertó 55,9 % desde 2010 (953 juegos, +8,9 % con la cuota real de cierre).",
                                     "Depende del pronóstico: si el viento baja, la ventaja se va."] + extra))
    # un solo pick por precio por juego y tipo (el de más valor): ganador y hándicap del mismo equipo van juntos
    mejor = {}
    for c in out:
        if c["tipo"] != "precio":
            continue
        k = (c["juego"], c["cat"])
        if k not in mejor or c["ev"] > mejor[k]["ev"]:
            mejor[k] = c
    out = [c for c in out if c["tipo"] != "precio" or mejor.get((c["juego"], c["cat"])) is c]
    # y excluyentes entre tipos: si el juego ya es Pick CTF, no sale también como Batacazo
    con_ctf = {c["juego"] for c in out if c["cat"] == "dale"}
    return [c for c in out if not (c["cat"] == "bata" and c["juego"] in con_ctf)]


def candidatos_jugador(ahora):
    JG = _leer(os.path.join(DATOS, "jugadores.json"), {"juegos": [], "calidad": {}})
    cal = JG.get("calidad", {})
    bajas = {(x["id"], b["nombre"]) for x in JG["juegos"] for s in ("l", "v") for b in x[s]["bajas"] if b["sev"] in ("alta", "media")}
    out = []
    for f in sorted(glob.glob(os.path.join(PROPS, "props_*.json")))[-3:]:
        doc = _leer(f, {"juegos": {}})
        for gid, g in doc["juegos"].items():
            if _ini(g["inicio"]) <= ahora:
                continue
            # la captura tiene que ser reciente (precio vigente)
            filas = []
            for clave, l in g["l"].items():
                t, dec, p = l["ultimo"]
                if p is None or not l.get("jugador") or ahora - _ini(t) > timedelta(hours=3):
                    continue
                pid, k, linea = clave.split("|")
                if k not in STATS_JUG:
                    continue
                q = (cal.get(GRUPO.get(g["deporte"], ""), {}) or {}).get(k) or {}
                if q.get("ece") is None or q["ece"] >= 0.05 or (gid, l["jugador"]) in bajas:
                    continue
                ev = p * dec - 1
                # diferencias enormes con la casa casi siempre son un dato malo (no ventaja): se descartan
                if EV_JUG <= ev <= 0.20 and C_MIN <= dec <= C_MAX and abs(p - 1 / dec) <= 0.10:
                    filas.append((ev, clave, l, dec, p, k, float(linea)))
            for ev, clave, l, dec, p, k, linea in sorted(filas, reverse=True)[:1]:   # como mucho 1 por juego
                umbral = int(linea + 0.5)
                out.append({"id": f"J|{gid}|{clave}", "juego": None, "espn": gid, "deporte": g["deporte"], "liga": g["deporte"], "inicio": g["inicio"],
                            "sin_hora": False, "local": g["local"], "visita": g["visita"], "cat": "dale", "tipo": "jugador",
                            "apuesta": f"{l['jugador']}: {umbral} o más {CORTO.get(k, k)}", "casa": "DraftKings", "cuota": dec, "p": p,
                            "ev": round(ev, 4), "meta": {"m": "prop", "clave": clave, "linea": linea},
                            "por_que": [f"Proyección {l['media']:g}; DraftKings paga {dec:.2f} por {umbral}+ y nuestro modelo le da {p:.0%} (justo: {1 / p:.2f}).",
                                        "Estadística con buena calibración en la prueba y jugador sin bajas.",
                                        "En prueba desde el 29-nov: se mide pick por pick en el historial."]})
    out.sort(key=lambda x: -x["ev"])
    return out[:6]


def resultados():
    """{id de tarjeta: (gl, gv)} desde el historial del motor; props: valores reales de la captura."""
    H = {x["id"]: (*x["res"], bool(x.get("prorroga"))) for x in _leer(os.path.join(DATOS, "analisis_historial.json"), {"juegos": []})["juegos"] if x.get("res")}
    P = {}
    for f in sorted(glob.glob(os.path.join(PROPS, "props_*.json")))[-5:]:
        for gid, g in _leer(f, {"juegos": {}})["juegos"].items():
            if g.get("res"):
                for clave, l in g["l"].items():
                    P[f"{gid}|{clave}"] = l.get("real")
    return H, P


HIST_ACTUAL = {}


def _por_que_se_cayo(h, cartas, vivos_por_juego, choque):
    """Explica en palabras por qué un pick vigente dejó de cumplir."""
    if h["tipo"] == "jugador":
        partes = (h.get("meta") or {}).get("clave", "").split("|")
        if len(partes) > 1 and partes[1] not in STATS_JUG:
            return "desde el 29-nov el CTF de jugador solo toma puntos y puntos + rebotes + asistencias"
        return "DraftKings movió o quitó la línea, o el valor salió del rango de 8 a 20 %"
    if h["cat"] == "bata" and (any(x.get("cat") == "dale" for x in vivos_por_juego.get(h.get("juego"), []))
                               or any(x.get("cat") == "dale" and x.get("juego") == h.get("juego") for x in HIST_ACTUAL.values())):
        return "el juego ya es Pick CTF: un juego va en una sola sección"
    if h["cat"] == "bata" and (h["cuota"] > BATA_CUOTA_MAX or h["ev"] > BATA_EV_MAX):
        return "cuota de más de 10 o valor de más de 15 %: casi siempre es un dato malo"
    g = cartas.get(h.get("juego"))
    if not g:
        return "Pinnacle ya no publica ese juego (o no quedan casas con precio), así que salió del análisis"
    if h["tipo"] == "viento":
        return "el pronóstico de viento salió del rango de 10 a 19 mph, o el estadio no está abierto"
    if h.get("juego") in choque:
        return "el viento y el precio se contradicen en el total: no se da ninguno"
    o = next((o for o in g.get("valor") or [] if o.get("apuesta") == h["apuesta"]), None)
    if not o:
        return f"ninguna casa ofrece ya «{h['apuesta']}» con la misma línea que Pinnacle"
    lado = (o.get("meta") or {}).get("lado")
    graves = (g.get("bajas_graves") or {}).get(lado) or []
    otros = [c for c in vivos_por_juego.get(h.get("juego"), []) if c["id"] != h["id"]]
    c0 = h["primero"]["cuota"]
    if o["ev"] < EV_MIN:
        mov = f"la mejor cuota bajó de {c0:.2f} a {o['cuota']:.2f} ({o['casa']})" if o["cuota"] < c0 - 0.005 else f"la cuota sigue en {o['cuota']:.2f} pero el precio justo se movió"
        return f"{mov} y el valor quedó en {o['ev']:+.1%} (hace falta 3 %)"
    if h["cat"] == "dale" and o["ev"] >= EV_MAX_CTF:
        return f"el valor subió a {o['ev']:+.1%}: más de 6 % casi siempre es un dato malo"
    if not o.get("motor_ok"):
        return "el motor dejó de respaldar ese lado"
    if graves:
        return f"baja grave en ese lado: {graves[0]}"
    if not (C_MIN <= o["cuota"] <= C_MAX) and h["cat"] == "dale":
        return f"la cuota ({o['cuota']:.2f}) salió del rango 1.70-4.00"
    if otros:
        return f"otro pick del mismo juego tiene más valor: {otros[0]['apuesta']}"
    return "dejó de cumplir antes del juego"


def correr(ahora=None):
    ahora = ahora or datetime.now(timezone.utc)
    doc = _leer(SALIDA, {"hist": {}})
    hist = doc.get("hist", {})
    # viento: un registro por juego (antes la línea iba en el id y un cambio de línea lo partía en dos); queda el primero
    for k in [k for k in hist if "|viento|" in k]:
        h = hist.pop(k)
        nk = k.rsplit("|", 1)[0]
        if nk not in hist or h["primero"]["t"] < hist[nk]["primero"]["t"]:
            hist[nk] = dict(h, id=nk, estado="vivo" if not _empezo(h, ahora) else h["estado"], resultado=h.get("resultado", "PENDIENTE"))
            hist[nk].pop("motivo", None)
    vivos = candidatos(ahora) + candidatos_jugador(ahora)
    # señales contrarias en el mismo total (viento dice baja y el precio dice alta, o al revés): no se da ninguna
    tots = {}
    for c in vivos:
        if (c.get("meta") or {}).get("m") == "tot":
            tots.setdefault(c["juego"], set()).add(c["meta"]["lado"])
    choque = {j for j, ls in tots.items() if len(ls) > 1}
    vivos = [c for c in vivos if not ((c.get("meta") or {}).get("m") == "tot" and c["juego"] in choque)]
    t = ahora.astimezone(CARACAS).isoformat(timespec="minutes")
    ids = set()
    for c in vivos:
        h = hist.get(c["id"])
        if h and h.get("estado") != "vivo":
            continue
        if h and c["tipo"] != "viento" and c["p"] < h["primero"]["p"] - 0.01:
            # Pinnacle (o el modelo) se movió en contra desde que apareció: se retira
            h.update(estado="retirado", retirado_t=t, motivo=f"el precio justo se movió en contra: la probabilidad pasó de {h['primero']['p']:.0%} a {c['p']:.0%} (más de 1 punto)")
            continue
        ids.add(c["id"])
        ult = {"t": t, "cuota": c["cuota"], "p": c["p"], "ev": c["ev"]}
        if h:
            h.update({k: c[k] for k in ("cuota", "p", "ev", "casa", "por_que")}, ultimo=ult)
            if c["tipo"] == "viento" and c["meta"]["linea"] != h["meta"]["linea"]:
                # se queda la línea con que apareció (es la que se califica); se avisa la de ahora
                h["por_que"] = c["por_que"] + [f"Apareció con la línea en {h['meta']['linea']:g}; ahora está en {c['meta']['linea']:g}. El récord cuenta {h['meta']['linea']:g}."]
        else:
            hist[c["id"]] = dict(c, primero=ult, ultimo=ult, estado="vivo", resultado="PENDIENTE")
    # lo que dejó de cumplir antes de empezar: se retira (no cuenta en el récord), diciendo por qué
    HIST_ACTUAL.clear()
    HIST_ACTUAL.update(hist)
    cartas = {g["id"]: g for g in _leer(os.path.join(DATOS, "juegos_analisis.json"), {}).get("juegos", [])}
    vivos_por_juego = {}
    for c in vivos:
        vivos_por_juego.setdefault(c.get("juego"), []).append(c)
    for k, h in hist.items():
        if h.get("estado") == "vivo" and k not in ids and not _empezo(h, ahora):
            h.update(estado="retirado", motivo=_por_que_se_cayo(h, cartas, vivos_por_juego, choque), retirado_t=t)
        elif h.get("estado") == "retirado" and h.get("motivo", "").startswith(("dejó de cumplir", "el juego salió del análisis")) and not _empezo(h, ahora):
            # los retirados antes de que se guardara la razón: las reglas fijas son seguras; lo demás se dice como «según los precios de ahora»
            m = _por_que_se_cayo(h, cartas, vivos_por_juego, choque)
            fijas = ("el juego ya es Pick CTF", "cuota de más de 10", "desde el 29-nov")
            h["motivo"] = m if m.startswith(fijas) or m.startswith("dejó de cumplir") else f"según los precios de ahora, {m}"
    # al empezar queda congelado; luego se califica
    H, P = resultados()
    for k, h in hist.items():
        if h.get("estado") == "vivo" and _empezo(h, ahora):
            h["estado"] = "jugado"
        # los retirados también se califican cuando se juegan, solo para saber qué habría pasado: nunca cuentan en el récord
        caido = h.get("estado") == "retirado" and _empezo(h, ahora)
        regrado = h.get("juego") in H and H[h["juego"]][2] and "(prórroga)" not in (h.get("marcador") or "")  # calificado antes de la regla de 90'
        if (h.get("estado") != "jugado" and not caido) or (h.get("resultado") not in (None, "PENDIENTE") and not regrado):
            continue
        if h["tipo"] == "jugador":
            clave = f"{h['espn']}|{h['meta']['clave']}"
            if clave in P:
                real = P[clave]
                h["real"] = real
                h["resultado"] = "NULO" if real is None else "GANADO" if real > h["meta"]["linea"] else "PERDIDO"
        elif h["juego"] in H:
            gl, gv, pr = H[h["juego"]]
            h["marcador"] = f"{gl}-{gv}" + (" (prórroga)" if pr else "")
            h["resultado"] = _calificar(h["meta"], gl, gv, pr)
        if h["resultado"] in ("GANADO", "PERDIDO", "PUSH", "NULO"):
            c = h["primero"]["cuota"]   # se toma al primer precio en que apareció
            h["unidades"] = round(c - 1, 3) if h["resultado"] == "GANADO" else -1.0 if h["resultado"] == "PERDIDO" else 0.0
            h["clv"] = round(c * h["ultimo"]["p"] - 1, 4) if h["tipo"] != "viento" else None
    # 60 días
    lim = (ahora - timedelta(days=60)).isoformat()
    hist = {k: v for k, v in hist.items() if v["inicio"] >= lim[:10]}
    ahora_l = [h for h in hist.values() if h.get("estado") == "vivo"]
    ahora_l.sort(key=lambda h: (h["cat"], -h["ev"]))
    out = {"generado": t, "reglas": {"ev_min": EV_MIN, "cuota_min": C_MIN, "cuota_max": C_MAX, "ev_jugador": EV_JUG, "ev_max_ctf": EV_MAX_CTF, "stats_jugador": list(STATS_JUG)},
           "ahora": ahora_l, "hist": hist}
    with open(SALIDA, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"pick dale: {sum(h['cat'] == 'dale' for h in ahora_l)} Pick Dale, {sum(h['cat'] == 'bata' for h in ahora_l)} batacazos ahora | historial {len(hist)}")


if __name__ == "__main__":
    correr()
