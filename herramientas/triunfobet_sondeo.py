"""Sondeo (solo lee): nombres de TriunfoBet que no se unieron y el béisbol crudo."""
import json, sys, collections
sys.path.insert(0, "herramientas")
from triunfobet import _j, API, Q
for sid, pal in ((67, ("loyola", "dickinson", "charleston", "colorado")), (66, ("norwich", "wolver", "wrexham", "queens"))):
    d = _j(f"{API}/GetEvents?{Q}&eventCount=0&sportId={sid}&period=0")
    for e in d["events"]:
        if any(p in e["name"].lower() for p in pal):
            print(sid, e["name"], e["startDate"], e.get("status"), e.get("champId"))
d = _j(f"{API}/GetEvents?{Q}&eventCount=0&sportId=76&period=0")
print("béisbol eventos", len(d["events"]), "champs", d.get("availableChamps"))
mk = {m["id"]: m for m in d["markets"]}; od = {o["id"]: o for o in d["odds"]}
print(collections.Counter((m["typeId"], m["name"]) for m in d["markets"]).most_common(15))
for e in d["events"][:6]:
    print(" ", e["name"], e["startDate"], e.get("status"), e.get("champId"))
    for mid in e["marketIds"]:
        m = mk.get(mid)
        if m: print("    ", m["typeId"], m["name"], m.get("sv"), [(od[i]["name"], od[i]["price"], od[i]["typeId"]) for i in m["oddIds"] if i in od])
