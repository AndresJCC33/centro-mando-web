import urllib.request,json,time
def ab(u,ag):
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":ag}),timeout=15) as r: return json.loads(r.read())
A="CENTROBET-AUTO/1.0 (simulador personal; solo lectura)"
for u in ("https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard/401873140","https://site.api.espn.com/apis/site/v2/sports/football/college-football/scoreboard/401874415","https://statsapi.mlb.com/api/v1/schedule?hydrate=linescore&gamePk=869893"):
    try:
        t=time.time(); j=ab(u,A); s=(j.get("competitions") or [{}])[0].get("status") or j["dates"][0]["games"][0]["status"]; print("SON",u[-30:],round(time.time()-t,2),json.dumps(s)[:260])
    except Exception as e: print("SON FALLA",u[-30:],type(e).__name__,e)
