"""Dónde está el marcador en vivo de cada juego (24-dic, pedido de Andrés: tiempo, puntos y estadísticas en vivo).

La página lo pide directo desde el teléfono, gratis y sin créditos: ESPN para casi todo y statsapi.mlb.com para la LVBP. Aquí solo se
escribe qué evento es cada juego: datos/vivo_enlaces.json {generado, juegos: {id: "ruta/evento"}}; con «!» delante, la fuente tiene al
local y al visitante al revés. Lo llama reloj.py (tb_rapido.yml, cada ~15 min).
"""
import json
import os
from datetime import datetime, timedelta

import reloj as R


def escribir(juegos, EN, ahora):
    EV = R.eventos(EN)
    lv = [(k, x) for k, x in R.leer("lvbp_abridores").items() if isinstance(x, dict) and x.get("inicio")]
    out = {}
    for g in juegos:
        if g.get("sin_hora") or not ahora - timedelta(hours=8) < R.ini(g) < ahora + timedelta(hours=40):
            continue
        e = EV.get((g["local"], g["visita"], R.dia(g)))
        if e:
            out[g["id"]] = ("!" if e[1] else "") + e[0].replace("/scoreboard/", "/")
        elif g["deporte"] == "LVBP":
            k = next((k for k, x in lv if R.J_igual(x["local"], g["local"]) and R.J_igual(x["visita"], g["visita"])
                      and abs((datetime.fromisoformat(x["inicio"].replace("Z", "+00:00")) - R.ini(g)).total_seconds()) < 8 * 3600), None)
            if k:
                out[g["id"]] = "mlb/" + k
    with open(os.path.join(R.DATOS, "vivo_enlaces.json"), "w", encoding="utf-8") as f:
        json.dump({"generado": ahora.astimezone(R.CCS).isoformat(timespec="minutes"), "juegos": out}, f, ensure_ascii=False, separators=(",", ":"))
    print(f"marcador en vivo: {len(out)} juegos enlazados")
