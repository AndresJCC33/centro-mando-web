"""Proyecciones por jugador, props de equipo (fútbol) y bajas, con validación sobre los partidos ya jugados.

Proyección (todas sin mirar el futuro):
- Básquet (NBA, NCAAB): ritmo por minuto de cada jugador (últimos partidos, pesando más los recientes) × minutos
  esperados × ajuste por lo que permite el rival en esa estadística.
- Fútbol americano (NFL, NCAAF): promedio reciente por partido según el papel (mariscal, corredor, receptor) × rival.
- Hockey (NHL): tiros a puerta y puntos por partido × rival; atajadas del portero titular más reciente.
- Fútbol: por partido como titular (tiros, tiros al arco, faltas, tarjeta) × rival; y de equipo: córners, tarjetas,
  faltas y tiros al arco del partido (lo que hace cada equipo y lo que le hacen al rival).
Distribución: binomial negativa en conteos y normal en yardas, con la dispersión medida en la validación.
Cuota justa = 1 / probabilidad. Si tu casa paga más que la cuota justa, hay valor (sin margen de error).
"""
import json
import math
import os
import re
import sys
import unicodedata
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import numpy as np
from scipy.stats import nbinom, norm, poisson

sys.path.insert(0, os.path.dirname(__file__))
import jugadores_datos as JD  # noqa: E402
from emparejar import DATOS  # noqa: E402
from beisbol import DEPS as BEIS  # noqa: E402

SALIDA = os.path.join(DATOS, "jugadores.json")
CARACAS = timezone(timedelta(hours=-4))

# estadística -> (etiqueta, tipo: c = conteo / y = yardas)
ST = {
    "pts": ("Puntos", "c"), "reb": ("Rebotes", "c"), "ast": ("Asistencias", "c"), "tpm": ("Triples", "c"),
    "pra": ("Pts+Reb+Ast", "c"),
    "pass_yds": ("Yardas de pase", "y"), "pass_td": ("TD de pase", "c"), "rush_yds": ("Yardas por tierra", "y"),
    "rec_yds": ("Yardas de recepción", "y"), "rec": ("Recepciones", "c"),
    "sog": ("Tiros a puerta", "c"), "hpts": ("Puntos (G+A)", "c"), "sv": ("Atajadas", "c"),
    "tiros": ("Tiros", "c"), "arco": ("Tiros al arco", "c"), "faltas": ("Faltas", "c"),
    "hits": ("Hits", "c"), "tb": ("Bases totales", "c"), "k_p": ("Ponches del abridor", "c"),
    "hrr": ("Hits + carreras + impulsadas", "c"), "runs": ("Carreras anotadas", "c"), "rbi": ("Carreras impulsadas", "c"),
    "outs": ("Outs del abridor", "c"),
    "e_corners": ("Córners del partido", "c"), "e_amarillas": ("Tarjetas amarillas del partido", "c"),
    "e_faltas": ("Faltas del partido", "c"), "e_arco": ("Tiros al arco del partido", "c"),
}
BASKET = {"NBA", "NCAAB"}
AMER = {"NFL", "NCAAF"}
DECAE = {"NBA": 0.93, "NCAAB": 0.93, "NFL": 0.85, "NCAAF": 0.85, "NHL": 0.93, "Fútbol": 0.93, **{d: 0.95 for d in BEIS}}
VENTANA = {"NBA": 12, "NCAAB": 10, "NFL": 8, "NCAAF": 8, "NHL": 12, "Fútbol": 10, **{d: 24 for d in BEIS}}
MIN_APARICIONES = 3
POR_MINUTO = {"NBA": False, "NCAAB": False, "NHL": False}   # ritmo × minutos (en la validación no mejoró al promedio)


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _n(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return " ".join(re.findall(r"[a-z0-9]+", s.replace(".", "").replace("'", "")))


def _ns(s):   # sin «Jr.», «III»…: el boxscore y la formación no siempre los traen igual
    return re.sub(r" (jr|sr|ii|iii|iv)$", "", _n(s))


# ---------------------------------------------------------------- datos por equipo
class Liga:
    """Partidos de un deporte/liga con acceso por equipo en orden de fecha."""

    def __init__(self, cajas, calendarios, ruta, deporte):
        self.dep, self.ruta = deporte, ruta
        self.cajas = cajas
        self.partidos = {}   # tid -> [(fecha, eid, rival)]
        for k, v in calendarios.items():
            r, tid = k.split("|", 1)
            if r != ruta:
                continue
            self.partidos[tid] = [(f, eid, riv) for eid, f, riv, _ in v.get("ev") or [] if eid in cajas]
        # partidos de equipos que no tienen calendario propio (rivales): se arman desde las cajas
        for eid, c in cajas.items():
            tids = list(c["eq"].keys())
            for t in tids:
                otro = next((x for x in tids if x != t), None)
                lst = self.partidos.setdefault(t, [])
                if eid not in {e for _, e, _ in lst}:
                    lst.append((c["f"], eid, otro))
        for t in self.partidos:
            self.partidos[t].sort()

    def juegos(self, tid, antes=None, n=None):
        xs = [x for x in self.partidos.get(tid, []) if antes is None or x[0] < antes]
        return xs[-(n or VENTANA[self.dep]):]

    def caja(self, eid, tid):
        return (self.cajas.get(eid, {}).get("eq") or {}).get(str(tid)) or {"pl": [], "dnp": [], "st": {}}


def _valor(dep, st, k):
    if k == "pra":
        a = [_f(st.get(x)) for x in ("pts", "reb", "ast")]
        return None if any(v is None for v in a) else sum(a)
    if k == "hpts":
        return _f(st.get("pts"))
    if k == "hrr":
        a = [_f(st.get(x)) for x in ("hits", "runs", "rbi")]
        return None if any(v is None for v in a) else sum(a)
    return _f(st.get(k))


def _expo(dep, st):
    if dep in BASKET:
        return _f(st.get("min"))
    if dep == "NHL":
        return _f(st.get("toi"))
    return 1.0


# ---------------------------------------------------------------- lo que permite cada rival
def permitido(L, tid, k, antes=None):
    """Promedio por partido de la estadística k que hicieron los RIVALES de tid (suma de sus jugadores)."""
    vals = []
    for f, eid, riv in L.juegos(tid, antes):
        if not riv:
            continue
        cj = L.caja(eid, riv)
        if L.dep == "Fútbol" and k.startswith("e_"):
            v = _f(cj["st"].get({"e_corners": "wonCorners", "e_amarillas": "yellowCards", "e_faltas": "foulsCommitted",
                                 "e_arco": "shotsOnTarget"}[k]))
        else:
            if not cj["pl"]:
                continue
            xs = [_valor(L.dep, p[4], k) for p in cj["pl"]]
            xs = [x for x in xs if x is not None]
            v = sum(xs) if xs else None
        if v is not None:
            vals.append(v)
    return (sum(vals) / len(vals), len(vals)) if vals else (None, 0)


def hecho(L, tid, k, antes=None):
    """Promedio por partido de lo que hizo el propio equipo (para props de equipo en fútbol)."""
    vals = []
    for f, eid, riv in L.juegos(tid, antes):
        v = _f(L.caja(eid, tid)["st"].get({"e_corners": "wonCorners", "e_amarillas": "yellowCards",
                                            "e_faltas": "foulsCommitted", "e_arco": "shotsOnTarget"}[k]))
        if v is not None:
            vals.append(v)
    return (sum(vals) / len(vals), len(vals)) if vals else (None, 0)


class Medias:
    """Promedio de la liga de lo permitido por equipo, para normalizar el ajuste por rival."""

    def __init__(self, L):
        self.L, self.cache = L, {}

    def liga(self, k):
        if k not in self.cache:
            xs = [permitido(self.L, t, k)[0] for t in self.L.partidos]
            xs = [x for x in xs if x]
            self.cache[k] = sum(xs) / len(xs) if xs else None
        return self.cache[k]


def factor_rival(L, M, riv, k, antes=None, peso=0.5, tope=0.15):
    a, n = permitido(L, riv, k, antes)
    m = M.liga(k)
    if not a or not m or n < 3:
        return 1.0
    return float(min(1 + tope, max(1 - tope, 1 + peso * (a / m - 1))))


# ---------------------------------------------------------------- historia de un jugador
def historia(L, tid, antes=None, n=None):
    """{pid: {"nombre", "pos", "apar": [(i, stats, titular)], "n_eq": partidos del equipo}} en la ventana."""
    js = L.juegos(tid, antes, n)
    out = {}
    for i, (f, eid, riv) in enumerate(js):
        cj = L.caja(eid, tid)
        for pid, nom, pos, tit, st in cj["pl"]:
            h = out.setdefault(pid, {"pid": pid, "nombre": nom, "pos": "" if pos == "SUB" else pos, "apar": [], "dnp": []})
            h["apar"].append((i, st, tit))
            if pos and pos != "SUB":   # en fútbol «SUB» es «entró de cambio», no una posición
                h["pos"] = pos
        for pid, nom, motivo in cj.get("dnp") or []:
            h = out.setdefault(pid, {"pid": pid, "nombre": nom, "pos": "", "apar": [], "dnp": []})
            h["dnp"].append((i, motivo))
    for h in out.values():
        h["n_eq"] = len(js)
    return out, js


def proyectar(L, M, h, k, riv, antes=None, solo_titular=False):
    """Media esperada de la estadística k del jugador h contra riv. None si no hay datos suficientes."""
    dep, d = L.dep, DECAE[L.dep]
    n = h["n_eq"]
    ap = [(i, st, tit) for i, st, tit in h["apar"] if _valor(dep, st, k) is not None]
    if solo_titular:
        ap = [x for x in ap if x[2]]
    if len(ap) < MIN_APARICIONES:
        return None
    if (dep in BASKET or dep == "NHL") and POR_MINUTO.get(dep):
        num = den = 0.0
        for i, st, _ in ap:
            e = _expo(dep, st)
            if not e:
                continue
            w = d ** (n - 1 - i)
            num += w * _valor(dep, st, k)
            den += w * e
        if den <= 0:
            return None
        ritmo = num / den
        ult = sorted(ap, key=lambda x: x[0])[-5:]
        we = [d ** (n - 1 - i) for i, _, _ in ult]
        expo = sum(w * (_expo(dep, st) or 0) for w, (i, st, _) in zip(we, ult)) / sum(we)
        media = ritmo * expo
    else:
        ws = [d ** (n - 1 - i) for i, _, _ in ap]
        media = sum(w * _valor(dep, st, k) for w, (i, st, _) in zip(ws, ap)) / sum(ws)
    clave_riv = {"hpts": "pts"}.get(k, k)
    if dep == "Fútbol":
        clave_riv = k
    f = factor_rival(L, M, riv, clave_riv, antes) if (riv and M is not None) else 1.0
    return max(media * f, 0.0)


# ---------------------------------------------------------------- distribución y probabilidades
class Dispersion:
    """var = a·media + b·media² por estadística, medido en la validación (con piso de Poisson en conteos)."""

    def __init__(self, ab=None):
        self.ab = ab or {}

    def var(self, k, mu):
        a, b = self.ab.get(k, (1.0, 0.15 if ST[k][1] == "c" else 0.12))
        return max(a * mu + b * mu * mu, mu if ST[k][1] == "c" else 1.0, 1e-6)

    def p_mas(self, k, mu, linea):
        """P(X > linea) con linea x.5."""
        if mu <= 0:
            return 0.0
        v = self.var(k, mu)
        if ST[k][1] == "y":
            return float(1 - norm.cdf(linea, mu, math.sqrt(v)))
        if v <= mu * 1.0001:
            return float(1 - poisson.cdf(math.floor(linea), mu))
        r = mu * mu / (v - mu)
        p = r / (r + mu)
        return float(1 - nbinom.cdf(math.floor(linea), r, p))

    def mediana(self, k, mu):
        if ST[k][1] == "y":
            return mu
        if mu <= 0:
            return 0.0
        v = self.var(k, mu)
        if v <= mu * 1.0001:
            return float(poisson.median(mu))
        r = mu * mu / (v - mu)
        return float(nbinom.median(r, r / (r + mu)))


def escalera(D, k, mu, pasos=None):
    """Líneas alrededor de la proyección con su probabilidad de «más» y cuotas justas."""
    if ST[k][1] == "y":
        paso = 5 if mu < 60 else 10
        base = round(mu / paso) * paso
        lineas = [base - paso + 0.5, base + 0.5, base + paso + 0.5]
    else:
        med = D.mediana(k, mu)
        paso = 1 if mu < 8 else 2 if mu < 20 else 3
        base = math.floor(med)
        lineas = sorted({max(0.5, base - paso + 0.5), max(0.5, base + 0.5), base + paso + 0.5})
    out = []
    for ln in lineas:
        p = D.p_mas(k, mu, ln)
        if 0.04 < p < 0.96:
            out.append({"linea": ln, "p_mas": round(p, 3), "justa_mas": round(1 / p, 2), "justa_menos": round(1 / (1 - p), 2)})
    return out


# ---------------------------------------------------------------- validación (sin mirar el futuro)
def validar(L, M, stats_por_rol, n_max=4000):
    """Para cada partido de la caché, proyecta a cada jugador con lo anterior y compara. Devuelve
    {stat: {"n", "mae", "mae_simple", "ab": (a, b), "cal": [...], "brier", "brier_base"}} y pares (mu, x)."""
    pares = defaultdict(list)
    simple = defaultdict(list)
    eids = sorted({(c["f"], e) for e, c in L.cajas.items()})
    for f, eid in eids[-600:]:
        c = L.cajas[eid]
        tids = list(c["eq"].keys())
        for tid in tids:
            riv = next((x for x in tids if x != tid), None)
            h, js = historia(L, tid, antes=f)
            if len(js) < 4:
                continue
            for pid, nom, pos, tit, st in c["eq"][tid]["pl"]:
                hh = h.get(pid)
                if not hh:
                    continue
                for k in stats_por_rol(L.dep, pos, hh):
                    if len(pares[k]) >= n_max:   # tope por estadística (las raras, como los abridores, siguen sumando)
                        continue
                    x = _valor(L.dep, st, k)
                    if x is None:
                        continue
                    mu = proyectar(L, M, hh, k, riv, antes=f, solo_titular=(L.dep in ("Fútbol", *BEIS)))
                    if mu is None:
                        continue
                    if L.dep in ("Fútbol", *BEIS) and not tit:
                        continue
                    pares[k].append((mu, x))
                    vals = [_valor(L.dep, s2, k) for _, s2, _ in hh["apar"]]
                    vals = [v for v in vals if v is not None]
                    simple[k].append(abs(sum(vals) / len(vals) - x))
        if len(pares) >= 3 and min(len(v) for v in pares.values()) >= n_max:
            break
    return pares, simple


def ajustar_dispersion(pares, k):
    """a, b de var = a·mu + b·mu² por mínimos cuadrados sobre grupos de medias parecidas."""
    xs = sorted(pares, key=lambda t: t[0])
    if len(xs) < 60:
        return None
    g = max(20, len(xs) // 12)
    filas = []
    for i in range(0, len(xs) - g + 1, g):
        bloque = xs[i:i + g]
        mu = np.mean([m for m, _ in bloque])
        v = np.mean([(x - m) ** 2 for m, x in bloque])
        filas.append((mu, v))
    A = np.array([[m, m * m] for m, _ in filas])
    y = np.array([v for _, v in filas])
    sol, *_ = np.linalg.lstsq(A, y, rcond=None)
    a, b = float(sol[0]), float(sol[1])
    if ST[k][1] == "c":
        a = max(a, 0.6)
    b = max(b, 0.0)
    if a < 0:
        a = 0.0
    return a, b


def calibracion(pares, D, k):
    """P(más) en la línea de la mediana ±paso contra lo que pasó."""
    filas = []
    for mu, x in pares:
        for e in escalera(D, k, mu):
            filas.append((e["p_mas"], 1.0 if x > e["linea"] else 0.0))
    if len(filas) < 50:
        return None
    p = np.array([a for a, _ in filas])
    y = np.array([b for _, b in filas])
    cortes = [0, 0.3, 0.4, 0.5, 0.6, 0.7, 1.01]
    cal = []
    for a, b in zip(cortes, cortes[1:]):
        m = (p >= a) & (p < b)
        if m.sum() >= 15:
            cal.append({"de": a, "a": min(b, 1.0), "n": int(m.sum()), "p": round(float(p[m].mean()), 3),
                        "real": round(float(y[m].mean()), 3)})
    return {"n": len(filas), "brier": round(float(((p - y) ** 2).mean()), 4),
            "brier_base": round(float(((y.mean() - y) ** 2).mean()), 4), "cal": cal}


def rol(dep, hh):
    """Papel más frecuente del jugador en la ventana."""
    if dep in AMER:
        cnt = defaultdict(int)
        for _, st, _ in hh["apar"]:
            p = "QB" if (st.get("pass_att") or 0) >= 5 else (
                "RB" if (st.get("rush_att") or 0) > (st.get("rec") or 0) else ("WR" if st.get("rec") is not None else ""))
            cnt[p] += 1
        return max(cnt, key=cnt.get) if cnt else ""
    return hh.get("pos") or ""


def stats_por_rol(dep, pos, hh):
    if dep in BASKET:
        return ["pts", "reb", "ast", "tpm", "pra"]
    if dep in AMER:
        r = rol(dep, hh)
        return {"QB": ["pass_yds", "pass_td"], "RB": ["rush_yds"], "WR": ["rec_yds", "rec"]}.get(r, [])
    if dep == "NHL":
        return ["sv"] if (hh.get("pos") == "G" or pos == "G") else ["sog", "hpts"]
    if dep == "Fútbol":
        return [] if (hh.get("pos") == "G" or pos == "G") else ["tiros", "arco", "faltas"]
    if dep in BEIS:
        return ["k_p", "outs"] if (hh.get("pos") == "P" or pos == "P") else ["hits", "tb", "hrr", "runs", "rbi"]
    return []


def ajustar_lineal(pares):
    """x ≈ alfa + beta·mu (corrige que las rachas regresan a la media). beta acotado a [0.55, 1.05]."""
    if len(pares) < 80:
        return (0.0, 1.0)
    a = np.array(pares)
    mu, x = a[:, 0], a[:, 1]
    beta = float(np.cov(mu, x)[0, 1] / max(np.var(mu, ddof=1), 1e-9))
    beta = min(1.05, max(0.55, beta))
    alfa = float(x.mean() - beta * mu.mean())
    return (round(alfa, 4), round(beta, 4))


def evaluar(L, M):
    """Ajuste lineal, dispersión y calibración por estadística con los partidos de la caché."""
    pares, simple = validar(L, M, stats_por_rol)
    out, D, LIN = {}, Dispersion(), {}
    for k, v in pares.items():
        LIN[k] = ajustar_lineal(v)
        al, be = LIN[k]
        v2 = [(max(al + be * m, 0.01), x) for m, x in v]
        ab = ajustar_dispersion(v2, k)
        if ab:
            D.ab[k] = ab
        c = calibracion(v2, D, k)
        out[k] = {"n": len(v), "mae": round(float(np.mean([abs(m - x) for m, x in v2])), 3),
                  "mae_simple": round(float(np.mean(simple[k])), 3), "lineal": LIN[k], "disp": D.ab.get(k),
                  **({"brier": c["brier"], "brier_base": c["brier_base"], "cal": c["cal"]} if c else {})}
    return out, D, LIN


# ---------------------------------------------------------------- distribución empírica (de los partidos reales)
class Empirica:
    """Para una media mu, usa los partidos de la validación con medias parecidas (±15 %, se ensancha si faltan) y su
    resultado corrido por la diferencia de medias. Así la forma (asimetría, ceros) sale de los datos y no de una fórmula."""

    def __init__(self, pares, lin):
        a = np.array(pares) if pares else np.zeros((0, 2))
        self.ok = len(a) >= 60
        al, be = lin
        self.mu = np.maximum(al + be * a[:, 0], 0.01) if len(a) else a
        self.x = a[:, 1] if len(a) else a

    def muestra(self, mu, minimo=80):
        d = np.abs(np.log(self.mu / max(mu, 1e-3)))
        for ancho in (0.15, 0.25, 0.4, 0.7, 3.0):
            m = d < ancho
            if m.sum() >= minimo:
                break
        if m.sum() < 10 and len(d):
            # 13-dic: una media fuera del rango de los datos (p. ej. 0,01) dejaba la muestra vacía, la mediana en NaN y
            # tumbaba jugadores.py desde el 9-dic. Ahora toma los partidos con la media más cercana.
            m = np.zeros(len(d), dtype=bool)
            m[np.argsort(d)[:minimo]] = True
        return self.x[m] + (mu - self.mu[m])

    def p_mas(self, mu, linea):
        return float((self.muestra(mu) > linea).mean())

    def cubre(self, mu):
        """Hay partidos con una media parecida (a menos del doble): si no, la escalera sería un invento."""
        return bool(len(self.mu)) and int((np.abs(np.log(self.mu / max(mu, 1e-3))) < 0.7).sum()) >= 10

    def mediana(self, mu):
        return float(np.median(self.muestra(mu)))


def escalera_emp(E, k, mu):
    if not E.cubre(mu) or not math.isfinite(E.mediana(mu)):
        return []
    if ST[k][1] == "y":
        paso = 5 if mu < 60 else 10
        med = E.mediana(mu)
        base = round(med / paso) * paso
        lineas = [base - paso + 0.5, base + 0.5, base + paso + 0.5]
    else:
        med = E.mediana(mu)
        paso = 1 if mu < 8 else 2 if mu < 20 else 3
        base = math.floor(med)
        lineas = sorted({max(0.5, base - paso + 0.5), max(0.5, base + 0.5), base + paso + 0.5})
    out = []
    for ln in lineas:
        p = E.p_mas(mu, ln)
        if 0.04 < p < 0.96:
            out.append({"linea": ln, "p_mas": round(p, 3), "justa_mas": round(1 / p, 2), "justa_menos": round(1 / (1 - p), 2)})
    return out


# ---------------------------------------------------------------- props de equipo (fútbol)
EQ = {"e_corners": "wonCorners", "e_amarillas": "yellowCards", "e_faltas": "foulsCommitted", "e_arco": "shotsOnTarget"}


def proy_equipo(L, tl, tv, k, antes=None):
    """Total del partido: (lo que hace el local + lo que le hacen al visitante)/2 + lo mismo al revés."""
    hl, nl = hecho(L, tl, k, antes)
    hv, nv = hecho(L, tv, k, antes)
    pl, _ = permitido(L, tl, k, antes)
    pv, _ = permitido(L, tv, k, antes)
    if None in (hl, hv, pl, pv) or nl < 3 or nv < 3:
        return None, None, None
    el, ev = (hl + pv) / 2, (hv + pl) / 2
    return el + ev, el, ev


def validar_equipo(Ls, n_max=3000):
    pares = defaultdict(list)
    for L in Ls:
        for eid, c in sorted(L.cajas.items(), key=lambda kv: kv[1]["f"])[-400:]:
            tids = list(c["eq"].keys())
            if len(tids) != 2:
                continue
            for k, nombre in EQ.items():
                xs = [_f(c["eq"][t]["st"].get(nombre)) for t in tids]
                if None in xs:
                    continue
                tot, _, _ = proy_equipo(L, tids[0], tids[1], k, antes=c["f"])
                if tot is not None:
                    pares[k].append((tot, sum(xs)))
    return pares


# ---------------------------------------------------------------- calidad (validación con mitad de los datos para probar)
def calidad(pares, simple, k):
    a = np.array(pares)
    if len(a) < 80:
        return None, (0.0, 1.0), Empirica([], (0.0, 1.0))
    rng = np.random.default_rng(7)
    idx = rng.permutation(len(a))
    tr, te = a[idx[: len(a) // 2]], a[idx[len(a) // 2:]]
    lin_tr = ajustar_lineal([tuple(r) for r in tr])
    E_tr = Empirica([tuple(r) for r in tr], lin_tr)
    filas = []
    for m0, x in te:
        mu = max(lin_tr[0] + lin_tr[1] * m0, 0.01)
        for e in escalera_emp(E_tr, k, mu):
            filas.append((e["p_mas"], 1.0 if x > e["linea"] else 0.0))
    lin = ajustar_lineal([tuple(r) for r in a])
    E = Empirica([tuple(r) for r in a], lin)
    mu_all = np.maximum(lin[0] + lin[1] * a[:, 0], 0)
    q = {"n": int(len(a)), "mae": round(float(np.mean(np.abs(mu_all - a[:, 1]))), 3),
         "mae_simple": round(float(np.mean(simple)), 3) if simple else None, "lineal": lin}
    if filas:
        p = np.array([f[0] for f in filas])
        y = np.array([f[1] for f in filas])
        cal = []
        for lo, hi in zip([0, .3, .4, .5, .6, .7], [.3, .4, .5, .6, .7, 1.01]):
            m = (p >= lo) & (p < hi)
            if m.sum() >= 20:
                cal.append({"de": lo, "a": min(hi, 1.0), "n": int(m.sum()), "p": round(float(p[m].mean()), 3),
                            "real": round(float(y[m].mean()), 3)})
        fuerte = (p >= 0.6) | (p <= 0.4)
        nb = sum(c["n"] for c in cal)
        ece = sum(abs(c["p"] - c["real"]) * c["n"] for c in cal) / nb if nb else None
        q.update(brier=round(float(((p - y) ** 2).mean()), 4), cal=cal, n_lineas=len(filas),
                 ece=round(ece, 3) if ece is not None else None, sesgo=round(float((p - y).mean()), 3),
                 acierto_fuerte=round(float(np.mean(np.where(p[fuerte] >= 0.5, y[fuerte], 1 - y[fuerte]))), 3) if fuerte.any() else None,
                 n_fuerte=int(fuerte.sum()))
    return q, lin, E


# ---------------------------------------------------------------- jugadores clave y bajas
GRAVE = {"Fuera", "Fuera (temporada)", "Fuera (PUP)", "Lista de lesionados", "Lesionado (puede volver)", "Suspendido",
         "Duda (difícil)"}


def _prom(h, k):
    v = [_valor_seguro(st, k) for _, st, _ in h["apar"]]
    v = [x for x in v if x is not None]
    return sum(v) / len(v) if v else 0.0


def _valor_seguro(st, k):
    return _f(st.get(k)) if k != "pra" else None


# cuántos partidos seguidos puede faltar un titular y seguir contando como clave (más allá ya es otra plantilla)
CAP_AUSENCIA = {"NBA": 8, "NCAAB": 6, "NHL": 8, "Fútbol": 6, **{d: 10 for d in BEIS}}


def _hasta(x, n, dep):
    """Partidos del equipo hasta la última aparición del jugador. Así un titular que lleva varios juegos fuera
    sigue siendo titular (su porcentaje se mide cuando estaba disponible). 0 si lleva demasiados fuera."""
    if not x["apar"]:
        return 0
    m = max(i for i, _, _ in x["apar"]) + 1
    return m if n - m <= CAP_AUSENCIA.get(dep, 6) else 0


def claves(L, h, js):
    """Jugadores clave del equipo en la ventana: {pid: (papel, texto de importancia)}."""
    dep, n = L.dep, len(js)
    out = {}
    if not n:
        return out
    if dep in BASKET:
        # clave: juega al menos la mitad de los partidos y es de los que más minutos o puntos aportan
        cand = [(pid, x) for pid, x in h.items() if (m := _hasta(x, n, dep)) and len(x["apar"]) >= max(3, 0.5 * m)]
        cand.sort(key=lambda t: -_prom(t[1], "min"))
        for pid, x in cand[:6]:
            mn, pt = _prom(x, "min"), _prom(x, "pts")
            if pt >= (14 if dep == "NBA" else 11) or (mn >= 28 and pt >= (8 if dep == "NBA" else 6)):
                out[pid] = (x.get("pos") or "", f"{pt:.1f} pts · {mn:.0f} min por juego ({len(x['apar'])} de {n})")
    elif dep in AMER:
        def tot(x, k):
            return sum(_f(st.get(k)) or 0 for _, st, _ in x["apar"])
        qb = max(h.items(), key=lambda t: tot(t[1], "pass_att"), default=None)
        if qb and tot(qb[1], "pass_att") >= 20:
            out[qb[0]] = ("QB", f"mariscal titular: {tot(qb[1], 'pass_yds'):,.0f} yds de pase en {len(qb[1]['apar'])} juegos".replace(",", "."))
        rbs = sorted(((pid, x) for pid, x in h.items() if pid not in out), key=lambda t: -tot(t[1], "rush_att"))
        if rbs and tot(rbs[0][1], "rush_att") >= 40 and len(rbs[0][1]["apar"]) >= 3:
            x = rbs[0][1]
            out[rbs[0][0]] = ("RB", f"corredor principal: {tot(x, 'rush_yds'):,.0f} yds en {len(x['apar'])} juegos".replace(",", "."))
        wrs = sorted(((pid, x) for pid, x in h.items() if pid not in out), key=lambda t: -tot(t[1], "rec_yds"))
        for pid, x in wrs[:2]:
            if tot(x, "rec_yds") >= 250 and len(x["apar"]) >= 3:
                out[pid] = ("WR", f"receptor: {tot(x, 'rec'):.0f} recepciones, {tot(x, 'rec_yds'):,.0f} yds".replace(",", "."))
    elif dep == "NHL":
        gs = [(pid, x) for pid, x in h.items() if x.get("pos") == "G"]
        if gs:
            pid, x = max(gs, key=lambda t: len(t[1]["apar"]))
            if len(x["apar"]) >= 0.5 * n:
                out[pid] = ("G", f"portero titular: {len(x['apar'])} de {n} partidos")
        sk = [(pid, x) for pid, x in h.items() if x.get("pos") != "G" and (m := _hasta(x, n, dep)) and len(x["apar"]) >= 0.5 * m]
        sk.sort(key=lambda t: -(_prom(t[1], "pts") * 2 + _prom(t[1], "toi") / 10))
        for pid, x in sk[:4]:
            out[pid] = (x.get("pos") or "", f"{_prom(x, 'pts'):.2f} puntos · {_prom(x, 'toi'):.0f} min por juego")
    elif dep in BEIS:
        cand = []
        for pid, x in h.items():
            if x.get("pos") == "P":
                continue
            tit = sum(1 for _, _, t in x["apar"] if t)
            ab = sum(_f(st.get("ab")) or 0 for _, st, _ in x["apar"])
            hi = sum(_f(st.get("hits")) or 0 for _, st, _ in x["apar"])
            cand.append((pid, x, tit, ab, hi, _hasta(x, n, dep)))
        # titulares fijos (medido mientras estaba disponible) y, de ellos, los 5 que más producen (promedio + slugging)
        reg = [c for c in cand if c[5] >= 6 and c[2] >= 0.7 * c[5] and c[3] >= 20]
        tb = {pid: sum(_f(st.get("tb")) or 0 for _, st, _ in x["apar"]) for pid, x, *_ in reg}
        for pid, x, tit, ab, hi, m in sorted(reg, key=lambda c: -(c[4] + tb[c[0]]) / c[3])[:5]:
            out[pid] = (x.get("pos") or "", f"titular en {tit} de {m} · promedio {f'{hi / ab:.3f}'.lstrip('0')}")
    else:   # fútbol
        cand = []
        for pid, x in h.items():
            tit = sum(1 for _, _, t in x["apar"] if t)
            ga = sum((_f(st.get("goles")) or 0) + (_f(st.get("asist")) or 0) for _, st, _ in x["apar"])
            cand.append((pid, x, tit, ga, _hasta(x, n, dep)))
        cand.sort(key=lambda t: (-t[3], -t[2]))
        for pid, x, tit, ga, m in cand[:3]:
            if m >= 4 and ga >= 2 and tit >= 0.6 * m:
                out[pid] = (x.get("pos") or "", f"{ga:.0f} goles+asistencias, titular en {tit} de {m}")
        for pid, x, tit, ga, m in sorted(cand, key=lambda t: -t[2]):
            if len(out) >= 6:
                break
            if pid not in out and m >= 4 and tit >= 0.8 * m:
                out[pid] = (x.get("pos") or "", f"titular fijo: {tit} de {m}")
    return out


# 25-dic (auditoría): «isn't expected to play» o «is not available» se leían como «Probable» (12 de 63 notas)
NEGADA = re.compile(r"won't|will not|not be available|unavailable|ruled out|out for|will miss|not expected"
                    r"|(?:isn't|is not|aren't|doesn't|does not|didn't|unlikely|uncertain|doubtful|no guarantee|non-?committal|wasn't willing|not certain|unclear)\b"
                    r"[^.]{0,80}?(?:play|available|return|expect)|when asked if|if .{0,40} will (?:play|return)")


def bajas_equipo(L, h, js, reporte=None, alineacion=None, reporte_ok=False, plantel=None):
    """Lista de bajas: reporte de lesiones + jugadores clave que no jugaron los últimos partidos + alineación."""
    n = len(js)
    cl = claves(L, h, js)
    por_nombre = {_n(x["nombre"]): pid for pid, x in h.items()}
    out, vistos = [], set()
    for r in reporte or []:
        if str(r.get("estado_en", "")).lower() in ("active", "activo", ""):
            # en la lista pero activo: no es baja. Si venía de perderse juegos, se avisa que vuelve
            pid = por_nombre.get(_n(r["nombre"]))
            if pid:
                vistos.add(pid)
                x = h.get(pid)
                if x and x["apar"] and pid in cl and (n - 1) not in {i for i, _, _ in x["apar"]}:
                    racha = n - 1 - max(i for i, _, _ in x["apar"])
                    out.append({"nombre": r["nombre"], "pos": cl[pid][0] or r["pos"], "estado": f"Activado: vuelve tras {racha} sin jugar",
                                "detalle": r["nota"], "clave": True, "impacto": cl[pid][1], "fuente": "reporte",
                                "fecha": r.get("fecha"), "sev": "baja"})
            continue
        # el estado del reporte a veces va atrás de la nota más reciente («upgraded to probable», «will play»)
        nota = (r.get("nota") or "").lower()
        negada = NEGADA.search(nota)
        if r["estado"] in GRAVE | {"Duda", "Día a día"} and not negada and re.search(
                r"upgraded to probable|will play|expected to play|cleared to play|will return|set to return|available", nota):
            r = dict(r, estado="Probable (según la nota más reciente)")
        pid = por_nombre.get(_n(r["nombre"]))
        x = h.get(pid) if pid else None
        es_clave = pid in cl
        jugo = x is not None and len(x["apar"]) > 0
        # en NFL la lista es enorme: solo cuentan los que juegan (aparecen en los boxscores) o son clave
        if L.dep == "NFL" and not jugo:
            continue
        sev = "alta" if (es_clave and r["estado"] in GRAVE) else ("media" if es_clave or (jugo and r["estado"] in GRAVE) else "baja")
        if L.dep == "NFL" and not es_clave:
            sev = "baja"   # la lista de la NFL es larga: fuera de los jugadores clave pesa poco
        out.append({"nombre": r["nombre"], "pos": cl.get(pid, (r["pos"], ""))[0] or r["pos"], "estado": r["estado"],
                    "detalle": r["nota"], "clave": es_clave, "impacto": cl.get(pid, ("", ""))[1], "fuente": "reporte",
                    "fecha": r.get("fecha"), "sev": sev})
        if pid:
            vistos.add(pid)
    if n >= 2:
        for pid, (papel, txt) in cl.items():
            if pid in vistos:
                continue
            if plantel and str(pid) not in plantel:
                continue   # ya no está en el equipo (traspaso o cortado): no es una baja
            x = h[pid]
            idx = {i for i, _, _ in x["apar"]}
            if L.dep in AMER and papel == "QB":
                idx = {i for i, st, _ in x["apar"] if (_f(st.get("pass_att")) or 0) >= 5}
            if n - 1 not in idx:
                racha = n - 1 - max(idx, default=-1)   # partidos seguidos sin jugar
                motivo = next((m for i, m in x.get("dnp", []) if i == n - 1 and m), "")
                if L.dep in AMER and papel == "QB":   # quién lanzó en el último juego
                    ult = [(st.get("pass_att") or 0, y["nombre"]) for y in h.values() for i, st, _ in y["apar"] if i == n - 1]
                    if ult and max(ult)[0] >= 5:
                        motivo = f"en el último juego lanzó {max(ult)[1]}"
                dos = racha >= 2
                # en la convocatoria pero sin jugar (suplente sin minutos, «coach's decision»): está disponible
                decision = bool(re.search(r"suplente sin jugar|coach", motivo, re.I))
                sev = "alta" if (dos or (L.dep in AMER and papel == "QB")) else "media"
                if L.dep in AMER and papel != "QB":
                    sev = "media"   # sin el mariscal cambia el juego; un corredor o receptor pesa menos
                if L.dep == "NHL" and papel == "G":
                    sev = "media"   # los porteros rotan
                if L.dep == "Fútbol" and not dos:
                    sev = "media"   # puede ser rotación
                if L.dep in BEIS:
                    # un bateador mueve poco el resultado (nunca frena un pick) y un día libre es normal
                    if not dos:
                        continue
                    sev = "media" if racha >= 3 else "baja"
                if decision:
                    sev = "baja"
                    motivo = "está disponible: no jugó por decisión del técnico"
                elif racha >= 3 and sev == "alta" and L.dep != "Fútbol":
                    # 3 o más seguidos sin jugar: el equipo ya juega sin él y el mercado ya lo descuenta; no frena picks
                    sev = "media"
                    motivo = (motivo + "; " if motivo else "") + f"lleva {racha} sin jugar: ya está descontado en la línea"
                cuando = f"los últimos {racha}" if dos else "el último partido"
                out.append({"nombre": x["nombre"], "pos": papel, "clave": True, "impacto": txt, "fuente": "boxscore", "sev": sev,
                            "estado": (("Suplente sin jugar en " if L.dep == "Fútbol" else "Sin minutos en ") + cuando) if decision
                                      else f"No jugó {cuando}",
                            "detalle": ((motivo[0].upper() + motivo[1:].lower() if motivo.isupper() else motivo[0].upper() + motivo[1:]) if motivo else "") or
                                       ("Sin reporte oficial: revisa si es lesión, sanción o rotación." if L.dep in ("Fútbol", "NCAAF", "NCAAB") else
                                        "Sin reporte oficial: puede ser lesión, descanso o que ya no esté con el equipo." if L.dep in BEIS else
                                        ("No figura en el reporte de lesiones: puede ser descanso, traspaso o algo aún no reportado."
                                         if reporte_ok else "Sin el reporte de lesiones a mano: revisa si es lesión, descanso o traspaso."))})
                vistos.add(pid)
    if alineacion:
        tit = {_n(x) for x in alineacion}
        for pid, (papel, txt) in cl.items():
            if pid in vistos:
                continue
            if _n(h[pid]["nombre"]) not in tit:
                out.append({"nombre": h[pid]["nombre"], "pos": papel, "clave": True, "impacto": txt, "fuente": "alineación",
                            "sev": "alta", "estado": "No es titular hoy", "detalle": "Alineación confirmada sin él."})
    orden = {"alta": 0, "media": 1, "baja": 2}
    out.sort(key=lambda b: (orden[b["sev"]], not b["clave"]))
    return out, cl


# ---------------------------------------------------------------- props de un equipo para el próximo juego
def props_equipo(L, M, h, js, riv, Q, bajas, cl, abridor=None, mariscal=None):
    """Q: {stat: (lin, Empirica)}. abridor: [id, nombre] del abridor anunciado (béisbol). Lista de props por jugador."""
    dep, n = L.dep, len(js)
    fuera = {_n(b["nombre"]) for b in bajas if b["sev"] == "alta" or b["estado"] in GRAVE}
    def ok(x):
        return _n(x["nombre"]) not in fuera and len(x["apar"]) >= MIN_APARICIONES and \
            any(i >= n - 3 for i, _, _ in x["apar"])   # jugó en alguno de los últimos 3
    elegidos = []
    if dep in BASKET:
        cand = sorted((x for x in h.values() if ok(x)), key=lambda x: -_prom(x, "pts"))
        cand = [x for x in cand if _prom(x, "min") >= (16 if dep == "NBA" else 14)]
        elegidos = [(x, ["pts", "reb", "ast", "tpm", "pra"]) for x in cand[: (6 if dep == "NBA" else 5)]]
    elif dep in AMER:
        por_rol = defaultdict(list)
        for x in h.values():
            if ok(x):
                por_rol[rol(dep, x)].append(x)
        def tot(x, k):
            return sum(_f(st.get(k)) or 0 for _, st, _ in x["apar"])
        if mariscal:   # NFL: solo el que sale en la formación de hoy (24-dic: salían líneas de Milton, lesionado)
            por_rol["QB"] = [x for x in h.values() if _ns(x["nombre"]) == _ns(mariscal) and len(x["apar"]) >= MIN_APARICIONES]
        if por_rol["QB"]:
            elegidos.append((max(por_rol["QB"], key=lambda x: tot(x, "pass_att")), ["pass_yds", "pass_td"]))
        for x in sorted(por_rol["RB"], key=lambda x: -tot(x, "rush_att"))[:2]:
            elegidos.append((x, ["rush_yds"]))
        for x in sorted(por_rol["WR"], key=lambda x: -tot(x, "rec_yds"))[:3]:
            elegidos.append((x, ["rec_yds", "rec"]))
    elif dep == "NHL":
        sk = sorted((x for x in h.values() if ok(x) and x.get("pos") != "G"), key=lambda x: -_prom(x, "toi"))
        elegidos = [(x, ["sog", "hpts"]) for x in sk[:6]]
        gs = [x for x in h.values() if x.get("pos") == "G" and x["apar"] and _n(x["nombre"]) not in fuera]
        if gs:
            g = max(gs, key=lambda x: (max(i for i, _, _ in x["apar"]), len(x["apar"])))
            if len(g["apar"]) >= MIN_APARICIONES:
                elegidos.append((g, ["sv"]))
    elif dep in BEIS:
        cand = [x for x in h.values() if ok(x) and x.get("pos") != "P" and any(i >= n - 2 for i, _, _ in x["apar"])
                and sum(1 for _, _, t in x["apar"] if t) >= max(MIN_APARICIONES, 0.6 * n)]
        elegidos = [(x, ["hits", "tb", "hrr", "runs", "rbi"]) for x in sorted(cand, key=lambda x: -_prom(x, "hits"))[:5]]
        a = h.get(str(abridor[0])) if abridor else None
        if a and sum(1 for _, _, t in a["apar"] if t) >= MIN_APARICIONES:
            elegidos.insert(0, (a, ["k_p", "outs"]))
    else:
        cand = [x for x in h.values() if ok(x) and x.get("pos") != "G"
                and sum(1 for _, _, t in x["apar"] if t) >= MIN_APARICIONES]
        for x in sorted(cand, key=lambda x: -_prom(x, "tiros"))[:4]:
            elegidos.append((x, ["tiros", "arco"]))
        for x in sorted(cand, key=lambda x: -_prom(x, "faltas"))[:2]:
            if all(x is not e[0] for e in elegidos):
                elegidos.append((x, ["faltas"]))
            else:
                for e in elegidos:
                    if e[0] is x:
                        e[1].append("faltas")
    out = []
    for x, ks in elegidos:
        fila = {"pid": x.get("pid"), "jugador": x["nombre"], "pos": rol(dep, x) if dep in AMER else (x.get("pos") or ""), "n": len(x["apar"]),
                "clave": any(_n(h[p]["nombre"]) == _n(x["nombre"]) for p in cl), "stats": []}
        if dep == "NHL" and ks == ["sv"]:
            fila["nota"] = "portero del último partido: confirma que sea titular"
        if dep in BEIS and "k_p" in ks:
            tit = sum(1 for _, _, t in x["apar"] if t)
            fila["pos"] = "Abridor"
            fila["nota"] = f"abridor anunciado · {tit} aperturas en los últimos {n} juegos del equipo"
        elif dep in ("Fútbol", *BEIS):
            tit = sum(1 for _, _, t in x["apar"] if t)
            fila["nota"] = f"titular en {tit} de {n}" + ("" if tit >= 0.7 * n else " · solo vale si es titular")
        for k in ks:
            if k not in Q:
                continue
            lin, E = Q[k]
            m0 = proyectar(L, M, x, k, riv, solo_titular=(dep in ("Fútbol", *BEIS)))
            if m0 is None:
                continue
            mu = max(lin[0] + lin[1] * m0, 0.01)
            ult = [_valor(dep, st, k) for _, st, _ in sorted(x["apar"], key=lambda t: t[0])[-5:]]
            esc = escalera_emp(E, k, mu) if E.ok else []
            if not esc:
                continue
            fila["stats"].append({"k": k, "nombre": ST[k][0], "media": round(mu, 1), "ult5": [None if v is None else round(v, 1) for v in ult],
                                  "lineas": esc})
        if fila["stats"]:
            out.append(fila)
    return out


# ---------------------------------------------------------------- armar datos/jugadores.json
GRUPO = {"NBA": "NBA", "NCAAB": "NCAAB", "NHL": "NHL", "NFL": "AMER", "NCAAF": "AMER", "Fútbol": "Fútbol", **{d: d for d in BEIS}}


def _alineaciones(js, ahora, errores):
    """Fútbol: alineación confirmada (titulares) de los partidos que empiezan en las próximas 3 h."""
    out = {}
    for j in js:
        if j["deporte"] != "Fútbol":
            continue
        ini = datetime.fromisoformat(j["inicio"].replace("Z", "+00:00"))
        if not (ahora - timedelta(minutes=30) <= ini <= ahora + timedelta(hours=3)):
            continue
        try:
            s = JD._j(f"{JD.ESPN}/{j['ruta']}/summary?event={j['id']}")
        except Exception as e:  # noqa: BLE001
            errores.append(f"alineación {j['id']}: {type(e).__name__}")
            continue
        for r in s.get("rosters") or []:
            tid = str((r.get("team") or {}).get("id"))
            tit = [(p.get("athlete") or {}).get("displayName") for p in r.get("roster") or [] if p.get("starter")]
            if len(tit) >= 10:
                out[(j["id"], tid)] = tit
    return out


def _noticias(cache, js, ahora, errores):
    """Titulares de bajas para deportes sin reporte oficial (NCAAF, NCAAB, fútbol). Se refrescan cada 3 h."""
    ruta_n = os.path.join(JD.CACHE, "noticias.json")
    try:
        N = json.load(open(ruta_n, encoding="utf-8"))
    except (OSError, ValueError):
        N = {}
    pedir = []
    for j in js:
        if j["deporte"] not in ("NCAAF", "NCAAB", "Fútbol"):
            continue
        for tid in (j["tl"], j["tv"]):
            k = f"{j['ruta']}|{tid}"
            t = N.get(k, {}).get("t")
            if not t or ahora - datetime.fromisoformat(t) > timedelta(hours=3):
                pedir.append((j["ruta"], tid))
    pedir = list(dict.fromkeys(pedir))

    def una(rt):
        try:
            return rt, JD.noticias(rt[0], rt[1], ahora)
        except Exception as e:  # noqa: BLE001
            return rt, e

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(JD.HILOS) as ex:
        for (r, t), res in ex.map(una, pedir):
            if isinstance(res, Exception):
                N[f"{r}|{t}"] = {"t": ahora.isoformat(timespec="minutes"), "a": [], "error": type(res).__name__}
                continue
            N[f"{r}|{t}"] = {"t": ahora.isoformat(timespec="minutes"), "a": res}
    with open(ruta_n, "w", encoding="utf-8") as fh:
        json.dump(N, fh, ensure_ascii=False, separators=(",", ":"))
    return N


def _mariscal(j, lado):
    """El mariscal de la formación de ESPN (alineaciones.py) o None."""
    if j.get("deporte") != "NFL":
        return None
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "datos", "alineaciones.json"), encoding="utf-8") as f:
            m = json.load(f).get("mariscales") or {}
        dia = datetime.fromisoformat(j["inicio"].replace("Z", "+00:00")).astimezone(timezone(timedelta(hours=-4))).date().isoformat()
        return (m.get(f'{j["local"]}|{j["visita"]}|{dia}') or (None, None))[lado == "v"]
    except (OSError, ValueError, KeyError):
        return None


CUANTOS = {"NBA": 5, "NCAAB": 5, "Fútbol": 11, **{d: 9 for d in BEIS}}
NO_JUEGA = re.compile(r"^(Fuera|Duda \(dif|Suspendido|Lista|Lesionado)")


def _dias(a, b):
    """Días entre dos fechas ISO (a − b)."""
    f = lambda t: datetime.fromisoformat(str(t).replace("Z", "+00:00"))
    return (f(a) - f(b)).days


def _linea(p):
    """Línea de un puesto de fútbol: 0 portero, 1 defensa, 2 contención, 3 medio, 4 mediapunta, 5 ataque."""
    for i, r in ((0, r"^(G|GK)$"), (1, r"^(RB|LB|CD|CB|D|[LR]WB)"), (2, r"^(DM|SW)"), (4, r"^AM"), (3, r"^(CM|LM|RM|M)")):
        if re.match(r, p or ""):
            return i
    return 5


def _afin(dep, puesto, jugo):
    """Qué tan bien cubre un puesto quien jugó en otro (1 = el mismo; 0 = no puede)."""
    if puesto == jugo:
        return 1.0
    if dep in BEIS:
        exterior = {"LF", "CF", "RF"}
        return 0.7 if {puesto, jugo} <= exterior or puesto == "DH" else 0.0 if puesto == "C" else 0.3
    a, b = _linea(puesto), _linea(jugo)
    if (a == 0) != (b == 0):
        return 0.0
    return 0.8 if a == b else 0.6 if abs(a - b) == 1 else 0.3


def ultimo_once(L, tid, jsx, fuera):
    """26-dic: el último once (o los últimos nueve bateadores) con su puesto, y quién entra por los que no juegan.
    Medido en 1.305 onces de fútbol: repetir el último acierta 8,6 de 11; «los que más arrancaron en 5», 8,2. En LVBP, igual (7,0 de 9)."""
    m = CUANTOS[L.dep]
    onces = []   # del más nuevo al más viejo
    for _, eid, _ in reversed(jsx):
        o = [p for p in L.caja(eid, tid)["pl"] if p[3] and not (L.dep in BEIS and p[2] in ("P", "Abridor"))]
        if len(o) == m:
            onces.append(o)
    if not onces:
        return None
    roja = {p[0] for p in onces[0] if (_f(p[4].get("rojas")) or 0) > 0}   # expulsado: 93 % no juega el siguiente
    libre = lambda p: _ns(p[1]) not in fuera and p[0] not in roja
    ya = {p[0] for p in onces[0] if libre(p)}
    out = []
    for p in onces[0]:
        if libre(p):
            out.append([p[0], p[1], p[2]])
            continue
        punt = defaultdict(float)
        nom = {}
        for i, o in enumerate(onces[:8]):
            for q in o:
                if q[0] not in ya and libre(q):
                    punt[q[0]] += 0.65 ** i * _afin(L.dep, p[2], q[2])
                    nom[q[0]] = q[1]
        mejor = max(punt, key=punt.get, default=None)
        if mejor and punt[mejor] > 0:
            ya.add(mejor)
            out.append([mejor, nom[mejor], p[2]])
    return out


def dato_jugador(L, tid):
    """{nombre: dato corto} para la cancha: puntos por juego (básquet), yardas (NFL y NCAAF), G y A (NHL), promedio o efectividad (LVBP)."""
    h, _ = historia(L, tid, n=99 if L.dep in BEIS else None)
    out = {}
    for x in h.values():
        ap = [st for _, st, _ in x["apar"]]
        s = lambda k: sum(_f(st.get(k)) or 0 for st in ap)
        n, t = len(ap), None
        if not n:
            continue
        if L.dep in BASKET:
            t = f"{s('pts') / n:.1f} pts"
        elif L.dep in AMER:
            k = {"QB": "pass_yds", "RB": "rush_yds", "WR": "rec_yds"}.get(x["pos"])
            t = f"{s(k) / n:.0f} yds" if k and s(k) > 0 else None
        elif L.dep == "NHL":
            sa = s("sa")
            t = f"{s('sv') / sa:.3f}".lstrip("0") if sa else f"{s('g'):.0f} G · {s('a'):.0f} A" if any("g" in st for st in ap) else None
        elif L.dep in BEIS:
            ab, outs = s("ab"), s("outs")
            t = f"{s('hits') / ab:.3f}".lstrip("0") if ab >= 5 else f"{s('er') * 27 / outs:.2f} EFE" if outs >= 9 else None
        if t:
            out[x["nombre"]] = t
    return out


def titulares(L, h, jsx, bajas, tid=None):
    """Alineación probable. Fútbol y LVBP: la última, sin los que ya se sabe que no juegan. Lo demás (24-dic, Andrés): los que más arrancaron.
    {"n": partidos mirados, "xs": [[nombre, pos, veces]], "ult": 1 si es la última, "fijos": [los que arrancan casi siempre, jueguen hoy o no]}."""
    if not jsx:
        return None
    n = min(5, len(jsx))
    desde = len(jsx) - n
    fuera = {_ns(b["nombre"]) for b in bajas if NO_JUEGA.match(str(b.get("estado") or ""))}
    if L.dep in ("NFL", "NCAAF"):   # no hay titulares en el boxscore: los que más se usaron en los últimos 3 partidos
        d3 = len(jsx) - min(3, len(jsx))

        def uso(x, *ks):
            return sum((st.get(k) or 0) for i, st, _ in x["apar"] if i >= d3 for k in ks)
        out, ya = [], set()
        for pos, ks, m in (("QB", ("pass_att",), 1), ("RB", ("rush_att",), 1), ("WR", ("rec_yds",), 3)):
            for x in sorted(h.values(), key=lambda x: -uso(x, *ks)):
                if m and uso(x, *ks) > 0 and x["pid"] not in ya and _ns(x["nombre"]) not in fuera:
                    out.append([x["nombre"], pos, sum(1 for i, _, _ in x["apar"] if i >= d3)])
                    ya.add(x["pid"])
                    m -= 1
        return {"n": len(jsx) - d3, "xs": out, "fijos": []} if out else None
    m = CUANTOS.get(L.dep)
    if not m:
        return None
    ar = []
    for x in h.values():
        v = [i for i, _, t in x["apar"] if t and i >= desde]
        if v and not (L.dep in BEIS and x["pos"] in ("P", "Abridor")):
            ar.append((len(v), max(v), x))
    ar.sort(key=lambda t: (-t[0], -t[1]))
    fijos = [x["nombre"] for v, _, x in ar if v >= 0.6 * n]
    if L.dep in ("Fútbol", *BEIS) and tid is not None:
        u = ultimo_once(L, tid, jsx, fuera)
        if u and len(u) >= m - 1:
            veces = {x["pid"]: v for v, _, x in ar}
            return {"n": n, "ult": 1, "xs": [[nom, pos, veces.get(pid, 0)] for pid, nom, pos in u], "fijos": fijos}
    xs, porteros = [], 0
    for v, _, x in ar:
        if len(xs) == m or _ns(x["nombre"]) in fuera:
            continue
        g = L.dep == "Fútbol" and x["pos"] in ("G", "GK")
        if g and porteros or L.dep == "Fútbol" and not g and not porteros and len(xs) == m - 1:
            continue   # un portero, ni dos ni ninguno
        porteros += g
        xs.append([x["nombre"], x["pos"], v])
    return {"n": n, "xs": xs, "fijos": fijos} if len(xs) >= m - 1 else None


def armar(cache, js, ahora, errores=None):
    errores = list(errores or [])
    cal = cache.calendarios()
    rutas = sorted({j["ruta"] for j in js})
    dep_de = {j["ruta"]: j["deporte"] for j in js}
    Ls = {r: Liga(cache.cajas_de(r), cal, r, dep_de[r]) for r in rutas}
    Ms = {r: Medias(L) for r, L in Ls.items()}
    # validación por grupo (los deportes parecidos juntan datos: NFL+NCAAF, todas las ligas de fútbol)
    pares_g, simple_g = defaultdict(lambda: defaultdict(list)), defaultdict(lambda: defaultdict(list))
    for r, L in Ls.items():
        p, s_ = validar(L, Ms[r], stats_por_rol, n_max=2500)
        g = GRUPO[L.dep]
        for k in p:
            pares_g[g][k].extend(p[k])
            simple_g[g][k].extend(s_[k])
    eq_pares = validar_equipo([L for L in Ls.values() if L.dep == "Fútbol"])
    for k, v in eq_pares.items():
        pares_g["Fútbol"][k].extend(v)
    Q, CAL = defaultdict(dict), defaultdict(dict)
    for g, d in pares_g.items():
        for k, v in d.items():
            q, lin, E = calidad(v, simple_g[g].get(k), k)
            Q[g][k] = (lin, E)
            if q:
                CAL[g][k] = {**q, "nombre": ST[k][0]}
    # reportes de lesiones
    rep = {}
    for dep in ("NBA", "NFL", "NHL"):
        if dep in dep_de.values():
            try:
                rep[dep] = JD.lesiones(dep)
            except Exception as e:  # noqa: BLE001
                errores.append(f"lesiones {dep}: {type(e).__name__}")
    # plantel de hoy (NBA, NFL, NHL: los traspasos pasan en plena temporada)
    PL = {}
    for j in js:
        if j["deporte"] not in ("NBA", "NFL", "NHL"):
            continue
        for tid in (j["tl"], j["tv"]):
            k = (j["ruta"], str(tid))
            if k in PL:
                continue
            try:
                ids = JD.plantel(j["ruta"], tid)
                PL[k] = ids if len(ids) >= 10 else None   # un plantel casi vacío es un error de la fuente: no se usa
            except Exception as e:  # noqa: BLE001
                PL[k] = None
                errores.append(f"plantel {j['ruta']} {tid}: {type(e).__name__}")
    # segunda fuente (Sleeper): a qué equipo pertenece hoy cada jugador; sirve aunque ESPN tarde en actualizar el plantel
    SL = {}
    for dep in ("NFL", "NBA"):
        if dep in dep_de.values():
            try:
                SL[dep] = {}
                for k, v in JD.sleeper(dep).items():
                    SL[dep].setdefault(_n(k), set()).update(v)
            except Exception as e:  # noqa: BLE001
                errores.append(f"sleeper {dep}: {type(e).__name__}")
    print("planteles:", sum(1 for v in PL.values() if v), "de", len(PL), "| Sleeper:", {k: len(v) for k, v in SL.items()})
    SALIDOS = []
    N = _noticias(cache, js, ahora, errores)
    ALI = _alineaciones(js, ahora, errores)
    salida = []
    for j in js:
        L, M = Ls[j["ruta"]], Ms[j["ruta"]]
        g = GRUPO[L.dep]
        lados = {}
        for lado, tid, riv in (("l", j["tl"], j["tv"]), ("v", j["tv"], j["tl"])):
            h, jsx = historia(L, tid)
            pl = PL.get((j["ruta"], str(tid)))
            if pl:   # los que ya no están en el equipo no cuentan para bajas ni para props
                h = {pid: x for pid, x in h.items() if str(pid) in pl}
            sl = SL.get(L.dep)
            if sl and jsx:
                # el equipo según Sleeper = el más común entre los que jugaron el último partido (así no hace falta traducir siglas)
                from collections import Counter
                ult = Counter(t for x in h.values() if any(i == len(jsx) - 1 for i, _, _ in x["apar"])
                              for t in (sl.get(_n(x["nombre"])) or set()) if t)
                if ult:
                    mio, cuantos = ult.most_common(1)[0]
                    if cuantos >= 5:
                        # fuera solo si Sleeper lo pone en OTRO equipo («sin equipo» no basta: para eso está el plantel de ESPN)
                        fuera = {pid for pid, x in h.items()
                                 if (ts := sl.get(_n(x["nombre"]))) and mio not in ts and any(t for t in ts)}
                        SALIDOS.extend(f"{h[p]['nombre']} ({j['local'] if lado == 'l' else j['visita']} → "
                                       f"{'/'.join(sorted(t for t in sl[_n(h[p]['nombre'])] if t))})" for p in fuera)
                        h = {pid: x for pid, x in h.items() if pid not in fuera}
            r_ = (rep.get(L.dep) or {}).get(str(tid))
            if L.dep == "NBA":   # 23-dic: el reporte oficial de la NBA manda sobre el de ESPN (reportes.py lo baja cada 15 min)
                try:
                    import reportes
                    r_ = reportes.fundir(r_, "NBA", j["local"] if lado == "l" else j["visita"], j["inicio"])
                except Exception as e:  # noqa: BLE001
                    errores.append(f"reporte oficial NBA: {type(e).__name__}")
            b, cl = bajas_equipo(L, h, jsx, r_, ALI.get((j["id"], str(tid))), L.dep in rep, pl)
            pr = props_equipo(L, M, h, jsx, riv, Q.get(g, {}), b, cl, j.get("abr_" + lado), _mariscal(j, lado)) if jsx else []
            lados[lado] = {"bajas": b[:12], "claves": [h[p]["nombre"] for p in cl if p in h], "props": pr, "partidos": len(jsx),
                           "noticias": (N.get(f"{j['ruta']}|{tid}") or {}).get("a", [])[:3],
                           "alineacion": bool(ALI.get((j["id"], str(tid))))}
            try:
                Lt, ht, jt = L, h, jsx
                if L.dep == "Fútbol":   # en copas, si ese torneo no tiene un once reciente, el de su liga
                    otras = [X for X in Ls.values() if X.dep == "Fútbol" and X is not L and X.partidos.get(str(tid))]
                    X = max(otras, key=lambda X: X.partidos[str(tid)][-1][0], default=None)
                    mia = L.partidos.get(str(tid)) or []
                    if X and (not mia or _dias(X.partidos[str(tid)][-1][0], mia[-1][0]) > 30):
                        Lt, (ht, jt) = X, historia(X, tid)
                tt = titulares(Lt, ht, jt, b, tid)
                if tt:
                    lados[lado]["tit"] = tt
                if L.dep != "Fútbol":   # en fútbol los goles y asistencias vienen con el plantel (alineaciones.py)
                    lados[lado]["dat"] = dato_jugador(L, tid)
            except Exception as e:  # noqa: BLE001
                errores.append(f"titulares: {type(e).__name__}")
        eq = []
        if L.dep == "Fútbol":
            for k in EQ:
                if k not in Q.get("Fútbol", {}):
                    continue
                tot, el, ev = proy_equipo(L, j["tl"], j["tv"], k)
                lin, E = Q["Fútbol"][k]
                if tot is None or not E.ok:
                    continue
                mu = max(lin[0] + lin[1] * tot, 0.01)
                esc = escalera_emp(E, k, mu)
                if esc:
                    eq.append({"k": k, "nombre": ST[k][0], "media": round(mu, 1), "local": round(el, 1), "visita": round(ev, 1),
                               "lineas": esc})
        if L.dep in BEIS:
            for lado in ("l", "v"):
                lados[lado]["abridor"] = (j.get("abr_" + lado) or [None, None])[1]
        salida.append({"id": j["id"], "deporte": j["deporte"], "liga": j["liga"], "inicio": j["inicio"],
                       "local": j.get("n_local") or j["local"], "visita": j.get("n_visita") or j["visita"],
                       "espn": [j["local"], j["visita"]], "unido": bool(j.get("n_local")), "ruta": j["ruta"], "tl": j["tl"], "tv": j["tv"],
                       **lados, "equipo": eq})
    doc = {"generado": ahora.astimezone(CARACAS).isoformat(timespec="minutes"), "juegos": salida,
           "calidad": CAL, "avisos": errores[:20]}
    with open(SALIDA, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, separators=(",", ":"))
    nb = sum(1 for x in salida for l in ("l", "v") for b in x[l]["bajas"] if b["sev"] == "alta")
    npr = sum(len(x[l]["props"]) for x in salida for l in ("l", "v"))
    print(f"jugadores: {len(salida)} juegos | bajas graves {nb} | jugadores con props {npr} | "
          f"calidad: {{{', '.join(f'{g}: {len(v)}' for g, v in CAL.items())}}} | avisos {len(errores)}")
    print("ya no están en su equipo según Sleeper:", len(SALIDOS), SALIDOS[:12])
    return doc
