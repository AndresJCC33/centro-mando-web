import alineaciones as A, base64, gzip, json
for n,e in (("TUL","football/college-football/401874415"),("UNL","football/college-football/401874416"),("PHI","football/nfl/401873140")):
    r,i=e.rsplit("/",1); j=A.bajar(f"{A.ESPN}/{r}/scoreboard/{i}")
    s=(j or {}).get("competitions",[{}])[0].get("status",{})
    print("SON",n,s.get("type",{}).get("state"),s.get("displayClock"),s.get("period"),len(json.dumps(j)))
    print("CRU",n,base64.b64encode(gzip.compress(json.dumps(j).encode())).decode())
for l in ("basketball/mens-college-basketball","basketball/nba","hockey/nhl","soccer/all"):
    j=A.bajar(f"{A.ESPN}/{l}/scoreboard") or {}
    v=[e for e in j.get("events",[]) if e["status"]["type"]["state"]=="in"]; print("SON",l,len(j.get("events",[])),"en vivo",len(v),[e["id"] for e in v][:4])
    for e in v[:1]:
        lg=l if l!="soccer/all" else None
        if lg: print("CRU","V_"+l.split("/")[1].replace("-",""),base64.b64encode(gzip.compress(json.dumps(A.bajar(f"{A.ESPN}/{lg}/scoreboard/{e['id']}")).encode())).decode())
j=A.bajar("https://statsapi.mlb.com/api/v1/schedule?sportId=17&date=2026-12-26&hydrate=linescore") or {}
print("SON lvbp 26:",[(g["gamePk"],g["teams"]["home"]["team"]["name"],g["gameDate"]) for d in j.get("dates",[]) for g in d["games"]][:5])
