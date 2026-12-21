import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import json, dk_splits as D
D.main()
js = json.load(open(os.path.join(D.DATOS, "juegos_analisis.json")))["juegos"]
for dep in ("NHL", "NCAAB", "F"):
    print(dep, [(g["local"], g["visita"], g["inicio"], g.get("liga")) for g in js if g["deporte"] == dep][:8])
