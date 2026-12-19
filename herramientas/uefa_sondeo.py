"""Sondeo (solo lee, no guarda en el repo): motor de copas UEFA. Baja los partidos europeos de ESPN, arma las ligas de
football-data a la fecha de cada jornada y mide el motor contra Pinnacle en los juegos del historial."""
import json
import math
import os
import sys
from collections import Counter
from datetime import date, datetime

sys.path.insert(0, os.path.dirname(__file__))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import analisis_juego as A  # noqa: E402

hoy = date.today()
F = A.filas_uefa(hoy, max_pedidos=1500)
print("partidos europeos ESPN:", len(F), min(f[0] for f in F), max(f[0] for f in F), Counter(f[5] for f in F))
a = hoy.year if hoy.month >= 7 else hoy.year - 1
temps = [f"{str(a - 1)[2:]}{str(a)[2:]}", f"{str(a)[2:]}{str(a + 1)[2:]}"]
codigos = sorted({c for c in A.LIGAS_FUT.values() if c and not c.startswith(("COPA:", "ESPN:"))} | set(A.LIGAS_SOLO_EST))
G = {}
for c in codigos:
    try:
        filas = []
        for r in A.filas_fd(c, temps, dias=730):
            dd = r["Date"]
            f = datetime.strptime(dd, "%d/%m/%Y" if len(dd) == 10 else "%d/%m/%y")
            filas.append((f, r["HomeTeam"], r["AwayTeam"], int(float(r["FTHG"])), int(float(r["FTAG"])), c))
        if len(filas) >= 60:
            G[c] = pd.DataFrame(filas, columns=["fecha", "local", "visita", "gl", "gv", "div"])
    except Exception as e:  # noqa: BLE001
        print("fd", c, e)
print("ligas football-data:", len(G))


def req(d):
    R_EQ, EQ = {}, {}
    for c, g in G.items():
        try:
            R = A._poisson_ratings(g, d)
        except Exception:  # noqa: BLE001
            continue
        for e in R["r"]:
            if e not in R_EQ:
                R_EQ[e], EQ[e] = R, c
    return R_EQ, EQ


hoyT = pd.Timestamp(hoy)
R_EQ, EQ = req(hoyT)
U, nom = A.modelo_uefa(F, R_EQ, EQ, hoyT)
print("niveles por liga:", {k: round(v, 2) for k, v in sorted(U["nivel"].items(), key=lambda t: -t[1])})
print("empates", round(U["emp"], 3), "| equipos sin liga:", len(U["otros"]))
print("unidos a football-data:", sorted((n, k[1]) for n, k in nom.items() if k[0] == "fd" and n != k[1]))
print("sin liga:", sorted(n for n, k in nom.items() if k[0] == "x"))
# validación: juegos europeos del historial con Pinnacle, cada jornada con lo anterior
H = [x for x in json.load(open(os.path.join(A.DATOS, "analisis_historial.json")))["juegos"]
     if x["liga"] in ("Champions League", "Europa League", "Conference League") and x.get("res") and x.get("pm") and x.get("gano") in ("l", "e", "v")]
K = {"l": 0, "e": 1, "v": 2}
NOMBRES = json.load(open(os.path.join(A.DATOS, "analisis.json")))["futbol"]["nombres"]
ll_m, ll_k, sin = [], [], []
cache, EQS = {}, {}
for x in H:
    d = pd.Timestamp(x["inicio"][:10])
    if d not in cache:
        R_d, EQ_d = req(d)
        cache[d] = (A.modelo_uefa(F, R_d, EQ_d, d)[0], R_d)
        EQS[d] = EQ_d
    Ud, R_d = cache[d]

    def ck(n):
        nf = NOMBRES.get(n) or (n if n in R_d else A.ALIAS.get(n) if A.ALIAS.get(n) in R_d else A._buscar(n, list(R_d)))
        if nf in Ud["fd"]:
            return ("fd", nf)
        k = Ud["clave"](n)
        if k[0] == "fd":
            return k
        m = k[1] if k[1] in Ud["otros"] else A.ALIAS_X.get(n) if A.ALIAS_X.get(n) in Ud["otros"] else A._unir_eq(n, Ud["otros"], difuso=True)
        return ("x", m) if m else None
    kl, kv = ck(x["local"]), ck(x["visita"])
    e_ = Ud["esperados"](kl, kv) if kl and kv else None
    if not e_:
        sin.append((x["local"], kl, x["visita"], kv))
        continue
    M = A._matriz(*e_, Ud["emp"])
    i, j = np.indices(M.shape)
    p = [M[i > j].sum(), np.trace(M), M[i < j].sum()]
    ll_m.append(-math.log(max(p[K[x["gano"]]], 1e-6)))
    ll_k.append(-math.log(max(x["pm"][K[x["gano"]]], 1e-6)))
print("juegos del historial:", len(H), "| sin motor:", sin)
print(f"MOTOR UEFA: n={len(ll_m)} log-loss motor {np.mean(ll_m):.4f} | Pinnacle {np.mean(ll_k):.4f}")
# sensibilidad: vida y anclas (mismos juegos)
for vida, al, ax in ((365, 3.0, 4.0), (180, 3.0, 4.0), (365, 1.0, 4.0), (365, 3.0, 8.0), (540, 3.0, 4.0)):
    L1 = []
    for x in H:
        d = pd.Timestamp(x["inicio"][:10])
        R_d = cache[d][1]
        EQ_d = {e: c for e, c in EQS[d].items()}
        Uv = A.modelo_uefa(F, R_d, EQ_d, d, vida=vida, ancla_l=al, ancla_x=ax)[0]
        Ud = Uv
        kl, kv = ck(x["local"]), ck(x["visita"])
        e_ = Uv["esperados"](kl, kv) if kl and kv else None
        if not e_:
            continue
        M = A._matriz(*e_, Uv["emp"])
        i, j = np.indices(M.shape)
        p = [M[i > j].sum(), np.trace(M), M[i < j].sum()]
        L1.append(-math.log(max(p[K[x["gano"]]], 1e-6)))
    print(f"   vida {vida} ancla liga {al} ancla equipo {ax}: n={len(L1)} log-loss {np.mean(L1):.4f}")
