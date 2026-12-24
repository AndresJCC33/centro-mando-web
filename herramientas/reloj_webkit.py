import subprocess,sys,base64,json
subprocess.run([sys.executable,"-m","pip","install","-q","playwright","pillow"],check=True)
subprocess.run([sys.executable,"-m","playwright","install","--with-deps","webkit"],check=True,stdout=subprocess.DEVNULL)
from playwright.sync_api import sync_playwright
from PIL import Image
U="https://andresjcc33.github.io/centro-mando-web/r/"
R="[document.documentElement.scrollWidth,location.pathname,[...document.images].filter(i=>i.offsetParent&&i.complete&&!i.naturalWidth).length,[...document.querySelectorAll('main *')].filter(e=>e.offsetParent&&e.clientWidth&&e.scrollWidth>e.clientWidth+2).map(e=>e.className+e.textContent.slice(0,20)).slice(0,4),[...document.querySelectorAll('.i:checked')].map(e=>e.id)]"
with sync_playwright() as p:
    b=p.webkit.launch()
    for w,h in((208,215),(187,190)):
        c=b.new_context(viewport={"width":w,"height":h},device_scale_factor=2,has_touch=True); g=c.new_page(); er=[]; ped=[]
        g.on("pageerror",lambda e:er.append(str(e))); g.on("console",lambda m:er.append(m.text) if m.type=="error" else None)
        g.on("response",lambda r:ped.append((r.status,r.url[-60:])) if r.status>=400 or "site.api" in r.url else None)
        def foto(n):
            for _ in range(9): g.evaluate("scrollBy(0,500)"); g.wait_for_timeout(100)
            g.evaluate("scrollTo(0,0)"); g.wait_for_timeout(300); print("SON",w,n,json.dumps(g.evaluate(R),ensure_ascii=False))
            g.screenshot(path="s.png",full_page=True); i=Image.open("s.png").convert("RGB"); i=i.crop((0,0,i.width,min(i.height,1700))); i.save("s.jpg",quality=70)
            print(f"IMG {w}_{n}",base64.b64encode(open("s.jpg","rb").read()).decode())
        g.goto(U,wait_until="networkidle"); g.locator("nav label[for=p2]").tap(); g.locator(".s2 .fi label[for=f-nfl]").tap(); g.wait_for_timeout(500)
        k=g.locator(".s2 a.j:visible").first; print("SON enlace",k.get_attribute("href")); k.tap(); g.wait_for_load_state("networkidle"); foto("res")
        for t in ("mer","for","jug"): g.locator(f".tb label[for=t-{t}]").first.tap(); g.wait_for_timeout(300); foto(t)
        g.locator(".vo").first.tap(); g.wait_for_timeout(1500); print("SON volver",json.dumps(g.evaluate(R),ensure_ascii=False))
        g.locator(".s2 a.j:visible").nth(1).tap(); g.wait_for_load_state("networkidle"); g.wait_for_timeout(500); print("SON otro juego",json.dumps(g.evaluate(R),ensure_ascii=False))
        g.go_back(); g.wait_for_timeout(1000); g.locator("nav label[for=p1]").tap(); g.locator(".fi:visible label[for=f-todas]").tap(); d=g.locator(".s1 a.dn").first
        if d.count(): d.tap(); g.wait_for_load_state("networkidle"); g.wait_for_timeout(500); print("SON por el dinero",json.dumps(g.evaluate(R),ensure_ascii=False))
        print("SON",w,"errores",er[:5],"pedidos",ped[:12])
