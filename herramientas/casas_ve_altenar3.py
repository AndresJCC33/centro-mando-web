"""Sondeo (solo lee): estructura de GetEvents de Altenar (TriunfoBet) para armar el lector."""
import collections
import json
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120 Safari/537.36"}
B = "https://sb2frontend-altenar2.biahosted.com/api/widget"
q = "culture=es-ES&timezoneOffset=240&deviceType=1&numFormat=en-GB&countryCode=VE&integration=triunfobet"


def j(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return json.loads(r.read().decode("utf-8", "ignore"))


for sid in (67, 66, 75, 70):
    d = j(f"{B}/GetEvents?{q}&eventCount=0&sportId={sid}&period=0")
    print("=== deporte", sid, "pageCount", d.get("pageCount"), "eventos", len(d["events"]), "mercados", len(d["markets"]), "cuotas", len(d["odds"]))
    print(" evento:", json.dumps(d["events"][0], ensure_ascii=False)[:700])
    print(" mercado:", json.dumps(d["markets"][0], ensure_ascii=False)[:400])
    print(" cuota:", json.dumps(d["odds"][0], ensure_ascii=False)[:300])
    print(" champs:", json.dumps((d.get("availableChamps") or [])[:3], ensure_ascii=False)[:500])
    c = collections.Counter((m.get("typeId"), m.get("name")) for m in d["markets"])
    print(" tipos de mercado:", c.most_common(12))
    for e in d["events"]:
        if any(k in e.get("name", "") for k in ("Loyola", "Lakers", "Real Madrid", "Chiefs", "Rangers")):
            print(" EJEMPLO:", e.get("name"), e.get("startDate"), e.get("champId"))
            ids = set(e.get("marketIds") or [])
            om = {o["id"]: o for o in d["odds"]}
            for m in d["markets"]:
                if m["id"] in ids:
                    print("   ", m.get("typeId"), m.get("name"), m.get("sv"), [(om[i].get("name"), om[i].get("price"), om[i].get("typeId")) for i in m.get("oddIds", []) if i in om])
            break
