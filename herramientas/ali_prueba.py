import alineaciones as A, base64, gzip, json
from datetime import date
A.correr()
Z=lambda n,b: print(n, base64.b64encode(gzip.compress(b)).decode())
Z("ALI", open(A.SALIDA,"rb").read())
nb=A.nba_dia(date(2026,12,22)); Z("NBD", json.dumps(nb).encode())
S=A.bajar(A.ESPN+"/soccer/eng.1/scoreboard?dates=20261215-20261224"); ev=[e["id"] for e in S.get("events",[]) if e["status"]["type"]["state"]=="post"][:1] or ["740705"]
j=A.bajar(A.ESPN+"/soccer/eng.1/summary?event="+ev[0]); print("SOC",ev,len(j.get("rosters") or []))
Z("FUT", json.dumps({k:j.get(k) for k in("header","rosters","boxscore","keyEvents")}).encode())
Z("ONC", json.dumps(A.futbol_once(j)).encode())
