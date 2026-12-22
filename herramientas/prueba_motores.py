"""Prueba (no publica): corre los cambios del 21-dic y muestra lo que sale."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analisis as AN, motores_eeuu as ME
try:
    ME.correr() if hasattr(ME, "correr") else ME.main()
except AttributeError:
    os.system("python herramientas/motores_eeuu.py")
m = json.load(open("datos/motores_eeuu.json"))
print("AVISOS", m["avisos"])
for j in m["deportes"]["NHL"]["juegos"]:
    print("NHLX", j["inicio"][:16], j["visita"], "|", j.get("portero_visita"), j.get("portero_visita_f"), j["sv_visita"], "@", j["local"], "|", j.get("portero_local"), j.get("portero_local_f"), j["sv_local"], round(j["p_motor"], 3))
os.system("python herramientas/analisis.py")
a = json.load(open("datos/analisis.json"))
print("NBAX", {k: [z["f"] for z in v["ultimos"]][:3] for k, v in a["nba"].items() if k in ("IND", "LAC", "NOP", "SAS", "MIL", "ATL")}, a.get("avisos"))
os.system("env -u NTFY_TOPIC python herramientas/analisis_juego.py")
d = json.load(open("datos/juegos_analisis.json")); print("AVISOSJ", d["avisos"])
for g in d["juegos"]:
    if g["deporte"] in ("NHL", "NFL"): print("POCAS", g["id"], [p for p in g["pocas"] if "Porteros" in p or "Ojo" in p])
    if g["deporte"] == "NBA": print("FORMA", g["id"], [(g.get("forma") or {}).get(l, [{}])[0].get("f") for l in "lv"])
    if "Celta" in g["local"]: print("CELTA", [f["n"] for f in g["fuentes"]], g["fuentes"])
