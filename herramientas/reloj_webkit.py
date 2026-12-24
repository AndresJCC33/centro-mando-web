import subprocess,sys,base64,json
subprocess.run([sys.executable,"-m","pip","install","-q","playwright","pillow"],check=True)
subprocess.run([sys.executable,"-m","playwright","install","--with-deps","webkit"],check=True,stdout=subprocess.DEVNULL)
from playwright.sync_api import sync_playwright
from PIL import Image
U="https://andresjcc33.github.io/centro-mando-web/r/"
with sync_playwright() as p:
    b=p.webkit.launch()
    for w,h in((187,190),(208,215)):
        c=b.new_context(viewport={"width":w,"height":h},device_scale_factor=2,has_touch=True); g=c.new_page(); er=[]; ped=[]
        g.on("pageerror",lambda e:er.append(str(e))); g.on("console",lambda m:er.append(m.text) if m.type=="error" else None)
        g.on("response",lambda r:ped.append((r.status,r.url[-60:])) if r.status>=400 or "site.api" in r.url else None)
        g.goto(U,wait_until="networkidle"); g.wait_for_timeout(2500)
        for n in ("1","2","3","f"):
            if n=="f":
                g.locator("nav label[for=p2]").tap(); g.locator(".s2 .fi label[for=f-ncaaf]").tap()
            else: g.locator(f"nav label[for=p{n}]").tap()
            g.wait_for_timeout(1500)
            y=0
            for _ in range(12): g.evaluate("scrollBy(0,400)"); g.wait_for_timeout(120)
            g.evaluate("scrollTo(0,0)"); g.wait_for_timeout(300)
            r=g.evaluate("[document.documentElement.scrollWidth,document.images.length,[...document.images].filter(i=>i.offsetParent&&i.complete&&!i.naturalWidth).length,[...document.querySelectorAll('.vv')].map(e=>e.innerText.slice(0,80)),[...document.querySelectorAll('main *')].filter(e=>e.offsetParent&&e.clientWidth&&e.scrollWidth>e.clientWidth+1).map(e=>e.className+e.textContent.slice(0,20)).slice(0,4)]")
            print("SON",w,n,json.dumps(r,ensure_ascii=False))
            g.screenshot(path="s.png",full_page=True); i=Image.open("s.png").convert("RGB"); i=i.crop((0,0,i.width,min(i.height,1500))); i.save("s.jpg",quality=72)
            print(f"IMG {w}_{n}",base64.b64encode(open("s.jpg","rb").read()).decode())
        print("SON",w,"errores",er[:5],"pedidos",ped[:12])
