import subprocess,sys
subprocess.run([sys.executable,"-m","pip","install","-q","playwright"],check=True); subprocess.run([sys.executable,"-m","playwright","install","--with-deps","webkit"],check=True,capture_output=True)
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b=p.webkit.launch(); c=b.new_context(viewport={'width':440,'height':1000},service_workers='block'); g=c.new_page(); e=[]; g.on('pageerror',lambda x:e.append(str(x)))
    g.goto('https://andresjcc33.github.io/centro-mando-web/?t=9'); g.wait_for_timeout(5000)
    print('SON',g.evaluate("[...document.scripts].map(s=>s.src).filter(s=>/app/.test(s)).join()"))
    for n in ('Picks','Análisis','Posiciones','Historial'):
        g.locator('.pestanas button',has_text=n).first.click(force=True); g.wait_for_timeout(1500)
        if n=='Picks': print('SON',g.inner_text('#pk-dale')[:300].replace('\n',' | ')); print('SON',g.inner_text('#pk-kpis').replace('\n',' '),g.inner_text('#pk-record'))
        if n=='Historial':
            t=g.inner_text('#motor-hist'); i=t.find('Cartera de prueba'); print('SON',t[i:i+1500].replace('\n',' | '))
    print('SON errores',e,g.evaluate('document.documentElement.scrollWidth'))
