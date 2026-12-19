"""Sondeo (solo lectura): ¿de dónde saca lvbp.com los abridores? Mira statsapi (schedule y feed de cada juego)."""
import json, urllib.request
def get(u):
    return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=25).read())
for fecha in ("2026-12-18", "2026-12-19", "2026-12-20"):
    d = get(f"https://statsapi.mlb.com/api/v1/schedule?sportId=17&date={fecha}&hydrate=probablePitcher,team")
    for dt in d.get("dates", []):
        for g in dt["games"]:
            t = g["teams"]
            print(fecha, g["gamePk"], g["gameDate"], g["status"]["detailedState"], "|", t["away"]["team"]["name"], (t["away"].get("probablePitcher") or {}).get("fullName"),
                  "@", t["home"]["team"]["name"], (t["home"].get("probablePitcher") or {}).get("fullName"))
            try:
                f = get(f"https://statsapi.mlb.com/api/v1.1/game/{g['gamePk']}/feed/live")
                pp = f["gameData"].get("probablePitchers") or {}
                bs = f["liveData"]["boxscore"]["teams"]
                pit = {k: (bs[k].get("pitchers") or [])[:1] for k in ("away", "home")}
                nombres = {k: [f["gameData"]["players"].get(f"ID{i}", {}).get("fullName") for i in v] for k, v in pit.items()}
                print("     feed probables:", {k: v.get("fullName") for k, v in pp.items()}, "| primer lanzador en el box:", nombres)
            except Exception as e:  # noqa: BLE001
                print("     feed:", type(e).__name__, e)
