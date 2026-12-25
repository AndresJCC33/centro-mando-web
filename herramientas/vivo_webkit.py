import subprocess,sys,base64,json
subprocess.run([sys.executable,"-m","pip","install","-q","playwright","pillow"],check=True)
subprocess.run([sys.executable,"-m","playwright","install","--with-deps","webkit"],check=True,stdout=subprocess.DEVNULL)
from playwright.sync_api import sync_playwright
from PIL import Image
with sync_playwright() as p:
    b=p.webkit.launch(); c=b.new_context(viewport={"width":390,"height":844},device_scale_factor=2,has_touch=True,is_mobile=True); g=c.new_page(); er=[]; ped=[]
    g.on("pageerror",lambda e:er.append(str(e))); g.on("console",lambda m:er.append(m.text) if m.type=="error" else None)
    g.on("response",lambda r:ped.append((r.status,r.url[-50:])) if "site.api" in r.url else None)
    def foto(n,h=2600):
        g.screenshot(path="s.png",full_page=n!="1"); i=Image.open("s.png").convert("RGB"); i=i.crop((0,0,i.width,min(i.height,h))); i.save("s.jpg",quality=68); print("IMG",n,base64.b64encode(open("s.jpg","rb").read()).decode())
    F="[...document.querySelectorAll('.viv-j')].map(e=>e.innerText.replace(/\\n+/g,' | '))"
    g.goto("https://andresjcc33.github.io/centro-mando-web/",wait_until="networkidle"); g.wait_for_timeout(4000)
    print("SON franja",json.dumps(g.evaluate(F),ensure_ascii=False)); foto("1")
    [(g.wait_for_timeout(45000),print("SON +45 s sin tocar",json.dumps(g.evaluate(F),ensure_ascii=False),len(ped),"pedidos")) for _ in range(5)]
    if g.locator(".viv-j").count():
        g.locator(".viv-j").first.tap(); g.wait_for_timeout(4000); e=g.locator(".an-juego[open]").first; print("SON panel",json.dumps(e.locator(".viv-panel").inner_text()[:1500],ensure_ascii=False))
        e.screenshot(path="s.png"); i=Image.open("s.png").convert("RGB"); i=i.crop((0,0,i.width,min(i.height,3400))); i.save("s.jpg",quality=68); print("IMG 2",base64.b64encode(open("s.jpg","rb").read()).decode())
    print("SON errores",er[:6],"ancho",g.evaluate("document.documentElement.scrollWidth"))
