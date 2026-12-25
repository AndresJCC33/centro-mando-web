import subprocess,sys,uuid,json
subprocess.run([sys.executable,"-m","pip","install","-q","playwright"]); subprocess.run([sys.executable,"-m","playwright","install","--with-deps","webkit"],stdout=subprocess.DEVNULL)
from playwright.sync_api import sync_playwright
T="cmj"+uuid.uuid4().hex[:24]
with sync_playwright() as p:
    b=p.webkit.launch(); g=b.new_page(); g.on("console",lambda m:print("SON con",m.text[:300])); g.on("requestfailed",lambda r:print("SON fallo",r.failure,r.url[:18]) if "ntfy" in r.url else None)
    g.on("response",lambda r:print("SON resp",r.status,{k:v for k,v in r.headers.items() if "access" in k or "retry" in k},r.text()[:200].replace(T,"T")) if "ntfy" in r.url else None)
    g.goto("https://andresjcc33.github.io/centro-mando-web/"); g.wait_for_timeout(3000)
    for q in ("{method:'POST',body:JSON.stringify({j:'NBA|NYK|SAS|2026-12-25',v:1})}","{method:'POST',body:'hola'}"):
        print("SON",g.evaluate("([t,q])=>fetch('https://ntfy.sh/'+t,eval('('+q+')')).then(r=>r.status).catch(e=>'ERR '+e.message)",[T,q])); g.wait_for_timeout(1500)
    b.close()
