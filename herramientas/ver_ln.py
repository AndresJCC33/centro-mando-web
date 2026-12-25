import os,sys,gzip,base64,json,time
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import lineas_eeuu as L
from datetime import date
t=time.time(); h=date(2026,12,25)
print("SON ej",L.linea("NBA",next(iter(L.terminados("NBA",date(2026,12,20))),"")))
for d,a in(("NBA","2026-10-19"),("NHL","2026-10-05"),("NFL","2026-09-08"),("NCAAF","2026-08-25"),("NCAAB","2026-11-01")): L.actualizar(date.fromisoformat(a),h,[d]); print("SON",d,round(time.time()-t))
b=base64.b64encode(gzip.compress(open(L.SALIDA,"rb").read(),9)).decode(); print("SON bytes",len(b))
for i in range(0,len(b),30000): print("CRU ln",b[i:i+30000])
