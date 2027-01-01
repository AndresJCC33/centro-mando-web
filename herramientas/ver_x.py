import subprocess,sys,base64
subprocess.run([sys.executable,'-m','pip','install','-q','playwright','pillow']); r=subprocess.run('timeout 200 playwright install --with-deps --only-shell chromium; timeout 240 playwright install --with-deps webkit',shell=True,capture_output=True,text=True)
from playwright.sync_api import sync_playwright as P
U='https://andresjcc33.github.io/centro-mando-web/'; er=[]
def foto(g,n): print('SONIMG',n,base64.b64encode(g.screenshot(type='jpeg',quality=62)).decode(),flush=True)
with P() as p:
    b=p.webkit.launch(); c=b.new_context(viewport={'width':395,'height':860},device_scale_factor=1.3,timezone_id='America/Caracas')
    g=c.new_page(); g.on('pageerror',lambda e:er.append(str(e)[:200])); g.goto(U,wait_until='domcontentloaded'); g.wait_for_timeout(9000)
    print('SON ver',g.evaluate("()=>[...document.scripts].map(s=>s.src).filter(s=>/app\\.js/.test(s))"))
    g.evaluate("()=>document.querySelector('[role=tab][data-tab=radar]').click()"); g.wait_for_timeout(3000); foto(g,'hoy')
    L="()=>[...document.querySelectorAll('.par-tk')].map(x=>x.innerText.replace(/\\n/g,' ')).join(' || ')"
    print('SON hoy',g.evaluate(L)[:850])
    g.evaluate("()=>[...document.querySelectorAll('.par-ord button')][1].click()"); g.wait_for_timeout(800); print('SON paga',g.evaluate("()=>[...document.querySelectorAll('.par-cab')].map(x=>x.innerText.replace(/\\n/g,' ')).join(' || ')"))
    g.evaluate("()=>[...document.querySelectorAll('#f-dia button')].find(x=>x.textContent.startsWith('Mañana')).click()"); g.wait_for_timeout(2500); foto(g,'man'); print('SON manana',g.evaluate("()=>[...document.querySelectorAll('.par-cab')].map(x=>x.innerText.replace(/\\n/g,' ')).join(' || ')"))
    print('SON fin',er)
