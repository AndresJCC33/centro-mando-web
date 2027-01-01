"""«Pick dorado», «Pick CTF», «Batacazo» y «Props» → datos/pick_dale.json (lo de ahora y su historial, calificado).

Desde el 5-dic-2026 (auditoría con backtest) el valor se mide SOLO contra Pinnacle sin margen; el motor no pesa ni se exige.
Pick dorado (en prueba, sin dinero hasta tener 30 picks con CLV positivo): valor de 6 a 15 % contra Pinnacle en la última
  corrida antes del juego (a 2 horas o menos), probabilidad de Pinnacle de 46 % o más, cuota 1.70 a 4.00, sin baja grave en
  ese lado; se toma la cuota de esa corrida. Backtest fútbol 2011-2026 (cierre de Pinnacle, cuota máxima): 2.662 apuestas,
  +9,3 % (IC 90 % +5,9 a +12,6), acierto 53 %, cuota media 2,06, 13 de 15 temporadas positivas; unas 5 por semana.
Pick CTF (cuota 1.70 a 4.00, nada de favoritos a -500):
  · precio: una casa paga entre 3 y 15 % más que la probabilidad justa de Pinnacle, no hay baja grave en ese lado y
    Pinnacle no se ha movido más de 1 punto en contra desde que apareció;
  · viento: NFL al aire libre con viento pronosticado de 10 a 19 mph (16 a 32 km/h) → baja del total
    (backtest 2010-2026, cuota real de cierre: 55,9 % de aciertos, +8,9 % en 953 juegos).
Solo informativos (no cuentan en el encabezado ni se recomiendan): Batacazo (valor de 3 a 15 % con cuota de 4.00 a 10;
  en el histórico de fútbol pierde −7,5 % / −8,9 %) y Props de jugador (DraftKings, «X o más» con 8 % o más según el modelo;
  la regla reproducida con todas las capturas dio −17,7 % en 30 apuestas).
En prueba (desde el 13-dic): la NCAAB, que en vivo no mostró ventaja; sus picks se registran sin aviso y se siguen midiendo.
Totales de NHL: fuera (las casas europeas suelen dar el total a 60 minutos y Pinnacle cuenta la prórroga).

Cada pick se guarda con el primer precio en que apareció y el último antes del juego (CLV) y se califica con el resultado.
"""
import glob
import json
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import beisbol  # noqa: E402

DATOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "datos")
PROPS = os.path.join(os.path.dirname(DATOS), "datos_pickdale")
SALIDA = os.path.join(DATOS, "pick_dale.json")
CARACAS = timezone(timedelta(hours=-4))
EV_MIN, C_MIN, C_MAX = 0.03, 1.70, 4.00
EV_MAX_CTF = 0.15          # 5-dic: con valor puro contra Pinnacle el tope sube de 6 a 15 % (el 6 % venía de medir contra la mezcla)
EV_ORO = 0.06              # Pick dorado: 6 a 15 % de valor puro en la última corrida antes del juego
P_ORO = 0.46               # 6-dic (pedido de Andrés): y que Pinnacle le dé 46 % o más (nada de batacazos en el dorado)
ORO_HORAS = 2.0
# 13-dic (revisión de rendimiento): la NCAAB no mostró ventaja (CTF 95 picks, −1,6 %; hándicap −11,6 % en 64) mientras el
# resto iba +30,7 % en 176. Desde PRUEBA_DESDE sus picks salen como «en prueba»: informativos, sin aviso, se siguen midiendo.
EN_PRUEBA = {"NCAAB"}
PRUEBA_DESDE = "2026-12-13T13:00-04:00"
STATS_JUG = ("pts", "pra")
BATA_CUOTA_MAX, BATA_EV_MAX = 10.0, 0.15   # 29-nov: cuotas de más de 10 o valor de más de 15 % casi siempre son un dato malo
# 19-dic (revisión de umbrales): en 230 props calificados los de 8 a 14 % de valor fueron 8-23 (−48 %) y los de 14 a 20 %
# 93-106 (+9 %). El modelo de jugadores se pasa de optimista (le daba 51,8 % a lo que salió 45,5 %; todos son «o más»):
# el valor que muestra está inflado unos 6 puntos de probabilidad. El mínimo sube de 8 a 14 %.
EV_JUG = 0.14
VIENTO = (16.1, 32.2)            # km/h = 10 a 19.9 mph
# 1-ene-2027 (Andrés: «¿cuándo voy a saber si el viento se mantiene?»). Medido con nuestros pronósticos de la NFL y universitario desde el
# 29-nov: a 36-50 h del juego el viento siguió en el rango 15 de 21 veces; a 3-6 h, 19 de 20. Antes de VIENTO_H no es pick: se vigila.
VIENTO_H = 6
VIENTO_LEJOS, VIENTO_CERCA = (15, 21), (19, 20)
P_VIENTO = 0.559                 # acierto histórico de la baja con ese viento
GRUPO = {"NBA": "NBA", "NCAAB": "NCAAB", "NHL": "NHL", "NFL": "AMER", "NCAAF": "AMER", "Fútbol": "Fútbol", **{d: d for d in beisbol.DEPS}}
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
    if m[:2] in ("h1", "p1", "q1"):   # parte del juego: gl y gv son los de esa parte
        m, prorroga = m[2:], False
    if m == "tt":    # total de un equipo
        if prorroga:
            return "NULO"
        d = ((gl if meta["eq"] == "l" else gv) - meta["linea"]) * (1 if lado == "o" else -1)
        return "GANADO" if d > 0 else "PUSH" if d == 0 else "PERDIDO"
    if m == "dnb":   # empate no válido: con empate a los 90' se devuelve
        if prorroga or gl == gv:
            return "PUSH"
        return "GANADO" if (gl > gv) == (lado == "l") else "PERDIDO"
    if m == "dc":    # doble oportunidad: le = local o empate, ev = empate o visita, lv = cualquiera de los dos
        if prorroga:
            gl = gv = 0
        return "GANADO" if {"le": gl >= gv, "ev": gl <= gv, "lv": gl != gv}[lado] else "PERDIDO"
    if m == "ambos":  # ambos marcan (a los 90'; con prórroga no se sabe el marcador de los 90')
        if prorroga:
            return "NULO"
        return "GANADO" if (gl > 0 and gv > 0) == (lado == "si") else "PERDIDO"
    if prorroga:  # fútbol que se fue a tiempo extra o penales: a los 90' fue empate; totales y hándicap no se pueden calificar
        if m in ("ml", "1x2"):
            return "GANADO" if lado == "e" else "PERDIDO"
        return "NULO"
    if m in ("ml", "1x2"):
        if m == "ml" and gl == gv:   # 25-dic: empate en la NFL (ganador a dos lados): la casa devuelve
            return "PUSH"
        return "GANADO" if {"l": gl > gv, "v": gl < gv, "e": gl == gv}[lado] else "PERDIDO"
    if m == "hcp":
        d = gl - gv + meta["linea"]
        d = d if lado == "l" else -d
    else:
        d = (gl + gv - meta["linea"]) * (1 if lado == "o" else -1)
    return "GANADO" if d > 0 else "PUSH" if d == 0 else "PERDIDO"


def _nn(t):
    import unicodedata
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(t.split())


SENAL_LVBP = []
MER_PIN = {"ml": "ml", "1x2": "ml", "dnb": "ml", "dc": "ml", "hcp": "hcp", "tot": "tot"}
VIENTOS = []             # juegos con viento en el rango a más de VIENTO_H horas: todavía no son pick
AVISADOS = set()         # picks de viento que ya se avisaron antes de esta regla
VIVOS_ANTES = set()      # ids de los picks que ya estaban vivos (esos siguen con la regla de siempre)
SIN_CARTA_MIN = 90       # minutos sin aparecer en ninguna fuente para dar por perdido un juego (25-dic: una descarga vacía tumbó 3 picks)


def _hora(t):
    d = _ini(t).astimezone(CARACAS)
    return f"{d.hour % 12 or 12}:{d:%M} {'am' if d.hour < 12 else 'pm'}"


# ---- cierre real (21-dic): hasta ahora el «Cierre» usaba el último precio de Pinnacle MIENTRAS el pick cumplía; si el
# precio se iba en contra y el pick se caía, ese movimiento no se contaba y el número salía inflado (+4,5 % contra +2,4 %).
# Ahora cada pick, vivo o caído, guarda el precio de Pinnacle de su misma apuesta hasta que empieza el juego.
SD_CIERRE = {("NBA", "hcp"): 12.5, ("NBA", "tot"): 18.5, ("NCAAB", "hcp"): 11.0, ("NCAAB", "tot"): 17.0, ("NFL", "hcp"): 13.0,
             ("NFL", "tot"): 13.3, ("NCAAF", "hcp"): 15.0, ("NCAAF", "tot"): 16.5}
CIERRE_HORAS = 3.5       # el último precio tiene que ser de las 3,5 horas antes del juego para llamarlo cierre


def _p_ahora(g, meta):
    """Probabilidad justa de Pinnacle ahora para esa misma apuesta (si la línea se movió en EE. UU., ajustada por los
    puntos con la desviación típica del deporte), o None."""
    from statistics import NormalDist
    m, lado, ln = meta.get("m"), meta.get("lado"), meta.get("linea")
    xs = [o for o in g.get("valor") or [] if o.get("mercado_ok") and o.get("p")]
    P1 = {o["meta"]["lado"]: o["p"] for o in xs if (o.get("meta") or {}).get("m") in ("1x2", "ml")}
    if m in ("1x2", "ml"):
        return P1.get(lado)
    if m in ("dnb", "dc"):
        if not {"l", "e", "v"} <= set(P1):
            return None
        s = P1["l"] + P1["e"] + P1["v"]
        return {("dnb", "l"): P1["l"] / (P1["l"] + P1["v"]), ("dnb", "v"): P1["v"] / (P1["l"] + P1["v"]), ("dc", "le"): (P1["l"] + P1["e"]) / s,
                ("dc", "ev"): (P1["e"] + P1["v"]) / s, ("dc", "lv"): (P1["l"] + P1["v"]) / s}.get((m, lado))
    if m == "ambos":
        import triunfobet
        p = triunfobet.btts_pinnacle(g)
        return None if p is None else p if lado == "si" else 1 - p
    o = next((o for o in xs if (o.get("meta") or {}).get("m") == m and o["meta"].get("lado") == lado), None)
    if not o or ln is None:
        return None
    d = o["meta"]["linea"] - ln
    if abs(d) < 1e-9:
        return o["p"]
    sd = SD_CIERRE.get((g.get("deporte"), m))
    if not sd or not 0.01 < o["p"] < 0.99:
        return None
    N = NormalDist()
    return N.cdf(N.inv_cdf(o["p"]) + {"l": -1, "v": 1, "o": 1, "u": -1}[lado] * d / sd)


def _clv(h, c):
    """Lo que valía de verdad la cuota tomada contra el cierre de Pinnacle, o None si no hubo precio cerca del juego."""
    x = h.get("cierre") or {}
    if h.get("tipo") in ("viento", "jugador", "abridor") or beisbol.es(h.get("deporte")) or not x.get("p") or not x.get("t"):
        return None
    # 25-dic (auditoría): tiene que ser un precio POSTERIOR al pick; con el mismo precio con que salió se comparaba consigo mismo
    foto = h["ultimo"] if h.get("cat") == "oro" else h["primero"]
    if _ini(x["t"]) <= _ini(foto["t"]) + timedelta(minutes=1):
        return None
    if _ini(h["inicio"]) - _ini(x["t"]) > timedelta(hours=CIERRE_HORAS):
        return None
    return round(c * x["p"] - 1, 4)


EV_ABRIDOR_AVISO = 0.05   # LVBP con abridores: aviso desde 5 %


def _kalshi_lvbp(g, meta):
    """25-dic: lo que paga Kalshi (dinero real, el único precio aparte de TriunfoBet en la LVBP) por el mismo equipo."""
    k = g.get("kalshi") or {}
    if meta.get("m") != "ml" or not k.get("p") or len(k["p"]) != 2:
        return []
    return [f"Kalshi le da {k['p'][0 if meta['lado'] == 'l' else 1]:.0%} ({k.get('vol') or 0:,} contratos).".replace(",", ".")]


def _clave(me):
    import pin_fresco
    return pin_fresco.clave(me)


def candidatos(ahora):
    SENAL_LVBP[:] = (_leer(os.path.join(DATOS, "caribe_senal.json"), {"juegos": {}}).get("juegos") or {}).values()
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
        faltan = (_ini(g["inicio"]) - ahora).total_seconds() / 3600
        # ---- precio (solo contra Pinnacle). 19-dic: TriunfoBet ya viene en la lista de valor cuando paga más que las otras
        # casas; aparte, su empate no válido y su doble oportunidad (fútbol) con el precio justo del 1X2 de Pinnacle
        try:
            import triunfobet
            extras_tb = triunfobet.extras_pinnacle(g)
        except Exception:  # noqa: BLE001
            extras_tb = []
        for o in (g.get("valor") or []) + extras_tb:
            c, ev, m = o.get("cuota"), o.get("ev"), o.get("meta") or {}
            if not c or ev is None or ev < EV_MIN or m.get("m") not in ("ml", "1x2", "hcp", "tot", "dnb", "dc", "ambos") or not o.get("mercado_ok"):
                continue
            if g["deporte"] == "NHL" and m.get("m") == "tot":
                continue   # total a 60 minutos en casas europeas contra el de Pinnacle con prórroga: no se comparan
            lado = {"le": "l", "ev": "v"}.get(m.get("lado"), m.get("lado"))
            if lado in ("l", "v") and bg.get(lado):
                continue   # baja grave en ese lado
            # 25-dic (auditoría externa): un pick NUEVO de TriunfoBet solo sale si pasó las tres pruebas de pin_fresco.revisar:
            # precio de Pinnacle reciente por su propia hora, otro precio (DraftKings o las casas) de acuerdo, y dos lecturas.
            t_pin = (g.get("pin_t") or {}).get(MER_PIN.get(m["m"])) if m["m"] != "ambos" else (g.get("mk_extra") or {}).get("t")
            rv = (g.get("tb_conf") or {}).get(_clave(m)) or {}
            if o.get("tb") and f"{g['id']}|{o['apuesta']}" not in VIVOS_ANTES and not rv.get("ok"):
                continue
            cats = []
            if C_MIN <= c <= C_MAX and ev <= EV_MAX_CTF and g["deporte"] in EN_PRUEBA:
                cats.append("prueba")
            elif C_MIN <= c <= C_MAX and ev <= EV_MAX_CTF:
                cats.append("dale")
                if ev >= EV_ORO and o["p"] >= P_ORO and not g.get("sin_hora") and 0 < faltan <= ORO_HORAS:
                    cats.append("oro")
            elif C_MAX < c <= BATA_CUOTA_MAX and ev <= BATA_EV_MAX:
                cats.append("bata")
            for cat in cats:
                pq = [f"{o.get('casa') or 'Una casa'} paga {c:.2f}; el precio justo de Pinnacle (sin margen) es {1 / o['p']:.2f}: {ev:+.1%} de valor."]
                hacia = mk.get("hacia")
                if hacia and lado in ("l", "v"):
                    pq.append("El mercado se viene moviendo hacia este lado." if hacia == lado else "Ojo: el mercado se viene moviendo hacia el otro lado.")
                if o.get("tb") and t_pin:
                    pq.append(f"Precio de Pinnacle de las {_hora(t_pin)}.")
                if cat == "oro":
                    pq.append(f"Faltan {faltan:.1f} h: es la última foto de precios antes del juego, la que vale para el dorado.")
                    pq.append("En prueba: se registra sin dinero hasta tener 30 picks con CLV positivo.")
                if cat == "bata":
                    pq.append(f"Gana {o['p']:.0%} de las veces. Solo informativo: en el histórico esta zona de cuotas pierde.")
                if cat == "prueba":
                    pq.append(f"{g['deporte']} en prueba: hasta ahora sus picks no mostraron ventaja; se registra sin aviso y se sigue midiendo.")
                out.append(dict(base, id=f"{g['id']}|{o['apuesta']}" + ("|oro" if cat == "oro" else ""), cat=cat, tipo="precio",
                                apuesta=o["apuesta"], casa=o.get("casa"), cuota=c, p=o["p"], ev=ev, meta=m, por_que=pq, v=2,
                                **({"testigo": {"quien": rv["quien"], "ev": rv["ev_testigo"]}} if rv.get("ok") else {})))
                if rv.get("ok"):
                    pq.append(f"TriunfoBet, comprobado: con el precio de {rv['quien']} el valor es {rv['ev_testigo']:+.1%}, en dos lecturas seguidas.")
        # 21-dic (Andrés): la LVBP solo sale con abridores publicados (abajo); se quitó la versión con lanzador promedio.
        # ---- LVBP con abridores (19-dic, en prueba): cuando salen los dos abridores, el motor corre con ellos y las cuotas
        # de TriunfoBet (caribe.py → datos/caribe_senal.json). Mismas reglas del CTF; informativo y sin aviso hasta medirlo.
        if beisbol.es(g["deporte"]):
            for sj in SENAL_LVBP:
                if g.get("mlb") and sj.get("game_pk") and str(sj["game_pk"]) != str(g["mlb"]):   # doble juego
                    continue
                if _nn(sj.get("local")) != _nn(g["local"]) or _nn(sj.get("visita")) != _nn(g["visita"]) or abs((_ini(sj["inicio"]) - _ini(g["inicio"])).total_seconds()) > 8 * 3600:
                    continue
                for x in sj.get("mercados") or []:
                    c, ev, pm = x.get("cuota"), x.get("ev_mezcla"), x.get("p_mezcla")
                    if None in (c, ev, pm) or not (EV_MIN <= ev <= EV_MAX_CTF) or not (C_MIN <= c <= C_MAX) or x.get("mercado") not in ("moneyline", "total"):
                        continue
                    if x["mercado"] == "moneyline":
                        lado = "l" if x["lado"] == "local" else "v"
                        meta, ap = {"m": "ml", "lado": lado}, f"{g['local'] if lado == 'l' else g['visita']} gana"
                    else:
                        lado = "o" if x["lado"] == "over" else "u"
                        meta, ap = {"m": "tot", "lado": lado, "linea": x["linea"]}, f"{'Over' if lado == 'o' else 'Under'} {x['linea']:g}"
                    out.append(dict(base, id=f"{g['id']}|{ap}|abridor", cat="prueba", tipo="abridor", apuesta=ap, casa="TriunfoBet",
                                    cuota=c, p=round(pm, 4), ev=round(ev, 4), meta=meta, v=2,
                                    por_que=[f"Abridores: {sj.get('sp_visita')} ({g['visita']}) vs {sj.get('sp_local')} ({g['local']}).",
                                             f"TriunfoBet paga {c:.2f}; el motor {g['deporte']} con esos abridores le da {pm:.0%} (justa {1 / pm:.2f}): {ev:+.1%} de valor.",
                                             *_kalshi_lvbp(g, meta), f"{g['deporte']} con abridores: en prueba, se mide."]))
        # ---- viento (NFL)
        cl = CL.get(f"{g['deporte']}|{g['local']}|{g['visita']}|{g['inicio'][:10]}")
        lt = (g.get("total") or {}).get("linea")
        u = next((o for o in g.get("valor") or [] if (o.get("meta") or {}).get("m") == "tot" and o["meta"].get("lado") == "u"), None)
        if u and u["meta"].get("linea") is not None:
            lt = u["meta"]["linea"]   # la línea de la cuota que se toma (con Pinnacle puede no ser la de ESPN)
        if g["deporte"] == "NFL" and cl and not cl.get("techado") and lt and VIENTO[0] <= cl["viento"] < VIENTO[1]:
            c = u["cuota"] if u else 1.91
            casa = (u or {}).get("casa") or "cuota típica"
            if "nflverse" in casa:
                casa = "línea de mercado"
            extra = ["El motor de puntos no lo ve por sí solo: esta ventaja sale del clima, no del motor."] if u and u.get("p", 1) < 0.5 else []
            lejos = faltan > VIENTO_H
            conf = (_ini(g["inicio"]) - timedelta(hours=VIENTO_H)).astimezone(CARACAS).isoformat(timespec="minutes")
            if lejos:
                VIENTOS.append(dict(base, apuesta=f"Baja {lt:g}", meta={"m": "tot", "lado": "u", "linea": lt}, mph=round(cl["viento"] / 1.609), confirma=conf))
                if f"{g['id']}|viento" not in AVISADOS:
                    continue
            out.append(dict(base, id=f"{g['id']}|viento", **({"por_confirmar": conf} if lejos else {}), cat="dale", tipo="viento", apuesta=f"Baja {lt:g}", casa=casa,
                            cuota=c, p=P_VIENTO, ev=round(P_VIENTO * c - 1, 4), meta={"m": "tot", "lado": "u", "linea": lt},
                            por_que=[f"Viento pronosticado de {cl['viento'] / 1.609:.0f} mph (ráfagas de {cl['rafagas'] / 1.609:.0f}) en {cl.get('estadio') or 'el estadio'}.",
                                     "Con viento de 10 a 19 mph la baja acertó 55,9 % desde 2010 (953 juegos, +8,9 % con la cuota real de cierre).",
                                     "Con el viento pronosticado antes del juego: 60 % en 316 juegos desde 2021 y 54 % desde 2024.",
                                     (f"Por confirmar: si el viento baja, no hay ventaja. Con tanta anticipación se mantuvo {VIENTO_LEJOS[0]} de {VIENTO_LEJOS[1]} veces." if lejos else
                                      f"Viento confirmado a menos de {VIENTO_H} horas del juego: así de cerca se mantuvo {VIENTO_CERCA[0]} de {VIENTO_CERCA[1]} veces.")] + extra))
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
    con_ctf = {c["juego"] for c in out if c["cat"] in ("dale", "prueba")}
    out = [c for c in out if not (c["cat"] == "bata" and c["juego"] in con_ctf)]
    # 18-dic: la cuota de TriunfoBet (donde apuesta el usuario) para la misma apuesta; no cambia el pick
    try:
        import triunfobet
        gm = {g["id"]: g for g in JA["juegos"]}
        for c in out:
            o = triunfobet.para_pick(gm.get(c["juego"]), c.get("meta"))
            url = ((gm.get(c["juego"]) or {}).get("tb") or {}).get("url")
            if url:
                c["url_tb"] = url   # 19-dic: el aviso abre el partido en TriunfoBet
            if o:
                c["tb"] = {k: o.get(k) for k in ("apuesta", "cuota", "ev", "cmp", "linea", "misma_linea")}
                rv = ((gm.get(c["juego"]) or {}).get("tb_conf") or {}).get(_clave(c.get("meta") or {})) or {}
                c["tb"]["conf"] = bool(c["tipo"] == "viento" or beisbol.es(c["deporte"]) or rv.get("ok"))
                if c["tipo"] == "viento":   # la ventaja del viento es la de la baja con viento, no la de Pinnacle
                    c["tb"]["ev"] = round(P_VIENTO * o["cuota"] - 1, 4) if o["misma_linea"] else None
                    c["tb"]["cmp"] = "=" if o["misma_linea"] else None
    except Exception as e:  # noqa: BLE001
        print("triunfobet en picks:", type(e).__name__, e)
    return out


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
                            "sin_hora": False, "local": g["local"], "visita": g["visita"], "cat": "prop", "tipo": "jugador",
                            "apuesta": f"{l['jugador']}: {umbral} o más {CORTO.get(k, k)}", "casa": "DraftKings", "cuota": dec, "p": p,
                            "ev": round(ev, 4), "meta": {"m": "prop", "clave": clave, "linea": linea},
                            "por_que": [f"Proyección {l['media']:g}; DraftKings paga {dec:.2f} por {umbral}+ y nuestro modelo le da {p:.0%} (justo: {1 / p:.2f}).",
                                        "Estadística con buena calibración en la prueba y jugador sin bajas.",
                                        "Solo informativo: no hay ventaja demostrada en props; se siguen midiendo en el historial."]})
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
    if h["tipo"] == "mercado":
        import mercados_tb
        return mercados_tb.por_que_se_cayo(h["id"]) or "TriunfoBet o Pinnacle movieron esa línea"
    if h["tipo"] == "jugador":
        partes = (h.get("meta") or {}).get("clave", "").split("|")
        if len(partes) > 1 and partes[1] not in STATS_JUG:
            return "desde el 29-nov el CTF de jugador solo toma puntos y puntos + rebotes + asistencias"
        return "DraftKings movió o quitó la línea, o el valor salió del rango de 8 a 20 %"
    if h["cat"] == "oro":
        g = cartas.get(h.get("juego"))
        o = next((o for o in (g or {}).get("valor") or [] if o.get("apuesta") == h["apuesta"]), None)
        if o and o["ev"] < EV_ORO:
            return f"en la última corrida antes del juego el valor quedó en {o['ev']:+.1%} (el dorado pide 6 %)"
        if o and o["p"] < P_ORO:
            return f"Pinnacle le da {o['p']:.0%} y el dorado pide 46 % o más"
    if h["cat"] == "bata" and (any(x.get("cat") == "dale" for x in vivos_por_juego.get(h.get("juego"), []))
                               or any(x.get("cat") == "dale" and x.get("juego") == h.get("juego") for x in HIST_ACTUAL.values())):
        return "el juego ya es Pick CTF: un juego va en una sola sección"
    if h["cat"] == "bata" and (h["cuota"] > BATA_CUOTA_MAX or h["ev"] > BATA_EV_MAX):
        return "cuota de más de 10 o valor de más de 15 %: casi siempre es un dato malo"
    g = cartas.get(h.get("juego"))
    if not g:
        return "lleva más de hora y media sin salir en ninguna fuente de precios"
    if h["tipo"] == "viento":
        return "el pronóstico de viento salió del rango de 10 a 19 mph en dos lecturas seguidas; si vuelve, el pick vuelve"
    if h.get("juego") in choque:
        return "el viento y el precio se contradicen en el total: no se da ninguno"
    # 19-dic: una baja clave en ese lado frena el pick (se revisa antes que la cuota)
    o_b = next((o for o in g.get("valor") or [] if o.get("apuesta") == h["apuesta"] and o.get("freno_baja")), None)
    if o_b:
        return f"baja clave en ese lado: {o_b['freno_baja']} no juega (con una baja así no se apuesta: la cuota puede no haberla descontado)"
    if h.get("casa") == "TriunfoBet":   # LVBP en prueba
        o = next((o for o in (g.get("tb") or {}).get("op") or [] if o.get("apuesta") == h["apuesta"]), None)
        if not o:
            return f"TriunfoBet ya no ofrece «{h['apuesta']}»"
        if o.get("ev") is not None and o["ev"] < EV_MIN:
            ref = "el motor" if beisbol.es(g.get("deporte")) else "Pinnacle"   # 21-dic: fuera de la LVBP el precio justo es el de Pinnacle
            return f"TriunfoBet paga {o['cuota']:.2f} y el valor contra {ref} quedó en {o['ev']:+.1%} (pide 3 %)"
        return "la cuota de TriunfoBet salió del rango de 1.70 a 4.00 o el valor pasó de 15 %"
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
    if h["cat"] in ("dale", "prueba") and o["ev"] >= EV_MAX_CTF:
        return f"el valor subió a {o['ev']:+.1%}: más de 15 % casi siempre es un dato malo"
    if not o.get("mercado_ok", True):
        return "Pinnacle dejó de publicar ese mercado: sin su precio no hay pick"
    if graves:
        return f"baja grave en ese lado: {graves[0]}"
    if not (C_MIN <= o["cuota"] <= C_MAX) and h["cat"] in ("dale", "prueba"):
        return f"la cuota ({o['cuota']:.2f}) salió del rango 1.70-4.00"
    if otros:
        return f"otro pick del mismo juego tiene más valor: {otros[0]['apuesta']}"
    return "dejó de cumplir antes del juego"


def _avisar_caida(h):
    """Si el pick ya se había avisado al teléfono, se avisa que se cayó y por qué (una sola vez)."""
    if not h.get("avisado") or h.get("aviso_caida"):
        return
    try:
        import avisar
        if avisar.aviso_caida(h, h.get("motivo") or "dejó de cumplir las reglas"):
            h["aviso_caida"] = h.get("retirado_t") or True
    except Exception as e:  # noqa: BLE001
        print("aviso caída:", type(e).__name__, e)


def catDe_(h):
    return "prop" if h.get("tipo") == "jugador" else h.get("cat")


_DK = {}


def _dk_lado(c):
    """% de boletos y % del dinero en DraftKings del lado de este pick (si DraftKings lo tiene), o None."""
    import re as _re
    if not _DK:
        _DK.update((_leer(os.path.join(DATOS, "dk_splits.json"), {"juegos": {}}).get("juegos") or {}))
    d, m = _DK.get(c.get("juego")), c.get("meta") or {}
    if not d:
        return None
    k = {"ml": "ml", "hcp": "spread", "tot": "total"}.get(m.get("m"))
    filas = (d.get("mercados") or {}).get(k) or []
    if len(filas) != 2:
        return None
    ap = lambda t: _re.sub(r"[^a-z0-9 ]", "", _re.sub(r"\s[+−-]?\d+(\.\d+)?$", "", str(t)).lower()).split()[-1:]
    if k == "total":
        fila = next((f for f in filas if f[0].startswith("Over" if m.get("lado") == "o" else "Under")), None)
    else:
        eq = d.get("local") if m.get("lado") == "l" else d.get("visita")
        fila = next((f for f in filas if ap(f[0]) == ap(eq)), None)
    if not fila:
        return None
    out = {"boletos": fila[3], "dinero": fila[2], "v": 2}
    sh = _dk_sharp(d, k == "total")
    if sh:   # 21-dic: ¿el dinero fuerte (mucho más % de dinero que de boletos) va con este lado o con el otro?
        mio = ("o" if m.get("lado") == "o" else "u") if k == "total" else m.get("lado")
        out["sharp"] = dict(sh, con=sh["lado"] == mio)
    return out


def _dk_sharp(d, total=False):
    """Dinero fuerte en DraftKings (21-dic, 2.ª versión): solo hándicap o total (en el ganador el favorito siempre junta
    más dinero por boleto); sin repartos extremos (0-3 % o 97-100 %: poco volumen); y la firma clásica: la mayoría del
    dinero (50 % o más) con la minoría de los boletos (menos de 50 %), 20 puntos o más de diferencia. None si no hay."""
    import re as _re
    ap = lambda t: _re.sub(r"[^a-z0-9 ]", "", _re.sub(r"\s[+−-]?\d+(\.\d+)?$", "", str(t)).lower()).split()[-1:]
    k = "total" if total else "spread"
    fs = (d.get("mercados") or {}).get(k) or []
    if len(fs) != 2 or any(v <= 3 or v >= 97 for f in fs for v in (f[2], f[3])):
        return None
    mejor = None
    for f in fs:
        dif = f[2] - f[3]
        if dif >= 20 and f[2] >= 50 and f[3] < 50 and (not mejor or dif > mejor["dif"]):
            if k == "total":
                lado = "o" if f[0].startswith("Over") else "u"
            else:
                lado = "l" if ap(f[0]) == ap(d.get("local")) else "v" if ap(f[0]) == ap(d.get("visita")) else None
            if lado:
                mejor = {"lado": lado, "mer": k, "sel": f[0], "dinero": f[2], "boletos": f[3], "dif": dif}
    return mejor


def _senales(S, cartas, vivos, H, ahora, t):
    """25-dic: toda cuota de TriunfoBet que mostró valor, haya pasado o no las tres pruebas, con lo que valió después. Así se ve si
    el filtro separa bien. Devuelve (registro, las que esperan ahora)."""
    espera = []
    for g in cartas.values():
        if g.get("en_juego") or _empezo(g, ahora):
            continue
        for r in (g.get("tb_conf") or {}).values():
            i = f"{g['id']}|{r['apuesta']}"
            s = S.setdefault(i, {"t": t, "juego": g["id"], "deporte": g["deporte"], "inicio": g["inicio"], "sin_hora": g.get("sin_hora", False),
                                 "meta": r["meta"], **{k: r[k] for k in ("apuesta", "cuota", "p", "ev")}, "ev_testigo": r.get("ev_testigo")})
            if r["ok"] and not s.get("ok"):
                s["ok"] = {"t": t, "cuota": r["cuota"], "p": r["p"], "ev": r["ev"], "ev_testigo": r.get("ev_testigo")}
            if not r["ok"] and i not in vivos and g["deporte"] not in EN_PRUEBA and 1.4 <= r["cuota"] <= C_MAX:
                espera.append({"id": i, "juego": g["id"], **{k: g.get(k) for k in ("deporte", "liga", "inicio", "local", "visita")}, "sin_hora": g.get("sin_hora", False),
                               "url_tb": (g.get("tb") or {}).get("url"), **{k: r.get(k) for k in ("apuesta", "meta", "cuota", "p", "ev", "quien", "ev_testigo", "falta")}})
    for i, s in S.items():
        g = cartas.get(s["juego"])
        if g and not g.get("en_juego") and not _empezo(s, ahora):
            try:
                p_ = _p_ahora(g, s["meta"])
            except Exception:  # noqa: BLE001
                p_ = None
            tp = (g.get("pin_t") or {}).get(MER_PIN.get(s["meta"].get("m")))
            if p_ and tp:
                s["cierre"] = {"t": tp, "p": round(p_, 4)}
        elif "clv" not in s and _empezo(s, ahora):
            x, f = s.get("cierre") or {}, s.get("ok") or s
            vale = x and _ini(x["t"]) > _ini(f["t"]) + timedelta(minutes=1) and _ini(s["inicio"]) - _ini(x["t"]) <= timedelta(hours=CIERRE_HORAS)
            s["clv"] = round(f["cuota"] * x["p"] - 1, 4) if vale else None
        if "resultado" not in s and s["juego"] in H:
            gl, gv, pr = H[s["juego"]]
            s["resultado"] = _calificar(s["meta"], gl, gv, pr)
    espera.sort(key=lambda e: (e["ev_testigo"] is None or e["ev_testigo"] < 0, e["inicio"]))
    return S, espera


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
    for h in hist.values():
        if h.get("tipo") == "jugador" and h.get("cat") == "dale":
            h["cat"] = "prop"   # 5-dic: los props salen del CTF (solo informativos)
        # 6-dic: el dorado pide 46 % o más; los que salieron antes con menos no cuentan
        if h.get("cat") == "oro" and h.get("estado") != "retirado" and (h.get("ultimo") or h)["p"] < P_ORO:
            h.update(estado="retirado", retirado_t=h.get("retirado_t") or "2026-12-06T00:30-04:00",
                     motivo=f"Pinnacle le daba {(h.get('ultimo') or h)['p']:.0%} y desde el 6-dic el dorado pide 46 % o más")
    VIVOS_ANTES.clear()
    VIVOS_ANTES.update(k[:-4] if k.endswith("|oro") else k for k, h in hist.items() if h.get("estado") == "vivo")
    VIENTOS.clear()
    AVISADOS.clear()
    for k in [k for k, h in hist.items() if h.get("tipo") == "viento" and h.get("estado") == "vivo" and _ini(h["inicio"]) - ahora > timedelta(hours=VIENTO_H)]:
        if hist[k].get("avisado"):
            AVISADOS.add(k)
        else:
            hist.pop(k)      # todavía no es pick (y nunca se avisó): vuelve cuando falten 6 horas, con la cuota de ese momento
    vivos = candidatos(ahora) + candidatos_jugador(ahora)
    try:   # 1-ene-2027 (Andrés): líneas alternas, total por equipo, 1.ª mitad y 1.er periodo en TriunfoBet
        import mercados_tb
        vivos += [c for c in mercados_tb.candidatos(_leer(os.path.join(DATOS, "juegos_analisis.json"), {"juegos": []})["juegos"]) if not _empezo(c, ahora)]
    except Exception as e:  # noqa: BLE001
        print("otros mercados:", type(e).__name__, e)
    # 19-dic (auditoría): el modelo de jugadores está bien calibrado en general, pero en los props que elige (donde más
    # difiere de DraftKings) acierta bastante menos de lo que dice. Cada prop lleva su récord real para no engañar.
    cal = [h for h in hist.values() if catDe_(h) == "prop" and h.get("resultado") in ("GANADO", "PERDIDO")]
    if len(cal) >= 30:
        ok = sum(h["resultado"] == "GANADO" for h in cal)
        pm = sum((h.get("primero") or h)["p"] for h in cal) / len(cal)
        u = sum(h.get("unidades") or 0 for h in cal)
        lin = (f"Récord real de los props desde el 29-nov: {ok}-{len(cal) - ok} ({ok / len(cal):.0%} de acierto, el modelo "
               f"esperaba {pm:.0%}), {u:+.1f} u. El valor real ha sido mucho menor que el estimado.")
        for c in vivos:
            if c.get("cat") == "prop":
                c["por_que"] = c["por_que"] + [lin]
    # señales contrarias en el mismo total (viento dice baja y el precio dice alta, o al revés): no se da ninguna
    tots = {}
    for c in vivos:
        if (c.get("meta") or {}).get("m") == "tot":
            tots.setdefault(c["juego"], set()).add(c["meta"]["lado"])
    choque = {j for j, ls in tots.items() if len(ls) > 1}
    vivos = [c for c in vivos if not ((c.get("meta") or {}).get("m") == "tot" and c["juego"] in choque)]
    t = ahora.astimezone(CARACAS).isoformat(timespec="minutes")
    ids = set()
    por_avisar = []
    for c in vivos:
        h = hist.get(c["id"])
        if h and h.get("estado") == "retirado" and c["tipo"] == "viento":
            # 25-dic (auditoría): el pronóstico va y viene; lo que cuenta es el último antes del juego. Si vuelve al rango, el pick vuelve
            h.update(estado="vivo", volvio=t)
            for q in ("motivo", "retirado_t", "fuera"):
                h.pop(q, None)
        if h and h.get("estado") != "vivo":
            continue
        if h and c["tipo"] != "viento" and c["cat"] != "oro" and c["p"] < h["primero"]["p"] - 0.01:
            # Pinnacle (o el modelo) se movió en contra desde que apareció: se retira
            h.update(estado="retirado", retirado_t=t, motivo=f"el precio justo se movió en contra: la probabilidad pasó de {h['primero']['p']:.0%} a {c['p']:.0%} (más de 1 punto)")
            _avisar_caida(h)
            continue
        ids.add(c["id"])
        if h and c["cat"] == "prueba" and h.get("cat") == "dale" and not h.get("avisado"):
            h["cat"] = "prueba"
        ult = {"t": t, "cuota": c["cuota"], "p": c["p"], "ev": c["ev"], "casa": c.get("casa")}
        if h:
            h.update({k: c[k] for k in ("cuota", "p", "ev", "casa", "por_que")}, ultimo=ult)
            for q in ("url_tb", "testigo"):
                if c.get(q):
                    h[q] = c[q]
            if c.get("tb"):
                h["tb"] = c["tb"]
            else:
                h.pop("tb", None)
            if c["tipo"] == "viento" and c["meta"]["linea"] != h["meta"]["linea"]:
                # se queda la línea con que apareció (es la que se califica); se avisa la de ahora
                h["por_que"] = c["por_que"] + [f"Apareció con la línea en {h['meta']['linea']:g}; ahora está en {c['meta']['linea']:g}. El récord cuenta {h['meta']['linea']:g}."]
        else:
            hist[c["id"]] = dict(c, primero=ult, ultimo=ult, estado="vivo", resultado="PENDIENTE")
            dk = _dk_lado(c)   # 21-dic: cómo estaba el reparto en DraftKings cuando salió (para medir después)
            if dk:
                hist[c["id"]]["dk"] = dk
            if c.get("tb"):
                hist[c["id"]]["tb_primero"] = dict(c["tb"], t=t)   # TriunfoBet al aparecer (para comparar con su cierre)
        # aviso al teléfono (ntfy) la primera vez que sale un Pick dorado o un Pick CTF
        hh = hist[c["id"]]
        if c["tipo"] == "viento":
            if c.get("por_confirmar"):
                hh["por_confirmar"] = c["por_confirmar"]
            elif hh.pop("por_confirmar", None):   # se avisó con días de anticipación y el viento sigue ahí
                try:
                    import avisar
                    avisar.viento_confirmado(hh)
                except Exception as e:  # noqa: BLE001
                    print("aviso viento:", type(e).__name__, e)
        if hh.get("estado") == "vivo" and (hh.get("dk") or {}).get("v") != 2:   # sin dato o con la regla vieja
            dk = _dk_lado(c)
            if dk:
                hh["dk"] = dk
        # 19-dic (Andrés): los de precio se dividen en TriunfoBet (se juegan) y otras casas (informativos); ambos van al
        # historial. Se marca la primera vez que se puede jugar en TriunfoBet, con la cuota de allá en ese momento.
        if hh.get("cat") in ("oro", "dale") and hh.get("estado") == "vivo" and not hh.get("en_tb"):
            try:
                import avisar
                if avisar.jugable_tb(hh):
                    hh["en_tb"] = {"t": t, "cuota": hh["cuota"] if hh.get("casa") == "TriunfoBet" else (hh.get("tb") or {}).get("cuota")}
            except Exception as e:  # noqa: BLE001
                print("en_tb:", type(e).__name__, e)
        if hh.get("cat") in ("oro", "dale") and not hh.get("avisado") and hh.get("estado") == "vivo":
            por_avisar.append(hh)   # se avisa después del recorrido (20-dic: un solo aviso si es CTF y Dorado a la vez)
        # 20-dic (Andrés): la LVBP no tiene Pinnacle; se avisa solo cuando el motor corrió con los dos abridores
        # confirmados y da 5 % o más contra TriunfoBet (sigue «en prueba», con récord propio)
        if hh.get("tipo") == "abridor" and hh.get("estado") == "vivo" and (hh.get("ev") or 0) >= EV_ABRIDOR_AVISO:
            if not hh.get("en_tb"):
                hh["en_tb"] = {"t": t, "cuota": hh["cuota"]}
            if not hh.get("avisado"):
                try:
                    import avisar
                    if avisar.aviso_pick(dict(hh, cat="lvbp"), prueba=True):
                        hh["avisado"] = t
                except Exception as e:  # noqa: BLE001
                    print("aviso béisbol:", type(e).__name__, e)
    # 20-dic (Andrés: «o es uno o es el otro»): la misma apuesta como CTF y como Dorado lleva UN solo aviso.
    # Primero va el Dorado; si su pareja ya se avisó, no se repite (queda marcado con la hora del primer aviso).
    def _pareja(h):
        return hist.get(h["id"][:-4] if h["id"].endswith("|oro") else h["id"] + "|oro")
    for hh in sorted(por_avisar, key=lambda h: h["cat"] != "oro"):
        par = _pareja(hh)
        if par and par.get("avisado"):
            hh["avisado"], hh["aviso_con"] = par["avisado"], par["id"]
            continue
        try:
            import avisar
            if avisar.jugable_tb(hh) and avisar.aviso_pick(hh):   # 19-dic: solo los que se juegan en TriunfoBet
                hh["avisado"] = t
        except Exception as e:  # noqa: BLE001
            print("aviso:", type(e).__name__, e)
    for h in hist.values():
        if h.get("cat") in ("oro", "dale") and not h.get("en_tb") and str(h.get("avisado") or "") >= "2026-12-19T19:30":
            tb0 = h.get("tb_primero") or h.get("tb") or {}
            cu = h["primero"]["cuota"] if h.get("casa") == "TriunfoBet" else tb0.get("cuota")
            if cu:
                h["en_tb"] = {"t": h["avisado"] if isinstance(h["avisado"], str) else t, "cuota": cu, "por_aviso": True}
    # lo que dejó de cumplir antes de empezar: se retira (no cuenta en el récord), diciendo por qué
    HIST_ACTUAL.clear()
    HIST_ACTUAL.update(hist)
    # 28-dic: un juego que quedó solo con DraftKings (Pinnacle cerró un rato) cuenta como sin carta: el pick espera sus 90 min, igual que antes
    cartas = {g["id"]: g for g in _leer(os.path.join(DATOS, "juegos_analisis.json"), {}).get("juegos", []) if not g.get("sin_pinnacle")}
    vivos_por_juego = {}
    for c in vivos:
        vivos_por_juego.setdefault(c.get("juego"), []).append(c)
    CL = _leer(os.path.join(DATOS, "clima.json"), {"juegos": {}})
    for k, h in hist.items():
        if k in ids or h.get("juego") in cartas:
            h.pop("sin_carta", None)
        if k in ids:
            h.pop("fuera", None)
        if h.get("estado") == "vivo" and k not in ids and not _empezo(h, ahora):
            # 25-dic: que falte el juego una vez suele ser una fuente que llegó vacía, no un cambio de verdad
            if h.get("tipo") != "jugador" and h.get("juego") not in cartas:
                h.setdefault("sin_carta", t)
                if ahora - _ini(h["sin_carta"]) < timedelta(minutes=SIN_CARTA_MIN):
                    continue
            elif h.get("tipo") == "viento" and h.get("juego") not in choque:
                cl = CL["juegos"].get(f"{h['deporte']}|{h['local']}|{h['visita']}|{h['inicio'][:10]}")
                if not cl or (not cl.get("techado") and VIENTO[0] <= cl["viento"] < VIENTO[1]):
                    continue                 # sin pronóstico o sin línea esta vez: no se sabe, sigue como estaba
                h.setdefault("fuera", CL.get("generado") or t)
                if not cl.get("techado") and _ini(CL.get("generado") or t) - _ini(h["fuera"]) < timedelta(minutes=30):
                    continue                 # hace falta que lo repita el pronóstico siguiente
            h.update(estado="retirado", motivo=_por_que_se_cayo(h, cartas, vivos_por_juego, choque), retirado_t=t)
            _avisar_caida(h)
        elif h.get("estado") == "retirado" and h.get("motivo", "") == "la cuota de TriunfoBet salió del rango de 1.70 a 4.00 o el valor pasó de 15 %" and not _empezo(h, ahora):
            # 19-dic: esa razón salía antes de mirar las bajas; se vuelve a explicar con los datos de ahora
            m = _por_que_se_cayo(h, cartas, vivos_por_juego, choque)
            if m.startswith("baja clave"):
                h["motivo"] = m
        elif h.get("estado") == "retirado" and h.get("motivo", "").startswith(("dejó de cumplir", "el juego salió del análisis")) and not _empezo(h, ahora):
            # los retirados antes de que se guardara la razón: las reglas fijas son seguras; lo demás se dice como «según los precios de ahora»
            m = _por_que_se_cayo(h, cartas, vivos_por_juego, choque)
            fijas = ("el juego ya es Pick CTF", "cuota de más de 10", "desde el 29-nov")
            h["motivo"] = m if m.startswith(fijas) or m.startswith("dejó de cumplir") else f"según los precios de ahora, {m}"
    # 21-dic: precio de Pinnacle de esa misma apuesta hasta que empieza el juego, siga vivo el pick o no (cierre real)
    for h in hist.values():
        g = cartas.get(h.get("juego"))
        if not g or g.get("en_juego") or h.get("tipo") in ("jugador", "abridor") or beisbol.es(h.get("deporte")) or _empezo(h, ahora):
            continue
        try:
            p_ = _p_ahora(g, h.get("meta") or {})
        except Exception:  # noqa: BLE001
            p_ = None
        t_ = (g.get("mk_extra") or {}).get("t") if h["meta"].get("m") == "ambos" else (g.get("pin_t") or {}).get(MER_PIN.get(h["meta"].get("m")))
        if p_ and t_:   # sin la hora del precio no se sabe si es posterior al pick: no cuenta
            h["cierre"] = {"t": t_, "p": round(p_, 4)}
    # los calificados antes del 21-dic: cierre reconstruido con las fotos guardadas del análisis (datos/cierres_previos.json)
    prev = _leer(os.path.join(DATOS, "cierres_previos.json"), {})
    for k, h in hist.items():
        if h.get("resultado") in ("GANADO", "PERDIDO", "PUSH", "NULO") and not h.get("cierre") and not h.get("cierre_rev"):
            if prev.get(k):
                h["cierre"] = prev[k]
            h["clv"] = _clv(h, h["ultimo"]["cuota"] if h["cat"] == "oro" else h["primero"]["cuota"])
            h["cierre_rev"] = True
    # al empezar queda congelado; luego se califica
    H, P = resultados()
    PARTES = _leer(os.path.join(DATOS, "partes.json"), {})
    for k, h in hist.items():
        if h.get("estado") == "vivo" and _empezo(h, ahora):
            h["estado"] = "jugado"
        # los retirados también se califican cuando se juegan, solo para saber qué habría pasado: nunca cuentan en el récord
        caido = h.get("estado") == "retirado" and _empezo(h, ahora)
        regrado = h.get("juego") in H and H[h["juego"]][2] and "(prórroga)" not in (h.get("marcador") or "")  # calificado antes de la regla de 90'
        # 23-dic: el pick sigue al marcador del juego. Si se corrigió (o se quitó porque el juego no ha terminado), el pick también
        if h.get("marcador") and h.get("tipo") != "jugador" and h.get("resultado") not in (None, "PENDIENTE"):
            if h.get("juego") in H and h["marcador"].split(" ")[0] != "{}-{}".format(*H[h["juego"]][:2]):
                regrado = True
            elif h.get("juego") not in H and ahora < _ini(h["inicio"]) + timedelta(hours=6):
                h["resultado"] = "PENDIENTE"
                for q in ("marcador", "unidades", "unidades_tb", "clv"):
                    h.pop(q, None)
        if (h.get("estado") != "jugado" and not caido) or (h.get("resultado") not in (None, "PENDIENTE") and not regrado):
            continue
        if h["tipo"] == "jugador":
            clave = f"{h['espn']}|{h['meta']['clave']}"
            if clave in P:
                real = P[clave]
                h["real"] = real
                h["resultado"] = "NULO" if real is None else "GANADO" if real > h["meta"]["linea"] else "PERDIDO"
        elif (h.get("meta") or {}).get("m", "")[:2] in ("h1", "p1", "q1"):   # se califica con el marcador de esa parte (tb_extra.py)
            r = (PARTES.get(h["juego"]) or {}).get(h["meta"]["m"][:2])
            if r:
                h["marcador"], h["resultado"] = f"{r[0]}-{r[1]}", _calificar(h["meta"], *r)
        elif h["juego"] in H:
            gl, gv, pr = H[h["juego"]]
            h["marcador"] = f"{gl}-{gv}" + (" (prórroga)" if pr else "")
            h["resultado"] = _calificar(h["meta"], gl, gv, pr)
        if h["resultado"] in ("GANADO", "PERDIDO", "PUSH", "NULO"):
            # se toma al primer precio en que apareció; el dorado, al de la última corrida antes del juego
            c = h["ultimo"]["cuota"] if h["cat"] == "oro" else h["primero"]["cuota"]
            h["unidades"] = round(c - 1, 3) if h["resultado"] == "GANADO" else -1.0 if h["resultado"] == "PERDIDO" else 0.0
            h["clv"] = _clv(h, c)
            ct = (h.get("en_tb") or {}).get("cuota")
            if ct:   # lo que dio a la cuota de TriunfoBet
                h["unidades_tb"] = round(ct - 1, 3) if h["resultado"] == "GANADO" else -1.0 if h["resultado"] == "PERDIDO" else 0.0
    # 25-dic (auditoría): antes se borraban los de más de 60 días y con ellos se iba el récord. Quedan todos; a los viejos solo
    # se les quita el texto de «por qué» y el detalle de TriunfoBet para que el archivo no crezca
    lim = (ahora - timedelta(days=60)).isoformat()[:10]
    for h in hist.values():
        if h["inicio"] < lim:
            for q in ("por_que", "tb", "dk", "url_tb"):
                h.pop(q, None)
    senales, espera = _senales(doc.get("senales") or {}, cartas, {h["id"] for h in hist.values() if h.get("estado") == "vivo"}, H, ahora, t)
    ahora_l = [h for h in hist.values() if h.get("estado") == "vivo"]
    ahora_l.sort(key=lambda h: (h["cat"], -h["ev"]))
    out = {"generado": t, "reglas": {"ev_min": EV_MIN, "cuota_min": C_MIN, "cuota_max": C_MAX, "ev_jugador": EV_JUG, "ev_max_ctf": EV_MAX_CTF,
                                    "ev_oro": EV_ORO, "p_oro": P_ORO, "oro_horas": ORO_HORAS, "stats_jugador": list(STATS_JUG), "desde_v2": "2026-12-05",
                                    "en_prueba": sorted(EN_PRUEBA), "prueba_desde": PRUEBA_DESDE},
           "ahora": ahora_l, "espera": espera, "vientos": sorted(VIENTOS, key=lambda v: v["inicio"]), "hist": hist, "senales": senales}
    with open(SALIDA, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))
    try:   # 1-ene-2027 (Andrés): parley recomendado del Radar; no es pick ni va al historial
        import parley
        parley.correr(ahora, DATOS, H)
    except Exception as e:  # noqa: BLE001
        print("parley:", type(e).__name__, e)
    n = lambda k: sum(h["cat"] == k for h in ahora_l)  # noqa: E731
    if espera:
        print("TriunfoBet por confirmar:", [(e["id"], f"{e['ev']:+.1%}", e["falta"]) for e in espera[:8]])
    print(f"pick dale: {n('oro')} dorados, {n('dale')} CTF, {n('prueba')} en prueba, {n('bata')} batacazos, {n('prop')} props ahora | historial {len(hist)}")


if __name__ == "__main__":
    correr()
