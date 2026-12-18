"""Sondeo (solo lee): ¿la integración «triunfobet» es real? Busca un partido y muestra sus cuotas en Altenar."""
import json
import sys
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120 Safari/537.36"}
B = "https://sb2frontend-altenar2.biahosted.com/api/widget"


def j(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25) as r:
        return json.loads(r.read().decode("utf-8", "ignore"))


q = "culture=es-ES&timezoneOffset=240&deviceType=1&numFormat=en-GB&countryCode=VE"
for integ in ("triunfobet", "zzz_no_existe_123"):
    try:
        d = j(f"{B}/GetSportMenu?{q}&integration={integ}&period=0")
        print(integ, "→ deportes", [(s.get("name"), s.get("id")) for s in d.get("sports", [])][:8])
    except Exception as e:  # noqa: BLE001
        print(integ, "→", type(e).__name__, str(e)[:120])
texto = " ".join(sys.argv[1:]) or "Loyola"
for path in (f"GetEvents?{q}&integration=triunfobet&eventCount=0&sportId=67&period=0", f"GetLiveEvents?{q}&integration=triunfobet&sportId=67"):
    try:
        d = j(f"{B}/{path}")
        evs = d.get("events", [])
        print(path.split("?")[0], "eventos", len(evs), "| claves", list(d.keys())[:12])
        for e in evs:
            if texto.lower() in json.dumps(e, ensure_ascii=False).lower():
                print("  EVENTO", json.dumps(e, ensure_ascii=False)[:600])
                ids = set(e.get("marketIds") or [])
                mk = [m for m in d.get("markets", []) if m.get("id") in ids]
                oddmap = {o["id"]: o for o in d.get("odds", [])}
                for m in mk:
                    print("   MERCADO", m.get("name"), m.get("sv") or m.get("specialValue"), [(oddmap[i].get("name"), oddmap[i].get("price")) for i in (m.get("oddIds") or []) if i in oddmap])
    except Exception as e:  # noqa: BLE001
        print(path.split("?")[0], "→", type(e).__name__, str(e)[:150])
