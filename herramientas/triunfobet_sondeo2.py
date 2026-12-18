"""Sondeo (solo lee): ¿qué trae el detalle de un evento de TriunfoBet (props, líneas alternas)?"""
import collections, json, sys
sys.path.insert(0, "herramientas")
from triunfobet import _j, API, Q
for sid, champ in ((67, "NBA"), (76, "LVBP"), (75, "NFL")):
    d = _j(f"{API}/GetEvents?{Q}&eventCount=0&sportId={sid}&period=0")
    ch = {c["id"]: c["name"] for c in d.get("availableChamps") or []}
    ev = next((e for e in d["events"] if ch.get(e.get("champId")) == champ), None)
    if not ev:
        print(champ, "sin eventos"); continue
    print("===", champ, ev["name"], ev["id"], "mc", ev.get("mc"))
    for path in ("GetEventDetails", "GetEvent"):
        try:
            x = _j(f"{API}/{path}?{Q}&eventId={ev['id']}")
            print(path, "claves", list(x.keys())[:20])
            mk = x.get("markets") or []
            c = collections.Counter(m.get("name") for m in mk)
            print("  mercados", len(mk), c.most_common(60))
            grupos = x.get("marketGroups") or x.get("childMarketGroups")
            if grupos: print("  grupos", [g.get("name") for g in grupos][:40])
            od = {o["id"]: o for o in x.get("odds") or []}
            for m in mk:
                if any(k in (m.get("name") or "").lower() for k in ("jugador", "player", "puntos de", "anotador", "lanzador", "ponches")):
                    print("   EJ", m.get("name"), m.get("sv"), [(od[i]["name"], od[i]["price"]) for i in m.get("oddIds", []) if i in od][:6])
                    break
            break
        except Exception as e:  # noqa: BLE001
            print(path, "→", type(e).__name__, str(e)[:120])
