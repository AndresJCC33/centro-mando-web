"""Análisis a fondo por juego para la página (datos/juegos_analisis.json): NFL, NBA y fútbol de las ligas principales.

Para cada juego de hoy y mañana (hora de Caracas) arma lo mismo que el resumen del cuaderno de Colab:
  - ¿quién gana? según el mercado (Pinnacle sin margen) y cada motor; la probabilidad final es la de Pinnacle (desde el
    5-dic-2026 el motor no pesa: el backtest mostró que restaba) y el motor queda como opinión;
  - cómo termina el margen contra el hándicap y la distribución del total;
  - valor esperado de cada apuesta con la mejor cuota contra Pinnacle; veredicto (verde: 3 a 15 % de valor, cuota menor a
    1.70, sin baja clave en ese lado);
  - datos clave de los dos equipos y un «en pocas palabras».
Motores:
  NFL: Motor 1 (ratings EPA + puntos + mariscal) y Motor 2 (Monte Carlo serie por serie), como el cuaderno.
  NBA: el motor NBA del Centro de Mando (margen y total esperados de la vitrina); forma del resultado con la
       desviación real contra el cierre (SBR 2014-2023: margen 12,66; total 17,93).
  Fútbol: Poisson de goles con ataque y defensa por equipo (temporada actual y anterior de football-data), empates
          calibrados con la propia liga.
"""
import json
import re
import math
import os
import sys
import zlib
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd
from scipy.stats import norm, poisson

sys.path.insert(0, os.path.dirname(__file__))
import beisbol  # noqa: E402
import motores_eeuu as ME  # noqa: E402  (descargas, TMP, nombres)
import fuerza  # noqa: E402
from actualizar import bajar, CARACAS, DATOS  # noqa: E402
from analisis import ALIAS, API_FD, COPAS, EXTRA_FD, LIGAS_FD, RELLENO, _buscar, filas_fd  # noqa: E402
from emparejar import Resultados, solo_draftkings  # noqa: E402
import historial_motor as HM  # noqa: E402
import rachas  # noqa: E402
from eeuu import nfl_motor, nfl_qb, nfl_series, nombres  # noqa: E402

SALIDA = os.path.join(DATOS, "juegos_analisis.json")
# 21-dic: cuánto puede seguir en juego un partido después de empezar (para mostrar los de ayer pasada la medianoche)
DURA_JUEGO = {"NBA": timedelta(hours=3), "NCAAB": timedelta(hours=2.75), "NHL": timedelta(hours=3.25), "NFL": timedelta(hours=4),
              "NCAAF": timedelta(hours=4), **{d: timedelta(hours=4) for d in beisbol.DEPS}, "F": timedelta(hours=2.5)}
# 5-dic-2026, auditoría con backtest: ningún motor le gana al cierre de Pinnacle. En fútbol (47.584 partidos 2020-2026,
# sin mirar el futuro) el peso óptimo del motor fue 0 en las 6 temporadas y el 20 % empeoraba 24 de 25 ligas; en NCAAB en
# vivo, igual. El motor queda como opinión en la tarjeta; el precio justo es el de Pinnacle sin margen.
PESO_MOTORES = 0.0
VALOR_MIN = 0.03
VALOR_MAX = 0.15     # más de 15 % de valor contra Pinnacle casi siempre es un dato malo (línea distinta, casa desfasada)
C_PICK_MAX = 1.70    # Pick (verde): cuota menor a 1.70; de 1.70 a 4.00 es Pick CTF (pick_dale.py); más de 4.00, Batacazo (informativo)
SIN_PINNACLE = ("cuota típica", "cierre nflverse")   # opciones cuyo precio justo no es el de Pinnacle: nunca son pick
SD_NBA = (12.66, 17.93)
# Copas nacionales (COPAS, en analisis.py): el motor junta las divisiones del país (football-data no trae las copas).
LIGAS_FUT = {**API_FD, "soccer_uefa_champs_league": None,   # todas las ligas del vigilante con datos en football-data
             # sin motor (no están en football-data): solo precio, como la Champions
             "soccer_uefa_europa_league": None, "soccer_uefa_europa_conference_league": None,
             # 19-dic (auditoría): la liga saudí no está en football-data; su motor sale de los marcadores de ESPN
             "soccer_saudi_arabia_pro_league": "ESPN:ksa.1",
             **{k: "COPA:" + "+".join(v) for k, v in COPAS.items()}}
# 22-dic (Inter-Lazio): supercopas. The Odds API no las trae, así que no hay Pinnacle: entran desde ESPN con el precio de
# DraftKings sin margen y el motor de las divisiones del país. Son informativas: sin Pinnacle no hay valor ni pick.
SUPERCOPAS = {"soccer/ita.super_cup": "COPA:I1+I2", "soccer/esp.super_cup": "COPA:SP1+SP2", "soccer/ger.super_cup": "COPA:D1+D2",
              "soccer/fra.super_cup": "COPA:F1+F2", "soccer/eng.charity": "COPA:E0+E1+E2+E3+EC", "soccer/uefa.super_cup": None}
LIGAS_FUT.update({"super:" + k: v for k, v in SUPERCOPAS.items()})
DE_ESPN = {"Internazionale": "Inter Milan"}   # nombre de ESPN → el que usa la página
TXT_SIN_PINNACLE = "este torneo no trae precio de Pinnacle: informativo, sin pick"
TXT_SIN_ABRIR = "Pinnacle todavía no abre este juego: informativo, sin pick"


def informativo(g, casa, razon):
    """Tarjeta con el precio de otra casa porque no hay el de Pinnacle: dice de quién es y no lleva valor ni pick."""
    casa = casa.replace("Draft Kings", "DraftKings")   # ESPN lo escribe de las dos formas y la página solo conoce una
    g.update(sin_pinnacle=True, valor=[], mejor=None, apostar=False, razon=razon)
    g["fuentes"] = [dict(f, n=f"Mercado ({casa})") if f["n"].startswith("Mercado") else f for f in g["fuentes"]]
    g["pocas"] = [t.replace("según Pinnacle", f"según {casa}") for t in g["pocas"]]


def supercopas(dias, ahora):
    try:
        js = json.load(open(os.path.join(DATOS, "mercado.json"), encoding="utf-8")).get("juegos") or []
    except (OSError, ValueError):
        return []
    out = []
    for g in js:
        ini = datetime.fromisoformat(g["inicio"].replace("Z", "+00:00"))
        dia = ini.astimezone(CARACAS).isoformat(timespec="minutes")
        if g.get("ruta") not in SUPERCOPAS or g.get("estado") != "pre" or ini <= ahora or dia[:10] not in dias:
            continue
        l, v = DE_ESPN.get(g["local"], g["local"]), DE_ESPN.get(g["visita"], g["visita"])
        if g.get("invertido"):   # la tarjeta conserva el orden que ya tenía la página
            l, v = g.get("n_local") or l, g.get("n_visita") or v
        q = g.get("p") or {}
        lados = [] if None in (q.get("l"), q.get("e"), q.get("v")) else [
            {"nombre": n, "clave": c, "p": q[k], "mejor": None, "casa": None} for n, c, k in ((l, l, "l"), ("Empate", "Draw", "e"), (v, v, "v"))]
        out.append({"id": "espn" + str(g["id"]), "inicio": dia, "local": l, "visita": v, "lados": lados, "tot": None, "hcp": None,
                    "_clave": "super:" + g["ruta"], "_liga": g["liga"], "_mercado": g.get("casa") or "DraftKings", "_neutral": bool(g.get("neutral"))})
    return out


PRE = {}   # (deporte, fecha) -> partidos de precios.json con hándicap y total de Pinnacle (EE. UU. y NBA)
NBA_NOMBRES = {"ATL": "Atlanta Hawks", "BOS": "Boston Celtics", "BKN": "Brooklyn Nets", "CHA": "Charlotte Hornets",
               "CHI": "Chicago Bulls", "CLE": "Cleveland Cavaliers", "DAL": "Dallas Mavericks", "DEN": "Denver Nuggets",
               "DET": "Detroit Pistons", "GSW": "Golden State Warriors", "HOU": "Houston Rockets", "IND": "Indiana Pacers",
               "LAC": "LA Clippers", "LAL": "Los Angeles Lakers", "MEM": "Memphis Grizzlies", "MIA": "Miami Heat",
               "MIL": "Milwaukee Bucks", "MIN": "Minnesota Timberwolves", "NOP": "New Orleans Pelicans", "NYK": "New York Knicks",
               "OKC": "Oklahoma City Thunder", "ORL": "Orlando Magic", "PHI": "Philadelphia 76ers", "PHX": "Phoenix Suns",
               "POR": "Portland Trail Blazers", "SAC": "Sacramento Kings", "SAS": "San Antonio Spurs", "TOR": "Toronto Raptors",
               "UTA": "Utah Jazz", "WAS": "Washington Wizards"}
AVISOS = []
RES = {}   # (deporte, local, visita, fecha) -> (goles/puntos local, visita) de juegos terminados, para calificar picks
FUENTE_FORMA = {}   # deporte -> [(fecha, local, visita, gl, gv)] para «últimos 5» y enfrentamientos directos
FD_USADAS = set()   # divisiones de football-data con partido hoy (para los enfrentamientos de temporadas viejas)
# 7-dic: estadísticas por equipo (football-data, liga): equipo -> [(fecha, casa, gf, gc, tiros f/c, al arco f/c, córners f/c,
# faltas f/c, amarillas f/c, rojas f/c)]; las ligas «extra» solo traen goles (lo demás va en None)
EST = {}
EST_LIGA = {}   # equipo -> código de liga de football-data
LIGAS_SOLO_EST = ("NOR", "SWE", "POL", "ROU", "SWZ", "IRL", "FIN")   # para los equipos de Champions / Europa de esas ligas
HIST = os.path.join(DATOS, "picks_historial.json")


# ---------------------------------------------------------------- utilidades
def am_dec(a):
    return a / 100 + 1 if a > 0 else 100 / -a + 1


def lo(p):
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def sin_nan(x):
    """NaN o infinito → None, en todo el documento: el navegador no acepta NaN en un JSON y la página entera dejaría de cargar."""
    if isinstance(x, float):
        return x if math.isfinite(x) else None
    if isinstance(x, dict):
        return {k: sin_nan(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [sin_nan(v) for v in x]
    return x


def sg(x):
    return 1 / (1 + math.exp(-x))


def mezcla2(pm, pk):
    if pk is None:
        return pm
    if pm is None:
        return pk
    return sg(PESO_MOTORES * lo(pm) + (1 - PESO_MOTORES) * lo(pk))


def mezcla3(pm, pk):
    """1X2: mezcla log-lineal y normaliza."""
    if pk is None:
        return pm
    q = np.exp(PESO_MOTORES * np.log(np.clip(pm, 1e-4, 1)) + (1 - PESO_MOTORES) * np.log(np.clip(pk, 1e-4, 1)))
    return q / q.sum()


def hist(valores, paso=1, recorte=None):
    v = np.asarray(valores)
    if recorte:
        v = v.clip(*recorte)
    b = np.floor(v / paso) * paso
    u, c = np.unique(b, return_counts=True)
    return [[float(x), round(float(y) / len(v), 5)] for x, y in zip(u, c)]


def tramos_hcp(m, linea_local, local, visita):
    """m: margen del local (muestras). linea_local: hándicap del local (negativo = favorito)."""
    L = -linea_local
    if L > 0:
        t = [(f"{visita} gana", (m < 0).mean(), "v"),
             (f"{local} gana por menos de {L:g}", ((m > 0) & (m < L)).mean(), "lc"),
             (f"{local} gana por {L:g} (push)", (m == L).mean(), "push") if float(L).is_integer() else None,
             (f"{local} gana por más de {L:g} (cubre)", (m > L).mean(), "l")]
    else:
        L2 = -L
        t = [(f"{local} gana", (m > 0).mean(), "l"),
             (f"{visita} gana por menos de {L2:g}", ((m < 0) & (m > -L2)).mean(), "vc"),
             (f"{visita} gana por {L2:g} (push)", (m == -L2).mean(), "push") if float(L2).is_integer() else None,
             (f"{visita} gana por más de {L2:g} (cubre)", (m < -L2).mean(), "v")]
    return [{"n": n, "p": round(float(p), 4), "c": c} for x in t if x for n, p, c in [x]]


def valor(apuestas, tope=0.20):
    """apuestas: (texto, casa, cuota_decimal, prob_final[, prob_motor, prob_mercado]). Ordenadas por valor esperado.
    «motor_ok»: el motor ve ese lado al menos tan probable como el mercado (si no, el valor sale solo de la cuota)."""
    out = []
    for x in apuestas:
        a, c, d, p = x[:4]
        if not (d and p):
            continue
        pm, pk = (x[4], x[5]) if len(x) >= 6 else (None, None)
        # el motor debe ver ese lado al menos tan probable como el mercado, pero sin irse a más de 20 puntos:
        # diferencias así casi siempre son un dato malo (cancha neutral mal cargada, lesión, pocos juegos)
        ok = bool(pm is not None and pk is not None and pk <= pm <= pk + tope)
        out.append({"apuesta": a, "casa": c, "cuota": round(d, 2), "p": round(p, 4), "ev": round(p * d - 1, 4),
                    "motor_ok": ok, "lejos": bool(pm is not None and pk is not None and pm > pk + tope),
                    # el valor solo cuenta si se mide contra Pinnacle (sin Pinnacle no hay pick)
                    "mercado_ok": bool(pk is not None and c not in SIN_PINNACLE),
                    "meta": x[6] if len(x) >= 7 else None})
    return sorted(out, key=lambda x: -x["ev"])


# 13-dic: la NCAAB pasa a «en prueba» (en vivo no mostró ventaja): su valor se sigue mostrando, pero no es pick
EN_PRUEBA = {"NCAAB"}


def es_pick(o, dep):
    """Pick (verde): valor de 3 a 15 % contra Pinnacle, cuota menor a 1.70, sin baja grave en ese lado.
    Los totales de NHL de otras casas no se comparan (a veces son a 60 minutos y Pinnacle cuenta la prórroga)."""
    m = (o.get("meta") or {}).get("m")
    return bool(o.get("mercado_ok") and VALOR_MIN <= o["ev"] <= VALOR_MAX and o["cuota"] < C_PICK_MAX
                and not o.get("freno_baja") and not (dep == "NHL" and m == "tot") and dep not in EN_PRUEBA
                # 21-dic: una cuota de TriunfoBet solo vale contra un precio de Pinnacle recién confirmado (pin_fresco.py)
                and not (o.get("tb") and o.get("conf") is False))


def lado_precio(p, nombre):
    return next((x for x in p["lados"] if x["nombre"] == nombre or x["clave"] == nombre), None)


def dec_de(lado):
    if not lado or not lado.get("mejor"):
        return None
    m = lado["mejor"]
    return m / 100 + 1 if m > 0 else 100 / -m + 1


_TOKEN = {}


def cartelera(fecha):
    """Cartelera del día en Drive (CENTRO_MANDO/cartelera/cartelera_AAAA-MM-DD.json); {} si no hay acceso."""
    import urllib.parse
    cid, sec, rt = (os.environ.get(k) for k in ("GDRIVE_CLIENT_ID", "GDRIVE_CLIENT_SECRET", "GDRIVE_REFRESH_TOKEN"))
    if not (cid and sec and rt):
        return {}
    try:
        if "h" not in _TOKEN:
            tok = json.loads(bajar("https://oauth2.googleapis.com/token", datos={
                "client_id": cid, "client_secret": sec, "refresh_token": rt, "grant_type": "refresh_token"}))["access_token"]
            _TOKEN["h"] = {"Authorization": f"Bearer {tok}"}
        q = f"name = 'cartelera_{fecha}.json' and trashed = false"
        url = "https://www.googleapis.com/drive/v3/files?" + urllib.parse.urlencode({"q": q, "fields": "files(id,modifiedTime)", "orderBy": "modifiedTime desc"})
        fs = json.loads(bajar(url, headers=_TOKEN["h"]))["files"]
        if not fs:
            return {}
        return json.loads(bajar(f"https://www.googleapis.com/drive/v3/files/{fs[0]['id']}?alt=media", headers=_TOKEN["h"]))
    except Exception as e:  # noqa: BLE001
        AVISOS.append(f"cartelera {fecha}: {e}")
        return {}


# ---------------------------------------------------------------- NFL
def nfl(partidos, hoy, ahora):
    if not partidos:
        return []
    t = hoy.year if hoy.month >= 8 else hoy.year - 1
    ME._bajar(f"{ME.NFLV}/schedules/games.csv", "nfl_games.csv")
    ME._jugadores_nfl()
    for y in (t - 2, t - 1, t):
        ME._bajar(f"{ME.NFLV}/pbp/play_by_play_{y}.parquet", f"nfl_pbp_{y}.parquet")
    d = pd.Timestamp(hoy)
    g = nfl_motor.juegos()
    G0, G1 = g[g.season == t - 1], g[g.season == t]
    R = nfl_motor.ajustar(G1, d, nfl_motor.ajustar(G0, G0[G0.result.notna()].fecha.max() + pd.Timedelta(days=1)))
    qr, qbase = nfl_qb.QB(nfl_qb.dropbacks()).ratings(d)
    pbp = nfl_series.cargar((t - 1, t), d)
    m2 = nfl_series.Motor2(pbp, t, d)
    perf = nfl_series.perfil(pbp, t)
    hist_cierre = g[g.season.between(2012, t - 1) & g.result.notna()]
    for r_ in G1[G1.result.notna()].itertuples():
        RES[("NFL", r_.home_team, r_.away_team, str(r_.gameday))] = (int(r_.home_score), int(r_.away_score))
    gj = g[g.result.notna()]
    FUENTE_FORMA["NFL"] = rachas.partidos({(r_.home_team, r_.away_team, str(r_.gameday)): (r_.home_score, r_.away_score)
                                           for r_ in gj.itertuples()})
    qb_duda = _mariscales_en_duda()
    sal = []
    for p in partidos:
        al, av = nombres.NFL.get(p["local"]), nombres.NFL.get(p["visita"])
        fila = G1[(G1.home_team == al) & (G1.away_team == av) & G1.result.isna()]
        if not al or not av or fila.empty:
            AVISOS.append(f"NFL sin datos: {p['visita']} @ {p['local']}")
            continue
        x = fila.iloc[0].copy()
        (x["home_qb_id"], x["home_qb_name"]), (x["away_qb_id"], x["away_qb_name"]), cam = nfl_qb.quien_sale(
            p["local"], p["visita"], p["inicio"], (x.home_qb_id, x.home_qb_name), (x.away_qb_id, x.away_qb_name), ME.ALINEACIONES)
        AVISOS.extend("mariscal " + c_ for c_ in cam)
        p = dict(p, neutral=bool(x.neutral))
        f = nfl_motor.rasgos(R, al, av, bool(x.neutral))
        aj = nfl_qb.QB.ajuste(qr, qbase, al, x.home_qb_id) - nfl_qb.QB.ajuste(qr, qbase, av, x.away_qb_id)
        B = ME.NFL_B
        mu1 = B[0] * f["epa_dif"] + B[1] * f["pts_dif"] + B[2] * f["loc"] + B[3] * aj + B[4]
        tot1 = ME.NFL_BT[0] * f["pts_tot"] + ME.NFL_BT[1]
        rng = np.random.default_rng(zlib.crc32(x.game_id.encode()))
        cerca = hist_cierre[np.abs(hist_cierre.spread_line - mu1) <= 1.5]
        if len(cerca) < 300:
            cerca = hist_cierre.iloc[np.argsort(np.abs(hist_cierre.spread_line.values - mu1))[:600]]
        M1 = np.rint(mu1 + rng.choice((cerca.result - cerca.spread_line).values, 100_000))
        T1 = tot1 + rng.choice((hist_cierre.total - hist_cierre.total_line).dropna().values, 100_000)
        sa, sb, pa, pb = m2.simular(al, av, 100_000, zlib.crc32(x.game_id.encode()), bool(x.neutral))
        M2, T2 = sa - sb, sa + sb
        MARG, TOT = np.concatenate([M1, M2]), np.concatenate([T1, T2])
        pg = lambda m: float((m > 0).mean() / max(1e-9, (m != 0).mean()))  # noqa: E731
        p1, p2, pmot = pg(M1), pg(M2), pg(MARG)
        ll, lv = lado_precio(p, p["local"]), lado_precio(p, p["visita"])
        pk = ll["p"] if ll else None
        if pk is None and pd.notna(x.home_moneyline):
            a, b = 1 / am_dec(x.home_moneyline), 1 / am_dec(x.away_moneyline)
            pk = a / (a + b)
        pfin = mezcla2(pmot, pk)
        # nflverse a veces no trae la línea o la cuota de un juego (vacío = NaN): sin ella no hay hándicap ni total de esa fuente
        con_h = all(pd.notna(z) for z in (x.spread_line, x.home_spread_odds, x.away_spread_odds))
        con_t = all(pd.notna(z) for z in (x.total_line, x.over_odds, x.under_odds))
        hcp = -float(x.spread_line) if con_h else None
        lt_nfl = float(x.total_line) if con_t else None
        pk_ = pk if pk is not None else 0.5
        ml_ok_l = pk is not None and p1 >= pk and p2 >= pk
        ml_ok_v = pk is not None and p1 <= pk and p2 <= pk
        # moneyline: los dos motores tienen que ver ese lado por encima del mercado (se usa el más prudente)
        ap = [(f"{p['local']} gana", ll["casa"] if ll else "", dec_de(ll), pfin, min(p1, p2), pk_, {"m": "ml", "lado": "l"}),
              (f"{p['visita']} gana", lv["casa"] if lv else "", dec_de(lv), 1 - pfin, 1 - max(p1, p2), 1 - pk_, {"m": "ml", "lado": "v"})]
        if con_h:
            cub = float((MARG + hcp > 0).mean() / max(1e-9, (MARG + hcp != 0).mean()))
            hk = 1 / am_dec(x.home_spread_odds), 1 / am_dec(x.away_spread_odds)
            p_hcp, hm = mezcla2(cub, hk[0] / sum(hk)), hk[0] / sum(hk)
            ap += [(f"{p['local']} {hcp:+g}", "cierre nflverse", am_dec(x.home_spread_odds), p_hcp, cub, hm, {"m": "hcp", "lado": "l", "linea": hcp}),
                   (f"{p['visita']} {-hcp:+g}", "cierre nflverse", am_dec(x.away_spread_odds), 1 - p_hcp, 1 - cub, 1 - hm, {"m": "hcp", "lado": "v", "linea": hcp})]
        if con_t:
            ovm = float((TOT > lt_nfl).mean() / max(1e-9, (TOT != lt_nfl).mean()))
            ok = 1 / am_dec(x.over_odds), 1 / am_dec(x.under_odds)
            p_ov, om = mezcla2(ovm, ok[0] / sum(ok)), ok[0] / sum(ok)
            ap += [(f"Over {lt_nfl:g}", "cierre nflverse", am_dec(x.over_odds), p_ov, ovm, om, {"m": "tot", "lado": "o", "linea": lt_nfl}),
                   (f"Under {lt_nfl:g}", "cierre nflverse", am_dec(x.under_odds), 1 - p_ov, 1 - ovm, 1 - om, {"m": "tot", "lado": "u", "linea": lt_nfl})]
        V = valor(ap)
        acuerdo = pk is not None and (p1 - pk) * (p2 - pk) > 0
        datos = []
        for titulo, eq_a, eq_d in ((f"Ataque {al} contra defensa {av}", al, av), (f"Ataque {av} contra defensa {al}", av, al)):
            filas = []
            for mtr in perf["ataque"].columns:
                va, vd = perf["ataque"][mtr].get(eq_a), perf["defensa"][mtr].get(eq_d)
                filas.append([mtr, _fmt(mtr, va), nfl_series.puesto(perf["ataque"], mtr, eq_a, False),
                              _fmt(mtr, vd), nfl_series.puesto(perf["defensa"], mtr, eq_d, True)])
            datos.append({"t": titulo, "cab": ["", f"ataque {eq_a}", "puesto", f"defensa {eq_d}", "puesto"], "filas": filas})
        qbt = []
        for eq, qid, qn in ((al, x.home_qb_id, x.home_qb_name), (av, x.away_qb_id, x.away_qb_name)):
            d_ = pbp[(pbp.season == t) & (pbp.qb_dropback == 1) & (pbp.passer_player_id == qid) & pbp.epa.notna()]
            qbt.append([f"{qn} ({eq})", len(d_), f"{d_.epa.mean():+.3f}" if len(d_) else "—",
                        f"{d_.success.mean():.0%}" if len(d_) else "—", f"{d_.sack.mean():.1%}" if len(d_) else "—"])
        datos.append({"t": "Mariscales (temporada)", "cab": ["", "pases", "EPA por pase", "% éxito", "% capturas"], "filas": qbt})
        tabla_series = [[f"serie de {al}"] + [f"{v:.0%}" for v in pa[:4]], [f"serie de {av}"] + [f"{v:.0%}" for v in pb[:4]]]
        datos.append({"t": "Cómo termina cada serie (Motor 2)", "cab": ["", "TD", "gol de campo", "sin puntos", "pérdida"], "filas": tabla_series})
        sal.append(_tarjeta(
            "NFL", "NFL", p, al, av, pk, [("Motor 1 (ratings)", p1), ("Motor 2 (series)", p2)], pfin,
            MARG, TOT, hcp, lt_nfl, V, acuerdo, datos,
            extra=[f"Mariscales: {x.home_qb_name} y {x.away_qb_name}" + (f" (ajuste {aj:+.1f} pts)" if abs(aj) >= 0.5 else ""),
                   *[f"Ojo: {qn} ({eq}) sale como «{qb_duda[(eq, _norm(qn))]}» en el reporte de lesiones y el motor todavía lo cuenta como titular."
                     for eq, qn in ((p["local"], x.home_qb_name), (p["visita"], x.away_qb_name)) if (eq, _norm(qn)) in qb_duda],
                   f"Puntos medios: {al} {(sa.mean() + (tot1 + mu1) / 2) / 2:.1f}, {av} {(sb.mean() + (tot1 - mu1) / 2) / 2:.1f}"]))
        sal[-1]["res"] = ["NFL", al, av, str(x.gameday)]
    return sal


def _fmt(m, v):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "—"
    if m.startswith("%"):
        return f"{v:.0%}" if "capturas" not in m else f"{v:.1%}"
    return f"{v:+.3f}" if "EPA" in m else f"{v:.2f}"


# ---------------------------------------------------------------- NBA
def nba(hoy, ahora):
    try:
        vit = json.load(open(os.path.join(DATOS, "vitrina.json"), encoding="utf-8"))
        t = vit["tablas"]["previa"]
        rows = [dict(zip(t["cols"], r)) for r in t["data"]]
    except (OSError, KeyError, ValueError):
        return []
    try:
        an = json.load(open(os.path.join(DATOS, "analisis.json"), encoding="utf-8")).get("nba") or {}
    except (OSError, ValueError):
        an = {}
    for r in rows:
        if r["deporte"] in ("NBA", "LVBP") and r.get("marcador") and "-" in str(r["marcador"]):
            v_, l_ = (int(z) for z in str(r["marcador"]).split("-")[:2])
            RES[(r["deporte"], r["local"], r["visitante"], r["fecha"])] = (l_, v_)
    fechas = {(hoy + timedelta(days=k)).isoformat() for k in (0, 1)}
    HORAS_NBA = _horas_espn("NBA")
    cart = {}
    for f in sorted(fechas):
        for j in (cartelera(f).get("NBA") or {}).get("JUEGOS_HOY_NBA", []):
            cart[(f, j["local"], j["visitante"])] = j
    sal = []
    for r in rows:
        if r["deporte"] != "NBA" or r["fecha"] not in fechas or r.get("marcador") or r.get("margen_pred") is None:
            continue
        L, V_ = r["local"], r["visitante"]
        mu, tot = float(r["margen_pred"]), float(r["total_pred"])
        rng = np.random.default_rng(zlib.crc32(f"{L}{V_}{r['fecha']}".encode()))
        M = np.rint(rng.normal(mu, SD_NBA[0], 200_000))
        M = np.where(M == 0, np.where(rng.random(len(M)) < norm.cdf(mu / SD_NBA[0]), 1, -1), M)  # prórroga: nadie empata
        T = np.rint(rng.normal(tot, SD_NBA[1], 200_000))
        # 19-dic (auditoría): la «p_local» de la vitrina ya viene mezclada con el mercado (queda a 1,8 pts de Pinnacle en
        # promedio), así que la barra «Motor NBA» repetía el mercado. Ahora es la del margen propio del motor: en 141
        # juegos su error de margen (13,72) igualó al de la línea (13,74) y su lado contra la línea fue 62-49.
        pm = float((M > 0).mean())
        pk = None
        if r.get("p_mer_fav") is not None:
            pk = r["p_mer_fav"] if r["favorito"] == L else 1 - r["p_mer_fav"]
        pfin = mezcla2(pm, pk)
        c = cart.get((r["fecha"], L, V_))
        ap, hcp, lt = [], None, r.get("linea_total")
        if c:
            if c.get("ml_local") and c.get("ml_visitante"):
                pkk = pk if pk is not None else 0.5
                ap += [(f"{NBA_NOMBRES.get(L, L)} gana", "cuota típica", am_dec(c["ml_local"]), pfin, pm, pkk, {"m": "ml", "lado": "l"}),
                       (f"{NBA_NOMBRES.get(V_, V_)} gana", "cuota típica", am_dec(c["ml_visitante"]), 1 - pfin, 1 - pm, 1 - pkk, {"m": "ml", "lado": "v"})]
            if c.get("handicap_local") is not None and c.get("cuota_hcp_local") and c.get("cuota_hcp_visitante"):
                hcp = float(c["handicap_local"])
                cub = float((M + hcp > 0).mean() / max(1e-9, (M + hcp != 0).mean()))
                hk = 1 / am_dec(c["cuota_hcp_local"]), 1 / am_dec(c["cuota_hcp_visitante"])
                ph = mezcla2(cub, hk[0] / sum(hk))
                hm = hk[0] / sum(hk)
                ap += [(f"{NBA_NOMBRES.get(L, L)} {hcp:+g}", "cuota típica", am_dec(c["cuota_hcp_local"]), ph, cub, hm, {"m": "hcp", "lado": "l", "linea": hcp}),
                       (f"{NBA_NOMBRES.get(V_, V_)} {-hcp:+g}", "cuota típica", am_dec(c["cuota_hcp_visitante"]), 1 - ph, 1 - cub, 1 - hm, {"m": "hcp", "lado": "v", "linea": hcp})]
            if c.get("total") and c.get("cuota_over") and c.get("cuota_under"):
                lt = float(c["total"])
                ovm = float((T > lt).mean() / max(1e-9, (T != lt).mean()))
                ok = 1 / am_dec(c["cuota_over"]), 1 / am_dec(c["cuota_under"])
                po = mezcla2(ovm, ok[0] / sum(ok))
                om = ok[0] / sum(ok)
                ap += [(f"Over {lt:g}", "cuota típica", am_dec(c["cuota_over"]), po, ovm, om, {"m": "tot", "lado": "o", "linea": lt}),
                       (f"Under {lt:g}", "cuota típica", am_dec(c["cuota_under"]), 1 - po, 1 - ovm, 1 - om, {"m": "tot", "lado": "u", "linea": lt})]
        elif r.get("cuota_fav_am"):
            ap.append((f"{NBA_NOMBRES.get(r['favorito'], r['favorito'])} gana", "cuota típica", am_dec(r["cuota_fav_am"]), pfin if r["favorito"] == L else 1 - pfin,
                       pm if r["favorito"] == L else 1 - pm, None, {"m": "ml", "lado": "l" if r["favorito"] == L else "v"}))
        datos = []
        if L in an and V_ in an:
            a, b = an[L], an[V_]
            filas = [[n, f"{a.get(k):.1f}" if a.get(k) is not None else "—", f"{b.get(k):.1f}" if b.get(k) is not None else "—"]
                     for k, n in (("pts", "puntos a favor"), ("pts_c", "puntos en contra"), ("reb", "rebotes"), ("ast", "asistencias"),
                                  ("tri", "triples"), ("perd", "pérdidas"), ("robos", "robos"), ("tapones", "tapones"))]
            filas.append(["últimos 5", " ".join(x["r"] for x in a.get("ultimos", [])), " ".join(x["r"] for x in b.get("ultimos", []))])
            datos.append({"t": "Promedios de la temporada", "cab": ["", L, V_], "filas": filas})
            for eq, E in ((L, a), (V_, b)):
                if E.get("jugadores"):
                    datos.append({"t": f"Jugadores de {eq} (más minutos)", "cab": ["", "min", "pts", "reb", "ast", "3P"],
                                  "filas": [[j["n"], j["min"], j["pts"], j["reb"], j["ast"], j["tri"]] for j in E["jugadores"][:6]]})
        nl, nv = NBA_NOMBRES.get(L, L), NBA_NOMBRES.get(V_, V_)
        hr = sorted(set(HORAS_NBA.get((nl, nv, r["fecha"]), [])))
        # hora real de ESPN si ya se unió el juego; si no, 7 pm sin hora exacta
        p = ({"local": nl, "visita": nv, "inicio": hr[0], "sin_hora": False} if len(hr) == 1 else
             {"local": nl, "visita": nv, "inicio": r["fecha"] + "T19:00-04:00", "sin_hora": True})
        sal.append(_tarjeta("NBA", "NBA", p, L, V_, pk, [("Motor NBA", pm)], pfin, M, T, hcp, lt, valor(ap),
                            True, datos, extra=[f"Señal del motor: {r['senal']} ({r['filtro'].lower()})" if r.get("senal") else ""]))
        sal[-1]["res"] = ["NBA", L, V_, r["fecha"]]
    # juegos con precio de Pinnacle que el motor NBA todavía no corrió (la cartelera sale en la mañana): solo mercado
    hechos = {(_norm(g["local"]), _norm(g["visita"]), g["inicio"][:10]) for g in sal} | \
             {(_norm(NBA_NOMBRES.get(r["local"], r["local"])), _norm(NBA_NOMBRES.get(r["visitante"], r["visitante"])), r["fecha"]) for r in rows if r["deporte"] == "NBA"}
    # 28-dic: los que Pinnacle todavía no abre, con la línea de DraftKings (informativos)
    sin_abrir = solo_draftkings("NBA", [x for f in fechas for x in PRE.get(("NBA", f), [])] + sal, ahora, DATOS)
    for f in sorted(fechas):
        for x in PRE.get(("NBA", f), []) + [q for q in sin_abrir if q["inicio"][:10] == f]:
            # la fecha del motor (hora del Este) y la de Caracas pueden diferir en un día (juegos del Oeste pasada la medianoche)
            f_cerca = {f, (date.fromisoformat(f) - timedelta(days=1)).isoformat(), (date.fromisoformat(f) + timedelta(days=1)).isoformat()}
            if x.get("empezado") or any((_norm(x["local"]), _norm(x["visita"]), ff) in hechos for ff in f_cerca):
                continue
            if any(_norm(x["local"]).split()[-1:] == k[0].split()[-1:] and _norm(x["visita"]).split()[-1:] == k[1].split()[-1:] and k[2] in f_cerca for k in hechos):
                continue
            ll, lv = lado_precio(x, x["local"]), lado_precio(x, x["visita"])
            pk = float(ll["p"]) if ll else None
            h, t = x.get("hcp") or {}, x.get("tot") or {}
            rng = np.random.default_rng(zlib.crc32(f"{x['local']}{x['visita']}{f}".encode()))
            mu = -float(h["linea"]) if h.get("linea") is not None else 0.0
            tl = float(t["linea"]) if t.get("linea") is not None else 225.0
            M = np.rint(rng.normal(mu, SD_NBA[0], 50_000))
            T = np.rint(rng.normal(tl, SD_NBA[1], 50_000))
            cl_, cv_ = _cod_nba(x["local"]), _cod_nba(x["visita"])
            if not cl_ or not cv_:
                continue
            p = {"local": NBA_NOMBRES.get(cl_, x["local"]), "visita": NBA_NOMBRES.get(cv_, x["visita"]), "inicio": x["inicio"], "sin_hora": False}
            sal.append(_tarjeta("NBA", "NBA", p, cl_, cv_, pk, [], pk, M, T, h.get("linea"), t.get("linea"), [],
                                False, [], extra=["Todavía sin la opinión del motor NBA (corre después de la cartelera de la mañana). "
                                                  "No afecta los picks: los decide el precio contra Pinnacle."]))
            if x.get("_mercado"):
                informativo(sal[-1], x["_mercado"], TXT_SIN_ABRIR)
    return sal


def _cod_nba(nombre):
    """Tricódigo de la NBA a partir del nombre de The Odds API (o por el apodo: «Clippers»)."""
    n = _norm(nombre)
    for k, v in NBA_NOMBRES.items():
        if _norm(v) == n:
            return k
    ap = n.split()[-1:]
    c = [k for k, v in NBA_NOMBRES.items() if _norm(v).split()[-1:] == ap]
    return c[0] if len(c) == 1 else None


# ---------------------------------------------------------------- LVBP
def _lvbp_k(liga="LVBP"):
    """Dispersión de las carreras por equipo (binomial negativa) medida en los juegos de la temporada."""
    if liga in beisbol.CARIBE:
        return 3.3      # medido en 9.500 juegos (caribe.py)
    try:
        c = json.load(open(os.path.join(DATOS, "cache", "lvbp_cajas.json"), encoding="utf-8"))
        r = np.array([x["carreras"] for v in c.values() for x in v["eq"].values() if x.get("carreras") is not None], float)
        m, v = r.mean(), r.var()
        return float(m ** 2 / (v - m)) if v > m and len(r) >= 60 else 6.0
    except (OSError, ValueError, KeyError):
        return 6.0


def _negbin(mu, k, n, rng):
    return rng.negative_binomial(k, k / (k + mu), n)


def _horas_espn(dep):
    """Hora real de los juegos que ya se unieron con ESPN (datos/espn_enlaces.json): {(local, visita, fecha de Caracas): [inicio]}."""
    out = {}
    try:
        en = json.load(open(os.path.join(DATOS, "espn_enlaces.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return out
    for x in en.values():
        if x.get("deporte") != dep or not x.get("n_local"):
            continue
        ini = datetime.fromisoformat(x["inicio"].replace("Z", "+00:00")).astimezone(timezone(timedelta(hours=-4)))
        out.setdefault((x["n_local"], x["n_visita"], ini.date().isoformat()), []).append(ini.isoformat(timespec="minutes"))
    return out


def _horas_lvbp():
    """Hora real y número oficial de los juegos LVBP: {(local, visita, fecha de Caracas): [(inicio, gamePk)]}, por hora.
    jugadores.json trae hoy y mañana, pero suelta el juego al empezar (26-dic: Cardenales–Tiburones quedó «sin hora», y sin hora no hay
    marcador); lvbp_abridores.json lo conserva y manda."""
    xs, out = {}, {}
    try:
        xs.update({str(x["id"]): x for x in json.load(open(os.path.join(DATOS, "jugadores.json"), encoding="utf-8"))["juegos"] if beisbol.es(x.get("deporte"))})
    except (OSError, ValueError, KeyError):
        pass
    try:
        xs.update({k: x for k, x in json.load(open(os.path.join(DATOS, "lvbp_abridores.json"), encoding="utf-8")).items() if isinstance(x, dict) and x.get("inicio")})
    except (OSError, ValueError):
        pass
    for k, x in xs.items():
        ini = datetime.fromisoformat(x["inicio"].replace("Z", "+00:00")).astimezone(timezone(timedelta(hours=-4)))
        out.setdefault((x["local"], x["visita"], ini.date().isoformat()), []).append((ini.isoformat(timespec="minutes"), k))
    return {k: sorted(v) for k, v in out.items()}


def _hora_lvbp(hr, n):
    """La hora del juego n (0, 1) de esa pareja ese día. En un doble juego, el segundo sin hora fijada va 2 h 30 después del primero."""
    if n >= len(hr):
        return None
    ini, pk = hr[n]
    if n == 0:
        return {"inicio": ini, "sin_hora": False, "mlb": pk}
    t0, t = datetime.fromisoformat(hr[0][0]), datetime.fromisoformat(ini)
    if t - t0 < timedelta(minutes=90):
        ini = (t0 + timedelta(hours=2, minutes=30)).isoformat(timespec="minutes")
    return {"inicio": ini, "sin_hora": False, "mlb": pk, "doble": 2}


# 21-dic (Andrés): «nada con picheo promedio, sino con lanzadores publicados y alineación oficial». El motor ya corre con ellos
# en el repo privado (lvbp_senal.json); aquí se usan ESOS números. Sin abridores la tarjeta queda marcada como provisional.
def _senales_lvbp():
    """Las corridas con abridores: la LVBP (repo privado) y LIDOM y LMP (caribe.py), con los mismos campos."""
    out = []
    for n in ("lvbp_senal.json", "caribe_senal.json"):
        try:
            out += (json.load(open(os.path.join(DATOS, n), encoding="utf-8")).get("juegos") or {}).values()
        except (OSError, ValueError):
            pass
    return out


def _senal_de(senales, L, V_, inicio, pk=None):
    """La corrida del motor con los abridores publicados de ese juego (misma pareja, mismo local, a menos de 8 h)."""
    t0 = datetime.fromisoformat(inicio)
    for s in senales:
        t = datetime.fromisoformat(s["inicio"].replace("Z", "+00:00"))
        if pk and s.get("game_pk") and str(s["game_pk"]) != str(pk):   # doble juego: cada uno con sus abridores
            continue
        if s.get("local") == L and s.get("visita") == V_ and abs((t - t0).total_seconds()) < 8 * 3600 and s.get("sp_local") and s.get("sp_visita"):
            ml = next((m for m in s.get("mercados") or [] if m["mercado"] == "moneyline" and m["lado"] == "local"), None)
            if not ml or ml.get("p_final") is None:
                continue
            fin = lambda m: float(m["p_mezcla"] if m.get("p_mezcla") is not None else m["p_final"])  # noqa: E731  25-dic: motor y TriunfoBet combinados, lo mismo que usan los picks
            ov = next((m for m in s["mercados"] if m["mercado"] == "total" and m["lado"] == "over" and m.get("linea") is not None), None)
            return {"l": s["sp_local"], "v": s["sp_visita"], "gen": s.get("generado"), "p": float(ml["p_final"]), "pf": fin(ml),
                    "linea": float(ov["linea"]) if ov else None, "over": fin(ov) if ov else None, "tot": s.get("tot")}
    return None


def _reparto_lvbp(p_obj, tot, k):
    """Parte del total que le toca al local para que gane con la probabilidad del motor."""
    lo_, hi_ = 0.25, 0.75
    for _ in range(20):
        sh = (lo_ + hi_) / 2
        a, b = _negbin(tot * sh, k, 40000, np.random.default_rng(3)), _negbin(tot * (1 - sh), k, 40000, np.random.default_rng(4))
        pw = (a > b).mean() + (a == b).mean() * sh
        lo_, hi_ = (sh, hi_) if pw < p_obj else (lo_, sh)
    return sh


def _total_lvbp(p_obj, linea, over, k):
    """Total de carreras que da, en esa línea, la misma probabilidad de Over que el motor."""
    lo_, hi_ = 5.0, 22.0
    for _ in range(16):
        tot = (lo_ + hi_) / 2
        sh = _reparto_lvbp(p_obj, tot, k)
        a, b = _negbin(tot * sh, k, 200_000, np.random.default_rng(5)), _negbin(tot * (1 - sh), k, 200_000, np.random.default_rng(6))
        T = a + b + (a == b)   # empate: extra innings, una carrera más (igual que en la tarjeta)
        dec = (T != linea).mean()
        lo_, hi_ = (tot, hi_) if (T > linea).mean() / max(dec, 1e-9) < over else (lo_, tot)
    return tot


def aplicar_abridores(juegos, ahora):
    """Para tb_rapido (cada 10 min): si el motor ya corrió con los abridores de un juego de la LVBP, su tarjeta pasa a esos números."""
    sen, n = _senales_lvbp(), 0
    for g in juegos:
        if not beisbol.es(g.get("deporte")) or g.get("en_juego") or datetime.fromisoformat(g["inicio"]) <= ahora:
            continue
        s = _senal_de(sen, g["local"], g["visita"], g["inicio"], g.get("mlb"))
        if s and (g.get("abr") or {}).get("gen") != s["gen"]:
            g.update(_tarjeta_lvbp(g["local"], g["visita"], {k_: g[k_] for k_ in ("local", "visita", "inicio", "sin_hora", "mlb", "doble") if k_ in g},
                                   None, None, None, g.get("datos") or [], s, _lvbp_k(g["deporte"]), g["deporte"]))
            n += 1
    return n


def _tarjeta_lvbp(L, V_, p, p_obj, tot, lt, datos, s, k, liga="LVBP"):
    """s = la corrida con abridores publicados (_senal_de) o None (provisional, con abridor promedio)."""
    motor = p_obj
    if s:
        motor, p_obj, lt = s["p"], s["pf"], s["linea"] or lt
        tot = _total_lvbp(p_obj, s["linea"], s["over"], k) if s["linea"] else (s.get("tot") or tot or 12.0)
    rng = np.random.default_rng(zlib.crc32(f"{L}{V_}{p['inicio'][:10]}".encode()))
    sh = _reparto_lvbp(p_obj, tot, k)
    A, B = _negbin(tot * sh, k, 200_000, rng), _negbin(tot * (1 - sh), k, 200_000, rng)
    emp = A == B   # extra innings: según fuerza
    gana_l = rng.random(len(A)) < sh
    A, B = A + (emp & gana_l), B + (emp & ~gana_l)
    M, T = (A - B).astype(float), (A + B).astype(float)
    g = _tarjeta(liga, liga, p, _corto(L), _corto(V_), None, [(f"Motor {liga}", motor)], p_obj, M, T, -1.5 if p_obj >= 0.5 else 1.5,
                 lt, [], True, datos,
                 extra=[f"Abridores: {s['v']} ({_corto(V_)}) vs {s['l']} ({_corto(L)})." if s else
                        "Provisional: sin abridores publicados. El motor corre solo cuando salgan.",
                        f"Carreras esperadas: {_corto(L)} {tot * sh:.1f} – {tot * (1 - sh):.1f} {_corto(V_)}"])
    g.update({k_: p[k_] for k_ in ("mlb", "doble") if p.get(k_)})
    if p.get("doble"):
        g["id"] += f"|{p['doble']}"
    g["abr"] = {"l": s["l"], "v": s["v"], "gen": s["gen"]} if s else None
    g["aviso"] = f"Sin cuotas: The Odds API no cubre la {liga}. Compara tú: cuota justa del favorito " + \
                 f"{1 / max(p_obj, 1 - p_obj):.2f} (si tu casa paga más que eso con 3 % de margen, hay valor)." if s else \
                 "Todavía no hay abridores: este número es provisional y no se usa para buscar valor."
    return g


# 28-dic (Andrés: «¿por qué no sale el comodín?»): los juegos de la LVBP entraban a la página solo si el motor los había corrido. Ahora un
# juego sale en cuanto la liga lo publica, corra o no el motor; y lo que la liga anunció y todavía no puso en su calendario va aquí a mano
# (deja de usarse solo cuando aparece el oficial).
_LE, _TI, _TG, _CA, _AG = "Leones del Caracas", "Tiburones de La Guaira", "Tigres de Aragua", "Cardenales de Lara", "Aguilas del Zulia"
# 1-ene: primera semana del Round Robin (calendario de la liga del 31-dic, en El Nacional y El Informador); en statsapi todavía no estaba
LVBP_ANUNCIADOS = [(l, v, f"2027-01-{d}:00-04:00" if ":" not in d else f"2027-01-{d}-04:00") for l, v, d in (
    (_LE, _TI, "02T19"), (_CA, _TG, "02T19"), (_LE, _AG, "03T17"), (_TG, _TI, "03T19:30"), (_TG, _AG, "04T19"), (_CA, _TI, "04T19"), (_LE, _AG, "05T19"),
    (_TG, _CA, "05T19"), (_LE, _CA, "06T19"), (_TI, _AG, "06T19"), (_TI, _TG, "07T18"), (_LE, _CA, "07T19"))]


def _temporada_lvbp(L, V_, liga="LVBP"):
    """(probabilidad del local, carreras esperadas) con los juegos de la temporada; casi todo es ventaja de casa: medido el 28-dic con
    164 juegos, las carreras de cada equipo no mejoran el pronóstico y jugar en casa sí (58 % de triunfos del local)."""
    try:
        cj = json.load(open(os.path.join(DATOS, "cache", f"{liga.lower()}_cajas.json"), encoding="utf-8")).values()
    except (OSError, ValueError):
        cj = []
    F, C, N, tot = {}, {}, {}, 0
    for x in cj:
        e = x.get("eq") or {}
        if len(e) != 2 or any(q.get("carreras") is None for q in e.values()):
            continue
        for t, r in ((a, b) for a in e for b in e if a != b):
            F[t], C[t], N[t] = F.get(t, 0) + e[t]["carreras"], C.get(t, 0) + e[r]["carreras"], N.get(t, 0) + 1
            tot += e[t]["carreras"]
    K, casa = 60, 1.06
    mu = tot / sum(N.values()) if N else 6.1
    q = lambda c, t: (c.get(t, 0) + K * mu) / (N.get(t, 0) + K) / mu  # noqa: E731
    a, b = mu * q(F, L) * q(C, V_) * casa, mu * q(F, V_) * q(C, L) / casa
    return a ** 1.83 / (a ** 1.83 + b ** 1.83), a + b


def _datos_lvbp(an, L, V_):
    if L not in an or V_ not in an:
        return []
    a_, b_ = an[L], an[V_]
    filas = [[n, f"{a_.get(c):.2f}" if a_.get(c) is not None else "—", f"{b_.get(c):.2f}" if b_.get(c) is not None else "—"]
             for c, n in (("carreras", "carreras anotadas"), ("carreras_c", "carreras permitidas"), ("hits", "hits"),
                          ("hr", "jonrones"), ("ponches", "ponches (bateando)"), ("boletos", "boletos (bateando)"),
                          ("total_prom", "total por juego"))]
    filas.append(["últimos 5", " ".join(x["r"] for x in a_.get("ultimos", [])), " ".join(x["r"] for x in b_.get("ultimos", []))])
    return [{"t": "Promedios por juego de la temporada", "cab": ["", _corto(L), _corto(V_)], "filas": filas}]


def _lvbp_sin_motor(sal, horas, fechas, an, senales, k, ahora, liga="LVBP"):
    """Los juegos del calendario oficial (o anunciados) que el motor todavía no corrió."""
    hay = {(g["local"], g["visita"], g["inicio"][:10], g.get("doble")) for g in sal}
    xs = [(L, V_, f, _hora_lvbp(hr, n)) for (L, V_, f), hr in horas.items() if beisbol.liga_de(L) == liga for n in range(len(hr))]
    con = {(frozenset((L, V_)), f) for L, V_, f in horas}
    xs += [(L, V_, ini[:10], {"inicio": ini, "sin_hora": False}) for L, V_, ini in LVBP_ANUNCIADOS if liga == "LVBP" and (frozenset((L, V_)), ini[:10]) not in con]
    out = []
    for L, V_, f, h in xs:
        if f not in fechas or "Determined" in L + V_ or (L, V_, f, h.get("doble")) in hay or datetime.fromisoformat(h["inicio"]) <= ahora:
            continue
        p_obj, tot = _temporada_lvbp(L, V_, liga)
        g = _tarjeta_lvbp(L, V_, {"local": L, "visita": V_, **h}, p_obj, tot, None, _datos_lvbp(an, L, V_),
                          _senal_de(senales, L, V_, h["inicio"], h.get("mlb")), k, liga)
        if not g["abr"]:
            for x in g["fuentes"]:
                if x["n"] == f"Motor {liga}":
                    x["n"] = "Temporada"
            g["pocas"] = [t.replace("según el motor (sin precio de Pinnacle: no hay pick)", "en casa, según la temporada") for t in g["pocas"]]
        out.append(g)
    return out


def lvbp(hoy, ahora=None):
    try:
        vit = json.load(open(os.path.join(DATOS, "vitrina.json"), encoding="utf-8"))
        t = vit["tablas"]["previa"]
        rows = [dict(zip(t["cols"], r)) for r in t["data"]]
        an = json.load(open(os.path.join(DATOS, "analisis.json"), encoding="utf-8")).get("lvbp") or {}
    except (OSError, KeyError, ValueError):
        return []
    fechas = {(hoy + timedelta(days=k)).isoformat() for k in (0, 1)}
    k = _lvbp_k()
    horas = _horas_lvbp()
    senales = _senales_lvbp()
    sal, van = [], {}
    for r in rows:
        if r["deporte"] == "LVBP":
            q = (r["local"], r["visitante"], r["fecha"])
            van[q] = van.get(q, -1) + 1    # el doble juego trae dos filas iguales: la primera es el primero
        if r["deporte"] != "LVBP" or r["fecha"] not in fechas or r.get("marcador") or r.get("p_local") is None or not r.get("total_pred"):
            continue
        L, V_ = r["local"], r["visitante"]
        hr = horas.get((L, V_, r["fecha"])) or []
        p_obj, tot = float(r["p_local"]), float(r["total_pred"])
        datos = _datos_lvbp(an, L, V_)
        # hora real de statsapi; si no la tiene, 7 pm sin hora exacta
        p = {"local": L, "visita": V_, **(_hora_lvbp(hr, van[q]) or {"inicio": r["fecha"] + "T19:00-04:00", "sin_hora": True})}
        g = _tarjeta_lvbp(L, V_, p, p_obj, tot, float(r["linea_total"]) if r.get("linea_total") else None, datos,
                          _senal_de(senales, L, V_, p["inicio"], p.get("mlb")), k)
        sal.append(g)
    try:
        sal += _lvbp_sin_motor(sal, horas, fechas, an, senales, k, ahora or datetime.now(timezone.utc))
    except Exception as e:  # noqa: BLE001
        AVISOS.append(f"LVBP sin motor: {type(e).__name__} {e}")
    return sal


CCS_ = timezone(timedelta(hours=-4))


def caribe(liga, hoy, ahora=None):
    """LIDOM y LMP (1-ene): la previa de caribe.py; lo que todavía no corrió entra igual con su localía."""
    an, previa = {}, {}
    try:
        an = json.load(open(os.path.join(DATOS, "analisis.json"), encoding="utf-8")).get(liga.lower()) or {}
    except (OSError, ValueError):
        pass
    try:
        previa = json.load(open(os.path.join(DATOS, "caribe.json"), encoding="utf-8")).get("juegos") or {}
    except (OSError, ValueError):
        pass
    fechas = {(hoy + timedelta(days=k)).isoformat() for k in (0, 1)}
    horas, senales, k, sal = _horas_lvbp(), _senales_lvbp(), _lvbp_k(liga), []
    por = {pk: _hora_lvbp(hr, n) for hr in horas.values() for n, (_, pk) in enumerate(hr)}
    for pk, x in previa.items():
        if x.get("liga") != liga:
            continue
        h = por.get(str(pk)) or {"inicio": datetime.fromisoformat(x["inicio"].replace("Z", "+00:00")).astimezone(CCS_).isoformat(timespec="minutes"),
                                 "sin_hora": False, "mlb": pk, **({"doble": 2} if x.get("n") == 2 else {})}
        if h["inicio"][:10] not in fechas:
            continue
        L, V_ = x["local"], x["visita"]
        sal.append(_tarjeta_lvbp(L, V_, {"local": L, "visita": V_, **h}, x["p"], x["ml"] + x["mv"], None, _datos_lvbp(an, L, V_),
                                 _senal_de(senales, L, V_, h["inicio"], pk), k, liga))
    return sal + _lvbp_sin_motor(sal, horas, fechas, an, senales, k, ahora or datetime.now(timezone.utc), liga)


def _corto(n):
    return n.split(" de ")[0].split(" del ")[0] if " de" in n else n


# ---------------------------------------------------------------- NCAAB
def ncaab(hoy):
    try:
        me = json.load(open(os.path.join(DATOS, "motores_eeuu.json"), encoding="utf-8"))["deportes"]["NCAAB"]["juegos"]
    except (OSError, KeyError, ValueError):
        return []
    try:
        for x in json.load(open(os.path.join(DATOS, "motores_eeuu_historial.json"), encoding="utf-8"))["juegos"]:
            if x.get("deporte") == "NCAAB" and x.get("marcador"):
                gl_, gv_ = (int(z) for z in x["marcador"].split("-"))
                RES[("NCAAB", str(x["k_local"]), str(x["k_visita"]), x["fecha"])] = (gl_, gv_)
    except (OSError, ValueError, KeyError):
        pass
    dias = {hoy.isoformat(), (hoy + timedelta(days=1)).isoformat()}
    t = ME.temporada_actual(hoy)
    caja = os.path.join(ME.TMP, f"mbb_box_{t}.parquet")
    ff, R = {}, None
    if os.path.exists(caja):
        from eeuu import ncaab_datos, ncaab_motor
        b = pd.read_parquet(caja)
        b = b[b.game_date < pd.Timestamp(hoy)] if b.game_date.dtype.kind == "M" else b[pd.to_datetime(b.game_date) < pd.Timestamp(hoy)]
        num = ["field_goals_made", "field_goals_attempted", "three_point_field_goals_made", "three_point_field_goals_attempted",
               "free_throws_made", "free_throws_attempted", "offensive_rebounds", "defensive_rebounds", "total_turnovers",
               "team_score", "opponent_team_score", "assists", "steals", "blocks"]
        for c in num:
            b[c] = pd.to_numeric(b[c], errors="coerce")
        b["pos"] = ncaab_datos.posesiones(b)
        op = b[["game_id", "team_id"] + num + ["pos"]].rename(columns={c: "op_" + c for c in num + ["pos", "team_id"]})
        x = b.merge(op, on="game_id")
        x = x[x.team_id != x.op_team_id]
        gq = x.groupby("team_id").sum(numeric_only=True)
        n = x.groupby("team_id").size()
        ff = pd.DataFrame({
            "juegos": n,
            "pts/100 pos (ataque)": 100 * gq.team_score / gq.pos, "pts/100 pos (defensa)": 100 * gq.opponent_team_score / gq.op_pos,
            "ritmo (posesiones)": gq.pos / n,
            "% tiro efectivo": (gq.field_goals_made + 0.5 * gq.three_point_field_goals_made) / gq.field_goals_attempted,
            "% tiro efectivo rival": (gq.op_field_goals_made + 0.5 * gq.op_three_point_field_goals_made) / gq.op_field_goals_attempted,
            "% pérdidas": gq.total_turnovers / gq.pos, "% pérdidas forzadas": gq.op_total_turnovers / gq.op_pos,
            "% rebote ofensivo": gq.offensive_rebounds / (gq.offensive_rebounds + gq.op_defensive_rebounds),
            "tiros libres / tiros": gq.free_throws_attempted / gq.field_goals_attempted,
            "% triples": gq.three_point_field_goals_made / gq.three_point_field_goals_attempted,
        })
        try:
            g = ncaab_datos.juegos([t - 1, t])
            G0, G1 = g[g.temporada == t - 1], g[g.temporada == t]
            prev = ncaab_motor.ajustar(G0, G0.fecha.max() + pd.Timedelta(days=1))
            R = ncaab_motor.ajustar(G1, pd.Timestamp(hoy), prev["r"] if prev else None)
        except Exception as e:  # noqa: BLE001
            AVISOS.append(f"NCAAB ratings: {e}")
    sal = []
    ahora = datetime.now(timezone.utc)
    for j in me:
        if j["inicio"][:10] not in dias or datetime.fromisoformat(j["inicio"]) < ahora - timedelta(hours=3):
            continue
        il, iv = j.get("id_local"), j.get("id_visita")
        mu, tm = j["pts_local"] - j["pts_visita"], j["pts_local"] + j["pts_visita"]
        rng = np.random.default_rng(zlib.crc32(f"{il}{iv}{j['inicio']}".encode()))
        M = np.rint(rng.normal(mu, ME.SD_NCAAB[0], 200_000))
        M = np.where(M == 0, np.where(rng.random(len(M)) < norm.cdf(mu / ME.SD_NCAAB[0]), 1, -1), M)
        T = np.rint(rng.normal(tm, ME.SD_NCAAB[1], 200_000))
        pm, pk, pf = j["p_motor"], j.get("p_mercado"), j.get("p_final") or j["p_motor"]
        ap = []
        for lado in j.get("lados", []):
            es_l = lado["nombre"] == j["local"]
            pp = lado["p_final"]
            dec = (1 + lado["ventaja_final"]) / pp if pp else None
            ap.append((f"{lado['nombre']}", lado.get("casa") or "mejor casa", dec, pp, pm if es_l else 1 - pm, (pk if es_l else 1 - pk) if pk is not None else None, {"m": "ml", "lado": "l" if es_l else "v"}))
        V = valor(ap)
        datos = []
        if len(ff) and il in ff.index and iv in ff.index:
            filas = []
            for c in ff.columns:
                a_, b_ = ff.loc[il, c], ff.loc[iv, c]
                fmt = (lambda v: f"{v:.0%}") if c.startswith("%") else (lambda v: f"{v:.2f}" if c == "tiros libres / tiros" else f"{v:.1f}")
                filas.append([c, fmt(a_), fmt(b_)])
            datos.append({"t": "Cuatro factores y eficiencia (temporada)", "cab": ["", j["local"], j["visita"]], "filas": filas})
        if R:
            orden = sorted(R["r"], key=lambda e: -(R["r"][e][0] + R["r"][e][1]))
            pos = {e: i + 1 for i, e in enumerate(orden)}
            filas = [[n, f"{R['r'].get(e, (0, 0, 0))[0]:+.1f} / {R['r'].get(e, (0, 0, 0))[1]:+.1f}", str(pos.get(e, '—'))]
                     for n, e in ((j["local"], il), (j["visita"], iv))]
            datos.append({"t": "Rating ajustado por rival (ataque / defensa, pts por 100 posesiones sobre la media)", "cab": ["", "ataque / defensa", f"puesto de {len(orden)}"], "filas": filas})
        p = {"local": j["local"], "visita": j["visita"], "inicio": j["inicio"], "neutral": j.get("neutral"), "_ids": (str(il), str(iv)) if il and iv else None}
        sal.append(_tarjeta("NCAAB", "NCAAB", p, _sigla(j["local"]), _sigla(j["visita"]), pk, [("Motor NCAAB", pm)], pf, M, T, None, None, V, True, datos,
                            extra=[f"Posesiones esperadas: {j.get('posesiones', 0):.0f}" + (" · cancha neutral" if j.get("neutral") else ""),
                                   "Pocos juegos esta temporada: el motor se apoya en la anterior." if (j.get("pj_local") or 0) < 5 or (j.get("pj_visita") or 0) < 5 else ""]))
        sal[-1]["res"] = ["NCAAB", str(il), str(iv), j["inicio"][:10]]
        sal[-1]["_rc"] = (j.get("rc_local"), j.get("rc_visita"))
        sal[-1]["forma"] = j.get("forma")
    return sal


# ---------------------------------------------------------------- NHL
def nhl(hoy):
    """Tarjetas NHL con el motor de goles + tiros + portero probable (motores_eeuu.json). Pesa 0 en la probabilidad final
    hasta demostrar en vivo que suma (backtest 2016-2023: log-loss 0,667 contra 0,662 del cierre): es opinión y simulación."""
    from eeuu import nhl_motor
    try:
        me = json.load(open(os.path.join(DATOS, "motores_eeuu.json"), encoding="utf-8"))["deportes"]["NHL"]["juegos"]
    except (OSError, KeyError, ValueError):
        return []
    try:   # puck line y total del mercado (ESPN)
        mk = {(j.get("n_local") or j["local"], j.get("n_visita") or j["visita"]): j
              for j in json.load(open(os.path.join(DATOS, "mercado.json"), encoding="utf-8"))["juegos"] if j["deporte"] == "NHL"}
    except (OSError, KeyError, ValueError):
        mk = {}
    dias = {hoy.isoformat(), (hoy + timedelta(days=1)).isoformat()}
    ahora = datetime.now(timezone.utc)
    sal = []
    for j in me:
        if j["inicio"][:10] not in dias or datetime.fromisoformat(j["inicio"]) < ahora - timedelta(hours=3):
            continue
        rng = np.random.default_rng(zlib.crc32(f"{j['local']}{j['visita']}{j['inicio']}".encode()))
        L, V_ = nhl_motor.simular(j["pts_local"], j["pts_visita"], 200_000, rng)
        M, T = (L - V_).astype(float), (L + V_).astype(float)
        pm, pk, pf = j["p_motor"], j.get("p_mercado"), j.get("p_final") or j["p_motor"]
        ap = []
        for lado in j.get("lados", []):
            es_l = lado["nombre"] == j["local"]
            pp = lado["p_final"]
            dec = (1 + lado["ventaja_final"]) / pp if pp else None
            ap.append((lado["nombre"], lado.get("casa") or "mejor casa", dec, pp, pm if es_l else 1 - pm,
                       (pk if es_l else 1 - pk) if pk is not None else None, {"m": "ml", "lado": "l" if es_l else "v"}))
        Vv = valor(ap)
        m = mk.get((j["local"], j["visita"])) or {}
        datos = [{"t": "Porteros y tiros esperados", "cab": ["", j["local"], j["visita"]], "filas": [
            ["Portero", j.get("portero_local") or "—", j.get("portero_visita") or "—"],
            ["Estado del portero", j.get("portero_local_f") or "estimado", j.get("portero_visita_f") or "estimado"],
            ["% de atajadas (encogido)", f"{j['sv_local']:.3f}" if j.get("sv_local") else "—", f"{j['sv_visita']:.3f}" if j.get("sv_visita") else "—"],
            ["Tiros a puerta esperados", f"{j.get('tiros_local', 0):.1f}", f"{j.get('tiros_visita', 0):.1f}"],
            ["Goles esperados", f"{j['pts_local']:.1f}", f"{j['pts_visita']:.1f}"],
            ["Gana por 2 o más (-1.5)", f"{j.get('p_local_m15', 0):.0%}", f"{j.get('p_visita_m15', 0):.0%}"],
            ["Juegos esta temporada", str(j.get("pj_local", "—")), str(j.get("pj_visita", "—"))]]}]
        p = {"local": j["local"], "visita": j["visita"], "inicio": j["inicio"]}
        sal.append(_tarjeta("NHL", "NHL", p, _sigla(j["local"]), _sigla(j["visita"]), pk, [("Motor NHL", pm)], pf, M, T,
                            m.get("hcp"), m.get("tot"), Vv, True, datos,
                            extra=[_txt_porteros(j), f"Prórroga o penales: {j.get('p_prorroga', 0):.0%}.",
                                   f"Marcadores más probables: {j['marcadores']}." if j.get("marcadores") else "",
                                   "El motor NHL todavía pesa 0 en la probabilidad final: es opinión hasta probarse en vivo."]))
        if j.get("mercado"):
            informativo(sal[-1], j["mercado"], TXT_SIN_ABRIR)
        sal[-1]["res"] = ["NHL", str(j.get("id_local")), str(j.get("id_visita")), j["inicio"][:10]]
        sal[-1]["_rc"] = (j.get("rc_local"), j.get("rc_visita"))
        sal[-1]["forma"] = j.get("forma")
    return sal


def _txt_porteros(j):
    f = [j.get("portero_local_f") or "estimado", j.get("portero_visita_f") or "estimado"]
    t = f"Porteros: {j.get('portero_visita')} ({f[1]}) vs {j.get('portero_local')} ({f[0]})."
    return t + (" Estimado: ESPN no lo ha publicado; el motor usa al que más juega." if "estimado" in f else "")


def _mariscales_en_duda():
    """{(equipo, mariscal): estado} de datos/jugadores.json: fuera o en duda en el reporte de lesiones."""
    out = {}
    try:
        for x in json.load(open(os.path.join(DATOS, "jugadores.json"), encoding="utf-8"))["juegos"]:
            if x.get("deporte") == "NFL":
                for lado, eq in (("l", x["local"]), ("v", x["visita"])):
                    for b in (x.get(lado) or {}).get("bajas") or []:
                        if b.get("pos") == "QB" and b.get("fuente") == "reporte" and b.get("estado") in ("Fuera", "Duda", "Dudoso", "Lista de lesionados"):
                            out[(eq, _norm(b["nombre"]))] = b["estado"]
    except (OSError, ValueError, KeyError):
        pass
    return out


def _sigla(n):
    w = n.split()
    return " ".join(w[:-1]) if len(w) > 1 else n

# ---------------------------------------------------------------- Fútbol
ESPN_FUT = "https://site.api.espn.com/apis/site/v2/sports/soccer"
ESPN_DESDE = {"ksa.1": "2026-01-01"}   # segunda mitad de la temporada pasada y la actual (el modelo pesa más lo reciente)


def filas_espn(liga, hoy, max_pedidos=160, desde=None, dia_ok=None):
    """Marcadores de una liga de fútbol desde ESPN (para ligas que football-data no tiene). ESPN solo acepta un día por
    pedido: se guardan en datos/cache/espn_futbol.json y cada corrida baja solo los días que faltan (y los 3 últimos,
    por si hubo cambios). dia_ok(fecha) → False para saltar días sin partidos (las copas UEFA juegan martes a jueves).
    Devuelve filas (fecha, local, visita, gl, gv, div) como las de football-data."""
    from actualizar import bajar
    ruta = os.path.join(DATOS, "cache", "espn_futbol.json")
    try:
        cache = json.load(open(ruta, encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    dias = cache.setdefault(liga, {})
    d0 = date.fromisoformat(desde or ESPN_DESDE.get(liga, f"{hoy.year - 1}-08-01"))
    pedidos = 0
    d = hoy - timedelta(days=1)
    while d >= d0 and pedidos < max_pedidos:   # de lo más reciente hacia atrás: lo nuevo primero
        k = d.strftime("%Y%m%d")
        if dia_ok and not dia_ok(d):
            d -= timedelta(days=1)
            continue
        if k not in dias or (hoy - d).days <= 3:
            try:
                ev = json.loads(bajar(f"{ESPN_FUT}/{liga}/scoreboard?dates={k}")).get("events", [])
                fil = []
                for e in ev:
                    if not ((e.get("status") or {}).get("type") or {}).get("completed"):
                        continue
                    c = {x["homeAway"]: x for x in e["competitions"][0]["competitors"]}
                    if "home" in c and "away" in c:
                        fil.append([c["home"]["team"]["displayName"], c["away"]["team"]["displayName"],
                                    int(float(c["home"].get("score") or 0)), int(float(c["away"].get("score") or 0))])
                dias[k] = fil
            except Exception as e:  # noqa: BLE001
                AVISOS.append(f"ESPN {liga} {k}: {type(e).__name__}")
            pedidos += 1
        d -= timedelta(days=1)
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, separators=(",", ":"))
    filas = []
    for k, fil in dias.items():
        f_ = datetime.strptime(k, "%Y%m%d")
        filas += [(f_, l_, v_, gl_, gv_, "ESPN:" + liga) for l_, v_, gl_, gv_ in fil]
    return filas


# ---------------------------------------------------------------- copas UEFA (19-dic)
# Champions, Europa y Conference no tienen liga propia en football-data. El motor junta la fuerza de cada equipo en su
# liga (ataque y defensa del modelo de esa liga) con un NIVEL por liga que se aprende de los partidos entre equipos de
# ligas distintas en las copas UEFA (ESPN, desde la temporada 2025-26, con las previas). Los equipos de ligas sin datos
# (Chequia, Croacia, Serbia…) tienen fuerza propia sacada solo de sus partidos europeos.
UEFA_ESPN = {"uefa.champions": None, "uefa.europa": None, "uefa.europa.conf": None,
             "uefa.champions_qual": (6, 7, 8), "uefa.europa_qual": (6, 7, 8), "uefa.europa.conf_qual": (6, 7, 8)}
UEFA_DESDE = "2025-06-20"
LIGAS_UEFA = {"E0", "SP1", "D1", "I1", "F1", "N1", "P1", "B1", "T1", "G1", "SC0", "AUT", "DNK", "SWZ", "NOR", "SWE", "POL", "ROU",
              "IRL", "FIN"}
UEFA_CLAVES = ("soccer_uefa_champs_league", "soccer_uefa_europa_league", "soccer_uefa_europa_conference_league")
ALIAS_ESPN = {"Internazionale": "Inter", "Inter Milan": "Inter", "Paris Saint-Germain": "Paris SG", "Bayer Leverkusen": "Leverkusen",
              "Borussia Dortmund": "Dortmund", "Atlético Madrid": "Ath Madrid", "Atletico Madrid": "Ath Madrid",
              "Athletic Club": "Ath Bilbao", "Sporting CP": "Sp Lisbon", "FC Porto": "Porto", "SC Braga": "Sp Braga",
              "Vitória de Guimarães": "Guimaraes", "Red Bull Salzburg": "Salzburg", "FC Salzburg": "Salzburg",
              "Eintracht Frankfurt": "Ein Frankfurt", "Borussia Mönchengladbach": "M'gladbach", "AZ Alkmaar": "AZ Alkmaar",
              "Olympiacos": "Olympiakos", "PAOK Salonika": "PAOK", "AEK Athens": "AEK", "Union St.-Gilloise": "St. Gilloise",
              "Union Saint-Gilloise": "St. Gilloise", "Real Betis": "Betis", "Celta Vigo": "Celta", "Real Sociedad": "Sociedad",
              "Rayo Vallecano": "Vallecano", "Manchester United": "Man United", "Manchester City": "Man City",
              "Tottenham Hotspur": "Tottenham", "Nottingham Forest": "Nott'm Forest", "Newcastle United": "Newcastle",
              "Aston Villa": "Aston Villa", "Crystal Palace": "Crystal Palace", "Olympique Lyonnais": "Lyon", "Lyon": "Lyon",
              "Olympique de Marseille": "Marseille", "Marseille": "Marseille", "AS Monaco": "Monaco", "Lille": "Lille",
              "Stade Rennais": "Rennes", "RC Strasbourg": "Strasbourg", "Strasbourg": "Strasbourg", "FC Copenhagen": "FC Copenhagen",
              "FC Midtjylland": "Midtjylland", "Bodø/Glimt": "Bodo/Glimt", "BSC Young Boys": "Young Boys", "FC Basel": "Basel",
              "FC Twente": "Twente", "Feyenoord Rotterdam": "Feyenoord", "PSV Eindhoven": "PSV Eindhoven", "Club Brugge": "Club Brugge",
              "Royal Antwerp": "Antwerp", "KRC Genk": "Genk", "Racing Genk": "Genk", "Galatasaray": "Galatasaray",
              "Fenerbahçe": "Fenerbahce", "Beşiktaş": "Besiktas", "Besiktas": "Besiktas", "Celtic": "Celtic", "Rangers": "Rangers",
              "Brighton & Hove Albion": "Brighton", "F.C. København": "FC Copenhagen", "Heart of Midlothian": "Hearts",
              "AGF": "Aarhus", "Besiktas JK": "Besiktas", "Atalanta BC": "Atalanta", "Sint-Truidense": "St Truiden",
              "Sint-Truiden": "St Truiden"}


CIUDADES = {"warsaw", "warszawa", "poznan", "krakow", "vienna", "wien", "athens", "lisbon", "lisboa", "prague", "praha",
            "rotterdam", "amsterdam", "eindhoven", "istanbul", "glasgow", "brugge", "bruges", "munich", "munchen", "milan",
            "milano", "rome", "roma", "turin", "torino", "madrid", "barcelona", "sevilla", "bilbao", "london", "copenhagen",
            "kobenhavn", "oslo", "stockholm", "bucharest", "bucuresti", "salzburg", "graz", "linz", "zurich", "basel", "bern",
            "geneva", "lyon", "marseille", "paris", "lille", "porto", "braga", "piraeus", "thessaloniki", "salonika",
            "alkmaar", "enschede", "arnhem", "frankfurt", "leipzig", "berlin", "stuttgart", "dortmund", "mainz", "freiburg",
            "napoli", "naples", "genoa", "florence", "bologna", "bergamo", "malmo", "goteborg", "gothenburg", "trondheim",
            "bergen", "molde", "aarhus", "herning", "cluj", "craiova", "genk", "gent", "ghent", "anderlecht", "brussels",
            "napoca", "czestochowa", "bialystok", "helsinki", "kuopio", "turku", "tampere", "seinajoki"}
ALIAS_X = {"Hapoel Be'er Sheva": "Hapoel Be'er", "Hapoel Beer Sheva": "Hapoel Be'er", "Crvena Zvezda": "Red Star Belgrade", "FK Crvena Zvezda": "Red Star Belgrade", "Red Star": "Red Star Belgrade",
           "Dinamo Zagreb": "Dinamo Zagreb", "GNK Dinamo Zagreb": "Dinamo Zagreb", "Ferencvarosi TC": "Ferencvaros",
           "Ferencváros": "Ferencvaros", "Qarabag FK": "FK Qarabag", "Qarabağ": "FK Qarabag", "FC Copenhagen": "F.C. København"}


GENERICOS = RELLENO | {"if", "ifk", "bk", "fk", "sk", "aif", "kaa", "nk", "jk", "se", "sports", "sport", "royal", "nec", "afc",
                       "pfc", "pfk", "kf", "hnk", "gnk", "ofk", "bfc", "csm",
                       "bc", "fc", "ac", "as", "sv", "vfl", "1", "1899", "1909", "1948", "1923", "1999", "03", "04", "05", "kv", "ff"}
_TR = str.maketrans({"ø": "o", "Ø": "o", "æ": "ae", "Æ": "ae", "å": "a", "ß": "ss", "ł": "l", "Ł": "l", "đ": "d", "ı": "i", "&": " "})


def _tok(n):
    """Palabras propias del nombre de un club (sin acentos ni relleno de club: «Brøndby IF» → {brondby})."""
    import unicodedata as _u
    t = _u.normalize("NFKD", str(n).translate(_TR)).encode("ascii", "ignore").decode().lower()
    return {w for w in re.findall(r"[a-z0-9]+", t) if w not in GENERICOS}


def _unir_eq(n, cands, difuso=False):
    """Busca n entre cands por palabras propias: las de uno contenidas en las del otro y que no haya dos candidatos.
    Lo que sobra tiene que ser una ciudad o relleno de club («Raków Częstochowa» → Rakow; «AEK Larnaca» no es «AEK»;
    «Dinamo Brest» no es el Brest francés).
    difuso: además acepta una sola palabra muy parecida (para «Omonoia» / «Omonia Nicosia»)."""
    tn = _tok(n)
    if not tn:
        return None
    toks = {c: _tok(c) for c in cands}
    buenos = []
    for c, tc in toks.items():
        if not tc:
            continue
        if tc == tn:
            return c
        # lo que sobra en el nombre buscado solo puede ser la ciudad («Dinamo Brest» no es el Brest francés); al revés no
        # se acepta nada («Dinamo City» de Albania no es el Dinamo Bucuresti)
        if tc < tn and not ((tn - tc) - CIUDADES):
            buenos.append(c)
    if len(buenos) == 1:
        return buenos[0]
    if difuso and not buenos:
        import difflib as _d
        par = [(c, max(_d.SequenceMatcher(None, a, b).ratio() for a in tn for b in tc)) for c, tc in toks.items() if tc]
        par = sorted(par, key=lambda t: -t[1])
        if par and par[0][1] >= 0.85 and (len(par) == 1 or par[1][1] < 0.8):
            return par[0][0]
    return None


def filas_uefa(hoy, max_pedidos=300):
    filas = []
    por_slug = max(20, max_pedidos // len(UEFA_ESPN))
    for slug, meses in UEFA_ESPN.items():
        ok = (lambda d, m=meses: d.weekday() in (1, 2, 3) and (m is None and d.month not in (6, 7) or m is not None and d.month in m))
        try:
            filas += filas_espn(slug, hoy, max_pedidos=por_slug, desde=UEFA_DESDE, dia_ok=ok)
        except Exception as e:  # noqa: BLE001
            AVISOS.append(f"ESPN {slug}: {type(e).__name__}: {e}")
    return filas


def modelo_uefa(filas, R_EQ, EQ_LIGA, fecha, vida=540.0, ancla_l=3.0, ancla_x=4.0):
    """Ajusta el nivel de cada liga (y la fuerza de los equipos sin liga) con los partidos europeos anteriores a fecha.
    Devuelve una función (local, visita) → (goles esperados local, visita) o None si falta un equipo, y el mapa de nombres."""
    from scipy.optimize import minimize
    nom = {}
    # solo primeras divisiones europeas: «Red Star Belgrade» no es el Red Star de la Ligue 2, ni «Racing Luxembourg» el
    # Racing Club argentino
    todos = [t for t in R_EQ if EQ_LIGA.get(t) in LIGAS_UEFA]
    R_EQ = {t: R_EQ[t] for t in todos}

    def clave(n):
        if n in nom:
            return nom[n]
        k = n if n in R_EQ else ALIAS_ESPN.get(n) if ALIAS_ESPN.get(n) in R_EQ else ALIAS.get(n) if ALIAS.get(n) in R_EQ else None
        if k is None:
            k = _unir_eq(n, todos)
        nom[n] = ("fd", k) if k else ("x", n)
        return nom[n]
    g = [(f, clave(l), clave(v), gl, gv) for f, l, v, gl, gv, _ in filas if f < fecha]
    if len(g) < 50:
        return None, nom
    ligas = sorted({EQ_LIGA[k[1]] for _, a, b, _, _ in g for k in (a, b) if k[0] == "fd"})
    otros = sorted({k[1] for _, a, b, _, _ in g for k in (a, b) if k[0] == "x"})
    li, xi = {c: i for i, c in enumerate(ligas)}, {n: i for i, n in enumerate(otros)}
    nl, nx = len(ligas), len(otros)
    eqs = sorted({k for _, a, b, _, _ in g for k in (a, b)})
    ei = {k: i for i, k in enumerate(eqs)}
    ne = len(eqs)
    base_a = np.array([R_EQ[k[1]]["r"][k[1]][0] if k[0] == "fd" else 0.0 for k in eqs])
    base_d = np.array([R_EQ[k[1]]["r"][k[1]][1] if k[0] == "fd" else 0.0 for k in eqs])
    eq_l = np.array([li[EQ_LIGA[k[1]]] if k[0] == "fd" else -1 for k in eqs])
    eq_x = np.array([xi[k[1]] if k[0] == "x" else -1 for k in eqs])
    il = np.array([ei[a] for _, a, _, _, _ in g])
    iv = np.array([ei[b] for _, _, b, _, _ in g])
    gl = np.array([x[3] for x in g], float)
    gv = np.array([x[4] for x in g], float)
    w = 0.5 ** (np.array([(fecha - x[0]).days for x in g]) / vida)
    esfd, esx = eq_l >= 0, eq_x >= 0

    def fuerzas(x):
        S, sx, U, V = x[2:2 + nl], x[2 + nl], x[3 + nl:3 + nl + nx], x[3 + nl + nx:]
        A, D = base_a.copy(), base_d.copy()
        A[esfd] += S[eq_l[esfd]]
        D[esfd] += S[eq_l[esfd]]
        A[esx] = sx + U[eq_x[esx]]
        D[esx] = sx + V[eq_x[esx]]
        return A, D

    def f(x):
        mu, h = x[0], x[1]
        A, D = fuerzas(x)
        Ll, Lv = mu + h + A[il] - D[iv], mu + A[iv] - D[il]
        el, ev = np.exp(Ll), np.exp(Lv)
        rl, rv = w * (el - gl), w * (ev - gv)
        S, U, V = x[2:2 + nl], x[3 + nl:3 + nl + nx], x[3 + nl + nx:]
        val = np.sum(w * (el - gl * Ll)) + np.sum(w * (ev - gv * Lv)) + ancla_l * S @ S + ancla_x * (U @ U + V @ V)
        gA = np.bincount(il, rl, ne) + np.bincount(iv, rv, ne)
        gD = -np.bincount(iv, rl, ne) - np.bincount(il, rv, ne)
        gS = np.bincount(eq_l[esfd], gA[esfd] + gD[esfd], nl) + 2 * ancla_l * S
        gsx = np.sum(gA[esx] + gD[esx])
        gU = np.bincount(eq_x[esx], gA[esx], nx) + 2 * ancla_x * U
        gV = np.bincount(eq_x[esx], gD[esx], nx) + 2 * ancla_x * V
        return val, np.concatenate([[rl.sum() + rv.sum(), rl.sum()], gS, [gsx], gU, gV])
    x = minimize(f, np.concatenate([[0.3, 0.2], np.zeros(nl + 1 + 2 * nx)]), jac=True, method="L-BFGS-B").x
    mu, h = x[0], x[1]
    S, sx, U, V = x[2:2 + nl], x[2 + nl], x[3 + nl:3 + nl + nx], x[3 + nl + nx:]
    nivel = {c: float(S[i]) for c, i in li.items()}
    propia = {n: (float(sx + U[i]), float(sx + V[i])) for n, i in xi.items()}

    def fuerza(k):
        if k[0] == "fd":
            c = EQ_LIGA.get(k[1])
            if c not in nivel:   # liga sin partidos europeos en la muestra: nivel 0 (el promedio)
                nivel[c] = 0.0
            a, d = R_EQ[k[1]]["r"][k[1]]
            return a + nivel[c], d + nivel[c]
        return propia.get(k[1])

    def esperados(local, visita):
        fl, fv = fuerza(local), fuerza(visita)
        if fl is None or fv is None:
            return None
        return math.exp(mu + h + fl[0] - fv[1]), math.exp(mu + fv[0] - fl[1])
    # empates: real / Poisson en la muestra (como en las ligas)
    pe, re_ = [], []
    for f_, a, b, x1, x2 in g:
        e_ = esperados(a, b)
        if e_:
            pe.append(np.trace(_matriz(*e_, 1.0)))
            re_.append(x1 == x2)
    emp = float(np.clip(np.mean(re_) / np.mean(pe), 0.85, 1.35)) if len(pe) >= 50 else 1.0
    return {"esperados": esperados, "clave": clave, "emp": emp, "nivel": nivel, "n": len(g), "otros": otros, "fd": set(todos)}, nom


def _poisson_ratings(g, fecha, vida=240.0, ancla=8.0):
    from scipy.optimize import minimize
    g = g[g.fecha < fecha]
    w = 0.5 ** ((fecha - g.fecha).dt.days.values / vida)
    eq = pd.Index(sorted(set(g.local) | set(g.visita)))
    n = len(eq)
    il, iv = eq.get_indexer(g.local), eq.get_indexer(g.visita)
    gl, gv = g.gl.values.astype(float), g.gv.values.astype(float)

    def f(x):
        mu, h, a, d = x[0], x[1], x[2:2 + n], x[2 + n:]
        ll_ = mu + h + a[il] - d[iv]
        lv_ = mu + a[iv] - d[il]
        el, ev = np.exp(ll_), np.exp(lv_)
        rl, rv = w * (el - gl), w * (ev - gv)
        val = np.sum(w * (el - gl * ll_)) + np.sum(w * (ev - gv * lv_)) + ancla * (a @ a + d @ d)
        ga = np.bincount(il, rl, n) + np.bincount(iv, rv, n) + 2 * ancla * a
        gd = -np.bincount(iv, rl, n) - np.bincount(il, rv, n) + 2 * ancla * d
        return val, np.concatenate([[rl.sum() + rv.sum(), rl.sum()], ga, gd])
    x = minimize(f, np.concatenate([[0.3, 0.2], np.zeros(2 * n)]), jac=True, method="L-BFGS-B").x
    return {"mu": x[0], "h": x[1], "r": {e: (x[2 + k], x[2 + n + k]) for k, e in enumerate(eq)}}


def _poisson_div(g, fecha, vida=240.0, ancla=8.0):
    """Como _poisson_ratings, con varias divisiones juntas: fuerza = nivel de su división (libre) + fuerza propia (anclada a 0).
    La división de cada equipo es la de su último partido; el nivel se aprende de los que cambiaron de división."""
    from scipy.optimize import minimize
    g = g[g.fecha < fecha].sort_values("fecha")
    w = 0.5 ** ((fecha - g.fecha).dt.days.values / vida)
    eq = pd.Index(sorted(set(g.local) | set(g.visita)))
    n = len(eq)
    ult = {}
    for r in g.itertuples():
        ult[r.local] = r.div
        ult[r.visita] = r.div
    divs = sorted(set(ult.values()))
    nd = len(divs)
    dv_eq = np.array([divs.index(ult[e]) for e in eq])
    il, iv = eq.get_indexer(g.local), eq.get_indexer(g.visita)
    gl, gv = g.gl.values.astype(float), g.gv.values.astype(float)

    def f(x):
        mu, h = x[0], x[1]
        A = np.concatenate([[0.0], x[2:1 + nd]])          # nivel de ataque por división (la primera = 0)
        D = np.concatenate([[0.0], x[1 + nd:nd + nd]])    # nivel de defensa por división
        a, d = x[2 * nd:2 * nd + n], x[2 * nd + n:]
        at, de = A[dv_eq] + a, D[dv_eq] + d
        ll_ = mu + h + at[il] - de[iv]
        lv_ = mu + at[iv] - de[il]
        el, ev = np.exp(ll_), np.exp(lv_)
        rl, rv = w * (el - gl), w * (ev - gv)
        val = np.sum(w * (el - gl * ll_)) + np.sum(w * (ev - gv * lv_)) + ancla * (a @ a + d @ d)
        g_at = np.bincount(il, rl, n) + np.bincount(iv, rv, n)
        g_de = -np.bincount(iv, rl, n) - np.bincount(il, rv, n)
        gA = np.bincount(dv_eq, g_at, nd)[1:]
        gD = np.bincount(dv_eq, g_de, nd)[1:]
        return val, np.concatenate([[rl.sum() + rv.sum(), rl.sum()], gA, gD, g_at + 2 * ancla * a, g_de + 2 * ancla * d])
    x = minimize(f, np.concatenate([[0.3, 0.2], np.zeros(2 * (nd - 1) + 2 * n)]), jac=True, method="L-BFGS-B").x
    A = np.concatenate([[0.0], x[2:1 + nd]])
    D = np.concatenate([[0.0], x[1 + nd:nd + nd]])
    a, d = x[2 * nd:2 * nd + n], x[2 * nd + n:]
    return {"mu": x[0], "h": x[1], "r": {e: (A[dv_eq[k]] + a[k], D[dv_eq[k]] + d[k]) for k, e in enumerate(eq)},
            "niveles": {dv: (round(float(A[i]), 3), round(float(D[i]), 3)) for i, dv in enumerate(divs)}}


def _poisson_cierre(g, fecha, R0, cierre, vida=50.0, ancla=0.15):
    """El mismo motor de goles, alimentado con los goles implícitos en la cuota de cierre de cada partido (22 ligas, 2024-26,
    15.206 partidos: log-loss 1,0225 → 1,0085; el cierre, 0,9983). Sin más/menos de 2,5 el total sale del motor de goles.
    None si faltan cuotas o algún equipo queda fuera."""
    q = [cierre.get((r.div, r.fecha, r.local, r.visita)) for r in g.itertuples()]
    ok = np.array([x is not None for x in q])
    rec = (g.fecha >= fecha - pd.Timedelta(days=120)).values & (g.fecha < fecha).values
    if ok.sum() < 60 or not rec.any() or ok[rec].mean() < 0.8:
        return None
    h = g[ok].copy()
    q = [x for x in q if x is not None]
    T = np.array([sum(_esperados(R0, l, v)) if l in R0["r"] and v in R0["r"] else np.nan for l, v in zip(h.local, h.visita)])
    pO = np.array([np.nan if x[2] is None else x[2] for x in q], float)
    con = ~np.isnan(pO)
    if con.any():
        a, b = fuerza.goles_cierre([x[0] for x, c_ in zip(q, con) if c_], [x[1] for x, c_ in zip(q, con) if c_], pO[con])
        T[con] = a + b
    h["gl"], h["gv"] = fuerza.goles_cierre([x[0] for x in q], [x[1] for x in q], T=np.where(np.isnan(T), 2.6, T))
    R = _poisson_ratings(h, fecha, vida=vida, ancla=ancla)
    act = g[rec]
    return R if (set(act.local) | set(act.visita)) <= set(R["r"]) else None


def _esperados(R, l, v):
    al, dl = R["r"][l]
    av, dv = R["r"][v]
    return math.exp(R["mu"] + R["h"] + al - dv), math.exp(R["mu"] + av - dl)


def _matriz(lh, la, emp, mx=10):
    M = np.outer(poisson.pmf(np.arange(mx + 1), lh), poisson.pmf(np.arange(mx + 1), la))
    M[np.diag_indices_from(M)] *= emp
    return M / M.sum()


def _n(r, k):
    try:
        x = r.get(k)
        return None if x in (None, "") else float(x)
    except (TypeError, ValueError):
        return None


def _guardar_est(r, f, c):
    """Una fila de football-data → una fila por equipo en EST (a favor / en contra)."""
    hg, ag = int(float(r["FTHG"])), int(float(r["FTAG"]))
    par = [(_n(r, "HS"), _n(r, "AS")), (_n(r, "HST"), _n(r, "AST")), (_n(r, "HC"), _n(r, "AC")),
           (_n(r, "HF"), _n(r, "AF")), (_n(r, "HY"), _n(r, "AY")), (_n(r, "HR"), _n(r, "AR"))]
    fs = f.strftime("%Y-%m-%d")
    for eq, casa in ((r["HomeTeam"], True), (r["AwayTeam"], False)):
        fila = [fs, casa, hg if casa else ag, ag if casa else hg]
        for a_, b_ in par:
            fila += [a_, b_] if casa else [b_, a_]
        EST.setdefault(eq, []).append(tuple(fila))
        EST_LIGA.setdefault(eq, c)


def _resumen_eq(eq, fecha, n=10):
    """Promedios de los últimos n partidos de liga antes de la fecha."""
    xs = sorted({x for x in EST.get(eq, []) if x[0] < fecha})[-n:]
    if not xs:
        return None

    def prom(i):
        v = [x[i] for x in xs if x[i] is not None]
        return round(sum(v) / len(v), 2) if v else None

    def pct(cond):
        v = [cond(x) for x in xs]
        v = [b for b in v if b is not None]
        return round(sum(v) / len(v), 3) if v else None

    def sumv(x, i, j):
        return None if x[i] is None or x[j] is None else x[i] + x[j]
    NOM_L = {**LIGAS_FD, "NOR": "Noruega", "SWE": "Suecia", "POL": "Polonia", "ROU": "Rumania", "SWZ": "Suiza"}
    return {"n": len(xs), "liga": NOM_L.get(EST_LIGA.get(eq), EST_LIGA.get(eq)), "desde": xs[0][0], "hasta": xs[-1][0],
            "gf": prom(2), "gc": prom(3), "tiros": prom(4), "tiros_c": prom(5), "arco": prom(6), "arco_c": prom(7),
            "corners": prom(8), "corners_c": prom(9), "faltas": prom(10), "faltas_c": prom(11),
            "amarillas": prom(12), "amarillas_c": prom(13), "rojas": prom(14), "rojas_c": prom(15),
            "o15": pct(lambda x: x[2] + x[3] > 1.5), "o25": pct(lambda x: x[2] + x[3] > 2.5), "o35": pct(lambda x: x[2] + x[3] > 3.5),
            "ambos": pct(lambda x: x[2] > 0 and x[3] > 0),
            "c95": pct(lambda x: None if sumv(x, 8, 9) is None else sumv(x, 8, 9) > 9.5),
            "t45": pct(lambda x: None if sumv(x, 12, 13) is None else sumv(x, 12, 13) > 4.5)}


def estadisticas(l, v, fecha):
    """Últimos 10 de liga de cada equipo y la proyección del partido (promedio de lo que hace uno y lo que permite el otro).
    Sin cuotas: es información, no pick."""
    A, B = _resumen_eq(l, fecha), _resumen_eq(v, fecha)
    if not A and not B:
        return None

    def cruz(k):
        if not A or not B or A.get(k) is None or B.get(k + "_c") is None or B.get(k) is None or A.get(k + "_c") is None:
            return None
        return [round((A[k] + B[k + "_c"]) / 2, 2), round((B[k] + A[k + "_c"]) / 2, 2)]
    pr = {}
    for k, kk in (("goles", "gf"), ("arco", "arco"), ("tiros", "tiros"), ("corners", "corners"), ("faltas", "faltas"),
                  ("amarillas", "amarillas")):
        if kk == "gf":
            pr[k] = None if not A or not B or None in (A["gf"], A["gc"], B["gf"], B["gc"]) else [round((A["gf"] + B["gc"]) / 2, 2), round((B["gf"] + A["gc"]) / 2, 2)]
        else:
            pr[k] = cruz(kk)
    misma = bool(A and B and A["liga"] == B["liga"])
    return {"l": A, "v": B, "proy": pr, "misma_liga": misma}


def _reparto(pk, T):
    """Con el total de goles esperado T fijo, el reparto local/visita que reproduce la diferencia del 1X2 de Pinnacle."""
    objetivo = pk[0] - pk[2]
    a_, b_ = 0.05, 0.95
    for _ in range(30):
        s_ = (a_ + b_) / 2
        M = _matriz(T * s_, T * (1 - s_), 1.0)
        i, j = np.indices(M.shape)
        d = M[i > j].sum() - M[i < j].sum()
        a_, b_ = (s_, b_) if d < objetivo else (a_, s_)
    s_ = (a_ + b_) / 2
    return T * s_, T * (1 - s_), _matriz(T * s_, T * (1 - s_), 1.0)


def _goles_mercado(pk, t):
    """Goles según Pinnacle (para partidos sin modelo, como la Champions): Poisson con los goles esperados de cada lado que
    reproducen el 1X2 y la línea de total de Pinnacle. Devuelve (lh, la, matriz) o None."""
    if pk is None or not t or t.get("linea") is None or t.get("p_over") is None:
        return None
    ln, po = float(t["linea"]), float(t["p_over"])

    def p_over(lh, la):
        M = _matriz(lh, la, 1.0)
        i, j = np.indices(M.shape)
        o = M[(i + j) > ln].sum()
        if float(ln).is_integer():
            o = o / max(1 - M[(i + j) == ln].sum(), 1e-9)
        return o, M

    def total_para(s):
        lo_, hi_ = 0.3, 7.0
        for _ in range(40):
            T = (lo_ + hi_) / 2
            o, _ = p_over(T * s, T * (1 - s))
            lo_, hi_ = (T, hi_) if o < po else (lo_, T)
        return (lo_ + hi_) / 2
    objetivo = pk[0] - pk[2]
    a_, b_ = 0.05, 0.95
    for _ in range(30):
        s_ = (a_ + b_) / 2
        T = total_para(s_)
        _, M = p_over(T * s_, T * (1 - s_))
        i, j = np.indices(M.shape)
        d = M[i > j].sum() - M[i < j].sum()
        a_, b_ = (s_, b_) if d < objetivo else (a_, s_)
    s_ = (a_ + b_) / 2
    T = total_para(s_)
    lh, la = T * s_, T * (1 - s_)
    return lh, la, _matriz(lh, la, 1.0)


def futbol(partidos, hoy):
    if not partidos:
        return []
    try:
        an = json.load(open(os.path.join(DATOS, "analisis.json"), encoding="utf-8")).get("futbol") or {}
    except (OSError, ValueError):
        an = {}
    nom = an.get("nombres", {})
    eqs = an.get("equipos", {})
    a = hoy.year if hoy.month >= 7 else hoy.year - 1
    temps = [f"{str(a - 1)[2:]}{str(a)[2:]}", f"{str(a)[2:]}{str(a + 1)[2:]}"]
    modelos = {}
    d = pd.Timestamp(hoy)
    cache_fd, CIERRE, R_GOLES = {}, {}, {}
    try:   # otros mercados de fútbol (precios.py → mercados_extra.py): por id de evento de The Odds API
        MX = json.load(open(os.path.join(DATOS, "mercados_extra.json"), encoding="utf-8")).get("partidos", {})
    except (OSError, ValueError):
        MX = {}

    def bajar_fd(c):
        if c not in cache_fd and c.startswith("ESPN:"):
            try:
                cache_fd[c] = filas_espn(c[5:], hoy)
            except Exception as e:  # noqa: BLE001
                AVISOS.append(f"ESPN {c}: {type(e).__name__}: {e}")
                cache_fd[c] = []
        if c not in cache_fd:
            filas = []
            try:
                for r in filas_fd(c, temps, dias=730):
                    dd = r["Date"]
                    f = datetime.strptime(dd, "%d/%m/%Y" if len(dd) == 10 else "%d/%m/%y")
                    filas.append((f, r["HomeTeam"], r["AwayTeam"], int(float(r["FTHG"])), int(float(r["FTAG"])), c))
                    CIERRE[(c, f, r["HomeTeam"], r["AwayTeam"])] = fuerza.cierre_fd(r)
                    _guardar_est(r, f, c)
            except Exception as e:  # noqa: BLE001
                AVISOS.append(f"football-data {c}: {e}")
            cache_fd[c] = filas
        return cache_fd[c]
    # solo se arman las copas que tienen partido en la lista (cada copa junta varias divisiones)
    usados = {LIGAS_FUT.get(p["_clave"]) for p in partidos}
    for cod in {c for c in LIGAS_FUT.values() if c and (not c.startswith(("COPA:", "ESPN:")) or c in usados)}:
        partes = cod[5:].split("+") if cod.startswith("COPA:") else [cod]
        filas = [x for c in partes for x in bajar_fd(c)]
        if not filas:
            continue
        g = pd.DataFrame(filas, columns=["fecha", "local", "visita", "gl", "gv", "div"])
        if not cod.startswith("COPA:"):
            for r_ in g.itertuples():
                RES[("F", r_.local, r_.visita, r_.fecha.strftime("%Y-%m-%d"))] = (int(r_.gl), int(r_.gv))
        if cod.startswith("COPA:"):
            R = _poisson_div(g, d)
            print(f"motor copa {cod}: {len(R['r'])} equipos, niveles (ataque, defensa) {R['niveles']}")
        else:
            R = R_GOLES[cod] = _poisson_ratings(g, d)
            try:   # 25-dic: la fuerza se aprende de los goles que esperaba el cierre, no de los que cayeron
                R = _poisson_cierre(g, d, R, CIERRE) or R
            except Exception as e:  # noqa: BLE001
                AVISOS.append(f"fuerza {cod}: {type(e).__name__}: {e}")
        # empates: cociente real / Poisson en los partidos del último año (sirve igual para ligas de año calendario)
        act = g[g.fecha >= d - pd.Timedelta(days=365)]
        pe = [np.trace(_matriz(*_esperados(R, r.local, r.visita), 1.0)) for r in act.itertuples()
              if r.local in R["r"] and r.visita in R["r"]]
        emp = float(np.clip((act.gl == act.gv).mean() / np.mean(pe), 0.85, 1.35)) if len(pe) >= 30 else 1.0
        modelos[cod] = (R, emp)
    for c in LIGAS_SOLO_EST:
        if c not in cache_fd:
            for r_ in bajar_fd(c):
                RES[("F", r_[1], r_[2], r_[0].strftime("%Y-%m-%d"))] = (int(r_[3]), int(r_[4]))
    # goles esperados de cada equipo en su liga (para Champions y Europa, donde no hay modelo propio): equipo -> (R, liga)
    R_EQ, EQ_LIGA = {}, {}
    for c in [c for c in LIGAS_FUT.values() if c and not c.startswith("COPA:")] + list(LIGAS_SOLO_EST):
        if c in modelos:
            Rc = R_GOLES.get(c) or modelos[c][0]   # las copas UEFA siguen con su motor de goles (así se calibró)
        else:
            fil = cache_fd.get(c) or []
            if len(fil) < 60:
                continue
            try:
                Rc = _poisson_ratings(pd.DataFrame(fil, columns=["fecha", "local", "visita", "gl", "gv", "div"]), d)
            except Exception as e:  # noqa: BLE001
                AVISOS.append(f"ratings {c}: {type(e).__name__}: {e}")
                continue
        for eq_ in Rc["r"]:
            if eq_ not in R_EQ:
                R_EQ[eq_] = Rc
                EQ_LIGA[eq_] = c
    todos_fd = list(EST)
    # copas UEFA: motor con el nivel de cada liga (19-dic)
    U = None
    try:   # la caché de partidos europeos se mantiene al día aunque hoy no haya copa (la primera vez baja ~900 días)
        F_UEFA = filas_uefa(hoy, max_pedidos=1500)
    except Exception as e:  # noqa: BLE001
        AVISOS.append(f"copas UEFA (ESPN): {type(e).__name__}: {e}")
        F_UEFA = []
    if F_UEFA and any(p["_clave"] in UEFA_CLAVES for p in partidos):
        try:
            U, _ = modelo_uefa(F_UEFA, R_EQ, EQ_LIGA, pd.Timestamp(hoy))
            if U:
                print(f"motor copas UEFA: {U['n']} partidos europeos, {len(U['nivel'])} ligas con nivel, {len(U['otros'])} equipos sin liga")
        except Exception as e:  # noqa: BLE001
            AVISOS.append(f"motor copas UEFA: {type(e).__name__}: {e}")

    def clave_uefa(n_casa, n_fd):
        if n_fd in U["fd"]:
            return ("fd", n_fd)
        k = U["clave"](n_casa)
        if k[0] == "fd":
            return k
        m = k[1] if k[1] in U["otros"] else ALIAS_X.get(n_casa) if ALIAS_X.get(n_casa) in U["otros"] else \
            _unir_eq(n_casa, U["otros"], difuso=True)
        return ("x", m) if m else None

    def nombre_fd(n, con_liga):
        """Nombre de The Odds API → football-data. En ligas y copas manda el mapa de analisis.json; en Champions y Europa
        (sin liga) se busca también en todas las ligas descargadas."""
        if n in nom:
            return nom[n]
        if con_liga:
            return n
        if n in EST:
            return n
        if ALIAS.get(n) in EST:
            return ALIAS[n]
        return _buscar(n, todos_fd) or n
    sal = []
    for p in partidos:
        cod = LIGAS_FUT.get(p["_clave"])
        l, v = nombre_fd(p["local"], bool(cod)), nombre_fd(p["visita"], bool(cod))
        if cod and cod.startswith("ESPN:") and cod in modelos:   # nombres de ESPN: búsqueda aproximada dentro de la liga
            eqs_m = list(modelos[cod][0]["r"])
            l = l if l in modelos[cod][0]["r"] else (_buscar(p["local"], eqs_m) or l)
            v = v if v in modelos[cod][0]["r"] else (_buscar(p["visita"], eqs_m) or v)
        if p.get("_mercado") and cod in modelos:   # supercopas: los nombres vienen de ESPN
            eqs_m = list(modelos[cod][0]["r"])
            l, v = [x if x in modelos[cod][0]["r"] else ALIAS.get(n) if ALIAS.get(n) in modelos[cod][0]["r"] else (_buscar(n, eqs_m) or x)
                    for x, n in ((l, p["local"]), (v, p["visita"]))]
        ll, le, lv = lado_precio(p, p["local"]), next((x for x in p["lados"] if x["clave"] == "Draw"), None), lado_precio(p, p["visita"])
        pk = np.array([ll["p"], le["p"], lv["p"]]) if ll and le and lv else None
        mot = None
        if cod in modelos and l in modelos[cod][0]["r"] and v in modelos[cod][0]["r"]:
            R, emp = modelos[cod]
            lh, la = _esperados(R, l, v)
            if p.get("_neutral"):   # cancha neutral: promedio de jugar en cada casa
                lv_, ll_ = _esperados(R, v, l)
                lh, la = (lh + ll_) / 2, (la + lv_) / 2
            Mx = _matriz(lh, la, emp)
            i, j = np.indices(Mx.shape)
            pm = np.array([Mx[i > j].sum(), np.trace(Mx), Mx[i < j].sum()])
            mot = (lh, la, Mx, pm)
        elif U and p["_clave"] in UEFA_CLAVES:
            kl, kv = clave_uefa(p["local"], l), clave_uefa(p["visita"], v)
            e_ = U["esperados"](kl, kv) if kl and kv else None
            if e_:
                lh, la = e_
                Mx = _matriz(lh, la, U["emp"])
                i, j = np.indices(Mx.shape)
                mot = (lh, la, Mx, np.array([Mx[i > j].sum(), np.trace(Mx), Mx[i < j].sum()]))
        if mot is None and pk is None:
            continue
        pfin = mezcla3(mot[3], pk) if mot else pk
        if mot:
            lh, la, Mx, pm = mot
            i, j = np.indices(Mx.shape)
            tot = i + j
            goles = [[float(k), round(float(Mx[tot == k].sum()), 5)] for k in range(0, 9)]
            extras = {"o15": float(Mx[tot > 1.5].sum()), "o25": float(Mx[tot > 2.5].sum()), "o35": float(Mx[tot > 3.5].sum()),
                      "ambos": float(Mx[(i > 0) & (j > 0)].sum()),
                      "marcadores": [[f"{a_}-{b_}", round(float(Mx[a_, b_]), 4)] for a_, b_ in
                                     sorted(((a_, b_) for a_ in range(6) for b_ in range(6)), key=lambda x: -Mx[x])[:6]],
                      "xg": [round(lh, 2), round(la, 2)]}
        else:
            goles, extras = None, {}
            gm = _goles_mercado(pk, p.get("tot"))
            fuente_g = "Pinnacle"
            if gm is None and pk is not None and l in R_EQ and v in R_EQ:
                # sin línea de total de Pinnacle: el total sale de los goles que hace y recibe cada uno en su liga
                # (ataque y defensa del modelo de cada liga) y el reparto, del 1X2 de Pinnacle
                RL, RV = R_EQ[l], R_EQ[v]
                al_, dl_ = RL["r"][l]
                av_, dv_ = RV["r"][v]
                mu_ = (RL["mu"] + RV["mu"]) / 2
                T = math.exp(mu_ + RL["h"] + al_ - dv_) + math.exp(mu_ + av_ - dl_)
                gm = _reparto(pk, T)
                fuente_g = "ligas"
            if gm:
                lh_, la_, Mm = gm
                i, j = np.indices(Mm.shape)
                tot = i + j
                goles = [[float(k), round(float(Mm[tot == k].sum()), 5)] for k in range(0, 9)]
                extras = {"o15": float(Mm[tot > 1.5].sum()), "o25": float(Mm[tot > 2.5].sum()), "o35": float(Mm[tot > 3.5].sum()),
                          "ambos": float(Mm[(i > 0) & (j > 0)].sum()),
                          "marcadores": [[f"{a_}-{b_}", round(float(Mm[a_, b_]), 4)] for a_, b_ in
                                         sorted(((a_, b_) for a_ in range(6) for b_ in range(6)), key=lambda x: -Mm[x])[:6]],
                          "xg": [round(lh_, 2), round(la_, 2)], "fuente": fuente_g}
        pmm = mot[3] if mot else [None] * 3
        pkk = pk if pk is not None else [None] * 3
        ap = [(f"{p['local']}", ll["casa"] if ll else "", dec_de(ll), pfin[0], pmm[0], pkk[0], {"m": "1x2", "lado": "l"}),
              ("Empate", le["casa"] if le else "", dec_de(le), pfin[1], pmm[1], pkk[1], {"m": "1x2", "lado": "e"}),
              (f"{p['visita']}", lv["casa"] if lv else "", dec_de(lv), pfin[2], pmm[2], pkk[2], {"m": "1x2", "lado": "v"})]
        # total de goles con precio de Pinnacle (desde el 29-nov): el motor da la probabilidad con su matriz de marcadores
        t = p.get("tot")
        if t and t.get("linea") is not None and t.get("p_over") is not None:
            ln, pko = float(t["linea"]), float(t["p_over"])
            pmo = None
            if mot:
                Mx_ = mot[2]
                i_, j_ = np.indices(Mx_.shape)
                pmo = float(Mx_[(i_ + j_) > ln].sum())
                # línea entera (p. ej. 3): sin el push; la probabilidad queda sobre lo que se decide
                if float(ln).is_integer():
                    pp = float(Mx_[(i_ + j_) == ln].sum())
                    pmo = pmo / max(1 - pp, 1e-6)
            pfo = mezcla2(pmo, pko)
            for lado, nombre, pf_, pm_, pk_ in (("over", f"Más de {ln:g} goles", pfo, pmo, pko),
                                               ("under", f"Menos de {ln:g} goles", 1 - pfo, None if pmo is None else 1 - pmo, 1 - pko)):
                o = t.get(lado)
                if o:
                    ap.append((nombre, o["casa"], float(o["cuota"]), pf_, pm_, pk_, {"m": "tot", "lado": lado[0], "linea": ln}))
        V = valor(ap)
        # en fútbol el «acuerdo» es que el motor y el mercado señalen el mismo lado con más valor
        acuerdo = bool(mot) and pk is not None and int(np.argmax(mot[3] - pk)) == int(np.argmax(pfin - pk))
        datos = []
        if l in eqs and v in eqs:
            A, B = eqs[l], eqs[v]
            c, f_ = A.get("casa", {}), B.get("fuera", {})
            filas = [[n, f"{c.get(k):.1f} / {c.get(k + '_c'):.1f}" if c.get(k) is not None else "—",
                      f"{f_.get(k):.1f} / {f_.get(k + '_c'):.1f}" if f_.get(k) is not None else "—"]
                     for k, n in (("goles", "goles (a favor / en contra)"), ("tiros", "tiros"), ("arco", "tiros al arco"),
                                  ("corners", "córners"), ("faltas", "faltas"), ("amarillas", "amarillas"))]
            filas.append(["% más de 2.5 / ambos anotan", f"{A.get('mas25', 0):.0%} / {A.get('ambos', 0):.0%}",
                          f"{B.get('mas25', 0):.0%} / {B.get('ambos', 0):.0%}"])
            filas.append(["últimos 5", " ".join(x["r"] for x in A.get("ultimos", [])), " ".join(x["r"] for x in B.get("ultimos", []))])
            datos.append({"t": f"{p['local']} en casa y {p['visita']} fuera (promedios por partido)", "cab": ["", p["local"], p["visita"]], "filas": filas})
        liga = p["_liga"]
        sal.append(_tarjeta_futbol(liga, p, pk, mot, pfin, goles, extras, V, acuerdo, datos))
        if cod and not cod.startswith("ESPN:"):
            FD_USADAS.update(cod[5:].split("+") if cod.startswith("COPA:") else [cod])
        sal[-1]["res"] = ["F", l, v, p["inicio"][:10]]
        if p.get("_mercado"):
            informativo(sal[-1], p["_mercado"], TXT_SIN_PINNACLE)
        mx_ = MX.get(p.get("id")) if p.get("id") else None
        if mx_ and mx_.get("mercados"):
            sal[-1]["mk_extra"] = dict(mx_["mercados"], t=mx_.get("t"))
        try:
            e_ = estadisticas(l, v, p["inicio"][:10])
            if e_:
                sal[-1]["estad"] = e_
        except Exception as e:  # noqa: BLE001
            AVISOS.append(f"estadísticas {l}-{v}: {type(e).__name__}: {e}")
    return sal


def _razon(m, apostar, futbol=False, dep=None):
    if not m or apostar or m["ev"] < VALOR_MIN:
        return ""
    if dep in EN_PRUEBA and m.get("mercado_ok") and m["ev"] <= VALOR_MAX:
        return f"{dep} en prueba: tiene valor, pero sus picks todavía no mostraron ventaja (informativo)"
    if not m.get("mercado_ok"):
        return "no hay precio de Pinnacle para compararlo: no se apuesta"
    if m["ev"] > VALOR_MAX:
        return "más de 15 % de valor casi siempre es un dato malo: no se apuesta"
    if m.get("freno_baja"):
        return f"baja clave en ese lado ({m['freno_baja']}): no se apuesta"
    if m.get("tb") and m.get("conf") is False:
        return "TriunfoBet paga por encima, pero falta confirmarlo con el precio de Pinnacle de ahora"
    if m["cuota"] > 4.0:
        return "cuota de más de 4.00: va como Batacazo, solo informativo"
    if m["cuota"] >= C_PICK_MAX:
        return "cuota de 1.70 a 4.00: se evalúa como Pick CTF"
    return ""


def _tarjeta_futbol(liga, p, pk, mot, pfin, goles, ex, V, acuerdo, datos):
    pick = next((o for o in V if es_pick(o, "Fútbol")), None)
    mejor = pick or (V[0] if V else None)
    apostar = bool(pick)
    razon = _razon(mejor, apostar, futbol=True)
    fav_i = int(np.argmax(pfin))
    fav = [p["local"], "Empate", p["visita"]][fav_i]
    fuentes = []
    if pk is not None:
        fuentes.append({"n": "Mercado (Pinnacle)", "p": [round(float(x), 4) for x in pk]})
    if mot:
        fuentes.append({"n": "Motor (Poisson)", "p": [round(float(x), 4) for x in mot[3]]})
    fuentes.append({"n": "FINAL", "p": [round(float(x), 4) for x in pfin]})
    pocas = [f"{'Gana ' + fav if fav_i != 1 else 'Lo más probable es el empate'} ({pfin[fav_i]:.0%}); empate {pfin[1]:.0%}."]
    if mot:
        pocas.append(f"Goles esperados: {p['local']} {ex['xg'][0]:.2f} – {ex['xg'][1]:.2f} {p['visita']}. Más de 2.5: {ex['o25']:.0%}; ambos anotan: {ex['ambos']:.0%}.")
        pocas.append(f"Marcador más probable: {ex['marcadores'][0][0]} ({ex['marcadores'][0][1]:.0%}).")
    if mejor:
        pocas.append(("Apuesta con valor: " if apostar else "Mejor valor esperado: ") + f"{mejor['apuesta']} en {mejor['casa']} a {mejor['cuota']:.2f} ({mejor['ev']:+.1%}).")
    return {"id": f"F|{p['local']}|{p['visita']}|{p['inicio'][:10]}", "deporte": "Fútbol", "liga": liga, "inicio": p["inicio"],
            "local": p["local"], "visita": p["visita"], "tres": True, "fuentes": fuentes, "favorito": fav, "p_fav": round(float(pfin[fav_i]), 4),
            "goles": goles, "extras": ex, "valor": V, "apostar": apostar, "razon": razon, "mejor": mejor, "datos": datos, "pocas": pocas,
            "sub": (f"xG {ex['xg'][0]:.2f} – {ex['xg'][1]:.2f}" if mot else
                    f"sin modelo propio: goles esperados según Pinnacle {ex['xg'][0]:.2f} – {ex['xg'][1]:.2f}" if ex.get("fuente") == "Pinnacle"
                    else f"goles esperados {ex['xg'][0]:.2f} – {ex['xg'][1]:.2f} (total según la liga de cada uno, reparto según Pinnacle)" if ex.get("fuente") == "ligas"
                    else "sin modelo para este partido: solo mercado")}


def _norm(n):
    n = "".join(c for c in (n or "").lower() if c.isalnum() or c == " ").split()
    return " ".join(n)


def _precio_de(dep, p):
    """El partido de precios.json (Pinnacle) que corresponde a esta tarjeta: mismo día y los dos equipos (nombre
    completo o, si no, el apodo: la última palabra, p. ej. «Clippers»)."""
    xs = PRE.get((dep, p["inicio"][:10]), [])
    l, v = _norm(p["local"]), _norm(p["visita"])
    for x in xs:
        if _norm(x["local"]) == l and _norm(x["visita"]) == v:
            return x
    ul, uv = l.split()[-1:] or [""], v.split()[-1:] or [""]
    cand = [x for x in xs if _norm(x["local"]).split()[-1:] == ul and _norm(x["visita"]).split()[-1:] == uv]
    return cand[0] if len(cand) == 1 else None


def _sin_push(gana, push):
    return float(gana) / max(1.0 - float(push), 1e-6)


def opciones_pinnacle(dep, p, MARG, TOT, l, v, pm_ml=None, sin_motor=False):
    """Hándicap y total (y en la NBA también el ganador) con el precio justo de Pinnacle y la mejor casa blanda con la
    misma línea; la probabilidad del motor sale de su simulación (sin contar el push). Sin motor (sin_motor=True) la
    probabilidad es la de Pinnacle sola y nada queda respaldado por el motor. Desde el 29-nov (plan 20K)."""
    x = _precio_de(dep, p)
    if not x:
        return [], set()
    ap, mercados = [], set()
    if dep == "NBA" and x.get("lados"):
        for lado, nom in (("l", x["local"]), ("v", x["visita"])):
            ld = lado_precio(x, nom)
            d = dec_de(ld)
            if ld and d:
                pk_ = float(ld["p"])
                pm_ = None if sin_motor or pm_ml is None else (pm_ml if lado == "l" else 1 - pm_ml)
                ap.append((f"{l if lado == 'l' else v} gana", ld["casa"], d, mezcla2(pm_, pk_), pm_, pk_, {"m": "ml", "lado": lado}))
                mercados.add("ml")
    h = x.get("hcp")
    if h and h.get("linea") is not None and h.get("p_local") is not None:
        pt = float(h["linea"])
        m = np.asarray(MARG, dtype=float)
        pml = _sin_push((m + pt > 0).mean(), (m + pt == 0).mean())
        pk = float(h["p_local"])
        for lado, nom, pk_, pm_ in (("local", f"{l} {pt:+g}", pk, None if sin_motor else pml), ("visita", f"{v} {-pt:+g}", 1 - pk, None if sin_motor else 1 - pml)):
            o = h.get(lado)
            if o:
                ap.append((nom, o["casa"], float(o["cuota"]), mezcla2(pm_, pk_), pm_, pk_, {"m": "hcp", "lado": lado[0], "linea": pt}))
                mercados.add("hcp")
    t = x.get("tot")
    if t and t.get("linea") is not None and t.get("p_over") is not None:
        ln = float(t["linea"])
        tt = np.asarray(TOT, dtype=float)
        pmo = _sin_push((tt > ln).mean(), (tt == ln).mean())
        pk = float(t["p_over"])
        for lado, nom, pk_, pm_ in (("over", f"Over {ln:g}", pk, None if sin_motor else pmo), ("under", f"Under {ln:g}", 1 - pk, None if sin_motor else 1 - pmo)):
            o = t.get(lado)
            if o:
                ap.append((nom, o["casa"], float(o["cuota"]), mezcla2(pm_, pk_), pm_, pk_, {"m": "tot", "lado": lado[0], "linea": ln}))
                mercados.add("tot")
    return ap, mercados


SD_MARGEN = {"NCAAB": 11.0, "NBA": 12.0, "NFL": 13.5, "NCAAF": 15.5}   # desviación típica del margen final (puntos)


def _tarjeta(dep, liga, p, l, v, pk, motores, pfin, MARG, TOT, hcp, lt, V, acuerdo, datos, extra=()):
    if dep == "NBA":
        try:
            x = _precio_de(dep, p)
            ld = lado_precio(x, x["local"]) if x and x.get("lados") else None
            if ld and ld.get("p") is not None:
                pk = float(ld["p"])
                pfin = mezcla2(float(np.mean([z[1] for z in motores])) if motores else None, pk)
        except Exception as e:  # noqa: BLE001
            AVISOS.append(f"NBA Pinnacle {p.get('local')}: {type(e).__name__}")
    fz = p.get("_fz")
    if dep in fuerza.PAR and "_fz" not in p:   # 25-dic: el motor se junta con la fuerza que dan las líneas de cierre pasadas
        try:
            motores, MARG, TOT, fz = fuerza.aplicar(dep, p, motores, MARG, TOT, p.get("_ids"))
            if fz and pk is None:
                pfin = float(np.mean([z[1] for z in motores if z[1] is not None]))
            for o in V if fz and pk is not None else []:   # la opinión del ganador también cambia de lado o de fuerza
                mt = o.get("meta") or {}
                if mt.get("m") == "ml" and mt.get("lado") in ("l", "v"):
                    q, k_ = float(np.mean([z[1] for z in motores if z[1] is not None])), pk
                    q, k_ = (q, k_) if mt["lado"] == "l" else (1 - q, 1 - k_)
                    o["motor_ok"], o["lejos"] = bool(k_ <= q <= k_ + 0.20), bool(q > k_ + 0.20)
        except Exception as e:  # noqa: BLE001
            AVISOS.append(f"fuerza {dep} {p.get('local')}: {type(e).__name__}: {e}")
    if dep in ("NFL", "NBA", "NCAAB", "NHL", "NCAAF"):
        try:
            pm_ml = float(np.mean([z[1] for z in motores if z[1] is not None])) if motores and any(z[1] is not None for z in motores) else None
            nuevas, mercs = opciones_pinnacle(dep, p, MARG, TOT, p["local"], p["visita"], pm_ml=pm_ml, sin_motor=not motores)
        except Exception as e:  # noqa: BLE001
            AVISOS.append(f"Pinnacle hándicap/total {dep} {p.get('local')}: {type(e).__name__}: {e}")
            nuevas, mercs = [], set()
        if nuevas:   # con precio de Pinnacle, el hándicap y el total de otras fuentes se reemplazan
            V = sorted([o for o in V if (o.get("meta") or {}).get("m") not in mercs] + valor(nuevas), key=lambda o: -o["ev"])
            # si la otra fuente no traía línea, se usa la de Pinnacle para el reparto del hándicap y del total
            for z in nuevas:
                mz = z[6] if len(z) >= 7 else {}
                if hcp is None and mz.get("m") == "hcp" and mz.get("lado") == "l":
                    hcp = float(mz["linea"])
                if not lt and mz.get("m") == "tot":
                    lt = float(mz["linea"])
    pick = next((o for o in V if es_pick(o, dep)), None)
    mejor = pick or (V[0] if V else None)
    pmot = float(np.mean([x[1] for x in motores])) if motores else (pk if pk is not None else pfin)
    acuerdo_ok = acuerdo and (pk is None or (pmot - pk) * (motores[0][1] - pk) > 0)
    apostar = bool(pick)
    razon = _razon(mejor, apostar, dep=dep)
    fav, pf = (p["local"], pfin) if pfin >= 0.5 else (p["visita"], 1 - pfin)
    fuentes = ([{"n": "Mercado", "p": [round(pk, 4)]}] if pk is not None else []) + \
              [{"n": n, "p": [round(x, 4)]} for n, x in motores] + [{"n": "FINAL", "p": [round(pfin, 4)]}]
    # 18-dic: en paliza anunciada (hándicap de 15 o más) Pinnacle no publica ganador; se estima desde su hándicap
    # (margen normal con la desviación típica del deporte). Solo se muestra: no cambia FINAL ni da picks de ganador.
    if pk is None and dep in SD_MARGEN:
        try:
            xh = (_precio_de(dep, p) or {}).get("hcp") or {}
            if xh.get("linea") is not None and xh.get("p_local") is not None and 0.01 < xh["p_local"] < 0.99:
                sd = SD_MARGEN[dep]
                mu = -float(xh["linea"]) + sd * float(norm.ppf(xh["p_local"]))
                # 29-dic: con hándicap de 43 o más el redondeo daba 1.0 (Vanderbilt -48.5): ningún juego es 100 % seguro. Los mismos topes de lo()
                fuentes.insert(0, {"n": "Mercado (≈ por hándicap)", "p": [round(min(max(float(norm.cdf(mu / sd)), 1e-4), 1 - 1e-4), 4)]})
        except Exception as e:  # noqa: BLE001
            AVISOS.append(f"mercado por hándicap {dep} {p.get('local')}: {type(e).__name__}")
    ml, tm = float(np.mean(MARG)), float(np.mean(TOT))
    pl_, pv_ = (tm + ml) / 2, (tm - ml) / 2
    t = {"linea": lt, "over": round(float((TOT > lt).mean()), 4), "under": round(float((TOT < lt).mean()), 4)} if lt else {}
    rango = {"NFL": (3, (12, 84)), "NCAAF": (3, (12, 90)), "NBA": (4, (170, 280)), "NCAAB": (3, (100, 190)), "NHL": (1, (0, 14))}.get(dep, (1, (0, 30)))
    t["hist"] = hist(TOT, rango[0], rango[1])
    pocas = [f"Gana {fav} con {pf:.0%}" + (f" según Pinnacle (el motor le da {pmot if fav == p['local'] else 1 - pmot:.0%})." if pk is not None and motores
                                           else " según Pinnacle." if pk is not None else " según el motor (sin precio de Pinnacle: no hay pick).")]
    if hcp is not None:
        L = -hcp
        pocas.append(f"Hándicap {l} {hcp:+g}: cubre {(MARG > L).mean():.0%}" + (f", push {(MARG == L).mean():.0%}" if float(L).is_integer() else "")
                     + f", no cubre {(MARG < L).mean():.0%}.")
    if lt:
        pocas.append(f"Total {lt:g}: over {t['over']:.0%} / under {t['under']:.0%}.")
    pocas += [e for e in extra if e]
    if mejor:
        pocas.append(("Apuesta con valor: " if apostar else "Mejor valor esperado: ") + f"{mejor['apuesta']} en {mejor['casa']} a {mejor['cuota']:.2f} ({mejor['ev']:+.1%}).")
    return {"id": f"{dep}|{l}|{v}|{p['inicio'][:10]}", "deporte": dep, "liga": liga, "inicio": p["inicio"], "sin_hora": p.get("sin_hora", False),
            "local": p["local"], "visita": p["visita"], "cod": [l, v], "tres": False, "fuentes": fuentes,
            "favorito": fav, "p_fav": round(pf, 4), "marcador": [round(pl_, 1), round(pv_, 1)], "total_esp": round(tm, 1), **({"fz": fz} if fz else {}),
            "hcp": {"linea": hcp, "tramos": tramos_hcp(MARG, hcp, l, v)} if hcp is not None else None,
            "total": t, "valor": V, "apostar": apostar, "razon": razon, "mejor": mejor, "datos": datos, "pocas": pocas}


def ncaaf(hoy):
    """Fútbol americano universitario: motor de puntos + Elo de CFBD (motores_eeuu.json) contra el precio de Pinnacle;
    hándicap y total con la línea de DraftKings que trae el mercado (datos/mercado.json), sin cuota: solo como referencia."""
    try:
        me = json.load(open(os.path.join(DATOS, "motores_eeuu.json"), encoding="utf-8"))["deportes"]["NCAAF"]["juegos"]
    except (OSError, KeyError, ValueError):
        return []
    try:
        mk = {(j.get("n_local"), j.get("n_visita")): j for j in json.load(open(os.path.join(DATOS, "mercado.json"), encoding="utf-8"))["juegos"]
              if j.get("deporte") == "NCAAF"}
    except (OSError, KeyError, ValueError):
        mk = {}
    try:
        for x in json.load(open(os.path.join(DATOS, "motores_eeuu_historial.json"), encoding="utf-8"))["juegos"]:
            if x.get("deporte") == "NCAAF" and x.get("marcador"):
                gl_, gv_ = (int(z) for z in x["marcador"].split("-"))
                RES[("NCAAF", str(x["k_local"]), str(x["k_visita"]), x["fecha"])] = (gl_, gv_)
    except (OSError, ValueError, KeyError):
        pass
    dias = {(hoy + timedelta(days=k)).isoformat() for k in range(8)}   # 15-dic: la semana completa (bowls y fines de semana)
    ahora = datetime.now(timezone.utc)
    sal = []
    for j in me:
        if j["inicio"][:10] not in dias or datetime.fromisoformat(j["inicio"]) < ahora - timedelta(hours=4):
            continue
        mu, tm = j["margen"], j["total"]
        rng = np.random.default_rng(zlib.crc32(f"{j['local']}{j['visita']}{j['inicio']}".encode()))
        M = np.rint(rng.normal(mu, ME.NCAAF_SD[0], 200_000))
        M = np.where(M == 0, np.where(rng.random(len(M)) < norm.cdf(mu / ME.NCAAF_SD[0]), 1, -1), M)  # prórroga
        T = np.rint(rng.normal(tm, ME.NCAAF_SD[1], 200_000))
        pm, pk, fz = j["p_motor"], j.get("p_mercado"), None
        try:   # 25-dic: junta la fuerza de las líneas de cierre pasadas
            [(_, pm)], M, T, fz = fuerza.aplicar("NCAAF", {"local": j["local"], "visita": j["visita"], "neutral": j.get("neutral")}, [("Motor NCAAF", pm)], M, T)
            mu, tm = float(M.mean()), float(T.mean())
        except Exception as e:  # noqa: BLE001
            AVISOS.append(f"fuerza NCAAF {j['local']}: {type(e).__name__}: {e}")
        pfin = mezcla2(pm, pk)
        ap = []
        for lado in j.get("lados", []):
            es_l = lado["nombre"] == j["local"]
            pp = lado["p_final"]   # probabilidad del mercado con la que se calculó su ventaja
            dec = (1 + lado["ventaja_final"]) / pp if pp else None
            ap.append((f"{lado['nombre']}", lado.get("casa") or "mejor casa", dec, pfin if es_l else 1 - pfin, pm if es_l else 1 - pm,
                       (pk if es_l else 1 - pk) if pk is not None else None, {"m": "ml", "lado": "l" if es_l else "v"}))
        # En NCAAF las noticias pesan mucho (un mariscal lesionado mueve 7-10 puntos) y el motor no las ve:
        # si se aparta más de 10 puntos del mercado, no respalda la apuesta.
        V = valor(ap, tope=0.10)
        m = mk.get((j["local"], j["visita"])) or {}
        hcp, lt = m.get("hcp"), m.get("tot")
        motores = [("Motor NCAAF", pm)] + ([("Elo de CFBD", j["p_elo"])] if j.get("p_elo") is not None else [])
        datos = [{"t": "Cómo los ve el motor", "cab": ["", j["local"], j["visita"]], "filas": [
            ["Elo previo (CFBD)", f"{j['elo_local']:.0f}" if j.get("elo_local") else "—", f"{j['elo_visita']:.0f}" if j.get("elo_visita") else "—"],
            ["Juegos esta temporada", str(j.get("pj_local") or 0), str(j.get("pj_visita") or 0)],
        ]}]
        extra = [f"Margen esperado {j['local']} {mu:+.1f}; total {tm:.1f}."
                 + (" Cancha neutral." if j.get("neutral") else ""),
                 "Hándicap y total con la línea de DraftKings, sin cuota: sirven de referencia, el valor se mide en el ganador." if (hcp is not None or lt) else ""]
        if pk is not None and abs(pm - pk) >= 0.12:
            extra.append(f"El motor se aparta {abs(pm - pk):.0%} del mercado: casi siempre es una noticia que el motor no ve "
                         "(lesión del mariscal, suspensiones, clima). Revisa antes de apostar.")
        p = {"local": j["local"], "visita": j["visita"], "inicio": j["inicio"], "_fz": fz}
        sal.append(_tarjeta("NCAAF", "NCAAF", p, _sigla(j["local"]), _sigla(j["visita"]), pk, motores, pfin,
                            M, T, hcp, lt, V, True, datos, extra=extra))
        sal[-1]["res"] = ["NCAAF", str(j["id_local"]), str(j["id_visita"]), j["inicio"][:10]]
        sal[-1]["_rc"] = (j.get("rc_local"), j.get("rc_visita"))
        sal[-1]["forma"] = j.get("forma")
    return sal


def calificar(meta, gl, gv, prorroga=False):
    m, lado = meta["m"], meta["lado"]
    if prorroga:  # fútbol que se fue a tiempo extra o penales: a los 90' fue empate; totales y hándicap no se pueden calificar
        if m in ("ml", "1x2"):
            return "GANADO" if lado == "e" else "PERDIDO"
        return "NULO"
    if m in ("ml", "1x2"):
        if m == "ml" and gl == gv:   # 25-dic: empate en la NFL: la casa devuelve
            return "PUSH"
        gano = {"l": gl > gv, "v": gl < gv, "e": gl == gv}[lado]
        return "GANADO" if gano else "PERDIDO"
    if m == "hcp":
        d = gl - gv + meta["linea"]
        d = d if lado == "l" else -d
    else:
        d = (gl + gv - meta["linea"]) * (1 if lado == "o" else -1)
    return "GANADO" if d > 0 else "PUSH" if d == 0 else "PERDIDO"


def _razon_caida_verde(x, g, pid_nuevo):
    """Por qué un Pick (verde) dejó de serlo, con lo que dice la tarjeta de ahora."""
    if pid_nuevo:
        return f"el Pick del juego pasó a otra apuesta ({pid_nuevo.split('|')[-1]})"
    o = next((v for v in g.get("valor") or [] if v.get("apuesta") == x["apuesta"]), None)
    if not o:
        return "esa apuesta ya no tiene precio de Pinnacle o salió del análisis"
    if o.get("freno_baja"):
        return f"baja clave en ese lado ({o['freno_baja']})"
    if not o.get("mercado_ok"):
        return "Pinnacle dejó de publicar ese mercado"
    if o["ev"] < VALOR_MIN:
        mov = f"la mejor cuota bajó de {x['cuota']:.2f} a {o['cuota']:.2f}" if o["cuota"] < x["cuota"] - 0.005 else "el precio de Pinnacle se movió"
        return f"{mov}: el valor quedó en {o['ev']:+.1%} (hace falta 3 %)"
    if o["ev"] > VALOR_MAX:
        return f"el valor subió a {o['ev']:+.1%}: más de 15 % casi siempre es un dato malo"
    if o["cuota"] >= C_PICK_MAX:
        return f"la cuota subió a {o['cuota']:.2f}: ahora se evalúa como Pick CTF"
    return g.get("razon") or "dejó de cumplir las reglas"


_LV = {}


def _lvbp_final(local, visita, dia, n=0):
    """Marcador oficial de la liga (statsapi, en lvbp_abridores.json): la vitrina solo lo trae cuando se corre CORRER_TODO en Colab
    (25-dic: tres juegos del 22-dic seguían sin resultado). El registro guarda [visita, local]."""
    if not _LV:
        try:
            for x in json.load(open(os.path.join(DATOS, "lvbp_abridores.json"), encoding="utf-8")).values():
                f = x.get("final")
                # 1-ene: en México hay juegos que aquí empiezan pasada la medianoche: cuenta el día de Caracas, como en la tarjeta
                d = datetime.fromisoformat(x["inicio"].replace("Z", "+00:00")).astimezone(CCS_).date().isoformat() if x.get("inicio") else x["fecha"]
                _LV.setdefault((x["local"], x["visita"], d), []).append(
                    (x.get("inicio") or "", (f[1], f[0]) if f and None not in f and x.get("estado_final") == "Final" else None))
        except (OSError, ValueError, KeyError, AttributeError):
            pass
        _LV.setdefault("", [])
    xs = _LV.get((local, visita, dia)) or next((v for k, v in _LV.items() if k and k[2] == dia and (_corto(k[0]), _corto(k[1])) == (_corto(local), _corto(visita))), [])
    xs = sorted(xs, key=lambda q: q[0])    # doble juego: por orden de hora
    return xs[n][1] if n < len(xs) else None


def _sigue(i, ini, ahora):
    """27-dic: Águilas–Leones pasó de las 4 h y a medianoche salió de «En vivo» con el juego andando."""
    try:
        import marcadores
        return marcadores.sigue(i, ini.timestamp(), ahora.timestamp())
    except Exception as e:  # noqa: BLE001
        print("sigue en juego:", type(e).__name__, e)
        return False


def _es_segundo(i):
    """El segundo de un doble juego lleva «|2» después de la fecha en su id."""
    return str(i or "").split("|")[4:5] == ["2"]


def picks_historial(juegos, ahora):
    try:
        H = {x["id"]: x for x in json.load(open(HIST, encoding="utf-8"))["picks"]}
    except (OSError, ValueError, KeyError):
        H = {}
    vivos = set()
    for g in juegos:
        if g.get("sin_pinnacle"):   # 28-dic: sin su precio no nace ni se cae un pick; antes este juego no venía en la lista
            continue
        empezo = datetime.fromisoformat(g["inicio"]) <= ahora and not g.get("sin_hora")
        if g.get("sin_hora"):  # NBA: la hora real no está; se congela al día siguiente
            empezo = datetime.fromisoformat(g["inicio"][:10] + "T23:59-04:00") <= ahora
        pid = None
        if g["apostar"] and g.get("mejor") and g["mejor"].get("meta"):
            m = g["mejor"]
            pid = f"{g['id']}|{m['apuesta']}"
            vivos.add(pid)
            if not empezo:
                prev = H.get(pid, {})
                nuevo = pid not in H
                # 25-dic: cuenta la cuota con que apareció, igual que los CTF; la de ahora va en «ultimo»
                pri = prev if prev.get("cuota") else m
                H[pid] = dict(id=pid, juego=g["id"], deporte=g["deporte"], liga=g["liga"], inicio=g["inicio"], sin_hora=g.get("sin_hora", False),
                              partido=f"{g['visita']} @ {g['local']}", local=g["local"], visita=g["visita"], apuesta=m["apuesta"], casa=pri["casa"], cuota=pri["cuota"], p=pri["p"],
                              ultimo={k: m[k] for k in ("casa", "cuota", "p", "ev")}, estado="vivo", ev=pri["ev"], meta=m["meta"], res=g.get("res"), resultado="PENDIENTE", unidades=None, marcador=None,
                              guardado=prev.get("guardado") or ahora.isoformat(timespec="minutes"), actualizado=ahora.isoformat(timespec="minutes"),
                              avisado=prev.get("avisado"))
                # aviso al teléfono (ntfy) la primera vez que sale el Pick
                if nuevo or not H[pid].get("avisado"):
                    try:
                        import avisar
                        import triunfobet as TB
                        hv = dict(H[pid], cat="verde", url_tb=(g.get("tb") or {}).get("url"), tb=TB.para_pick(g, m["meta"]))
                        if avisar.jugable_tb(hv) and avisar.aviso_pick(hv):   # 19-dic: solo si se juega en TriunfoBet
                            H[pid]["avisado"] = ahora.isoformat(timespec="minutes")
                    except Exception as e:  # noqa: BLE001
                        print("aviso pick:", type(e).__name__, e)
        if not empezo:  # un pick que dejó de ser verde antes de empezar se retira (25-dic: queda en el récord, antes se borraba)
            for k in [k for k, x in H.items() if x["juego"] == g["id"] and x["resultado"] == "PENDIENTE" and k != pid and x.get("estado") != "retirado"]:
                H[k].update(estado="retirado", retirado_t=ahora.astimezone(CARACAS).isoformat(timespec="minutes"), motivo=_razon_caida_verde(H[k], g, pid))
                if H[k].get("avisado"):
                    try:
                        import avisar
                        avisar.aviso_caida(dict(H[k], cat="verde"), H[k]["motivo"])
                    except Exception as e:  # noqa: BLE001
                        print("aviso caída:", type(e).__name__, e)
    R = Resultados()
    for x in H.values():
        # los de fútbol ya calificados antes de la regla de 90' se revisan una vez más por si hubo prórroga
        revisar = x["resultado"] != "PENDIENTE" and x["deporte"] == "Fútbol" and "(prórroga)" not in (x.get("marcador") or "") and x["inicio"] >= "2026-11-25"
        if x["resultado"] != "PENDIENTE" and not revisar and not beisbol.es(x["deporte"]) and x.get("local") and x.get("marcador"):
            rx = R.buscar_exacto(x["deporte"], x["local"], x["visita"], x["inicio"])   # 23-dic: si el marcador se corrigió, el pick también
            revisar_m = rx is not None and "{}-{}".format(*rx) != x["marcador"].split(" ")[0]
        else:
            revisar_m = False
        if x["resultado"] != "PENDIENTE" and not revisar and not revisar_m:
            continue
        r = None
        # 1) marcador final de ESPN (todos los deportes menos la LVBP), con nuestros nombres
        if not beisbol.es(x["deporte"]) and HM._empezo(x, ahora):
            l, v = x.get("local"), x.get("visita")
            if not l:
                v, l = x["partido"].split(" @ ", 1)
            r = R.buscar(x["deporte"], l, v, x["inicio"])
        # 2) la fuente de cada motor (vitrina para NBA/LVBP, football-data, nflverse…)
        if r is None and x.get("res"):
            dep, l, v, f = x["res"]
            f0 = datetime.strptime(f, "%Y-%m-%d").date()
            for dd in ((0,) if beisbol.es(dep) else (0, -1, 1)):   # LVBP: series de días seguidos, solo el mismo día
                k = (dep, l, v, (f0 + timedelta(days=dd)).isoformat())
                dos = _es_segundo(x.get("juego") or x.get("id"))
                r = (_lvbp_final(*k[1:], n=int(dos)) or (None if dos else RES.get(k))) if beisbol.es(dep) else RES.get(k)
                if r:
                    break
        if revisar and not getattr(r, "prorroga", False):
            continue
        if r is not None:
            gl, gv = r
            pr = getattr(r, "prorroga", False)
            x["resultado"] = calificar(x["meta"], gl, gv, pr)
            x["unidades"] = round(x["cuota"] - 1, 3) if x["resultado"] == "GANADO" else 0.0 if x["resultado"] in ("PUSH", "NULO") else -1.0
            x["marcador"] = f"{gl}-{gv}" + (" (prórroga)" if pr else "")
    lista = sorted(H.values(), key=lambda x: x["inicio"], reverse=True)
    with open(HIST, "w", encoding="utf-8") as fh:
        json.dump(sin_nan({"picks": lista}), fh, ensure_ascii=False, indent=0, allow_nan=False)
    return lista


def _fd_viejo(cods, hoy):
    """Partidos de liga de 3 temporadas más atrás (football-data), solo para enfrentamientos directos. Esas temporadas ya
    no cambian: se guardan en datos/cache/fd_h2h.json y se bajan una vez por temporada."""
    ruta = os.path.join(DATOS, "cache", "fd_h2h.json")
    try:
        C = json.load(open(ruta, encoding="utf-8"))
    except (OSError, ValueError):
        C = {}
    a = hoy.year if hoy.month >= 7 else hoy.year - 1
    viejas = [f"{str(a - k)[2:]}{str(a - k + 1)[2:]}" for k in (2, 3, 4)]
    clave, corte = "+".join(viejas), (hoy - timedelta(days=730)).isoformat()
    cambio, out = False, []
    for c in sorted(cods):
        if (C.get(c) or {}).get("t") != clave:
            try:
                filas = filas_fd(c, [], dias=1825) if c in EXTRA_FD else filas_fd(c, viejas)
                rows = []
                for r in filas:
                    dd = r["Date"]
                    f = datetime.strptime(dd, "%d/%m/%Y" if len(dd) == 10 else "%d/%m/%y").date().isoformat()
                    if f < corte:
                        rows.append([f, r["HomeTeam"], r["AwayTeam"], int(float(r["FTHG"])), int(float(r["FTAG"]))])
                C[c] = {"t": clave, "f": rows}
                cambio = True
            except Exception as e:  # noqa: BLE001
                AVISOS.append(f"enfrentamientos {c}: {type(e).__name__}: {e}")
                continue
        out += [tuple(x) for x in C[c]["f"]]
    if cambio:
        with open(ruta, "w", encoding="utf-8") as fh:
            json.dump(C, fh, ensure_ascii=False, separators=(",", ":"))
    return out


def poner_forma(juegos, hoy):
    """Últimos 5 juegos de cada equipo y últimos 5 enfrentamientos directos, con lo que hay de cada deporte (antes del
    partido). NCAAB, NHL y NCAAF ya vienen de motores_eeuu (esta temporada y la anterior)."""
    nota = {"Fútbol": "Liga (football-data): últimos 5 de esta temporada y la anterior; enfrentamientos de hasta 5 temporadas.",
            "NFL": "nflverse; enfrentamientos desde 1999.", "NBA": "Esta temporada.", **{d: "Esta temporada (statsapi)." for d in beisbol.DEPS},
            "NCAAB": "Esta temporada y la anterior.", "NHL": "Esta temporada y la anterior.", "NCAAF": "Esta temporada y la anterior."}
    try:
        viejo = _fd_viejo(FD_USADAS, hoy) if FD_USADAS else []
    except Exception as e:  # noqa: BLE001
        AVISOS.append(f"enfrentamientos fútbol: {type(e).__name__}: {e}")
        viejo = []
    FUENTE_FORMA["Fútbol"] = rachas.partidos({**{(l, v, f): (gl, gv) for f, l, v, gl, gv in viejo},
                                              **{(l, v, f): r for (d, l, v, f), r in RES.items() if d == "F"}})
    for dep, archivo in (("NBA", "nba_cajas.json"), *((d, f"{d.lower()}_cajas.json") for d in beisbol.DEPS)):
        try:
            cj = json.load(open(os.path.join(DATOS, "cache", archivo), encoding="utf-8"))
        except (OSError, ValueError):
            continue
        r_ = {}
        for c in cj.values():
            eqs = list(c.get("eq", {}).items())
            if len(eqs) != 2:
                continue
            (a, da), (b, db) = eqs
            (lo_, dl), (vi_, dv) = ((a, da), (b, db)) if da.get("local") else ((b, db), (a, da))
            k = "pts" if dep == "NBA" else "carreras"
            if dl.get(k) is not None and dv.get(k) is not None:
                r_[(lo_, vi_, c["f"])] = (dl[k], dv[k])
        FUENTE_FORMA[dep] = rachas.partidos(r_)
    nom_nfl = {v: k for k, v in nombres.NFL.items()}
    n = 0
    for g in juegos:
        dep, dia = g["deporte"], g["inicio"][:10]
        if g.get("forma") is None and dep in FUENTE_FORMA:
            res = g.get("res") or [None] * 4
            a, b = (g.get("cod") or [None, None]) if dep == "NBA" else (g["local"], g["visita"]) if beisbol.es(dep) else (res[1], res[2])
            nm = {"NBA": lambda k: NBA_NOMBRES.get(k, k), **{d: _corto for d in beisbol.DEPS}, "NFL": lambda k: nom_nfl.get(k, k)}.get(dep, str)
            if a and b:
                g["forma"] = rachas.forma(FUENTE_FORMA[dep], a, b, dia, nom=nm)
        if g.get("forma"):
            g["forma_nota"] = nota.get(dep, "")
            n += 1
    return n


def _est_partido(nombre, fecha):
    """Fila de football-data (EST) del partido de ese equipo en esa fecha (± 1 día), con el nombre de The Odds API."""
    cand = [nombre, ALIAS.get(nombre)]
    try:
        nom = json.load(open(os.path.join(DATOS, "analisis.json"), encoding="utf-8")).get("futbol", {}).get("nombres", {})
        cand.insert(0, nom.get(nombre))
    except (OSError, ValueError):
        pass
    eq = next((c for c in cand if c and c in EST), None) or (_buscar(nombre, list(EST)) if EST else None)
    if not eq:
        return None
    f0 = datetime.strptime(fecha[:10], "%Y-%m-%d").date()
    dias = {(f0 + timedelta(days=d)).isoformat() for d in (0, -1, 1)}
    return next((x for x in EST.get(eq, []) if x[0] in dias), None)


def calificar_extra(ahora):
    """Califica la prueba en vivo de otros mercados (mercados_extra_hist.json): doble oportunidad y ambos anotan con el
    marcador a los 90'; córners y tarjetas con football-data (tarjetas = amarillas + rojas); total por equipo (NBA, NFL)
    con el marcador final. Mitades y periodos todavía no tienen fuente: quedan «sin dato» a los 3 días."""
    ruta = os.path.join(DATOS, "mercados_extra_hist.json")
    try:
        h = json.load(open(ruta, encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    R = Resultados()
    n = 0
    for f in h.get("filas", {}).values():
        if f.get("resultado") != "PENDIENTE":
            continue
        ini = datetime.fromisoformat(f["inicio"])
        if ini > ahora - timedelta(hours=3):
            continue
        k, res = f.get("mercado"), None
        try:
            if k in ("dc", "btts", "tt"):
                r = R.buscar(f["deporte"], f["local"], f["visita"], f["inicio"])
                if r is not None:
                    gl, gv = r
                    pr = getattr(r, "prorroga", False)
                    if k == "dc":
                        a90 = (0, 0) if pr else (gl, gv)   # con prórroga, a los 90' fue empate
                        ok = {"1X": a90[0] >= a90[1], "X2": a90[1] >= a90[0], "12": a90[0] != a90[1]}[f["combo"]]
                        res = "GANADO" if ok else "PERDIDO"
                    elif k == "btts":
                        res = "NULO" if pr else ("GANADO" if (gl > 0 and gv > 0) == f["si"] else "PERDIDO")
                    else:
                        pts = gl if f.get("eq") == f["local"] else gv if f.get("eq") == f["visita"] else None
                        if pts is not None:
                            d = (pts - f["linea"]) * (1 if f["lado"] == "o" else -1)
                            res = "GANADO" if d > 0 else "PERDIDO" if d < 0 else "NULO"
            elif k in ("corners", "tarjetas"):
                x = _est_partido(f["local"], f["inicio"])
                if x is not None:
                    tot = (x[8] + x[9]) if k == "corners" and x[8] is not None and x[9] is not None else \
                          (x[12] + x[13] + (x[14] or 0) + (x[15] or 0)) if k == "tarjetas" and x[12] is not None and x[13] is not None else None
                    if tot is not None:
                        d = (tot - f["linea"]) * (1 if f["lado"] == "o" else -1)
                        res = "GANADO" if d > 0 else "PERDIDO" if d < 0 else "NULO"
                        f["total_real"] = tot
        except Exception as e:  # noqa: BLE001
            AVISOS.append(f"calificar {f.get('id')}: {type(e).__name__}: {e}")
        if res is None and ini < ahora - timedelta(days=3):
            res = "SIN_DATO"
        if res:
            f["resultado"] = res
            f["unidades"] = round(f["mejor"] - 1, 3) if res == "GANADO" else -1.0 if res == "PERDIDO" else 0.0
            n += 1
    with open(ruta, "w", encoding="utf-8") as fh:
        json.dump(h, fh, ensure_ascii=False, separators=(",", ":"))
    return n


def poner_mercados_extra(juegos):
    """NFL y NHL: otros mercados (total por equipo, 1.ª mitad, 1.er periodo) de mercados_extra.json, por nombres y fecha."""
    try:
        MX = json.load(open(os.path.join(DATOS, "mercados_extra.json"), encoding="utf-8")).get("partidos", {})
    except (OSError, ValueError):
        return 0
    idx = {(v.get("local"), v.get("visita"), str(v.get("inicio"))[:10]): v for v in MX.values() if v.get("deporte") in ("NFL", "NHL", "NBA")}
    n = 0
    for g in juegos:
        if g["deporte"] not in ("NFL", "NHL", "NBA") or g.get("mk_extra"):
            continue
        v = idx.get((g["local"], g["visita"], g["inicio"][:10]))
        if v and v.get("mercados"):
            g["mk_extra"] = dict(v["mercados"], t=v.get("t"))
            n += 1
    return n


def poner_rachas(juegos):
    """Rachas de 5 o más (señal adicional del análisis, no un filtro): victorias o derrotas seguidas y, en fútbol, también
    partidos sin perder o sin ganar. Solo con juegos anteriores al partido. Devuelve cuántas tarjetas tienen alguna."""
    try:
        A = json.load(open(os.path.join(DATOS, "analisis.json"), encoding="utf-8"))
    except (OSError, ValueError):
        A = {}
    eq_f = (A.get("futbol") or {}).get("equipos") or {}
    eq_nba, eq_lv = A.get("nba") or {}, {k: v for d in beisbol.DEPS for k, v in (A.get(d.lower()) or {}).items()}
    forma_nfl = rachas.por_equipo({(l, v, f): r for (d, l, v, f), r in RES.items() if d == "NFL"})
    nota = {"Fútbol": "En liga, esta temporada (football-data).", **{d: "Esta temporada (statsapi)." for d in beisbol.DEPS}, "NBA": "Esta temporada."}
    n = 0
    for g in juegos:
        dep, dia = g["deporte"], g["inicio"][:10]
        res = g.get("res") or [None, None, None, None]

        def de_tabla(tabla, k):
            e = tabla.get(k) or {}
            return e.get("rc") if e.get("rc_f") and str(e["rc_f"]) < dia else None
        rl = rv = None
        if dep == "Fútbol":
            rl, rv = de_tabla(eq_f, res[1]), de_tabla(eq_f, res[2])
        elif dep == "NBA":
            rl, rv = de_tabla(eq_nba, (g.get("cod") or [None, None])[0]), de_tabla(eq_nba, (g.get("cod") or [None, None])[1])
        elif beisbol.es(dep):
            rl, rv = de_tabla(eq_lv, g["local"]), de_tabla(eq_lv, g["visita"])
        elif dep == "NFL":
            rl, rv = rachas.antes_de(forma_nfl.get(res[1]), dia), rachas.antes_de(forma_nfl.get(res[2]), dia)
        else:
            rl, rv = g.get("_rc") or (None, None)
        g.pop("_rc", None)
        fut = dep == "Fútbol"
        g["rachas"] = rachas.describir(g["local"], rl, fut) + rachas.describir(g["visita"], rv, fut)
        if g["rachas"]:
            g["rachas_nota"] = nota.get(dep, "Esta temporada.")
            n += 1
    return n


def frenar_por_bajas(juegos):
    """Si el lado del pick tiene una baja grave (reporte de lesiones, mariscal o jugador clave que no jugó, alineación sin él),
    ese lado no es pick: la cuota de otra casa puede no haberla descontado todavía. Se marca cada opción con freno_baja."""
    try:
        jd = json.load(open(os.path.join(DATOS, "jugadores.json"), encoding="utf-8"))["juegos"]
    except (OSError, ValueError, KeyError):
        return 0
    idx = {(x["deporte"], x["local"], x["visita"]): x for x in jd}
    frenos = 0
    for g in juegos:
        x = idx.get((g["deporte"], g["local"], g["visita"]))
        if not x:
            continue
        graves = {lado: [b for b in x[lado]["bajas"] if b["sev"] == "alta"] for lado in ("l", "v")}
        g["bajas_graves"] = {lado: [f"{b['nombre']} ({b['pos']}): {b['estado'].lower()}" for b in bs][:3] for lado, bs in graves.items()}
        for lado, bs in graves.items():
            if bs:
                eq = g["local"] if lado == "l" else g["visita"]
                g["pocas"] = [p for p in g["pocas"] if not str(p).startswith(f"Baja importante en {eq}:")]   # un juego empezado se arrastra: no repetir
                g["pocas"].append(f"Baja importante en {eq}: " + "; ".join(f"{b['nombre']} ({b['estado'].lower()})" for b in bs[:2]) + ".")
        V = g.get("valor") or []
        for m in V:
            lado = (m.get("meta") or {}).get("lado")
            if lado in ("l", "v") and graves.get(lado):
                m["freno_baja"] = graves[lado][0]["nombre"]
        mejor = g.get("mejor")
        if g.get("apostar") and mejor and mejor.get("freno_baja"):
            dep = g.get("deporte")
            otro = next((o for o in V if es_pick(o, dep)), None)
            if otro:
                g["mejor"] = otro
            else:
                g["apostar"] = False
                b = graves[(mejor.get("meta") or {}).get("lado")][0]
                g["razon"] = f"baja clave: {b['nombre']} ({b['estado'].lower()}): no se apuesta"
            frenos += 1
    return frenos


def correr():
    os.makedirs(ME.TMP, exist_ok=True)
    ahora = datetime.now(timezone.utc)
    hoy = datetime.now(CARACAS).date()
    dias = {hoy.isoformat(), (hoy + timedelta(days=1)).isoformat()}
    # 15-dic: la NFL juega jueves, sábado, domingo y lunes: se analiza la semana completa apenas hay cuotas
    SEMANA = {(hoy + timedelta(days=k)).isoformat() for k in range(8)}
    pr = json.load(open(os.path.join(DATOS, "precios.json"), encoding="utf-8"))
    sel = {"NFL": [], "Fútbol": []}
    PRE.clear()
    for l in pr.get("ligas", []):
        if l.get("deporte") in ("NFL", "NBA", "NCAAB", "NHL", "NCAAF"):
            for p in l.get("partidos", []):
                PRE.setdefault((l["deporte"], p["inicio"][:10]), []).append(p)
        for p in l.get("partidos", []):
            dias_l = SEMANA if l.get("deporte") == "NFL" else dias
            if p["inicio"][:10] not in dias_l or datetime.fromisoformat(p["inicio"]) < ahora - timedelta(hours=3):
                continue
            if l["deporte"] == "NFL":
                sel["NFL"].append(p)
            elif l["clave"] in LIGAS_FUT:
                sel["Fútbol"].append(dict(p, _clave=l["clave"], _liga=l["nombre"]))
    sel["Fútbol"] += supercopas(dias, ahora)
    juegos, fallo = [], set()
    for nombre, fn in (("NFL", lambda: nfl(sel["NFL"], hoy, ahora)), ("NBA", lambda: nba(hoy, ahora)),
                       ("Fútbol", lambda: futbol(sel["Fútbol"], hoy)), ("LVBP", lambda: lvbp(hoy)), ("LIDOM", lambda: caribe("LIDOM", hoy, ahora)), ("LMP", lambda: caribe("LMP", hoy, ahora)), ("NCAAB", lambda: ncaab(hoy)),
                       ("NCAAF", lambda: ncaaf(hoy)), ("NHL", lambda: nhl(hoy))):
        try:
            juegos += fn()
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            AVISOS.append(f"{nombre}: {type(e).__name__}: {e}")
            fallo.add(nombre)
    # juegos que ya empezaron: las fuentes (Odds API, ESPN) los quitan al empezar; se conserva la tarjeta de antes
    try:
        previo = json.load(open(os.path.join(DATOS, "juegos_analisis.json"), encoding="utf-8"))["juegos"]
    except (OSError, ValueError, KeyError):
        previo = []
    hl = _horas_lvbp()
    for g in previo:      # una tarjeta que se quedó sin hora la recupera
        h = _hora_lvbp(hl.get((g["local"], g["visita"], g["inicio"][:10])) or [], 0) if beisbol.es(g.get("deporte")) and g.get("sin_hora") else None
        if h:
            g.update(h)
    # 26-dic: la vitrina sigue trayendo los de la LVBP ya empezados; se queda la tarjeta de antes de empezar
    ya = {g["id"]: g for g in previo if beisbol.es(g.get("deporte")) and not g.get("sin_hora")}
    juegos = [dict(ya[j["id"]], en_juego=True) if beisbol.es(j.get("deporte")) and not j.get("sin_hora") and j["id"] in ya
              and datetime.fromisoformat(j["inicio"]) <= ahora and datetime.fromisoformat(ya[j["id"]]["inicio"]) <= ahora else j for j in juegos]
    ids = {j["id"] for j in juegos}
    # 25-dic (auditoría): si la fuente de un deporte falló, sus juegos se quedan con la tarjeta de la corrida anterior (antes desaparecían
    # y se tumbaban sus picks con un motivo falso)
    for g in previo:
        if g.get("deporte") in fallo and g["id"] not in ids and not HM._empezo(g, ahora):
            juegos.append(dict(g, conservado=True))
            ids.add(g["id"])
    if fallo:
        print("fuente caída, se conservan las tarjetas de antes:", sorted(fallo), sum(bool(j.get("conservado")) for j in juegos))
    for g in previo:
        # 21-dic (Andrés): pasada la medianoche también se conservan los de ayer que empezaron hace menos de 8 h (en juego)
        ini = datetime.fromisoformat(g["inicio"]) if len(g["inicio"]) > 10 else None
        if g["id"] not in ids and ini and ini <= ahora and (g["inicio"][:10] in dias or ahora - ini <= DURA_JUEGO.get(g["id"].split("|")[0], timedelta(hours=3.5)) or _sigue(g["id"], ini, ahora)):
            g["en_juego"] = True
            juegos.append(g)
            ids.add(g["id"])
    juegos.sort(key=lambda j: j["inicio"])
    try:
        n_frenos = frenar_por_bajas(juegos)
        import reportes as RP_   # 23-dic: cambios del reporte de lesiones de los últimos minutos
        RP_.aplicar(juegos, ahora)
    except Exception as e:  # noqa: BLE001
        AVISOS.append(f"bajas: {type(e).__name__}: {e}")
        n_frenos = 0
    try:
        n_rachas = poner_rachas(juegos)
        print("rachas de 5 o más:", n_rachas, "juegos")
    except Exception as e:  # noqa: BLE001
        AVISOS.append(f"rachas: {type(e).__name__}: {e}")
    try:
        print("otros mercados NFL/NHL:", poner_mercados_extra(juegos), "juegos")
    except Exception as e:  # noqa: BLE001
        AVISOS.append(f"otros mercados: {type(e).__name__}: {e}")
    try:
        print("últimos 5 y enfrentamientos:", poner_forma(juegos, hoy), "juegos")
    except Exception as e:  # noqa: BLE001
        AVISOS.append(f"forma: {type(e).__name__}: {e}")
    if n_frenos:
        print("picks frenados por bajas:", n_frenos)
    # 18-dic: cuotas de TriunfoBet (solo se leen; no cambian los picks) en cada juego que esté allá
    try:
        import triunfobet as TB
        try:
            doc_tb = TB.bajar()
            if not doc_tb.get("eventos"):
                doc_tb = TB.cargar()
        except Exception as e:  # noqa: BLE001
            AVISOS.append(f"TriunfoBet (bajar): {type(e).__name__}: {e}")
            doc_tb = TB.cargar()
        PRE_TODO = {}
        for l in pr.get("ligas", []):
            for p in l.get("partidos", []):
                PRE_TODO.setdefault((_norm(p["local"]), _norm(p["visita"]), p["inicio"][:10]), p)

        def _pre(j):
            if j["deporte"] in ("NFL", "NBA", "NCAAB", "NHL", "NCAAF"):
                x = _precio_de(j["deporte"], j)
                if x:
                    return x
            return PRE_TODO.get((_norm(j["local"]), _norm(j["visita"]), j["inicio"][:10]))
        print("TriunfoBet:", TB.anotar(juegos, doc_tb, _pre, guardar=True), "juegos con cuota de TriunfoBet")
        # 19-dic (revisión de umbrales): TriunfoBet es una casa más en la lista de valor. Si paga más que la mejor de las
        # otras en la misma apuesta, la opción pasa a ser la suya y se vuelve a ver si el juego tiene Pick (verde).
        n_tb = 0
        con_tb = [j for j in juegos if TB.a_valor(j)]
        # 21-dic (auditoría): antes de dar un pick de TriunfoBet se confirma con el precio de Pinnacle de este momento
        try:
            import pin_fresco as PF
            F_ = PF.cargar()
            idx_ = PF.Indice(F_, pr)
            for j in juegos:
                x_ = idx_.crudo(j) if not j.get("en_juego") else None
                if x_ and x_.get("act"):
                    j["pin_t"] = PF.horas(x_)
            n_f = PF.poner_al_dia(juegos, ahora, idx_)
            if n_f:
                TB.anotar(juegos, doc_tb, _pre)
                con_tb = [j for j in juegos if TB.a_valor(j)]
            nuevos_ = PF.confirmar(juegos, doc_tb, ahora, idx_, F_)
            PF.guardar(F_, ahora)
            for j in juegos:
                if PF._por_empezar(j, ahora):
                    PF.repasar_pick(j)
            print("Pinnacle fresco:", n_f, "juegos al día,", len(nuevos_), "confirmados; créditos hoy", F_["gastado"])
        except Exception as e:  # noqa: BLE001
            AVISOS.append(f"Pinnacle fresco: {type(e).__name__}")
        for j in con_tb:
            n_tb += 1
            V, dep = j["valor"], j.get("deporte")
            pick = next((o for o in V if es_pick(o, dep)), None)
            if pick:
                j["mejor"], j["apostar"], j["razon"] = pick, True, ""
            elif not j.get("apostar"):
                j["mejor"] = V[0]
                j["razon"] = _razon(V[0], False, futbol=bool(j.get("tres")), dep=dep) or j.get("razon", "")
        print("TriunfoBet paga más que las otras casas en", n_tb, "juegos")
    except Exception as e:  # noqa: BLE001
        AVISOS.append(f"TriunfoBet: {type(e).__name__}: {e}")
    # 19-dic: Kalshi (mercado de predicción con dinero real): precio, volumen e interés abierto de cada juego. Solo contexto.
    try:
        import kalshi as KS
        print("Kalshi:", KS.anotar(juegos), "juegos")
    except Exception as e:  # noqa: BLE001
        AVISOS.append(f"Kalshi: {type(e).__name__}: {e}")
    # 21-dic: Polymarket (otro mercado de predicción, API gratis): segunda opinión junto a Kalshi. Solo contexto.
    try:
        import polymarket as PM
        print("Polymarket:", PM.anotar(juegos), "juegos")
    except Exception as e:  # noqa: BLE001
        AVISOS.append(f"Polymarket: {type(e).__name__}: {e}")
    # 21-dic: pronóstico del modelo de ESPN (BPI/FPI), lo baja espn_extra.py en la corrida de Mercado. Solo contexto.
    try:
        from emparejar import unir as _unir
        _pe = json.load(open(os.path.join(DATOS, "espn_extra.json"), encoding="utf-8")).get("pronostico") or {}
        _cand = [(k, v["local"], v["visita"], v["inicio"]) for k, v in _pe.items()]
        _n = 0
        for j in juegos:
            j.pop("espn", None)
            if j.get("deporte") not in ("NBA", "NFL", "NHL", "NCAAB", "NCAAF") or j.get("tres"):
                continue
            r = _unir(j["local"], j["visita"], j["inicio"], [c for c in _cand if c[0].startswith(j["deporte"] + "|")], horas=6, minimo=0.75)
            if r:
                v = _pe[r[0]]
                pl = v["p_local"] if not r[1] else 1 - v["p_local"]
                j["espn"] = {"p": [round(pl, 4), round(1 - pl, 4)], "modelo": v["modelo"]}
                _n += 1
        print("pronóstico de ESPN:", _n, "juegos")
    except Exception as e:  # noqa: BLE001
        AVISOS.append(f"pronóstico de ESPN: {type(e).__name__}: {e}")
    try:
        picks = picks_historial(juegos, ahora)
    except Exception as e:  # noqa: BLE001
        AVISOS.append(f"historial de picks: {type(e).__name__}: {e}")
        picks = []
    try:
        print("otros mercados calificados:", calificar_extra(ahora))
    except Exception as e:  # noqa: BLE001
        AVISOS.append(f"otros mercados (calificar): {type(e).__name__}: {e}")
    # historial del motor: foto previa de cada juego y su calificación
    try:
        def lvbp_res(s_):
            if not beisbol.es(s_["deporte"]):
                return None
            # solo el marcador del MISMO día: en la LVBP los mismos equipos juegan días seguidos (serie) y buscar el de
            # ayer le ponía al juego de hoy el resultado de ayer (7 de 18 mal calificados hasta el 5-dic)
            k = (s_["deporte"], s_["local"], s_["visita"], datetime.fromisoformat(s_["inicio"]).date().isoformat())
            dos = _es_segundo(s_["id"])
            return _lvbp_final(*k[1:], n=int(dos)) or (None if dos else RES.get(k))
        HM.escribir(HM.actualizar(juegos, ahora, Resultados(), lvbp_res), picks)
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        AVISOS.append(f"historial del motor: {type(e).__name__}: {e}")
    doc = {"generado": datetime.now(CARACAS).isoformat(timespec="minutes"), "dias": sorted(dias), "juegos": juegos,
           "picks": [{k: v for k, v in x.items() if k not in ("ultimo", "res", "actualizado", "guardado")} for x in picks], "avisos": AVISOS}
    with open(SALIDA, "w", encoding="utf-8") as f:
        json.dump(sin_nan(doc), f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    try:   # Pick Dale y Batacazo (lee lo que se acaba de escribir)
        import pick_dale  # noqa: E402
        pick_dale.correr()
    except Exception as e:  # noqa: BLE001
        print("pick dale:", type(e).__name__, e)
    print("análisis por juego:", {d: sum(j["deporte"] == d for j in juegos) for d in ("NFL", "NBA", "Fútbol", *beisbol.DEPS, "NCAAB", "NCAAF", "NHL")},
          "| avisos:", AVISOS)


if __name__ == "__main__":
    correr()
