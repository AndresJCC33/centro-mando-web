"""Sondeo (solo lectura): mercados extra de NBA, NHL y NFL en The Odds API (totales por equipo y del primer
tiempo/periodo) y qué casas los tienen. Gasta pocos créditos. No imprime la clave."""
import sys

import precios as P

PRUEBAS = {"basketball_nba": "team_totals,totals_h1,spreads_h1,totals_q1",
           "icehockey_nhl": "team_totals,totals_p1,h2h_p1",
           "americanfootball_nfl": "team_totals,totals_h1,spreads_h1"}
clave = P.clave_odds()
for dep, merc in PRUEBAS.items():
    try:
        evs, info = P.api(f"/sports/{dep}/events", clave)
    except Exception as e:  # noqa: BLE001
        print(dep, "sin eventos:", e)
        continue
    if not evs:
        print(dep, "sin partidos")
        continue
    from datetime import datetime, timedelta, timezone
    ahora = datetime.now(timezone.utc)
    fut = [e for e in evs if datetime.fromisoformat(e["commence_time"].replace("Z", "+00:00")) > ahora + timedelta(hours=6)]
    if not fut:
        print(dep, "sin partidos futuros")
        continue
    ev = sorted(fut, key=lambda e: e["commence_time"])[0]
    datos, info = P.api(f"/sports/{dep}/events/{ev['id']}/odds", clave, regions=(sys.argv[1] if len(sys.argv) > 1 else P.REGIONES), markets=merc, oddsFormat="decimal")
    por = {}
    for b in datos.get("bookmakers", []):
        for m in b.get("markets", []):
            por.setdefault(m["key"], []).append(b["key"])
    print(f"== {dep}: {ev['home_team']} vs {ev['away_team']} | costo {info.get('x-requests-last')} | quedan {info.get('x-requests-remaining')}")
    for m in merc.split(","):
        print(f"   {m}: {len(por.get(m, []))} casas {sorted(por.get(m, []))[:10]} | pinnacle: {'pinnacle' in por.get(m, [])}")
