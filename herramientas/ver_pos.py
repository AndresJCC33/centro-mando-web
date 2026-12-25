import subprocess,sys,base64,io
subprocess.run([sys.executable,"-m","pip","install","-q","playwright","pillow"]); subprocess.run([sys.executable,"-m","playwright","install","--with-deps","webkit"],stdout=subprocess.DEVNULL)
from playwright.sync_api import sync_playwright
from PIL import Image
with sync_playwright() as p:
    b=p.webkit.launch(); c=b.new_context(viewport={"width":390,"height":844},device_scale_factor=2,is_mobile=True,has_touch=True,timezone_id="America/Caracas"); g=c.new_page(); e=[]
    g.on("pageerror",lambda x:e.append(str(x)[:200])); g.goto("https://andresjcc33.github.io/centro-mando-web/#analisis"); g.wait_for_timeout(9000)
    print("SON v",g.evaluate("[...document.scripts].map(s=>s.src.split('?')[1]).join()"))
    for d in ("Todos","NBA","NFL","LVBP"):
        g.locator(f'.deportes button[data-dep="{d}"]').tap(); g.wait_for_timeout(600); print("SON franja",d,g.evaluate("[...document.querySelectorAll('#vivo .viv-j')].map(e=>e.innerText.replace(/\\n/g,' '))"))
    g.locator('.f-btn:visible',has_text='Ver posiciones').tap(); g.wait_for_timeout(4000); i=Image.open(io.BytesIO(g.screenshot())).convert("RGB"); o=io.BytesIO(); i.save(o,"JPEG",quality=80); print("IMG pos",base64.b64encode(o.getvalue()).decode())
    print("SON logos",g.evaluate("[...document.querySelectorAll('#tablas img')].map(i=>i.naturalWidth>0)"),g.evaluate("document.documentElement.scrollWidth"))
    g.locator('.pestanas button[data-tab=analisis]').tap(); g.evaluate("[...document.querySelectorAll('.deportes button')].find(b=>b.dataset.dep=='NBA').click()"); g.evaluate("[...document.querySelectorAll('button')].find(b=>b.offsetParent&&/^ma.ana/i.test(b.textContent.trim())).click()"); g.wait_for_timeout(700)
    g.evaluate("[...document.querySelectorAll('.an-juego')].find(e=>e.offsetParent).open=true"); g.wait_for_timeout(800); print("SON campana",g.evaluate("(()=>{const a=[...document.querySelectorAll('.an-camp')].find(e=>e.offsetParent);return [a.innerText,a.href]})()")); print("SON errores",e); b.close()
