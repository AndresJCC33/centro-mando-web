"""Motores de simulación NCAAB, NHL y NFL para la página (datos/motores_eeuu.json).

Toma los juegos que sigue el vigilante de precios (datos/precios.json), ajusta los ratings de cada deporte con los
juegos ya jugados y simula cada partido. Publica el pronóstico del motor, el del mercado (Pinnacle sin margen) y la
mezcla, y guarda cada pronóstico antes del juego para medir después si el motor le gana al mercado.

Fuentes (sin créditos de The Odds API):
  NCAAB: cajas de ESPN (sportsdataverse)      NHL: calendario y marcadores (sportsdataverse)
  NFL: jugadas y juegos de nflverse (EPA)
Backtest (carpeta estudios/ del repo de motores; resumen en LEEME de herramientas/eeuu):
  NCAAB 2016-2021 (sin 2019-20, cierres dudosos): error medio del margen 8,7-9,1 contra 8,6-9,1 del cierre según
  los juegos jugados; mezclado al 10-15 % iguala o mejora apenas al cierre.
  NHL 2015-2023: log-loss 0,673 (cierre 0,667). NFL 2014-2026: error medio 10,33 (cierre 9,92).
"""
import json
import math
import zlib
import os
import sys
import time
import unicodedata
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
TMP = os.environ.setdefault("EEUU_DATOS", "/tmp/eeuu_datos")
from actualizar import bajar, CARACAS, DATOS  # noqa: E402
from emparejar import solo_draftkings  # noqa: E402
from eeuu import ncaab_datos, ncaab_motor, ncaaf_motor, nhl_motor, nhl2, nfl_motor, nfl_qb, nombres  # noqa: E402
import rachas  # noqa: E402

SALIDA = os.path.join(DATOS, "motores_eeuu.json")
HIST = os.path.join(DATOS, "motores_eeuu_historial.json")
SDV = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download"
NFLV = "https://github.com/nflverse/nflverse-data/releases/download"
# peso del motor en la probabilidad final (el resto es el mercado). Solo NCAAB mejoró al cierre en el backtest.
MEZCLA = {"NCAAB": 0.0, "NHL": 0.0, "NFL": 0.0, "NCAAF": 0.0}   # 5-dic: auditoría, el motor NCAAB restaba en vivo (−3,7/1000)
CFB = "https://raw.githubusercontent.com/sportsdataverse/cfbfastR-data/main/schedules/parquet"
# NCAAF (backtest 2023-2026, 3.090 juegos FBS, cada semana con lo jugado antes): margen = a*modelo_puntos + b*dif_Elo
# (error medio 15,95 pts; solo puntos 16,52; el cierre en 2014-2023 rondó 15,9); total = c*modelo_total + d (16,1).
NCAAF_M = (0.4876, 0.01831)    # margen
NCAAF_HFA_ELO = 70.7           # ventaja de local en puntos de Elo (ajustada en el backtest)
NCAAF_T = (0.7756, 11.749)     # total
NCAAF_SD = (16.0, 16.1)        # desviación del margen y del total
NCAAF_RIDGE = ((1.0, 1.0), (8.0, 0.6))   # (lambda, arrastre) para el margen y para el total
PJ_MEZCLA = 4  # con menos juegos de un equipo esta temporada, el motor no entra en la mezcla
SD_NCAAB = (11.3, 17.0)  # desviación del margen y del total (residuos del backtest con 6+ juegos)
NFL_B = (16.686, 0.713, 0.637, 1.167, 0.123)  # margen = b0*epa_dif + b1*pts_dif + b2*local + b3*qb_dif + b4 (2012-2025)
NHL_ALFA = 0.6           # peso de tiros + portero frente al motor de goles (backtest 2016-2023)
NHL_CAL = (-0.065, 1.501)  # recalibración del motor NHL: logit' = a + b*logit (estaba demasiado cauto)
NFL_BT = (0.658, 15.502)               # total = a*pts_tot + c
AVISOS = []


def _bajar(url, nombre):
    ruta = os.path.join(TMP, nombre)
    if not os.path.exists(ruta):
        for i in range(3):   # 25-dic: el 23-dic el archivo de la NFL llegó vacío y se perdieron 16 juegos; vacío cuenta como fallo
            b = bajar(url, timeout=180)
            if len(b) > 500:
                break
            time.sleep(10 * (i + 1))
        else:
            raise ValueError(f"{nombre} llegó vacío ({len(b)} bytes)")
        with open(ruta, "wb") as f:
            f.write(b)
    return ruta


def temporada_actual(hoy):
    return hoy.year + 1 if hoy.month >= 8 else hoy.year


def _logit(p):
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def mezclar(pm, pk, w):
    if pk is None:
        return pm
    if pm is None or w == 0:
        return pk
    return 1 / (1 + math.exp(-(w * _logit(pm) + (1 - w) * _logit(pk))))


PREV = {}    # deporte -> resultados de la temporada anterior (para enfrentamientos directos)
NOMID = {}   # deporte -> {clave del motor: nombre para mostrar}


# ---------------------------------------------------------------- NCAAB
def motor_ncaab(partidos, hoy):
    t = temporada_actual(hoy)
    for y in (t - 1, t):
        _bajar(f"{SDV}/espn_mens_college_basketball_team_boxscores/team_box_{y}.parquet", f"mbb_box_{y}.parquet")
        _bajar(f"{SDV}/espn_mens_college_basketball_schedules/mbb_schedule_{y}.parquet", f"mbb_sched_{y}.parquet")
    g = ncaab_datos.juegos([t - 1, t])
    G0, G1 = g[g.temporada == t - 1], g[g.temporada == t]
    previo = ncaab_motor.ajustar(G0, G0.fecha.max() + pd.Timedelta(days=1)) if len(G0) else None
    R = ncaab_motor.ajustar(G1, pd.Timestamp(hoy), previo["r"] if previo else None)
    cal = pd.read_parquet(os.path.join(TMP, f"mbb_sched_{t}.parquet"),
                          columns=["home_id", "away_id", "game_date", "neutral_site", "home_display_name", "away_display_name"])
    espn = {}
    for c in ("home", "away"):
        espn.update(dict(zip(cal[f"{c}_display_name"], pd.to_numeric(cal[f"{c}_id"]))))
    b = pd.read_parquet(os.path.join(TMP, f"mbb_box_{t - 1}.parquet"), columns=["team_display_name", "team_id"])
    for k, v in zip(b.team_display_name, b.team_id):
        espn.setdefault(k, v)
    neutral = {(int(h), int(a), str(d)[:10]): bool(n) for h, a, d, n in zip(pd.to_numeric(cal.home_id), pd.to_numeric(cal.away_id), cal.game_date, cal.neutral_site)}
    NOMID["NCAAB"] = {int(v): k for k, v in espn.items() if pd.notna(v)}
    PREV["NCAAB"] = {(int(r.local), int(r.visita), r.fecha.strftime("%Y-%m-%d")): (int(r.pl), int(r.pv)) for r in G0.itertuples()}
    sal, sin = [], []
    for p in partidos:
        il, iv = nombres.ncaab(p["local"], espn), nombres.ncaab(p["visita"], espn)
        if il is None or iv is None:
            sin.append(p["local"] if il is None else p["visita"])
            continue
        fecha = p["inicio"][:10]
        # 5-dic: en cancha neutral la casa a veces pone local y visita al revés que ESPN, y la fecha de ESPN puede ser
        # la del día siguiente (UTC). Antes esos juegos se simulaban con ventaja de local para el equipo equivocado.
        neu, al_reves = False, False
        f0 = datetime.strptime(fecha, "%Y-%m-%d").date()
        for dd in (0, 1, -1):
            f = (f0 + timedelta(days=dd)).isoformat()
            if (int(il), int(iv), f) in neutral:
                neu = neutral[(int(il), int(iv), f)]
                break
            if (int(iv), int(il), f) in neutral:
                neu, al_reves = neutral[(int(iv), int(il), f)], True
                break
        if al_reves and not neu:   # para ESPN el local es el otro equipo: la ventaja de local va para él
            pv, pl, pos = ncaab_motor.predecir(R, iv, il, False)
        else:
            pl, pv, pos = ncaab_motor.predecir(R, il, iv, neu)
        L, V = ncaab_motor.simular(pl, pv, pos, *SD_NCAAB, n=20000, rng=np.random.default_rng(zlib.crc32(f'{il}{iv}{fecha}'.encode())))
        r = ncaab_motor.resumen_sim(L, V)
        sal.append(dict(p_local=r["p_local"], pts_local=r["pts_local"], pts_visita=r["pts_visita"], posesiones=float(pos),
                        neutral=neu, pj_local=int(R["pj"].get(il, 0)), pj_visita=int(R["pj"].get(iv, 0)), _p=p,
                        id_local=int(il), id_visita=int(iv)))
    if sin:
        AVISOS.append("NCAAB sin equipo en los datos: " + ", ".join(sorted(set(sin))))
    # resultados para calificar: juegos terminados de la temporada (por ids y fecha)
    res = {(int(r.local), int(r.visita), r.fecha.strftime("%Y-%m-%d")): (int(r.pl), int(r.pv)) for r in G1.itertuples()}
    for r in G1.itertuples():   # por si la casa los puso al revés (cancha neutral): el marcador se da vuelta
        res.setdefault((int(r.visita), int(r.local), r.fecha.strftime("%Y-%m-%d")), (int(r.pv), int(r.pl)))
    return sal, res


# ---------------------------------------------------------------- NHL
def portero_probable(gb, equipo, fecha):
    """Titular probable: el que más juegos empezó en los últimos 5 del equipo (si ayer jugó, el otro)."""
    s = gb[(gb.team_abbrev == equipo) & (gb.starter == True) & (gb.fecha < fecha)].sort_values("fecha")  # noqa: E712
    if s.empty:
        return None, None
    ult = s.tail(5)
    pid = ult.player_id.value_counts().idxmax()
    if (fecha - s.fecha.iloc[-1]).days <= 1 and s.player_id.iloc[-1] == pid:  # segundo juego seguido: suele ir el suplente
        otros = s[s.player_id != pid].tail(10)
        if len(otros):
            pid = otros.player_id.value_counts().idxmax()
    return pid, s[s.player_id == pid].player_name.iloc[-1]


def _np(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower().replace(".", " ")
    return " ".join(s.replace("-", " ").split())


def porteros_espn(hoy):
    """21-dic (Andrés: que no pase como en la LVBP): portero confirmado o esperado de cada equipo según ESPN.
    {(sigla del equipo, fecha y hora UTC del juego): (nombre completo, «confirmado» | «esperado»)}"""
    sig = {_np(k): v for k, v in nombres.NHL.items()}
    out = {}
    for k in (0, 1, 2):
        dia = (hoy + timedelta(days=k)).strftime("%Y%m%d")
        try:
            evs = json.loads(bajar(f"https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates={dia}", timeout=30)).get("events", [])
        except Exception as e:  # noqa: BLE001
            AVISOS.append(f"porteros ESPN {dia}: {type(e).__name__}")
            continue
        for e in evs:
            for c in e["competitions"][0]["competitors"]:
                eq = sig.get(_np(c["team"].get("displayName")))
                pr = next((x for x in c.get("probables") or [] if (x.get("athlete") or {}).get("displayName")), None)
                if eq and pr:
                    tipo = (pr.get("status") or {}).get("type")
                    out[(eq, e["date"])] = (pr["athlete"]["displayName"], "confirmado" if tipo == "confirmed" else "esperado")
    return out


def con_hora_nhl(partidos, hoy):
    """28-dic: ESPN tenía Jets–Sharks una hora más tarde que la liga. A los juegos que entran por ESPN la hora se la pone la propia NHL."""
    ult = lambda n: _np(n).split()[-1:]  # noqa: E731
    try:
        d = json.loads(bajar(f"https://api-web.nhle.com/v1/schedule/{hoy - timedelta(days=1)}", timeout=30)) if partidos else {}
        H = [(ult(x["homeTeam"]["commonName"]["default"]), ult(x["awayTeam"]["commonName"]["default"]), datetime.fromisoformat(x["startTimeUTC"].replace("Z", "+00:00")))
             for s in d.get("gameWeek") or [] for x in s.get("games") or []]
    except Exception as e:  # noqa: BLE001
        AVISOS.append(f"calendario NHL: {type(e).__name__}")
        return partidos
    for p in partidos:
        t = next((t for l, v, t in H if (l, v) == (ult(p["local"]), ult(p["visita"])) and abs((t - datetime.fromisoformat(p["inicio"])).total_seconds()) < 14 * 3600), None)
        if t:
            p["inicio"] = t.astimezone(CARACAS).isoformat(timespec="minutes")
    return partidos


def portero_de(gb, espn, equipo, inicio, fecha):
    """(player_id, nombre, fuente): el de ESPN para ese juego; si ESPN no lo trae, el probable por sus últimos juegos."""
    t0 = pd.Timestamp(inicio).tz_convert("UTC")
    for (eq, f), (nom, fuente) in espn.items():
        if eq != equipo or abs((pd.Timestamp(f) - t0).total_seconds()) > 6 * 3600:
            continue
        cn = _np(nom)   # el historial trae «U. Luukkonen»: misma inicial y el nombre de ESPN termina en ese apellido
        s = gb[gb.fecha < fecha]
        n = s.player_name.map(_np)
        m = s[n.map(lambda z: len(z.split()) > 1 and z[0] == cn[0] and cn.endswith(" " + " ".join(z.split()[1:])))].sort_values("fecha")
        if len(m):
            propio = m[m.team_abbrev == equipo]
            m = propio if len(propio) else m
            return m.player_id.iloc[-1], m.player_name.iloc[-1], fuente
        return None, nom, fuente   # debutante: sin historial cuenta como el promedio de la liga
    pid, n = portero_probable(gb, equipo, fecha)
    return pid, n, "estimado"


def motor_nhl(partidos, hoy):
    t = temporada_actual(hoy)
    for y in (t - 1, t):
        _bajar(f"{SDV}/nhl_team_boxscores/team_box_{y}.parquet", f"nhl_tbox_{y}.parquet")
        _bajar(f"{SDV}/nhl_goalie_boxscores/goalie_box_{y}.parquet", f"nhl_gbox_{y}.parquet")
    j, gb = nhl2.cargar([t - 1, t])
    d = pd.Timestamp(hoy)
    J0, J1 = j[j.temporada == t - 1], j[j.temporada == t]
    tiros = lambda x: x.rename(columns={"gl": "x1", "gv": "x2"}).rename(columns={"sl": "gl", "sv": "gv"})  # noqa: E731
    pg = nhl_motor.ajustar(J0, J0.fecha.max() + pd.Timedelta(days=1)) if len(J0) else None
    ps = nhl_motor.ajustar(tiros(J0), J0.fecha.max() + pd.Timedelta(days=1)) if len(J0) else None
    Rg = nhl_motor.ajustar(J1, d, pg) or pg
    Rs = nhl_motor.ajustar(tiros(J1), d, ps) or ps
    port, sv_lg = nhl2.Porteros(gb).tabla(d)
    fin = nhl2.tiro_equipos(j, d)
    espn = porteros_espn(hoy)
    sal, sin = [], []
    for p in partidos:
        al, av = nombres.NHL.get(p["local"]), nombres.NHL.get(p["visita"])
        if not al or not av:
            sin.append(p["local"] if not al else p["visita"])
            continue
        fecha = pd.Timestamp(p["inicio"][:10])
        pl_id, pl_n, pl_f = portero_de(gb, espn, al, p["inicio"], fecha)
        pv_id, pv_n, pv_f = portero_de(gb, espn, av, p["inicio"], fecha)
        lg_, vg_ = nhl_motor.esperados(Rg, al, av)
        ls_, vs_ = nhl_motor.esperados(Rs, al, av)
        lx = ls_ * (1 - port.get(pv_id, sv_lg)) * fin.get(al, 1.0)
        vx = vs_ * (1 - port.get(pl_id, sv_lg)) * fin.get(av, 1.0)
        lh, la = NHL_ALFA * lx + (1 - NHL_ALFA) * lg_, NHL_ALFA * vx + (1 - NHL_ALFA) * vg_
        r = nhl_motor.probabilidades(lh, la)
        pc = 1 / (1 + math.exp(-(NHL_CAL[0] + NHL_CAL[1] * _logit(r["p_local"]))))
        L, V = nhl_motor.simular(lh, la, 20000)
        top = pd.Series([f"{a}-{b}" for a, b in zip(L, V)]).value_counts(normalize=True).head(4)
        sal.append(dict(p_local=pc, pts_local=lh, pts_visita=la, p_prorroga=r["p_prorroga"],
                        p_local_m15=r["p_local_m15"], p_visita_m15=r["p_visita_m15"],
                        tiros_local=round(ls_, 1), tiros_visita=round(vs_, 1),
                        portero_local=pl_n, portero_visita=pv_n, portero_local_f=pl_f, portero_visita_f=pv_f,
                        sv_local=round(port.get(pl_id, sv_lg), 3), sv_visita=round(port.get(pv_id, sv_lg), 3),
                        marcadores=", ".join(f"{k} {v * 100:.0f} %" for k, v in top.items()),
                        pj_local=int(Rg["pj"].get(al, 0)), pj_visita=int(Rg["pj"].get(av, 0)), _p=p, id_local=al, id_visita=av))
    if sin:
        AVISOS.append("NHL sin equipo: " + ", ".join(sorted(set(sin))))
    res = {(r.local, r.visita, r.fecha.strftime("%Y-%m-%d")): (int(r.gl), int(r.gv)) for r in J1.itertuples()}
    PREV["NHL"] = {(r.local, r.visita, r.fecha.strftime("%Y-%m-%d")): (int(r.gl), int(r.gv)) for r in J0.itertuples()}
    NOMID["NHL"] = {ab: full for full, ab in nombres.NHL.items()}
    return sal, res


# ---------------------------------------------------------------- NFL
ALINEACIONES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "datos", "alineaciones.json")


def _jugadores_nfl():
    try:
        _bajar(f"{NFLV}/players/players.csv", "nfl_players.csv")
    except Exception as e:  # noqa: BLE001
        AVISOS.append(f"lista de jugadores NFL: {type(e).__name__}")


def motor_nfl(partidos, hoy):
    t = hoy.year if hoy.month >= 8 else hoy.year - 1
    _bajar(f"{NFLV}/schedules/games.csv", "nfl_games.csv")
    _jugadores_nfl()
    for y in (t - 2, t - 1, t):
        _bajar(f"{NFLV}/pbp/play_by_play_{y}.parquet", f"nfl_pbp_{y}.parquet")
    qr, qbase = nfl_qb.QB(nfl_qb.dropbacks()).ratings(pd.Timestamp(hoy))
    g = nfl_motor.juegos()
    G0, G1 = g[g.season == t - 1], g[g.season == t]
    previo = nfl_motor.ajustar(G0, G0[G0.result.notna()].fecha.max() + pd.Timedelta(days=1))
    R = nfl_motor.ajustar(G1, pd.Timestamp(hoy), previo) or previo
    sim = nfl_motor.Simulador(pd.read_csv(os.path.join(os.path.dirname(__file__), "eeuu", "nfl_residuos.csv")))
    sal, sin = [], []
    for p in partidos:
        al, av = nombres.NFL.get(p["local"]), nombres.NFL.get(p["visita"])
        if not al or not av:
            sin.append(p["local"] if not al else p["visita"])
            continue
        fila = G1[(G1.home_team == al) & (G1.away_team == av) & G1.result.isna()]
        neu = bool(fila.neutral.iloc[0]) if len(fila) else False
        f = nfl_motor.rasgos(R, al, av, neu)
        qb_l = (fila.home_qb_id.iloc[0], fila.home_qb_name.iloc[0]) if len(fila) else (None, None)
        qb_v = (fila.away_qb_id.iloc[0], fila.away_qb_name.iloc[0]) if len(fila) else (None, None)
        if len(fila):
            qb_l, qb_v, cam = nfl_qb.quien_sale(p["local"], p["visita"], p["inicio"], qb_l, qb_v, ALINEACIONES)
            AVISOS.extend("mariscal " + x for x in cam)
        aj_l = nfl_qb.QB.ajuste(qr, qbase, al, qb_l[0])
        aj_v = nfl_qb.QB.ajuste(qr, qbase, av, qb_v[0])
        mu = (NFL_B[0] * f["epa_dif"] + NFL_B[1] * f["pts_dif"] + NFL_B[2] * f["loc"] + NFL_B[3] * (aj_l - aj_v) + NFL_B[4])
        tot = NFL_BT[0] * f["pts_tot"] + NFL_BT[1]
        r = sim.probabilidades(mu, tot)
        sal.append(dict(p_local=r["p_local"], pts_local=(tot + mu) / 2, pts_visita=(tot - mu) / 2, _p=p,
                        qb_local=qb_l[1],
                        qb_visita=qb_v[1],
                        ajuste_qb_local=round(aj_l, 1), ajuste_qb_visita=round(aj_v, 1),
                        id_local=al, id_visita=av, pj_local=None, pj_visita=None))
    if sin:
        AVISOS.append("NFL sin equipo: " + ", ".join(sorted(set(sin))))
    res = {(r.home_team, r.away_team, r.fecha.strftime("%Y-%m-%d")): (int(r.home_score), int(r.away_score))
           for r in G1[G1.result.notna()].itertuples()}
    return sal, res


# ---------------------------------------------------------------- NCAAF
def motor_ncaaf(partidos, hoy):
    t = hoy.year if hoy.month >= 7 else hoy.year - 1
    rutas = [_bajar(f"{CFB}/cfb_schedules_{y}.parquet", f"cfb_sched_{y}.parquet") for y in (t - 1, t)]
    g = ncaaf_motor.juegos(rutas)
    G0, G1 = g[g.temporada == t - 1], g[g.temporada == t]
    fin0 = G0.fecha.max() + pd.Timedelta(days=1)
    (lm, am_), (lt, at) = NCAAF_RIDGE
    Rm = ncaaf_motor.ajustar(G1, pd.Timestamp(hoy), ncaaf_motor.ajustar(G0, fin0, None, lm, am_)["r"], lm, am_)
    Rt = ncaaf_motor.ajustar(G1, pd.Timestamp(hoy), ncaaf_motor.ajustar(G0, fin0, None, lt, at)["r"], lt, at)
    escuelas = set(G1.local) | set(G1.visita)
    pend = G1[~G1.jugado]
    sal, sin = [], []
    for p in partidos:
        el, ev = nombres.ncaaf(p["local"], escuelas), nombres.ncaaf(p["visita"], escuelas)
        if not el or not ev:
            sin.append(p["local"] if not el else p["visita"])
            continue
        fila = pend[(pend.local == el) & (pend.visita == ev)]
        inv = False
        if not len(fila):  # la casa a veces pone al revés local y visita (cancha neutral)
            fila = pend[(pend.local == ev) & (pend.visita == el)]
            inv = len(fila) > 0
        neu = bool(fila.neutral.iloc[0]) if len(fila) else False
        if inv:
            neu = True
        pl, pv = ncaaf_motor.predecir(Rm, el, ev, neu)
        tl, tv = ncaaf_motor.predecir(Rt, el, ev, neu)
        elo_l = float(fila.elo_v.iloc[0] if inv else fila.elo_l.iloc[0]) if len(fila) else None
        elo_v = float(fila.elo_l.iloc[0] if inv else fila.elo_v.iloc[0]) if len(fila) else None
        dif_elo = None if elo_l is None or elo_v is None or np.isnan(elo_l) or np.isnan(elo_v) else \
            elo_l - elo_v + (0.0 if neu else NCAAF_HFA_ELO)
        # sin Elo, el margen del modelo de puntos solo (con su escala propia)
        mu = NCAAF_M[0] * (pl - pv) + NCAAF_M[1] * dif_elo if dif_elo is not None else (pl - pv) * 0.85
        tot = NCAAF_T[0] * (tl + tv) + NCAAF_T[1]
        sal.append(dict(p_local=ncaaf_motor.p_gana(mu, NCAAF_SD[0]), pts_local=(tot + mu) / 2, pts_visita=(tot - mu) / 2,
                        margen=round(mu, 2), total=round(tot, 2), margen_puntos=round(pl - pv, 2),
                        p_elo=ncaaf_motor.p_elo(elo_l, elo_v, neu, NCAAF_HFA_ELO) if elo_l is not None else None,
                        elo_local=elo_l, elo_visita=elo_v, neutral=neu, escuela_local=el, escuela_visita=ev,
                        pj_local=int(Rm["pj"].get(el, 0)), pj_visita=int(Rm["pj"].get(ev, 0)), _p=p,
                        id_local=el, id_visita=ev))
    if sin:
        AVISOS.append("NCAAF sin equipo en los datos: " + ", ".join(sorted(set(sin))))
    res = {}
    for r in G1[G1.jugado].itertuples():
        f = r.fecha.tz_convert("America/Caracas").strftime("%Y-%m-%d")
        res[(r.local, r.visita, f)] = (int(r.pl), int(r.pv))
        res[(r.visita, r.local, f)] = (int(r.pv), int(r.pl))   # por si la casa los puso al revés
    PREV["NCAAF"] = {(r.local, r.visita, r.fecha.tz_convert("America/Caracas").strftime("%Y-%m-%d")): (int(r.pl), int(r.pv))
                     for r in G0[G0.jugado].itertuples()}
    return sal, res


MOTORES = {"NCAAB": motor_ncaab, "NHL": motor_nhl, "NFL": motor_nfl, "NCAAF": motor_ncaaf}


def leer(ruta, defecto):
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defecto


def correr():
    os.makedirs(TMP, exist_ok=True)
    pr = leer(os.path.join(DATOS, "precios.json"), {})
    ahora = datetime.now(timezone.utc)
    hoy = datetime.now(CARACAS).date()
    hist = leer(HIST, {"juegos": []})
    H = {x["id"]: x for x in hist["juegos"]}
    doc = {"generado": datetime.now(CARACAS).isoformat(timespec="minutes"), "mezcla": MEZCLA, "deportes": {}}
    for dep, fn in MOTORES.items():
        partidos = [p for l in pr.get("ligas", []) if l.get("deporte") == dep for p in l.get("partidos", [])]
        if dep == "NHL":   # 28-dic: los que Pinnacle todavía no abre entran con la línea de DraftKings (informativos)
            partidos += con_hora_nhl(solo_draftkings(dep, partidos, ahora, DATOS), hoy)
        try:
            sal, res = fn(partidos, hoy)
        except Exception as e:  # noqa: BLE001 — un deporte roto no tumba a los demás
            AVISOS.append(f"{dep}: {type(e).__name__}: {e}")
            continue
        # rachas (señal del análisis, no filtro): con los juegos de la temporada anteriores al partido
        try:
            forma = rachas.por_equipo(res)
            for s_ in sal:
                f_ = s_["_p"]["inicio"][:10]
                s_["rc_local"] = rachas.antes_de(forma.get(s_["id_local"]), f_)
                s_["rc_visita"] = rachas.antes_de(forma.get(s_["id_visita"]), f_)
        except Exception as e:  # noqa: BLE001
            AVISOS.append(f"rachas {dep}: {type(e).__name__}: {e}")
        # últimos 5 de cada uno y enfrentamientos directos (esta temporada y la anterior)
        try:
            lista = rachas.partidos({**PREV.get(dep, {}), **res})
            nm = NOMID.get(dep, {})
            for s_ in sal:
                s_["forma"] = rachas.forma(lista, s_["id_local"], s_["id_visita"], s_["_p"]["inicio"][:10], nom=lambda k: nm.get(k, str(k)))
        except Exception as e:  # noqa: BLE001
            AVISOS.append(f"forma {dep}: {type(e).__name__}: {e}")
        juegos = []
        for s in sal:
            p = s.pop("_p")
            lado_l = next((x for x in p["lados"] if x["clave"] == p["local"] or x["nombre"] == p["local"]), None)
            lado_v = next((x for x in p["lados"] if x["clave"] == p["visita"] or x["nombre"] == p["visita"]), None)
            pk = lado_l["p"] if lado_l else None
            w = MEZCLA[dep] if (s.get("pj_local") or 0) >= PJ_MEZCLA and (s.get("pj_visita") or 0) >= PJ_MEZCLA else 0.0
            pf = mezclar(s["p_local"], pk, w)
            lados = []
            for lado, pp in ((lado_l, pf), (lado_v, None if pf is None else 1 - pf)):
                if not lado or not lado.get("mejor"):
                    continue
                dec = lado["mejor"] / 100 + 1 if lado["mejor"] > 0 else 100 / -lado["mejor"] + 1
                lados.append({"nombre": lado["nombre"], "p_final": round(pp, 4), "ventaja_final": round(dec * pp - 1, 4),
                              "tipo_precio": lado.get("tipo") or "", "casa": lado.get("casa") or ""})
            j = dict(local=p["local"], visita=p["visita"], inicio=p["inicio"], p_motor=round(s["p_local"], 4),
                     p_mercado=None if pk is None else round(pk, 4), p_final=round(pf, 4) if pf is not None else None,
                     pts_local=round(s["pts_local"], 1), pts_visita=round(s["pts_visita"], 1), lados=lados,
                     **{k: (round(v, 4) if isinstance(v, float) else v) for k, v in s.items()
                        if k not in ("p_local", "pts_local", "pts_visita")})
            if p.get("_mercado"):
                j["mercado"] = p["_mercado"]
            juegos.append(j)
            # historial: el pronóstico que vale es el último antes de empezar
            fecha_loc = p["inicio"][:10]
            hid = f"{dep}|{s['id_local']}|{s['id_visita']}|{fecha_loc}"
            if p.get("_mercado") and (H.get(hid) or {}).get("p_mercado") is not None:
                continue   # ya se guardó con el precio de Pinnacle: esa foto vale más
            if datetime.fromisoformat(p["inicio"]) > ahora:
                H[hid] = dict(id=hid, deporte=dep, fecha=fecha_loc, partido=f"{p['visita']} @ {p['local']}",
                              k_local=s["id_local"], k_visita=s["id_visita"], p_motor=j["p_motor"], p_mercado=None if p.get("_mercado") else j["p_mercado"],
                              p_final=j["p_final"], pts_local=j["pts_local"], pts_visita=j["pts_visita"],
                              marcador=H.get(hid, {}).get("marcador"), gano_local=H.get(hid, {}).get("gano_local"))
        # calificar con marcadores (la fecha de la fuente puede ir un día antes o después por la zona horaria)
        # 23-dic: si los mismos equipos juegan dos días seguidos, cada juego con el marcador de su día (Stars–Jets, 19 y 20-dic)
        def _k(x, f):
            k = (x["k_local"], x["k_visita"], f)
            return (int(k[0]), int(k[1]), k[2]) if dep == "NCAAB" else k
        dias = {_k(x, x["fecha"]) for x in H.values() if x["deporte"] == dep}
        for x in H.values():
            if x["deporte"] != dep:
                continue
            f0 = datetime.strptime(x["fecha"], "%Y-%m-%d").date()
            for dd in (0, -1, 1):
                if dd and x.get("marcador"):
                    break   # ya calificado: solo se corrige con el marcador de su mismo día
                k = _k(x, (f0 + timedelta(days=dd)).isoformat())
                if dd and k in dias:
                    continue   # ese marcador es del otro juego
                if k in res:
                    gl, gv = res[k]
                    x["marcador"] = f"{gl}-{gv}"
                    x["gano_local"] = gl > gv
                    break
        juegos.sort(key=lambda j: j["inicio"])
        cal = [x for x in H.values() if x["deporte"] == dep and x.get("marcador") and x.get("p_mercado") is not None]

        def ll(campo):
            if not cal:
                return None
            return round(-sum(math.log(x[campo] if x["gano_local"] else 1 - x[campo]) for x in cal) / len(cal), 4)
        doc["deportes"][dep] = {"juegos": juegos, "calificados": len(cal), "ll_motor": ll("p_motor"),
                                "ll_mercado": ll("p_mercado"), "ll_final": ll("p_final"),
                                "acierto_motor": round(sum((x["p_motor"] > 0.5) == x["gano_local"] for x in cal) / len(cal), 3) if cal else None}
    doc["avisos"] = AVISOS
    lista = sorted(H.values(), key=lambda x: x["fecha"], reverse=True)
    with open(HIST, "w", encoding="utf-8") as f:
        json.dump({"juegos": lista}, f, ensure_ascii=False, indent=0)
    doc["historial"] = lista[:600]
    with open(SALIDA, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    print("motores EE. UU.:", {d: len(v["juegos"]) for d, v in doc["deportes"].items()}, "| avisos:", AVISOS)


if __name__ == "__main__":
    correr()
