import alineaciones as A, base64, gzip, json
Z=lambda n,b: print(n, base64.b64encode(gzip.compress(b)).decode())
E=A.leer("espn_enlaces"); k=0
for i,v in E.items():
    if v["deporte"]=="Fútbol" and v["inicio"]<"2026-12-24T12" and k<4:
        j=A.bajar(A.ESPN+f"/{v['ruta']}/summary?event={i}"); k+=1
        if not j: print("SOC no",i,v["ruta"]); continue
        print("SOC",i,v["ruta"],v["n_local"],v["n_visita"],len(j.get("rosters") or []),{a:len(b.get("starters") or b) for a,b in A.futbol_once(j).items()})
        if A.futbol_once(j): Z("FUT", json.dumps({q:j.get(q) for q in("header","rosters","boxscore","keyEvents")}).encode()); Z("ONC", json.dumps(A.futbol_once(j)).encode()); break
