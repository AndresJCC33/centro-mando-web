"""Backtest (solo lectura) de las señales NFL para «Pick Dale»: viento/frío → baja del total; descanso → hándicap.
Datos: nflverse games.csv (línea de cierre). Se asume cuota -110 (1.909) a falta de la cuota real de cada lado."""
import io
import numpy as np, pandas as pd
from curl_cffi import requests as R
g = pd.read_csv(io.StringIO(R.get("https://github.com/nflverse/nfldata/raw/master/data/games.csv", impersonate="chrome", timeout=60).text))
g = g[(g.season >= 2010) & g.result.notna() & g.total_line.notna()].copy()
g["tot"] = g.home_score + g.away_score
g["under"] = np.where(g.tot < g.total_line, 1, np.where(g.tot > g.total_line, 0, np.nan))
g["cubre_v"] = np.where(g.result < g.spread_line, 1, np.where(g.result > g.spread_line, 0, np.nan))
# cuotas reales del total si existen en el archivo
cu = "under_odds" if "under_odds" in g.columns else None
print("columnas de cuotas:", [c for c in g.columns if "odds" in c or "moneyline" in c])
def dec(a):
    a = np.asarray(a, float); return np.where(a > 0, 1 + a / 100, 1 + 100 / np.abs(a))
def met(s, col, nom, ccol=None):
    s = s[s[col].notna()]
    if not len(s): return
    c = dec(s[ccol]) if ccol and s[ccol].notna().all() else np.full(len(s), 1.909)
    u = np.where(s[col] == 1, c - 1, -1.0)
    rng = np.random.default_rng(3); bs = np.sort([rng.choice(u, len(u)).mean() for _ in range(2000)])
    print(f"  {nom:40} n={len(s):4} acierta={s[col].mean():.1%} ROI={u.mean():+.1%} [95%: {bs[50]:+.0%} a {bs[1950]:+.0%}]")
out = g[g.roof.isin(["outdoors", "open"])]
print("\nBAJA con viento 10-19 mph (estadio abierto), por época:")
for a, b in [(2010, 2014), (2015, 2018), (2019, 2022), (2023, 2026)]:
    met(out[(out.wind >= 10) & (out.wind < 20) & out.season.between(a, b)], "under", f"{a}-{b}", cu)
met(out[(out.wind >= 10) & (out.wind < 20)], "under", "TODO 2010-2026", cu)
met(out[(out.wind >= 12) & (out.wind < 20)], "under", "viento 12-19", cu)
met(out[(out.wind >= 15) & (out.wind < 20)], "under", "viento 15-19", cu)
met(out[out.wind >= 20], "under", "viento 20+", cu)
met(out[out.temp <= 25], "under", "frío <= 25F", cu)
met(out[(out.wind < 10) & (out.temp > 25)], "under", "sin viento ni frío (control)", cu)
print("\nVISITA con 3+ días más de descanso cubre el hándicap, por época:")
g["dd"] = g.away_rest - g.home_rest
for a, b in [(2010, 2014), (2015, 2018), (2019, 2022), (2023, 2026)]:
    met(g[(g.dd >= 3) & g.season.between(a, b)], "cubre_v", f"{a}-{b}")
met(g[g.dd >= 3], "cubre_v", "TODO 2010-2026")
