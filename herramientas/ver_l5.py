import os,sys,gzip,base64,json,time
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import lineas_eeuu as L
from datetime import date
L.SALIDA="/tmp/l25.json"; t=time.time()
for d,a,b in(("NBA","2025-10-20","2026-06-20"),("NHL","2025-10-06","2026-06-20"),("NFL","2025-09-03","2026-02-10"),("NCAAF","2025-08-23","2026-01-20"),("NCAAB","2025-11-01","2026-04-08")): L.actualizar(date.fromisoformat(a),date.fromisoformat(b),[d]); print("SON",d,round(time.time()-t))
b=base64.b64encode(gzip.compress(open(L.SALIDA,"rb").read(),9)).decode(); print("SON bytes",len(b))
for i in range(0,len(b),30000): print("CRU ln",b[i:i+30000])
