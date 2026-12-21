import json, urllib.request
def get(u): return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=25).read())
for dep, path in (("NBA", "basketball/nba"), ("NHL", "hockey/nhl"), ("NFL", "football/nfl")):
    d = get(f"https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates=20261214-20261221&limit=300")
    evs = d.get("events", [])
    print(dep, len(evs), evs[0]["date"] if evs else None, [c["team"]["displayName"] + ("(h)" if c["homeAway"] == "home" else "") for c in evs[0]["competitions"][0]["competitors"]] if evs else None, evs[0]["status"]["type"]["name"] if evs else None)
