"""Vigilante de precios: cuotas de Pinnacle y de casas blandas (The Odds API) para ligas elegidas.

Por cada partido publica el pronóstico (probabilidad justa de Pinnacle, sin margen), la cuota justa, la cuota mínima
que tendría que pagar tu casa para que valga la pena (justa x (1 + VENTAJA)) y los picks de valor: casas blandas que pagan
VENTAJA o más sobre el precio justo de Pinnacle. Guarda cada pick, toma la última foto antes del partido como cierre
(CLV) y lo califica con los marcadores de The Odds API.

Uso:  python herramientas/precios.py sondeo      (ver créditos y casas disponibles; gasta 2 créditos)
      python herramientas/precios.py cierre      (solo ligas con partidos en la próxima hora y media: precio de cierre)
      python herramientas/precios.py             (corrida normal)
Escribe datos/precios.json y datos/precios_historial.json.
"""
import json
import os
import sys
import urllib.parse
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(__file__))
from actualizar import bajar, CARACAS, DATOS  # noqa: E402

API = "https://api.the-odds-api.com/v4"
VENTAJA = 0.04
VENTAJA_MAX = 0.15
# «Valor probado» (desde el 25-nov-2026): probabilidad de 25 % a 45 % y la casa paga 3 % o más sobre el precio justo.
# En 7 temporadas de 22 ligas de fútbol (football-data, mejor cuota contra Pinnacle de apertura sin margen por el
# método de potencia) ese tramo dio ROI de +4,0 % en 3.841 apuestas; los batacazos de menos de 12 % perdieron.
VENTAJA_VP = 0.03
PROB_VP = 0.25
# deporte en The Odds API -> (nombre en la página, deporte de la página, mercados)
LIGAS = {
    "soccer_uefa_champs_league": ("Champions League", "Fútbol", "h2h,totals"),
    "soccer_epl": ("Inglaterra · Premier League", "Fútbol", "h2h,totals"),
    "soccer_spain_la_liga": ("España · LaLiga", "Fútbol", "h2h,totals"),
    "soccer_germany_bundesliga": ("Alemania · Bundesliga", "Fútbol", "h2h,totals"),
    "soccer_italy_serie_a": ("Italia · Serie A", "Fútbol", "h2h,totals"),
    "soccer_france_ligue_one": ("Francia · Ligue 1", "Fútbol", "h2h,totals"),
    "soccer_greece_super_league": ("Grecia · Super League", "Fútbol", "h2h,totals"),
    "soccer_netherlands_eredivisie": ("Países Bajos · Eredivisie", "Fútbol", "h2h,totals"),
    "soccer_spain_segunda_division": ("España · LaLiga 2", "Fútbol", "h2h,totals"),
    "soccer_germany_bundesliga2": ("Alemania · 2. Bundesliga", "Fútbol", "h2h,totals"),
    # Desde el 26-nov: ligas donde el estudio de 7 temporadas (football-data) vio más veces la mejor cuota
    # por encima del precio justo de Pinnacle con ROI positivo (estudios/ligas del repo motores).
    "soccer_argentina_primera_division": ("Argentina · Liga Profesional", "Fútbol", "h2h,totals"),
    "soccer_brazil_campeonato": ("Brasil · Serie A", "Fútbol", "h2h,totals"),
    "soccer_england_league2": ("Inglaterra · League Two", "Fútbol", "h2h,totals"),
    "soccer_belgium_first_div": ("Bélgica · Pro League", "Fútbol", "h2h,totals"),
    "soccer_austria_bundesliga": ("Austria · Bundesliga", "Fútbol", "h2h,totals"),
    "soccer_italy_serie_b": ("Italia · Serie B", "Fútbol", "h2h,totals"),
    "soccer_denmark_superliga": ("Dinamarca · Superliga", "Fútbol", "h2h,totals"),
    "soccer_mexico_ligamx": ("México · Liga MX", "Fútbol", "h2h,totals"),
    "soccer_japan_j_league": ("Japón · J1 League", "Fútbol", "h2h,totals"),
    "soccer_efl_champ": ("Inglaterra · Championship", "Fútbol", "h2h,totals"),
    # desde el 29-nov (plan 20K): más ligas; las 7 primeras con motor (football-data), las demás solo precio
    "soccer_turkey_super_league": ("Turquía · Süper Lig", "Fútbol", "h2h,totals"),
    "soccer_portugal_primeira_liga": ("Portugal · Primeira Liga", "Fútbol", "h2h,totals"),
    "soccer_spl": ("Escocia · Premiership", "Fútbol", "h2h,totals"),
    "soccer_england_league1": ("Inglaterra · League One", "Fútbol", "h2h,totals"),
    "soccer_france_ligue_two": ("Francia · Ligue 2", "Fútbol", "h2h,totals"),
    "soccer_switzerland_superleague": ("Suiza · Super League", "Fútbol", "h2h,totals"),
    "soccer_saudi_arabia_pro_league": ("Arabia Saudita · Pro League", "Fútbol", "h2h,totals"),
    "soccer_australia_aleague": ("Australia · A-League", "Fútbol", "h2h,totals"),   # 1-ene-2027: TriunfoBet y Pinnacle la tienen
    "soccer_uefa_europa_league": ("Europa League", "Fútbol", "h2h,totals"),
    "soccer_uefa_europa_conference_league": ("Conference League", "Fútbol", "h2h,totals"),
    "soccer_fa_cup": ("Inglaterra · FA Cup", "Fútbol", "h2h,totals"),
    "soccer_spain_copa_del_rey": ("España · Copa del Rey", "Fútbol", "h2h,totals"),
    "soccer_germany_dfb_pokal": ("Alemania · DFB-Pokal", "Fútbol", "h2h,totals"),
    "soccer_england_efl_cup": ("Inglaterra · EFL Cup", "Fútbol", "h2h,totals"),
    "soccer_italy_coppa_italia": ("Italia · Coppa Italia", "Fútbol", "h2h,totals"),
    "soccer_france_coupe_de_france": ("Francia · Coupe de France", "Fútbol", "h2h,totals"),   # 1-dic: pedido del usuario, solo precio
    # desde el 29-nov (plan 20K): EE. UU. con hándicap y total de Pinnacle; la NBA entra también
    "basketball_nba": ("NBA", "NBA", "h2h,spreads,totals"),
    "basketball_ncaab": ("NCAAB", "NCAAB", "h2h,spreads,totals"),
    "icehockey_nhl": ("NHL", "NHL", "h2h,spreads,totals"),
    "americanfootball_nfl": ("NFL", "NFL", "h2h,spreads,totals"),
    "americanfootball_ncaaf": ("NCAAF", "NCAAF", "h2h,spreads,totals"),
}
# Las cuotas de una liga solo se piden (1 crédito) si tiene partidos en las próximas HORAS_PEDIR horas; la lista de
# partidos (/events) es gratis. Así se pueden seguir muchas ligas sin gastar créditos en días sin juegos.
HORAS_PEDIR = 36
SIN_ESPN = ("soccer_switzerland_superleague",)   # ESPN no publica sus marcadores
# 15-dic: NFL y NCAAF juegan una vez por semana: se piden y se guardan los de los próximos 8 días
SEMANALES = {"americanfootball_nfl", "americanfootball_ncaaf"}
HORAS_SEMANA = 8 * 24
# Si quedan menos créditos que esto, el vigilante se detiene para no dejar sin cuotas a la cartelera automática.
RESERVA_CREDITOS = 300   # plan 20K: reserva para la cartelera automática de NBA (misma clave)
SHARP = "pinnacle"
REGIONES = "eu"
NO_BLANDAS = {"pinnacle", "everygame", "gtbets", "betfair_ex_eu", "betfair_ex_uk", "betfair_ex_au", "smarkets", "matchbook", "betonlineag", "lowvig"}
PROB_MIN = 0.45
HORAS = 96
HIST = os.path.join(DATOS, "precios_historial.json")
# Movimiento del mercado: la primera probabilidad de Pinnacle que vimos de cada partido contra la de ahora.
# Pinnacle mueve su línea cuando entra dinero fuerte (apostadores profesionales), así que el movimiento
# es la mejor pista gratuita de hacia dónde va ese dinero.
MOV = os.path.join(DATOS, "movimientos.json")
SALIDA = os.path.join(DATOS, "precios.json")


def clave_odds():
    cid, sec, rt = (os.environ.get(k) for k in ("GDRIVE_CLIENT_ID", "GDRIVE_CLIENT_SECRET", "GDRIVE_REFRESH_TOKEN"))
    tok = json.loads(bajar("https://oauth2.googleapis.com/token", datos={
        "client_id": cid, "client_secret": sec, "refresh_token": rt, "grant_type": "refresh_token"}))["access_token"]
    h = {"Authorization": f"Bearer {tok}"}

    def listar(q):
        url = "https://www.googleapis.com/drive/v3/files?" + urllib.parse.urlencode(
            {"q": q, "fields": "files(id,name)", "pageSize": 10})
        return json.loads(bajar(url, headers=h))["files"]

    cm = listar("name = 'CENTRO_MANDO' and 'root' in parents and mimeType = 'application/vnd.google-apps.folder' and trashed = false")
    cf = listar(f"name = 'config' and '{cm[0]['id']}' in parents and trashed = false")
    k = listar(f"name = 'odds_api_key.txt' and '{cf[0]['id']}' in parents and trashed = false")
    return bajar(f"https://www.googleapis.com/drive/v3/files/{k[0]['id']}?alt=media", headers=h).decode().strip()


def api(ruta, clave, **params):
    from curl_cffi import requests as creq
    params["apiKey"] = clave
    r = creq.get(f"{API}{ruta}?" + urllib.parse.urlencode(params), timeout=40)
    info = {k: r.headers.get(k) for k in ("x-requests-remaining", "x-requests-used", "x-requests-last")}
    if r.status_code != 200:
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:200]}")
    return r.json(), info


def sondeo():
    clave = clave_odds()
    deportes, info = api("/sports", clave, all="true")
    claves = {d["key"] for d in deportes}
    print("créditos:", info)
    for k in LIGAS:
        print(k, "OK" if k in claves else "NO ESTÁ")
    datos, info = api("/sports/soccer_greece_super_league/odds", clave, regions=REGIONES, markets="h2h", oddsFormat="decimal")
    print("créditos tras una llamada:", info)
    casas = sorted({b["key"] for e in datos for b in e["bookmakers"]})
    print("partidos:", len(datos), "casas:", casas)
    datos, info = api("/sports/basketball_ncaab/odds", clave, regions=REGIONES, markets="h2h", oddsFormat="decimal")
    print("NCAAB partidos:", len(datos), "con pinnacle:", sum(any(b["key"] == SHARP for b in e["bookmakers"]) for e in datos),
          "casas:", sorted({b["key"] for e in datos for b in e["bookmakers"]}), info)


def am(dec):
    if dec is None or dec <= 1:
        return None
    return round((dec - 1) * 100) if dec >= 2 else round(-100 / (dec - 1))


def leer(path, defecto):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defecto


def sin_margen(inv):
    """Probabilidad justa por el método de potencia: p_i = (1/cuota_i)^k con k tal que sumen 1. A diferencia del
    reparto proporcional, no le regala probabilidad a los batacazos (sesgo favorito-batacazo)."""
    lo, hi = 1.0, 3.0
    for _ in range(60):
        k = (lo + hi) / 2
        if sum(v ** k for v in inv.values()) > 1:
            lo = k
        else:
            hi = k
    k = (lo + hi) / 2
    tot = sum(v ** k for v in inv.values())
    return {n: v ** k / tot for n, v in inv.items()}


def _hace(t, ahora):
    try:
        return (ahora - datetime.fromisoformat(str(t).replace("Z", "+00:00"))).total_seconds()
    except ValueError:
        return None


def horas_reales(pin):
    """25-dic (auditoría): a qué hora vio The Odds API cada precio de Pinnacle. Si Pinnacle suspende el mercado, este reloj se
    para aunque el precio viejo siga llegando unos 15 minutos; por eso no vale la hora en que se bajó."""
    out = {}
    for q, k in (("ml", "h2h"), ("hcp", "spreads"), ("tot", "totals")):
        t = next((m.get("last_update") or pin.get("last_update") for m in pin["markets"] if m["key"] == k), None)
        if t:
            out[q] = datetime.fromisoformat(t.replace("Z", "+00:00")).astimezone(CARACAS).isoformat(timespec="seconds")
    return out


CASAS_MIN = 5          # con menos casas no hay consenso
FRESCA = 240           # segundos: la cuota de la casa tiene que ser de ahora


def consenso(e, ahora, vias, tot=None, hcp=None):
    """Probabilidad sin margen de las otras casas (la mediana), en los mismos mercados y líneas que Pinnacle: segunda opinión
    para saber si el precio de Pinnacle va atrasado. Solo cuotas recién vistas, de 5 casas o más."""
    from statistics import median
    V = {}
    for b in e["bookmakers"]:
        if b["key"] == SHARP:
            continue
        for m in b["markets"]:
            h = _hace(m.get("last_update") or b.get("last_update"), ahora)
            if h is None or h > FRESCA:
                continue
            os_ = [o for o in m["outcomes"] if o.get("price", 0) > 1]
            if m["key"] == "h2h":
                q = {o["name"]: 1 / o["price"] for o in os_}
                if len(q) >= 2:
                    V.setdefault(("ml", len(q)), []).append(sin_margen(q))
            elif m["key"] == "spreads" and hcp is not None:
                q = {o["name"]: 1 / o["price"] for o in os_ if o.get("point") is not None and float(o["point"]) == (hcp if o["name"] == e["home_team"] else -hcp)}
                if len(q) == 2:
                    V.setdefault("hcp", []).append(sin_margen(q)[e["home_team"]])
            elif m["key"] == "totals" and tot is not None:
                q = {o["name"]: 1 / o["price"] for o in os_ if o.get("point") is not None and float(o["point"]) == tot}
                if len(q) == 2 and "Over" in q:
                    V.setdefault("tot", []).append(sin_margen(q)["Over"])
    out = {}
    xs = [x for x in V.get(("ml", len(vias))) or [] if set(x) == set(vias)]
    if vias and len(xs) >= CASAS_MIN:
        out["ml"] = {k: round(median(x[k] for x in xs), 4) for k in vias}
    for q in ("hcp", "tot"):
        if len(V.get(q) or []) >= CASAS_MIN:
            out[q] = round(median(V[q]), 4)
    return out


def betfair(e, ahora, vias):
    """Ganador según Betfair Exchange (apostadores contra apostadores, casi sin margen): {clave: prob.} o None. Llega en la misma
    consulta que Pinnacle. Solo si es de ahora y su mercado está vivo (las cuotas suman entre 99 y 104 %)."""
    b = next((b for b in e["bookmakers"] if b["key"].startswith("betfair_ex")), None)
    m = next((m for m in (b or {}).get("markets") or [] if m["key"] == "h2h"), None)
    h = _hace(m.get("last_update") or b.get("last_update"), ahora) if m else None
    q = {o["name"]: 1 / o["price"] for o in (m or {}).get("outcomes") or [] if o.get("price", 0) > 1}
    if h is None or h > FRESCA or set(q) != set(vias) or not 0.99 <= sum(q.values()) <= 1.04:
        return None
    return {k: round(v / sum(q.values()), 4) for k, v in q.items()}


def analizar_evento(e, ahora):
    a = _analizar(e, ahora)
    if a:
        pin = next(b for b in e["bookmakers"] if b["key"] == SHARP)
        a["lu"] = horas_reales(pin)
        c = consenso(e, ahora, [l["clave"] for l in a.get("lados") or []], (a.get("tot") or {}).get("linea"), (a.get("hcp") or {}).get("linea"))
        if c:
            a["cons"] = c
        bf = betfair(e, ahora, [l["clave"] for l in a.get("lados") or []])
        if bf:
            a["bf"] = bf
    return a


def _analizar(e, ahora):
    pin = next((b for b in e["bookmakers"] if b["key"] == SHARP), None)
    if pin is None:
        return None
    mk = next((m for m in pin["markets"] if m["key"] == "h2h"), None)
    if mk is None or len(mk["outcomes"]) < 2:
        hc, tt = hcp_evento(e, pin), totales_evento(e, pin)
        if not hc and not tt:
            return None
        inicio = datetime.fromisoformat(e["commence_time"].replace("Z", "+00:00"))
        return dict(id=e["id"], inicio=inicio.astimezone(CARACAS).isoformat(timespec="minutes"), local=e["home_team"],
                    visita=e["away_team"], lados=[], empezado=inicio <= ahora, tot=tt, hcp=hc)
    inv = {o["name"]: 1 / o["price"] for o in mk["outcomes"] if o.get("price", 0) > 1}
    justa = sin_margen(inv)
    blandas = {}
    for b in e["bookmakers"]:
        if b["key"] in NO_BLANDAS:
            continue
        m = next((m for m in b["markets"] if m["key"] == "h2h"), None)
        if not m:
            continue
        # Mismo mercado que Pinnacle: en hockey algunas casas dan a 3 vías (90 minutos con empate) y su cuota
        # de cada equipo no es comparable con la de Pinnacle, que incluye la prórroga.
        if len(m["outcomes"]) != len(mk["outcomes"]) or {o["name"] for o in m["outcomes"]} != set(inv):
            continue
        for o in m["outcomes"]:
            blandas.setdefault(o["name"], []).append((o["price"], b["title"]))
    orden = [e["home_team"]] + (["Draw"] if "Draw" in justa else []) + [e["away_team"]]
    lados = []
    for nombre in orden:
        p = justa.get(nombre)
        if p is None:
            continue
        ofertas = sorted(blandas.get(nombre, []), reverse=True)
        mejor, casa = (ofertas[0] if ofertas else (None, None))
        ventaja = mejor * p - 1 if mejor else None
        if ventaja is not None and ventaja > VENTAJA_MAX:  # más que esto es casi siempre un error de la casa o del mercado
            ofertas = [(c, k) for c, k in ofertas if c * p - 1 <= VENTAJA_MAX]
            mejor, casa = (ofertas[0] if ofertas else (None, None))
            ventaja = mejor * p - 1 if mejor else None
        n_valor = sum(1 for c, _ in ofertas if c * p - 1 >= VENTAJA)
        tipo = ""
        if ventaja is not None and ventaja >= VENTAJA and p >= PROB_MIN:
            tipo = "PICK CONFIABLE"
        elif ventaja is not None and ventaja >= VENTAJA_VP and PROB_VP <= p < PROB_MIN:
            tipo = "VALOR PROBADO"
        elif ventaja is not None and ventaja >= VENTAJA:
            tipo = "VALOR SIN CONFIANZA"
        lados.append(dict(nombre="Empate" if nombre == "Draw" else nombre, clave=nombre, p=round(p, 4),
                          justa=am(1 / p), minima=am((1 / p) * (1 + VENTAJA)), minima_vp=am((1 / p) * (1 + VENTAJA_VP)),
                          mejor=am(mejor) if mejor else None, casa=casa, ventaja=round(ventaja, 4) if ventaja is not None else None,
                          casas_con_valor=n_valor, casas=len(ofertas), tipo=tipo))
    inicio = datetime.fromisoformat(e["commence_time"].replace("Z", "+00:00"))
    return dict(id=e["id"], inicio=inicio.astimezone(CARACAS).isoformat(timespec="minutes"), local=e["home_team"],
                visita=e["away_team"], lados=lados, empezado=inicio <= ahora, tot=totales_evento(e, pin), hcp=hcp_evento(e, pin))


def hcp_evento(e, pin):
    """Hándicap con la línea de Pinnacle (punto del local): probabilidad justa de que cubra el local y la mejor casa
    blanda con esa MISMA línea para cada lado."""
    mk = next((m for m in pin["markets"] if m["key"] == "spreads"), None)
    if not mk:
        return None
    o = {x["name"]: x for x in mk["outcomes"] if x.get("point") is not None and x.get("price", 0) > 1}
    hl, hv = o.get(e["home_team"]), o.get(e["away_team"])
    if not hl or not hv or float(hl["point"]) != -float(hv["point"]):
        return None
    pt = float(hl["point"])
    justa = sin_margen({"l": 1 / hl["price"], "v": 1 / hv["price"]})
    out = {"linea": pt, "p_local": round(justa["l"], 4)}
    for lado, nombre, punto in (("local", e["home_team"], pt), ("visita", e["away_team"], -pt)):
        ofertas = []
        for b in e["bookmakers"]:
            if b["key"] in NO_BLANDAS:
                continue
            m = next((m for m in b["markets"] if m["key"] == "spreads"), None)
            for x in (m or {}).get("outcomes", []):
                if x["name"] == nombre and x.get("point") is not None and float(x["point"]) == punto and x.get("price", 0) > 1:
                    ofertas.append((x["price"], b["title"]))
        p = justa["l" if lado == "local" else "v"]
        ofertas = [(c, k) for c, k in sorted(ofertas, reverse=True) if c * p - 1 <= VENTAJA_MAX]
        if ofertas:
            out[lado] = {"cuota": ofertas[0][0], "casa": ofertas[0][1], "ventaja": round(ofertas[0][0] * p - 1, 4)}
    return out


def totales_evento(e, pin):
    """Total (más/menos) con la línea de Pinnacle: probabilidad justa sin margen y la mejor casa blanda con esa MISMA
    línea. Desde el 29-nov (plan 20K): fútbol (goles) y EE. UU./NBA (puntos, goles en NHL)."""
    mk = next((m for m in pin["markets"] if m["key"] == "totals"), None)
    if not mk:
        return None
    por_linea = {}
    for o in mk["outcomes"]:
        if o.get("point") is not None and o.get("price", 0) > 1:
            por_linea.setdefault(float(o["point"]), {})[o["name"]] = o["price"]
    # solo líneas .0 y .5: las asiáticas (2.25, 2.75) se pagan por mitades y no se califican igual
    lineas = [l for l, d in por_linea.items() if {"Over", "Under"} <= set(d) and float(l * 2).is_integer()]
    if not lineas:
        return None
    ln = min(lineas, key=lambda l: abs(1 / por_linea[l]["Over"] - 1 / por_linea[l]["Under"]))   # la más pareja = principal
    justa = sin_margen({"Over": 1 / por_linea[ln]["Over"], "Under": 1 / por_linea[ln]["Under"]})
    out = {"linea": ln, "p_over": round(justa["Over"], 4)}
    for lado in ("Over", "Under"):
        ofertas = []
        for b in e["bookmakers"]:
            if b["key"] in NO_BLANDAS:
                continue
            m = next((m for m in b["markets"] if m["key"] == "totals"), None)
            for o in (m or {}).get("outcomes", []):
                if o["name"] == lado and o.get("point") is not None and float(o["point"]) == ln and o.get("price", 0) > 1:
                    ofertas.append((o["price"], b["title"]))
        p = justa[lado]
        ofertas = [(c, k) for c, k in sorted(ofertas, reverse=True) if c * p - 1 <= VENTAJA_MAX]
        if ofertas:
            out[lado.lower()] = {"cuota": ofertas[0][0], "casa": ofertas[0][1], "ventaja": round(ofertas[0][0] * p - 1, 4)}
    return out


def ganador(ev):
    sc = {s["name"]: float(s["score"]) for s in (ev.get("scores") or []) if s.get("score") not in (None, "")}
    if len(sc) < 2 or not ev.get("completed"):
        return None, None
    a, b = ev["home_team"], ev["away_team"]
    marcador = f"{int(sc.get(a, 0))}-{int(sc.get(b, 0))}"
    if sc.get(a) == sc.get(b):
        return "Draw", marcador
    return (a if sc.get(a, 0) > sc.get(b, 0) else b), marcador


def correr(ventana=None):
    """ventana=None: corrida completa (ligas con partidos en HORAS_PEDIR h).
    ventana=h: corrida de cierre: solo ligas con partidos que empiezan en las próximas h horas (precio de cierre fresco
    para el análisis y el CLV); las demás ligas se copian de la corrida anterior."""
    clave = clave_odds()
    ahora = datetime.now(timezone.utc)
    previo = {l["clave"]: l for l in leer(SALIDA, {}).get("ligas", [])}
    hist = leer(HIST, {"picks": []})
    picks = {p["id"]: p for p in hist["picks"]}
    mov = leer(MOV, {})
    mov = {k: v for k, v in mov.items() if datetime.fromisoformat(v["inicio"]) > ahora - timedelta(days=3)}
    ligas, creditos, avisos = [], None, []
    for k, (nombre, deporte, mercados) in LIGAS.items():
        try:
            evs, _ = api(f"/sports/{k}/events", clave)  # gratis
            pronto = [e for e in evs if ahora < datetime.fromisoformat(e["commence_time"].replace("Z", "+00:00"))
                      <= ahora + timedelta(hours=ventana or (HORAS_SEMANA if k in SEMANALES else HORAS_PEDIR))]
            # también si hay un pick guardado por jugar (para su foto de cierre)
            pend = ventana is None and any(p["deporte_api"] == k and p["resultado"] == "PENDIENTE"
                                           and datetime.fromisoformat(p["inicio"]) > ahora for p in picks.values())
            if not pronto and not pend:
                ant = previo.get(k)
                if ventana and ant:   # corrida de cierre: esta liga no se pide, queda como estaba (solo lo que no empezó)
                    ligas.append(dict(ant, partidos=[x for x in ant.get("partidos", []) if datetime.fromisoformat(x["inicio"]) > ahora]))
                else:
                    ligas.append(dict(clave=k, nombre=nombre, deporte=deporte, partidos=[]))
                continue
        except Exception as ex:  # noqa: BLE001
            avisos.append(f"{nombre} (lista de partidos): {ex}")
            continue
        try:
            datos, info = api(f"/sports/{k}/odds", clave, regions=REGIONES, markets=mercados, oddsFormat="decimal")
            creditos = info.get("x-requests-remaining")
        except Exception as ex:  # noqa: BLE001
            avisos.append(f"{nombre}: {ex}")
            continue
        if creditos is not None and float(creditos) < RESERVA_CREDITOS:
            avisos.append(f"Quedan {creditos} créditos de The Odds API: me detuve en {nombre} para guardar la reserva.")
            parar = True
        else:
            parar = False
        partidos = []
        for e in datos:
            inicio = datetime.fromisoformat(e["commence_time"].replace("Z", "+00:00"))
            a = analizar_evento(e, ahora)
            if a is None:
                continue
            # foto de cierre para los picks guardados de este partido (la última antes de empezar)
            if inicio > ahora:
                for l in a["lados"]:
                    pid = f"{e['id']}|{l['clave']}"
                    if pid in picks and picks[pid]["resultado"] == "PENDIENTE":
                        picks[pid]["p_cierre"] = l["p"]
                        picks[pid]["foto_cierre"] = ahora.astimezone(CARACAS).isoformat(timespec="minutes")
                        picks[pid]["clv"] = round(picks[pid]["cuota_dec"] * l["p"] - 1, 4)
            if inicio > ahora + timedelta(hours=HORAS_SEMANA if k in SEMANALES else HORAS) or inicio <= ahora:
                continue
            m = mov.setdefault(e["id"], {"inicio": e["commence_time"], "t0": ahora.isoformat(timespec="minutes"),
                                         "p0": {l["clave"]: l["p"] for l in a["lados"]}})
            m["t"] = ahora.isoformat(timespec="minutes")
            for l in a["lados"]:
                p0 = m["p0"].get(l["clave"])
                if p0 is not None and m["t0"] != m["t"]:
                    l["p_apertura"] = p0
                    l["mov"] = round(l["p"] - p0, 4)
            a["act"] = ahora.astimezone(CARACAS).isoformat(timespec="minutes")   # 21-dic: hora de este precio (pin_fresco.py)
            a["desde"] = datetime.fromisoformat(m["t0"]).astimezone(CARACAS).isoformat(timespec="minutes")
            partidos.append(a)
            for l in a["lados"]:
                pid = f"{e['id']}|{l['clave']}"
                # antes de empezar, un pick guardado toma la clasificación vigente (cambió la regla o la cuota)
                if l["tipo"] and pid in picks and picks[pid]["resultado"] == "PENDIENTE" and picks[pid]["tipo"] != l["tipo"]:
                    dec = (1 + l["ventaja"]) / l["p"]
                    picks[pid].update(tipo=l["tipo"], cuota=l["mejor"], cuota_dec=round(dec, 3), casa=l["casa"],
                                      p_justa=l["p"], ventaja=l["ventaja"])
                if l["tipo"] and pid not in picks:
                    dec = (1 + l["ventaja"]) / l["p"]
                    picks[pid] = dict(id=pid, evento=e["id"], deporte_api=k, liga=nombre, deporte=deporte,
                                      fecha=a["inicio"][:10], inicio=a["inicio"], partido=f"{a['local']} vs {a['visita']}",
                                      seleccion=l["nombre"], clave=l["clave"], cuota=l["mejor"], cuota_dec=round(dec, 3),
                                      casa=l["casa"], p_justa=l["p"], ventaja=l["ventaja"], tipo=l["tipo"],
                                      detectado=ahora.astimezone(CARACAS).isoformat(timespec="minutes"),
                                      p_cierre=l["p"], clv=round(dec * l["p"] - 1, 4), resultado="PENDIENTE",
                                      marcador="", unidades=None)
        partidos.sort(key=lambda x: x["inicio"])
        ligas.append(dict(clave=k, nombre=nombre, deporte=deporte, partidos=partidos))
        if parar:
            break
    # Calificar con marcadores (solo deportes con picks ya jugados hace más de 3 horas)
    # 25-dic: ligas que ESPN no trae: su marcador sale de aquí (2 créditos cuando hay un partido sin resultado) y va a resultados_odds.json
    ruta_ro = os.path.join(DATOS, "resultados_odds.json")
    RO = leer(ruta_ro, {})
    sin_res = set()
    if ventana is None:
        NOM = {LIGAS[k][0]: k for k in SIN_ESPN}
        for x in leer(os.path.join(DATOS, "analisis_historial.json"), {"juegos": []})["juegos"]:
            ini = datetime.fromisoformat(x["inicio"])
            if x.get("liga") in NOM and not x.get("res") and timedelta(hours=2.2) < ahora - ini < timedelta(days=3) \
                    and not any(r["local"] == x["local"] and r["visita"] == x["visita"] and abs((datetime.fromisoformat(r["inicio"].replace("Z", "+00:00")) - ini).total_seconds()) < 43200 for r in RO.values()):
                sin_res.add(NOM[x["liga"]])
    por_calificar = {p["deporte_api"] for p in picks.values() if p["resultado"] == "PENDIENTE"
                     and datetime.fromisoformat(p["inicio"]) < ahora - timedelta(hours=3)} if ventana is None else set()
    for k in sorted(por_calificar | sin_res):
        try:
            evs, info = api(f"/sports/{k}/scores", clave, daysFrom=3)
            creditos = info.get("x-requests-remaining")
        except Exception as ex:  # noqa: BLE001
            avisos.append(f"marcadores {k}: {ex}")
            continue
        res = {ev["id"]: ganador(ev) for ev in evs}
        if k in SIN_ESPN:
            for ev in evs:
                if res[ev["id"]][0]:
                    gl, gv = (int(z) for z in res[ev["id"]][1].split("-"))
                    RO[ev["id"]] = {"deporte": LIGAS[k][1], "liga": LIGAS[k][0], "inicio": ev["commence_time"], "local": ev["home_team"], "visita": ev["away_team"],
                                    "n_local": ev["home_team"], "n_visita": ev["away_team"], "invertido": False, "gl": gl, "gv": gv, "detalle": "FT", "fuente": "The Odds API"}
        for p in picks.values():
            if p["deporte_api"] == k and p["resultado"] == "PENDIENTE" and res.get(p["evento"], (None, None))[0]:
                g, marc = res[p["evento"]]
                p["marcador"] = marc
                p["resultado"] = "GANADO" if g == p["clave"] else "PERDIDO"
                p["unidades"] = round(p["cuota_dec"] - 1, 3) if p["resultado"] == "GANADO" else -1.0
    if RO:
        with open(ruta_ro, "w", encoding="utf-8") as f:
            json.dump(RO, f, ensure_ascii=False, separators=(",", ":"))
    with open(MOV, "w", encoding="utf-8") as f:
        json.dump(mov, f, ensure_ascii=False, separators=(",", ":"))
    lista = sorted(picks.values(), key=lambda p: p["inicio"], reverse=True)
    with open(HIST, "w", encoding="utf-8") as f:
        json.dump({"picks": lista}, f, ensure_ascii=False, indent=0)
    if creditos is None:
        creditos = leer(SALIDA, {}).get("creditos_restantes")
    completa = ahora.astimezone(CARACAS).isoformat(timespec="minutes") if ventana is None else leer(SALIDA, {}).get("completa")
    doc = dict(completa=completa, generado=ahora.astimezone(CARACAS).isoformat(timespec="minutes"), ventaja=VENTAJA, prob_min=PROB_MIN,
               creditos_restantes=creditos, avisos=avisos, ligas=ligas, picks=lista[:400])
    with open(SALIDA, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    # otros mercados de fútbol (doble oportunidad, ambos anotan, córners, tarjetas): una vez por partido, 3 h antes
    try:
        import mercados_extra
        mercados_extra.correr(clave, ligas, ahora)
    except Exception as ex:  # noqa: BLE001
        print("mercados extra:", type(ex).__name__, ex)
    print("créditos restantes:", creditos, "| ligas:", [(l["nombre"], len(l["partidos"])) for l in ligas],
          "| picks guardados:", len(lista), "| avisos:", avisos)


def revisar_ligas():
    """Sin gastar créditos (/sports y /events son gratis): ¿existe cada liga y cuántos partidos tiene pronto?"""
    clave = clave_odds()
    ahora = datetime.now(timezone.utc)
    activos, info = api("/sports", clave)
    activos = {d["key"] for d in activos}
    print("créditos:", info)
    for k, (nombre, _, _) in LIGAS.items():
        if k not in activos:
            print(f"{nombre:34s} {k:38s} NO ACTIVA HOY")
            continue
        evs, _ = api(f"/sports/{k}/events", clave)
        t = [datetime.fromisoformat(e["commence_time"].replace("Z", "+00:00")) for e in evs]
        print(f"{nombre:34s} {k:38s} {sum(ahora < x <= ahora + timedelta(hours=HORAS_PEDIR) for x in t):3d} en {HORAS_PEDIR} h"
              f" | {sum(ahora < x <= ahora + timedelta(days=7) for x in t):3d} en 7 días")


if __name__ == "__main__":
    if sys.argv[1:] == ["sondeo"]:
        sondeo()
    elif sys.argv[1:] == ["cierre"]:
        correr(ventana=1.5)
    elif sys.argv[1:] == ["ligas"]:
        revisar_ligas()
    else:
        correr()
