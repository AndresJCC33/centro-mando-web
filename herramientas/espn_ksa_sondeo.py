"""Sondeo (solo lee, no guarda en el repo): motor de la liga saudí con ESPN. Baja la temporada, une los nombres de
los juegos del historial y mide el motor contra Pinnacle en esos juegos (cada uno con lo jugado antes)."""
import json
import math
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(__file__))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import analisis_juego as A  # noqa: E402

filas = A.filas_espn("ksa.1", date.today(), max_pedidos=420)
g = pd.DataFrame(filas, columns=["fecha", "local", "visita", "gl", "gv", "div"])
print("partidos ESPN ksa.1:", len(g), g.fecha.min(), g.fecha.max(), "equipos", len(set(g.local) | set(g.visita)), "| avisos", A.AVISOS[:3])
H = [x for x in json.load(open(os.path.join(A.DATOS, "analisis_historial.json")))["juegos"] if x["liga"].startswith("Arabia") and x.get("res") and x.get("pm")]
print("juegos saudíes con resultado en el historial:", len(H))
K = {"l": 0, "e": 1, "v": 2}
ll_m, ll_k, sin = [], [], []
for x in H:
    d = pd.Timestamp(x["inicio"][:10])
    R = A._poisson_ratings(g, d)
    eqs = list(R["r"])
    l, v = A._buscar(x["local"], eqs), A._buscar(x["visita"], eqs)
    if not l or not v:
        sin.append((x["local"], l, x["visita"], v))
        continue
    lh, la = A._esperados(R, l, v)
    M = A._matriz(lh, la, 1.0)
    i, j = np.indices(M.shape)
    pm = [M[i > j].sum(), np.trace(M), M[i < j].sum()]
    k = K[x["gano"]]
    ll_m.append(-math.log(max(pm[k], 1e-6)))
    ll_k.append(-math.log(max(x["pm"][k], 1e-6)))
print("sin unir:", sin)
print(f"motor ESPN: n={len(ll_m)} log-loss motor {np.mean(ll_m):.4f} | Pinnacle {np.mean(ll_k):.4f}")
