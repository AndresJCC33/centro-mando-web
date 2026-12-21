import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dk_splits as D
D.main()
d = json.load(open(D.SALIDA))
for k, v in list(d["juegos"].items())[:4]:
    print(k, json.dumps(v, ensure_ascii=False)[:700])
h = D.get(D.URL + "?tb_eg=42648&tb_edate=n7days&tb_emt=0")
js = D.leer_pagina(h); print("NBA página 1:", len(js), [ (j["visita"], j["local"], j["inicio"]) for j in js[:6]])
nba = [g for g in json.load(open(os.path.join(D.DATOS, "juegos_analisis.json")))["juegos"] if g["deporte"] == "NBA"]
print("NBA nuestros:", [(g["id"], g["local"], g["visita"], g["inicio"]) for g in nba[:6]])
