import json, os, sys, time, urllib.request, urllib.parse, urllib.error
K = os.environ["ODDSPAPI_KEY"].strip()
def g(r, **p):
    time.sleep(3.1)
    try: return json.loads(urllib.request.urlopen(urllib.request.Request("https://api.oddspapi.io/v4/"+r+"?"+urllib.parse.urlencode(dict(p, apiKey=K)), headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"}), timeout=60).read())
    except urllib.error.HTTPError as e: return {"err": e.code, "txt": e.read().decode("utf8", "replace").replace(K, "***")[:300]}
f = sys.argv[1]
for c in sys.argv[2:]:
    h = g("historical-odds", fixtureId=f, bookmakers=c)
    print("SON", c, h if "err" in h else {b: {m: sum(len((o.get("players") or {}).get("0") or []) for o in v["outcomes"].values()) for m, v in list(x.get("markets", {}).items())[:3]} for b, x in (h.get("bookmakers") or {}).items()})
