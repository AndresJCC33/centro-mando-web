import subprocess,sys,base64,io
subprocess.run([sys.executable,"-m","pip","install","-q","playwright","pillow"]); subprocess.run([sys.executable,"-m","playwright","install","--with-deps","webkit"],stdout=subprocess.DEVNULL)
from playwright.sync_api import sync_playwright
from PIL import Image
with sync_playwright() as p:
    b=p.webkit.launch(); c=b.new_context(viewport={"width":440,"height":956},device_scale_factor=2,is_mobile=True,has_touch=True,timezone_id="America/Caracas"); g=c.new_page(); e=[]
    g.on("pageerror",lambda x:e.append(str(x)[:200])); g.goto("https://andresjcc33.github.io/centro-mando-web/#mercado"); g.wait_for_timeout(9000)
    print("SON v",g.url[-10:],g.evaluate("[...document.scripts].map(s=>s.src.split('?')[1]).join()"),g.evaluate("[...document.querySelector('.pestanas').children].map(e=>e.innerText+' '+Math.round(e.getBoundingClientRect().right))"))
    g.locator('#f-dia .f-vivo').tap(); g.wait_for_timeout(1500); print("SON",g.evaluate("document.querySelector('#an-juegos').innerText.replace(/\\n+/g,' | ')")); i=Image.open(io.BytesIO(g.screenshot())).convert("RGB"); o=io.BytesIO(); i.save(o,"JPEG",quality=82); print("IMG ev",base64.b64encode(o.getvalue()).decode())
    g.locator('.pest-enlace').tap(); g.wait_for_timeout(4000); print("SON sim",g.url); print("SON errores",e); b.close()
