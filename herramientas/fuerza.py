"""Motor de fuerza (25-dic-2026): la fuerza de cada equipo se aprende de las líneas de cierre de sus juegos pasados.

El marcador de un juego tiene mucho azar; la línea con que cerró, muy poco: resume lo que el mercado entero sabía de cada
equipo ese día. Con esa fuerza se pronostica el margen y el total del próximo juego y se junta con el motor de cada
deporte (que sí ve lesiones, mariscal o portero). Solo usa juegos ya terminados.

Medido hacia adelante. Error contra el resultado, antes → ahora (cierre):
  NBA 2018-2022, 5.362 juegos: error cuadrático del margen 183,9 → 178,5 (172,2) · NCAAB, 18.396: 125,2 → 121,1 (119,5)
  NCAAF, 5.011: 265,8 → 259,3 (247,3) · NFL, 1.938: 179,0 → 174,6 (171,1) · NHL, 5.019: 6,24 → 6,15 (6,10)
  Fútbol (22 ligas, 15.206 partidos): log-loss 1,0225 → 1,0085 (0,9983); más de 2,5: 0,6875 → 0,6800 (0,6770)
No le gana al cierre: sirve para que la opinión del motor sea más certera, no para apostar sola.

EE. UU.: filtro de Kalman por equipo (margen y total), con la temporada pasada como partida (datos/fuerza_base.json) y las
líneas de esta (datos/lineas_eeuu.json, las llena lineas_eeuu.py). Fútbol: goles implícitos en el cierre (goles_cierre).
Uso: python herramientas/fuerza.py            tabla de control
     python herramientas/fuerza.py base RUTA   rehace la partida con las líneas de una temporada terminada
"""
import json
import math
import os
import re
import sys
import unicodedata
from datetime import datetime, timedelta, timezone

import numpy as np

DATOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "datos")
# margen: (cambio por juego, ruido de la línea, arrastre entre temporadas, varianza inicial, ventaja de local) · total: igual
# sin la ventaja · peso de la fuerza frente al motor de siempre en el margen y en el total
PAR = {"NBA": dict(m=(.3, 8, .5, 40, 2.0), t=(1.5, 6, .4, 25), k=.55, kt=.85),
       "NCAAB": dict(m=(1, 4, .8, 120, 3.3), t=(1.5, 5, .7, 40), k=.80, kt=.85),
       "NFL": dict(m=(1.6, 7, .7, 40, 1.7), t=(.6, 3, .7, 10), k=.65, kt=.60),
       "NCAAF": dict(m=(2, 12, .85, 300, 2.7), t=(3, 6, .4, 60), k=.50, kt=.85),
       "NHL": dict(m=(.002, .02, .7, .15, .15), t=(.002, .2, .7, .1), k=.80, kt=.50)}   # NHL: el margen va en logit del ganador
TOT_MIN = {"NBA": 150, "NCAAB": 90, "NFL": 25, "NCAAF": 25, "NHL": 4}
MIN_JUEGOS = 3


def _lo(p):
    p = min(max(p, .05), .95)
    return math.log(p / (1 - p))


def llano(s):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower().replace("state", "st"))


def _dia(iso):
    return (datetime.fromisoformat(iso.replace("Z", "+00:00")) - timedelta(hours=5)).date().isoformat()


class Fuerza:
    """Fuerza de cada equipo de una liga. signo=-1: margen (local − visita); +1: total (local + visita)."""

    def __init__(self, q, rv, arrastre, ini, h=0.0, signo=-1, base=None, paso=.004):
        self.q, self.rv, self.ini, self.h, self.signo, self.paso = q, rv, ini, h, signo, paso
        self.arrastre, self.R, self.S, self.n = arrastre, {}, {}, {}
        if base:
            self.h = base["h"]
            for e, (r, s) in base["eq"].items():
                self.R[e], self.S[e] = r, s
            self.receso()

    def receso(self):
        """Temporada nueva: cada equipo vuelve en parte hacia la media, crece la duda y se cuentan los juegos de cero."""
        mu = sum(self.R.values()) / max(1, len(self.R)) if self.signo < 0 else 0.0
        for e in self.R:
            self.R[e], self.S[e] = mu + (self.R[e] - mu) * self.arrastre, min(self.S[e] + self.ini * .35, self.ini)
        self.n = {}

    def _prep(self, *eqs):
        for e in eqs:
            if e not in self.R:
                self.R[e], self.S[e] = 0.0, self.ini

    def pron(self, l, v, neutral=False):
        self._prep(l, v)
        return (0.0 if neutral and self.signo < 0 else self.h) + self.R[l] + self.signo * self.R[v]

    def dia(self, juegos):
        """juegos de un mismo día: [(local, visita, neutral, valor visto o None)]. Primero crece la duda, después se aprende."""
        pend = []
        for l, v, neu, y in juegos:
            self._prep(l, v)
            for e in (l, v):
                self.S[e] = min(self.S[e] + self.q, self.ini)
            if y is not None:
                pend.append((l, v, neu, y))
        for l, v, neu, y in pend:
            e = y - self.pron(l, v, neu)
            s = self.S[l] + self.S[v] + self.rv
            kl, kv = self.S[l] / s, self.S[v] / s
            self.R[l] += kl * e
            self.R[v] += self.signo * kv * e
            self.S[l] *= 1 - kl
            self.S[v] *= 1 - kv
            if self.signo > 0 or not neu:
                self.h += self.paso * e
            for x in (l, v):
                self.n[x] = self.n.get(x, 0) + 1

    def base(self):
        return {"h": round(self.h, 4), "eq": {e: [round(self.R[e], 3), round(self.S[e], 4)] for e in self.R}}


def correr(dep, lineas, base=None, hasta=None):
    """(margen, total) con todos los juegos de `lineas` {id: fila} anteriores al día `hasta` (AAAA-MM-DD)."""
    p, b = PAR[dep], (base or {}).get(dep) or {}
    F = Fuerza(*p["m"][:4], h=p["m"][4], base=b.get("m"))
    tt = sorted((v for v in lineas.values()), key=lambda v: v[0])
    ini_t = [v[7] for v in tt[:200] if v[7] and v[7] > TOT_MIN[dep]]
    G = Fuerza(*p["t"], h=sum(ini_t) / len(ini_t) if ini_t else 0.0, signo=1, base=b.get("t"), paso=.01)
    dias = {}
    for v in tt:
        d = _dia(v[0])
        if hasta is None or d < hasta:
            m = (_lo(v[8]) if v[8] else None) if dep == "NHL" else (-v[6] if v[6] is not None and abs(v[6]) <= 65 else None)
            dias.setdefault(d, []).append((v[1], v[2], v[3], m, v[7] if v[7] and v[7] >= TOT_MIN[dep] else None))
    ant = None
    for d in sorted(dias):
        if ant and (datetime.fromisoformat(d) - datetime.fromisoformat(ant)).days > 75:   # empezó otra temporada
            F.receso()
            G.receso()
        ant = d
        F.dia([(l, v, n, m) for l, v, n, m, _ in dias[d]])
        G.dia([(l, v, n, t) for l, v, n, _, t in dias[d]])
    return F, G


_CACHE = {}


def _cargar():
    if not _CACHE:
        def leer(n):
            try:
                return json.load(open(os.path.join(DATOS, n), encoding="utf-8"))
            except (OSError, ValueError):
                return {}
        J, B = leer("lineas_eeuu.json"), leer("fuerza_base.json")
        nom = J.pop("_nombres", {})
        _CACHE["F"] = {dep: correr(dep, J[dep], B) for dep in PAR if J.get(dep)}
        _CACHE["N"] = {dep: {llano(n): i for i, n in (nom.get(dep) or {}).items()} for dep in PAR}
    return _CACHE


def esperado(dep, local, visita, neutral=False, ids=None):
    """{"m": margen (o logit del ganador en NHL), "t": total, "n": juegos del que menos lleva} o None si no se conoce a un equipo."""
    c = _cargar()
    if dep not in c["F"]:
        return None
    N = c["N"][dep]
    l, v = ids or (N.get(llano(local)), N.get(llano(visita)))
    F, G = c["F"][dep]
    if not l or not v or min(F.n.get(l, 0), F.n.get(v, 0)) < MIN_JUEGOS:
        return None
    return {"m": F.pron(l, v, neutral), "t": G.pron(l, v), "n": min(F.n[l], F.n[v])}


# ---------------------------------------------------------------- simulaciones
def mover(X, meta, fn=None, tope=1.2):
    """Vuelve a sortear una simulación entera para que su media (o fn(pesos)) llegue a `meta`, pesando cada resultado con
    exp(θ·x): conserva los números que más salen (3 y 7 en NFL, sin empates en baloncesto, impares en béisbol)."""
    X = np.asarray(X, float)
    u, c = np.unique(np.round(X, 3), return_counts=True)
    sd = float(X.std()) or 1.0
    z = (u - X.mean()) / sd
    f = fn or (lambda w: float(w @ u))
    lo_, hi = -tope, tope
    for _ in range(50):
        th = (lo_ + hi) / 2
        w = c * np.exp(th * z)
        w /= w.sum()
        if f(w) < meta:
            lo_ = th
        else:
            hi = th
    rng = np.random.default_rng(int(abs(X[:50]).sum() * 1000) % (2 ** 32))
    return rng.choice(u, len(X), p=w)


def _gana(X):
    g, e = float((X > 0).mean()), float((X == 0).mean())
    return g / max(1e-9, 1 - e)


def aplicar(dep, p, motores, MARG, TOT, ids=None):
    """Junta la fuerza con la simulación del motor. Devuelve (motores, MARG, TOT, detalle o None)."""
    f = esperado(dep, p["local"], p["visita"], bool(p.get("neutral")), ids) if motores else None
    if not f:
        return motores, MARG, TOT, None
    k, kt = PAR[dep]["k"], PAR[dep]["kt"]
    M, T = np.asarray(MARG, float), np.asarray(TOT, float)
    antes = min(max(_gana(M), .005), .995)
    lg = lambda q: math.log(q / (1 - q))   # noqa: E731
    if dep == "NHL":
        meta = 1 / (1 + math.exp(-(k * f["m"] + (1 - k) * lg(antes))))
        u = np.unique(np.round(M, 3))
        M2 = mover(M, meta, lambda w: float(w[u > 0].sum() / max(1e-9, w[u != 0].sum())))
    else:
        M2 = mover(M, k * f["m"] + (1 - k) * float(M.mean()))
    T2 = mover(T, kt * f["t"] + (1 - kt) * float(T.mean()))
    d = lg(min(max(_gana(M2), .005), .995)) - lg(antes)
    mot = [(n, None if q is None else 1 / (1 + math.exp(-(lg(min(max(q, .005), .995)) + d)))) if n.startswith("Motor") else (n, q) for n, q in motores]
    return mot, M2, T2, {"m": round(f["m"], 2), "t": round(f["t"], 1), "n": f["n"], "m0": round(float(M.mean()), 2), "t0": round(float(T.mean()), 1)}


# ---------------------------------------------------------------- fútbol
def goles_cierre(pH, pA, pO=None, T=None, emp=1.08):
    """Goles esperados (local, visita) que explican la cuota de cierre: el total sale del más/menos de 2,5 (o se da en T) y la
    diferencia, del 1X2. Todo en arreglos de numpy."""
    pH, pA = np.asarray(pH, float), np.asarray(pA, float)
    k = np.arange(11)
    fa = np.array([math.factorial(i) for i in k], float)
    if T is None:
        a, b = np.full(len(pH), .6), np.full(len(pH), 7.0)
        for _ in range(40):
            m = (a + b) / 2
            o = 1 - np.exp(-m) * (1 + m + m * m / 2)
            a, b = np.where(o < pO, m, a), np.where(o < pO, b, m)
        T = (a + b) / 2
    T = np.asarray(T, float)
    lo_, hi = -T * .97, T * .97
    for _ in range(30):
        S = (lo_ + hi) / 2
        x, y = (T + S) / 2, (T - S) / 2
        P = np.exp(-x)[:, None] * x[:, None] ** k / fa
        Q = np.exp(-y)[:, None] * y[:, None] ** k / fa
        h, a = (P[:, 1:] * np.cumsum(Q, 1)[:, :-1]).sum(1), (Q[:, 1:] * np.cumsum(P, 1)[:, :-1]).sum(1)
        z = (h - a) / (h + a + (P * Q).sum(1) * emp)
        lo_, hi = np.where(z < pH - pA, S, lo_), np.where(z < pH - pA, hi, S)
    return (T + S) / 2, (T - S) / 2


def cierre_fd(r):
    """(prob. local, prob. visita, prob. más de 2,5 o None) del cierre en una fila de football-data; None si no trae cuotas."""
    def num(k):
        try:
            x = float(r.get(k) or 0)
            return x if x > 1 else None
        except (TypeError, ValueError):
            return None
    for a in (("PSCH", "PSCD", "PSCA"), ("AvgCH", "AvgCD", "AvgCA"), ("B365CH", "B365CD", "B365CA"), ("PSH", "PSD", "PSA"), ("AvgH", "AvgD", "AvgA")):
        q = [num(k) for k in a]
        if all(q):
            q = [1 / x for x in q]
            break
    else:
        return None
    o = None
    for a in (("PC>2.5", "PC<2.5"), ("AvgC>2.5", "AvgC<2.5"), ("B365C>2.5", "B365C<2.5"), ("P>2.5", "P<2.5"), ("Avg>2.5", "Avg<2.5")):
        x = [num(k) for k in a]
        if all(x):
            o = (1 / x[0]) / (1 / x[0] + 1 / x[1])
            break
    return q[0] / sum(q), q[2] / sum(q), o


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "base":
        J = json.load(open(sys.argv[2], encoding="utf-8"))
        out = {}
        for dep_ in PAR:
            a_, b_ = correr(dep_, J[dep_])
            out[dep_] = {"m": a_.base(), "t": b_.base()}
        json.dump(out, open(os.path.join(DATOS, "fuerza_base.json"), "w", encoding="utf-8"), separators=(",", ":"))
        print({k_: len(v_["m"]["eq"]) for k_, v_ in out.items()})
    else:
        C = _cargar()
        for dep_, (a_, b_) in C["F"].items():
            inv = {i: n for n, i in C["N"][dep_].items()}
            x_ = sorted(((r, e) for e, r in a_.R.items() if a_.n.get(e, 0) >= MIN_JUEGOS), reverse=True)
            print("FUERZA", dep_, len(x_), "local", round(a_.h, 2), [(inv.get(e, e), round(r, 2)) for r, e in x_[:4]], "…", [(inv.get(e, e), round(r, 2)) for r, e in x_[-2:]], "total", round(b_.h, 1))
