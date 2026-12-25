import subprocess,sys,json,base64,io,urllib.request
r=json.load(urllib.request.urlopen('https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard'))
for e in r['events']:
    if 'PHI' in e['shortName']: print('SON',e['shortName'],e['status']['type']['shortDetail'],[(c['team']['abbreviation'],c['score']) for c in e['competitions'][0]['competitors']])
subprocess.run([sys.executable,'-m','pip','install','-q','playwright','pillow'],check=True); subprocess.run([sys.executable,'-m','playwright','install','--with-deps','webkit'],check=True,stdout=subprocess.DEVNULL)
from playwright.sync_api import sync_playwright
from PIL import Image
with sync_playwright() as p:
    b=p.webkit.launch(); c=b.new_context(viewport={'width':440,'height':956},device_scale_factor=1,has_touch=True,is_mobile=True,timezone_id='America/Caracas'); g=c.new_page(); er=[]; g.on('pageerror',lambda e:er.append(str(e)[:150]))
    g.goto('https://andresjcc33.github.io/centro-mando-web/#analisis'); g.wait_for_timeout(9000)
    Q="[...document.querySelectorAll('#an-juegos .an-juego')].filter(e=>e.offsetParent).slice(0,12).map(e=>{const c=e.querySelector('.an-camp');return e.dataset.id.slice(0,12)+' '+(c?c.getAttribute('aria-label')+(c.href?' >':'')+' '+Math.round(c.getBoundingClientRect().width)+'x'+Math.round(c.getBoundingClientRect().height):'-')})"
    print('SON',g.evaluate("[...document.scripts].map(s=>s.src.split('/').pop()).join()"),g.evaluate(Q))
    def f(n):
        i=Image.open(io.BytesIO(g.screenshot())).convert('RGB'); o=io.BytesIO(); i.save(o,'JPEG',quality=60); print('IMG',n,base64.b64encode(o.getvalue()).decode())
    f('wk_hoy'); g.locator('#f-dia .f-vivo').tap(); g.wait_for_timeout(1500); print('SON vivo',g.evaluate(Q)); f('wk_vivo'); print('SON errores',er)
