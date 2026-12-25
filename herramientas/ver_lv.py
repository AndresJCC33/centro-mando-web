import json,sys,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import kalshi as KS,tabla as TA,actualizar as AC,analisis as AN,jugadores_datos as JD
from analisis_juego import _corto
from datetime import datetime,timezone,timedelta,date
P=JD.lvbp_proximos(datetime.now(timezone.utc),horas=80)
J=[{"deporte":"LVBP","local":_corto(p["local"]),"visita":_corto(p["visita"]),"inicio":p["inicio"].replace("Z","+00:00")} for p in P]
print("SON juegos",len(J),"Kalshi",KS.anotar(J))
for j in J: print("SON",j["visita"],"@",j["local"],j["inicio"],{k:j["kalshi"][k] for k in("ev","p","vol")} if j.get("kalshi") else None, [(j["kalshi"]["l"]["n"],j["kalshi"]["l"]["bid"],j["kalshi"]["l"]["ask"])] if j.get("kalshi") else "")
for t in TA.lvbp(): print("SON tabla",t["nombre"],t["filas"][:7],t["zonas"])
e=AC.lvbp()[0]["equipos"]; print("SON forma",len(e),e[0])
print("SON temporada",{k:len(v) for k,v in JD.lvbp_temporada(date(2026,1,20)).items()})
