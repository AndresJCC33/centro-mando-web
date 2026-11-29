"""Sondeo (solo lectura) para «Pick Dale»: estructura de las apuestas por jugador de DraftKings en ESPN,
backtest NFL de clima y descanso contra el cierre (nflverse) y si hay porcentajes de apuestas públicos."""
import io, json, collections
import pandas as pd, numpy as np
from curl_cffi import requests as R
def get(u, **k): return R.get(u, impersonate="chrome", timeout=40, **k)
# ---- A. DraftKings props: estructura y tipos
sb = get("https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard").json()
ev = sb["events"][0]["id"]
base = f"https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/events/{ev}/competitions/{ev}/odds/100/propBets?lang=en&region=us&limit=1000"
d = get(base).json()
print("NBA props", d.get("count"), "página", d.get("pageSize"))
it = d["items"]
print(json.dumps(it[0], indent=0)[:1200])
print("tipos:", collections.Counter(x["type"]["name"] for x in it).most_common(40))
# pares: mismos atleta/tipo/línea
it = [x for x in it if x.get("athlete")]
k = collections.Counter((x["athlete"]["$ref"].split("/athletes/")[1].split("?")[0], x["type"]["name"], (x.get("current") or {}).get("target", {}).get("value")) for x in it)
print("grupos por (atleta,tipo,línea):", collections.Counter(k.values()))
par = [x for x in it if x["type"]["name"] == "Total Points"][:4]
for x in par:
    print(x["athlete"]["$ref"].split("/athletes/")[1][:8], {kk: x.get(kk) for kk in x if kk not in ("competition", "provider", "athlete")})
mil = [x for x in it if x["type"]["name"] == "Points Milestones"][:3]
for x in mil:
    print("MILESTONE", x["athlete"]["$ref"].split("/athletes/")[1][:8], {kk: x.get(kk) for kk in x if kk not in ("competition", "provider", "athlete")})
# ---- B. NFL nflverse: clima, descanso
g = pd.read_csv(io.StringIO(get("https://github.com/nflverse/nfldata/raw/master/data/games.csv").text))
g = g[(g.season >= 2015) & g.result.notna() & g.total_line.notna()]
g["tot"] = g.home_score + g.away_score
g["over"] = np.where(g.tot > g.total_line, 1, np.where(g.tot < g.total_line, 0, np.nan))
g["cubre_l"] = np.where(g.result > g.spread_line, 1, np.where(g.result < g.spread_line, 0, np.nan))
print("\nNFL", len(g), "juegos 2015+; columnas clima:", [c for c in g.columns if c in ("wind", "temp", "roof", "surface")])
out = g[g.roof.isin(["outdoors", "open"])]
for nom, m in [("viento <10", out.wind < 10), ("viento 10-14", (out.wind >= 10) & (out.wind < 15)), ("viento 15-19", (out.wind >= 15) & (out.wind < 20)), ("viento >=20", out.wind >= 20),
               ("temp <=25F", out.temp <= 25), ("domo/cerrado", None)]:
    s = g[g.roof.isin(["dome", "closed"])] if m is None else out[m]
    s = s[s.over.notna()]
    print(f"  {nom:14} n={len(s):5} over={s.over.mean():.1%}  total medio línea {s.total_line.mean():.1f} real {s.tot.mean():.1f}")
g["dif_desc"] = g.home_rest - g.away_rest
for nom, m in [("local +3 días o más de descanso", g.dif_desc >= 3), ("visita +3 días o más", g.dif_desc <= -3), ("igual", g.dif_desc.abs() <= 1)]:
    s = g[m & g.cubre_l.notna()]
    print(f"  {nom:32} n={len(s):5} local cubre {s.cubre_l.mean():.1%}")
for nom, m in [("local sale de bye", g.home_rest >= 13), ("visita sale de bye", g.away_rest >= 13), ("jueves (descanso corto ambos)", (g.home_rest <= 4) & (g.away_rest <= 4))]:
    s = g[m & g.cubre_l.notna()]
    print(f"  {nom:32} n={len(s):5} local cubre {s.cubre_l.mean():.1%}  over {s.over.mean():.1%}")
# ---- C. porcentajes de apuestas públicos
for u in ("https://dknetwork.draftkings.com/draftkings-sportsbook-betting-splits/",
          "https://www.covers.com/sports/nba/matchups"):
    try:
        r = get(u); t = r.text
        print("\n", u, r.status_code, len(t), "bets%" if ("% of bets" in t.lower() or "bets %" in t.lower() or "handle" in t.lower()) else "", t[:200].replace("\n", " "))
    except Exception as e:
        print(u, "ERROR", e)
