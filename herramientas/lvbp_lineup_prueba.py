"""Prueba (solo lectura): alineaciones y titulares habituales del 19-dic con lvbp_abridores (sin escribir ni avisar)."""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lvbp_abridores as L
cal = L.get(f"{L.API}/v1/schedule?sportId=17&leagueId={L.LIGA_LVBP}&date=2026-12-19&hydrate=lineups")
for dt in cal["dates"]:
    for g in dt["games"]:
        print(g["gamePk"], g["teams"]["away"]["team"]["name"], "@", g["teams"]["home"]["team"]["name"], g.get("season"))
        for lado in ("away", "home"):
            print("  ", lado, json.dumps(L.resumen_lineup(g, lado), ensure_ascii=False))
h = L.habituales(695, "2026"); print("Leones top 9:", [h["nombre"][i] + f" ({h['pa'][i]})" for i in h["top"]])
# mensaje que saldría (sin enviar)
L.avisar_descanso.__globals__["sys"] = sys
r = {"local": "Cardenales de Lara", "visita": "Leones del Caracas", "tb_ultima": {"ml": [1.769, None, 1.952]}}
g = [g for dt in cal["dates"] for g in dt["games"] if g["gamePk"] == 869897][0]
al = {"local": L.resumen_lineup(g, "home"), "visita": L.resumen_lineup(g, "away")}
r["alineacion"] = dict(al)
os.environ.pop("NTFY_TOPIC", None)
L.avisar_descanso(r, al)
