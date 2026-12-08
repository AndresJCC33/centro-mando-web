"""Sondeo (solo lectura): qué mercados extra de fútbol trae The Odds API para un partido de Champions y qué casas
los tienen (doble oportunidad, ambos anotan, empate no válido, córners y tarjetas). Gasta pocos créditos (uno por
mercado devuelto). No imprime la clave."""
import precios as P

MERC = "double_chance,draw_no_bet,btts,alternate_totals_corners,alternate_totals_cards"
clave = P.clave_odds()
eventos, info = P.api("/sports/soccer_uefa_champs_league/events", clave)
print("partidos de Champions:", len(eventos), "| créditos:", info.get("x-requests-remaining"))
ev = sorted(eventos, key=lambda e: e["commence_time"])[0]
print("partido de prueba:", ev["home_team"], "vs", ev["away_team"], ev["commence_time"])
datos, info = P.api(f"/sports/soccer_uefa_champs_league/events/{ev['id']}/odds", clave, regions=P.REGIONES, markets=MERC, oddsFormat="decimal")
print("costo de la llamada:", info.get("x-requests-last"), "| quedan:", info.get("x-requests-remaining"))
por = {}
for b in datos.get("bookmakers", []):
    for m in b.get("markets", []):
        por.setdefault(m["key"], []).append(b["key"])
for m in MERC.split(","):
    print(f"{m}: {len(por.get(m, []))} casas", sorted(por.get(m, []))[:12], "| pinnacle:", "pinnacle" in por.get(m, []))
for b in datos.get("bookmakers", []):
    for m in b.get("markets", []):
        if m["key"] == "double_chance":
            print("ejemplo doble oportunidad", b["key"], [(o["name"], o["price"]) for o in m["outcomes"]])
            break
