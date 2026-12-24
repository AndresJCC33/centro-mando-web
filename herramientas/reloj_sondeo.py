import urllib.request, json, gzip, base64
B="https://site.api.espn.com/apis/site/v2/sports/"
E=json.load(open("datos/espn_enlaces.json"))
ids={}
for k,v in E.items(): ids[v["ruta"]]=k
for ruta,i in ids.items():
    if ruta.split("/")[0]=="soccer" and "eng.1" not in ruta: continue
    for u in (f"{B}{ruta}/scoreboard/{i}", f"{B}{ruta}/scoreboard?event={i}"):
        try:
            r=urllib.request.urlopen(urllib.request.Request(u,headers={"Origin":"https://andresjcc33.github.io","User-Agent":"Mozilla/5.0","Accept-Encoding":"gzip"}),timeout=20)
            b=r.read(); d=gzip.decompress(b) if b[:2]==b"\x1f\x8b" else b; j=json.loads(d)
            c=(j.get("competitions") or (j.get("events") or [{}])[0].get("competitions") or [{}])[0]
            print("SON",ruta,i,u.split("/scoreboard")[1],len(b),len(d),"CORS",r.headers.get("Access-Control-Allow-Origin"),list(j)[:6],
                  [(t.get("homeAway"),t.get("score"),(t.get("team") or {}).get("displayName")) for t in c.get("competitors",[])],json.dumps((j.get("status") or c.get("status") or {}).get("type",{}))[:230])
        except Exception as e: print("SON",ruta,i,"ERR",repr(e)[:120])
L=json.load(open("datos/logos.json"))
J=json.load(open("datos/juegos_analisis.json"))["juegos"]
import glob
eq={g[k] for g in J if g["inicio"][:10]<="2026-12-28" for k in("local","visita")}|{f["g"][k] for a in ("2026-12-23","2026-12-24") for f in json.load(open(f"datos/dias/{a}.json"))["juegos"].values() for k in("local","visita")}
us={L["equipos"].get(n) for n in eq}|set(L["ligas"][k] for k in ("NBA","NFL","NCAAF","NCAAB","NHL","Champions League","LVBP") if k in L["ligas"])
import sys; print("SON logos",len(us))
for u in filter(None,us):
    q=u.split("espncdn.com",1); c=f"{q[0]}espncdn.com/combiner/i?img={q[1]}&w=112&h=112" if len(q)==2 and q[1].startswith("/i/") else u
    try: print("B64",c.replace("http://","https://"),base64.b64encode(urllib.request.urlopen(urllib.request.Request(c,headers={"User-Agent":"Mozilla/5.0"}),timeout=20).read()).decode())
    except Exception as e: print("SON logo",u,repr(e)[:80])
