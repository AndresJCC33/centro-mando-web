"""Sondeo (solo lee): porteros probables/confirmados en ESPN y NHL, y acierto del «portero probable» del motor esta temporada."""
import json, sys, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import motores_eeuu as ME, pandas as pd
def j(u):
    try: return json.loads(ME.bajar(u, timeout=40))
    except Exception as e: print("ERR", u[:110], type(e).__name__, str(e)[:80]); return {}
for d in ("20261221", "20261222"):
    s = j(f"https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates={d}")
    for e in s.get("events", []):
        c = e["competitions"][0]
        print("ESPN", d, e["shortName"], e["status"]["type"]["name"], [(t["homeAway"], [(p.get("name"), (p.get("athlete") or {}).get("displayName"), p.get("status")) for p in t.get("probables") or []]) for t in c["competitors"]])
w = j("https://api-web.nhle.com/v1/schedule/2026-12-21")
gs = [g for x in w.get("gameWeek", [])[:2] for g in x["games"]]
for g in gs[:14]:
    p = j(f"https://api-web.nhle.com/v1/gamecenter/{g['id']}/landing")
    b = j(f"https://api-web.nhle.com/v1/gamecenter/{g['id']}/boxscore").get("playerByGameStats") or {}
    print("NHL", g["awayTeam"]["abbrev"], g["homeTeam"]["abbrev"], g["gameState"], "matchup:", list((p.get("matchup") or {}).keys()), json.dumps((p.get("matchup") or {}).get("goalieComparison"))[:300], "box:", {k: [(z["name"]["default"], z.get("starter")) for z in v.get("goalies", [])] for k, v in b.items()})
hoy = pd.Timestamp("2026-12-21"); T = ME.temporada_actual(hoy)
gb = pd.concat([pd.read_parquet(ME._bajar(f"{ME.SDV}/nhl_goalie_boxscores/goalie_box_{y}.parquet", f"nhl_gbox_{y}.parquet")) for y in (T,)])
print(gb.columns.tolist()[:40]); print(len(gb))
