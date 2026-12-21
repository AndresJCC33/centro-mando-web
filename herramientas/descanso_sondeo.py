import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import descanso as D
D.main()
d = json.load(open(D.SALIDA))
for k in ("NBA|Brooklyn Nets", "NBA|Portland Trail Blazers", "NHL|Vegas Golden Knights", "NFL|Kansas City Chiefs", "NFL|New England Patriots"):
    print(k, d["equipos"].get(k))
print("seguidos:", [k for k, v in d["equipos"].items() if v["seguidos"]][:12])
