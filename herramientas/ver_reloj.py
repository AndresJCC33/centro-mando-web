import subprocess,sys,base64,io
subprocess.run([sys.executable,"-m","pip","install","-q","playwright","pillow"]); subprocess.run([sys.executable,"-m","playwright","install","--with-deps","webkit"],stdout=subprocess.DEVNULL)
from playwright.sync_api import sync_playwright
from PIL import Image
U="https://andresjcc33.github.io/centro-mando-web/r/"
def img(n,b):
    i=Image.open(io.BytesIO(b)).convert("RGB"); o=io.BytesIO(); i.save(o,"JPEG",quality=80); print("IMG",n,base64.b64encode(o.getvalue()).decode())
EST="[document.documentElement.scrollWidth,document.querySelector('nav').innerText.replace(/\\n/g,' '),[...document.querySelectorAll('.s4 .lv')].filter(e=>e.offsetParent).map(e=>(e.closest('.vf')?'FIN ':'')+e.innerText.replace(/\\n+/g,' | ')),document.querySelector('.vh').innerText,[...document.querySelectorAll('.s4 img')].filter(e=>e.offsetParent&&!e.naturalWidth).length]"
with sync_playwright() as p:
    b=p.webkit.launch()
    for w,h in ((187,223),(208,248)):
        c=b.new_context(viewport={"width":w,"height":h},device_scale_factor=2,has_touch=True,timezone_id="America/Caracas"); g=c.new_page(); e=[]; g.on("pageerror",lambda x:e.append(str(x)[:200]))
        g.goto(U); g.wait_for_timeout(5000); print("SON picks",g.evaluate("document.querySelector('nav').innerText.replace(/\\n/g,' ')"))
        g.locator("nav label[for=p4]").tap(); g.wait_for_timeout(3000); print("SON",w,g.evaluate(EST)); img(f"w{w}",g.screenshot(full_page=True))
        if w==187:
            g.wait_for_timeout(45000); print("SON +45 s",g.evaluate(EST))
        if g.locator(".s4 .bl .lv:not(.vx)").count():
            g.locator(".s4 .bl .lv:not(.vx)").first.tap(); g.wait_for_timeout(5000); print("SON ficha",g.url,g.evaluate("[document.documentElement.scrollWidth,document.querySelector('.j').innerText.replace(/\\n+/g,' | ')]")); img(f"f{w}",g.screenshot(clip={"x":0,"y":0,"width":w,"height":420},full_page=True))
            g.locator(".vo").first.tap(); g.wait_for_timeout(3000); print("SON volver",g.evaluate("[location.href,[...document.querySelectorAll('.i:checked')].map(e=>e.id)]"))
        print("SON errores",e)
    b.close()
