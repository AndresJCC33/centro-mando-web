"""Sondeo (solo lee): ¿ESPN trae los resultados de la temporada de la liga saudí (ksa.1) y de otras sin football-data?"""
import json
import urllib.request

MESES = [("20260801", "20260831"), ("20260901", "20260930"), ("20261001", "20261031"), ("20261101", "20261130"), ("20261201", "20261218")]
for liga in ("ksa.1", "sui.1", "uefa.champions", "uefa.europa", "uefa.europa.conf"):
    ev = []
    for a, b in MESES:
        u = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{liga}/scoreboard?dates={a}-{b}&limit=300"
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=40))
            ev += d.get("events", [])
        except Exception as e:  # noqa: BLE001
            print(liga, a, "error", e)
    fin = [e for e in ev if (e.get("status", {}).get("type", {}) or {}).get("completed")]
    print(liga, "eventos", len(ev), "terminados", len(fin), "| primero", ev[0]["date"] if ev else None, "| último", ev[-1]["date"] if ev else None)
    if fin:
        c = fin[-1]["competitions"][0]["competitors"]
        print("   ej:", fin[-1]["date"], [(x["homeAway"], x["team"]["displayName"], x.get("score")) for x in c])
