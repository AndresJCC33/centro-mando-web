import subprocess,sys,base64,io
subprocess.run([sys.executable,"-m","pip","install","-q","playwright","pillow"]); subprocess.run([sys.executable,"-m","playwright","install","--with-deps","webkit"],stdout=subprocess.DEVNULL)
from playwright.sync_api import sync_playwright
from PIL import Image
U="https://andresjcc33.github.io/centro-mando-web/"
def img(n,b):
    i=Image.open(io.BytesIO(b)).convert("RGB"); i.thumbnail((800,3600)); o=io.BytesIO(); i.save(o,"JPEG",quality=70); print("IMG",n,base64.b64encode(o.getvalue()).decode())
with sync_playwright() as p:
    b=p.webkit.launch(); c=b.new_context(viewport={"width":390,"height":844},device_scale_factor=2,is_mobile=True,has_touch=True); g=c.new_page(); e=[]
    g.on("pageerror",lambda x:e.append(str(x)[:200])); g.goto(U+"#analisis"); g.wait_for_timeout(9000)
    print("SON v",g.evaluate("[...document.scripts].map(s=>s.src).filter(s=>s.includes('app.js'))"),"vivos",g.evaluate("[...document.querySelectorAll('.viv-j')].map(e=>e.innerText.replace(/\\n/g,' | '))"))
    for i,k in enumerate(a.replace("_","|") for a in sys.argv[1:]):
        ok=g.evaluate("""async k=>{const f=()=>[...document.querySelectorAll('.an-juego')].find(e=>e.dataset.id&&e.dataset.id.startsWith(k)); let e=f(); for(const t of ['Hoy','Mañana','Todos']){ if(e)break; for(const b of [...document.querySelectorAll('button')].filter(b=>b.offsetParent&&b.textContent.trim().startsWith(t)).slice(0,3)){b.click(); await new Promise(r=>setTimeout(r,300)); e=f(); if(e)break;}} if(!e)return ''; e.open=true; e.scrollIntoView(); return e.dataset.id}""",k)
        print("SON",k,ok)
        if not ok: continue
        q=g.locator(f'.an-juego[data-id="{ok}"]').first; g.wait_for_timeout(5000)
        if q.locator(".viv-panel").count(): img(f"viv{i}",q.screenshot())
        q.locator(".an-tab",has_text="Jugadores").click(); g.wait_for_timeout(1500); img(f"jug{i}",q.screenshot()); print("SON ancho",g.evaluate("document.documentElement.scrollWidth"))
    print("SON errores",e); b.close()
