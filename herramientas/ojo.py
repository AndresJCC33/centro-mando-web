"""Ojo (27-dic-2026): abre la página publicada y el reloj con un navegador, como los ve Andrés, y mira que lo que sale en pantalla sea verdad.

Varias fallas solo se veían en la pantalla: los datos estaban bien y la página decía «Ya empezó» de un juego terminado, o el reloj cortaba nombres.
  - Análisis «Ayer» y «Hoy»: cada juego terminado (según la liga) dice Final con su marcador; uno en curso tiene marcador; uno por jugar no.
  - Abre juegos de cada liga y recorre sus pestañas: sin errores, sin textos rotos (undefined, NaN) y sin nada que se salga.
  - Toca un jugador de cada deporte: tiene que traer su temporada y sus últimos juegos.
  - Picks, Posiciones e Historial tienen contenido.
  - Reloj (42 mm): portada y una ficha de cada liga, todas las pestañas, sin desborde.
Lo que falla se vuelve a mirar a los 80 segundos (la página pregunta sola cada minuto) y cuenta solo si sigue igual. Deja ojo.json en la rama «ojo».
Marcha atrás: si la página sale rota (da error o sale vacía) y su código cambió desde la última vez que se vio bien, vuelve sola a esa versión y lo
deja anotado para que Claude lo corrija. Así un cambio malo dura minutos, no hasta que alguien lo note.
python herramientas/ojo.py [--seco] [--base http://localhost:8129/]
"""
import json
import os
import re
import subprocess
import sys
import time

import revisor as V

RARO = r"undefined|NaN|\bnull\b|\[object|Infinity|Invalid Date"
LEE = """()=>[...document.querySelectorAll('#an-juegos .an-juego')].map(x=>[x.dataset.id,x.querySelector('summary').innerText.replace(/\\s+/g,' '),
 [...x.querySelectorAll('summary .an-marc')].map(b=>b.textContent.trim())])"""
ABRE = """async()=>{for(let i=0;i<3;i++){for(const d of document.querySelectorAll('#an-juegos .an-liga-g'))if(!d.open)d.querySelector('summary').click();await new Promise(r=>setTimeout(r,250))}}"""
PESTANAS = """async([i,raro,ancho])=>{const w=t=>new Promise(r=>setTimeout(r,t));for(const x of document.querySelectorAll('.an-juego[open]'))x.open=false;
 const d=[...document.querySelectorAll('.an-juego')].find(x=>x.dataset.id===i);if(!d)return[];d.querySelector('summary').click();await w(700);const out=[],re=new RegExp(raro);
 for(const b of d.querySelectorAll('.an-tab')){b.click();await w(120);const t=d.innerText,m=t.match(re);if(m)out.push(b.textContent.trim()+': «'+t.slice(Math.max(0,m.index-25),m.index+20).replace(/\\s+/g,' ')+'»');
 if(document.documentElement.scrollWidth>ancho+1)out.push(b.textContent.trim()+': se sale de la pantalla')}d.open=false;return out}"""
# toca hasta tres jugadores de la alineación: con uno que traiga sus últimos juegos basta
JUGADOR = """async([i,raro])=>{const w=t=>new Promise(r=>setTimeout(r,t)),D=document.querySelector('#ficha-d');for(const x of document.querySelectorAll('.an-juego[open]'))x.open=false;
 const d=[...document.querySelectorAll('.an-juego')].find(x=>x.dataset.id===i);if(!d||!D)return'nada';d.querySelector('summary').click();await w(500);
 const b=[...d.querySelectorAll('.an-tab')].find(x=>x.textContent.trim()==='Jugadores');if(!b)return'nada';b.click();await w(300);const xs=[...d.querySelectorAll('.ali .jf')];if(!xs.length)return'nada';let r='';
 for(const q of[0,3,6]){if(!xs[q])continue;xs[q].click();for(let t=0;t<30&&!D.querySelector('.fj-t,.fj-vacio');t++)await w(500);const T=D.innerText,m=T.match(new RegExp(raro));r=m?'sale con un texto roto: '+m[0]:D.querySelector('.fj-t')?'':'no trae sus números';D.close();if(!r||m)break}
 d.open=false;return r}"""
RELOJ = """async(raro)=>{const w=t=>new Promise(r=>setTimeout(r,t)),out=[],re=new RegExp(raro);await document.fonts.ready;
 for(const t of document.querySelectorAll('input[name=t],input[name=p]')){t.checked=true;t.dispatchEvent(new Event('change',{bubbles:true}));for(const q of['q-l','q-v']){const e=document.getElementById(q);if(e)e.checked=true;await w(60);
 if(document.documentElement.scrollWidth>innerWidth+1)out.push(t.id+': se sale de la pantalla');const m=document.body.innerText.match(re);if(m)out.push(t.id+': '+m[0]);
 for(const x of document.querySelectorAll('.ju span,.tb label,.eqs b'))if(x.offsetParent&&(x.getBoundingClientRect().right>innerWidth+1||x.scrollWidth>x.clientWidth+1&&getComputedStyle(x).display!='inline'))out.push(t.id+': se corta «'+x.textContent.trim().slice(0,25)+'»')}}
 return[...new Set(out)]}"""


def comparar(m, vistos, of):
    """[(clave, texto)] de los juegos cuya fila no dice la verdad. vistos: [(id, texto, [local, visita])]."""
    mal, J = [], m.juegos()
    for i, txt, marc in vistos:
        g, e = J.get(i), m.enlace(i)
        if not g:
            continue
        eq = f"{g['local']} – {g['visita']}"
        if e in of:
            a, b, pro = of[e]
            a, b = (b, a) if m.d("vivo_enlaces")["juegos"][i].startswith("!") else (a, b)
            if "Final" not in txt:
                mal.append((f"final|{i}", f"En pantalla, {eq} no dice Final y terminó {a}-{b}"))
            elif not pro and marc != [str(a), str(b)]:
                mal.append((f"marca|{i}", f"En pantalla, {eq} dice {'-'.join(marc) or 'nada'} y terminó {a}-{b}"))
        elif "Final" in txt and e:
            mal.append((f"antes|{i}", f"En pantalla, {eq} dice Final y la liga no lo da por terminado"))
        elif "Ya empezó" in txt and not marc and e and (m.ahora - V.T(g["inicio"])).total_seconds() > 20 * 60:
            mal.append((f"sin_marca|{i}", f"En pantalla, {eq} ya empezó y no tiene marcador"))
    return mal


def siguen(primera, segunda):
    """Lo que está mal en las dos miradas. 28-dic: Ole Miss terminó entre una y otra, y contaba como falla sin darle su minuto a la página."""
    ya = {k for k, _ in primera}
    return [(k, t) for k, t in segunda if k in ya]


def mirar(base):
    from playwright.sync_api import sync_playwright
    fallas, m, errores = {}, V.Mundo(), []
    pon = lambda k, t: fallas.setdefault(k, t)  # noqa: E731
    with sync_playwright() as p:
        b = p.chromium.launch()
        c = b.new_context(viewport={"width": 393, "height": 852}, device_scale_factor=2, is_mobile=True, has_touch=True, timezone_id="America/Caracas", locale="es-VE", service_workers="block")
        g = c.new_page()
        g.on("pageerror", lambda e: errores.append(str(e)[:120]))
        g.goto(base + "#analisis", wait_until="load", timeout=60000)
        g.wait_for_function("()=>document.querySelectorAll('#an-juegos .an-juego, #an-juegos .an-liga-g').length", timeout=40000)

        def dia(d):
            g.evaluate("(d)=>[...document.querySelectorAll('#f-dia button')].find(x=>x.textContent.trim().startsWith(d)).click()", d)
            g.wait_for_timeout(2500)
            g.evaluate(ABRE)
            g.wait_for_timeout(6000)
            return g.evaluate(LEE)
        n = 0
        for d in ("Ayer", "Hoy"):
            vis = dia(d)
            n += len(vis)
            mal = comparar(m, vis, V._oficiales(m))
            if not vis:
                pon(f"vacio|{d}", f"En pantalla, «{d}» sale sin juegos")
            if mal:   # segunda mirada, con la fuente leída otra vez
                g.wait_for_timeout(80000)
                m = V.Mundo()
                for k, t in siguen(mal, comparar(m, dia(d), V._oficiales(m))):
                    pon(k, t)
        vis, por = dia("Hoy"), {}
        for i, _, _ in vis:
            por.setdefault(m.juegos().get(i, {}).get("liga"), []).append(i)
        abiertos = [i for xs in por.values() for i in xs[:2]][:24]
        for i in abiertos:
            for t in g.evaluate(PESTANAS, [i, RARO, 393]):
                pon(f"ficha|{i}|{t[:12]}", f"En pantalla, {m.juegos()[i]['local']} – {m.juegos()[i]['visita']}, {t}")
        dep = {}
        for i in abiertos:
            dep.setdefault(m.juegos()[i].get("deporte"), []).append(i)
        for x, xs in dep.items():
            r = [q for q in (g.evaluate(JUGADOR, [i, RARO]) for i in xs[:3]) if q != "nada"]
            if r and all(r):
                pon(f"jugador|{x}", f"En pantalla, la ficha de los jugadores de {x} {r[0]}")
        for h, nom in (("picks", "Picks"), ("posiciones", "Posiciones"), ("historial", "Historial")):
            q = c.new_page()
            q.on("pageerror", lambda e: errores.append(str(e)[:120]))
            q.goto(base + "#" + h, wait_until="load", timeout=60000)
            q.wait_for_timeout(5000)
            t = q.evaluate("()=>document.body.innerText")
            r = re.search(RARO, t)
            if len(t) < 500 or r:
                pon(f"tab|{h}", f"En pantalla, «{nom}» sale {'vacía' if len(t) < 500 else 'con un texto roto: ' + r[0]}")
            q.close()
        w = b.new_context(viewport={"width": 187, "height": 223}, device_scale_factor=2, timezone_id="America/Caracas", service_workers="block").new_page()
        w.on("pageerror", lambda e: errores.append("reloj: " + str(e)[:110]))
        w.goto(base + "r/", wait_until="load", timeout=60000)
        w.wait_for_timeout(2500)
        for t in w.evaluate(RELOJ, RARO):
            pon("reloj|" + t[:20], "En el reloj, la portada: " + t)
        fichas = [f for f in sorted(os.listdir(os.path.join(V.AQUI, "..", "reloj", "j"))) if m.dia() in f]
        porl = {}
        for f in fichas:
            porl.setdefault(f.split("-")[0], []).append(f)
        nf = 0
        for f in [f for xs in porl.values() for f in xs[:3]]:
            if w.goto(base + "reloj/j/" + f, wait_until="load", timeout=60000).status != 200:
                pon("ficha_reloj|" + f, f"En el reloj no abre la ficha {f}")
                continue
            nf += 1
            for t in w.evaluate(RELOJ, RARO):
                pon(f"ficha_reloj|{f}|{t[:14]}", f"En el reloj, {f.rsplit('-2', 1)[0]}: {t}")
        b.close()
    for e in dict.fromkeys(errores):
        pon("error|" + e[:40], "La página dio un error: " + e)
    if not fichas:
        pon("reloj_vacio", "El reloj no tiene fichas de hoy")
    return {"generado": m.local().isoformat(timespec="minutes"), "mirado": f"{n} juegos, {len(abiertos)} abiertos por dentro y {nf} en el reloj", "fallas": [{"id": k, "txt": t} for k, t in fallas.items()]}


CODIGO = ("app.js", "estilos.css", "index.html")


def grave(doc):
    return [f for f in doc["fallas"] if f["id"].split("|")[0] in ("error", "vacio", "tab") and "reloj" not in f["txt"]]


def version(gh):
    """El último cambio del código de la página."""
    return max((gh(f"commits?path={a}&per_page=1")[0] for a in CODIGO), key=lambda x: x["commit"]["committer"]["date"])["sha"]


def volver(sha, raiz=os.path.join(V.AQUI, "..")):
    """Publica otra vez app.js, estilos.css e index.html como estaban en ese cambio. Devuelve el cambio nuevo."""
    g = lambda *a: subprocess.run(["git", *a], cwd=raiz, check=True, capture_output=True, text=True).stdout.strip()  # noqa: E731
    g("config", "user.name", "centro-mando-bot")
    g("config", "user.email", "actions@users.noreply.github.com")
    for i in range(4):
        g("fetch", "-q", "--depth", "1", "origin", "main")
        g("reset", "-q", "--hard", "FETCH_HEAD")
        g("fetch", "-q", "--depth", "1", "origin", sha)
        g("checkout", "FETCH_HEAD", "--", *CODIGO)
        g("commit", "-qm", f"Marcha atrás: la página salía rota; vuelve a {sha[:8]}")
        try:
            g("push", "-q", "origin", "HEAD:main")
            return g("rev-parse", "HEAD")
        except subprocess.CalledProcessError:
            time.sleep(4 * (i + 1))
    raise RuntimeError("no pude publicar la marcha atrás")


def decidir(doc, antes, ahora_, mirar_otra, volver_):
    """Qué hacer con lo visto: anota la versión buena, o vuelve a ella si la de ahora sale rota dos veces seguidas."""
    bueno, m = antes.get("bueno"), antes.get("marcha")
    if not grave(doc):
        doc["bueno"] = ahora_
        if m and m["en"] == ahora_:       # se volvió atrás y nadie ha corregido todavía el cambio malo
            doc["marcha"] = m
    else:
        doc["bueno"] = bueno
        if bueno and bueno != ahora_:
            otra = mirar_otra()
            if grave(otra):
                txt = grave(otra)[0]["txt"]
                doc["marcha"] = {"de": ahora_, "a": bueno, "en": volver_(bueno), "txt": txt}
                doc["bueno"] = doc["marcha"]["en"]
            else:
                doc.update(otra, bueno=ahora_)
    if doc.get("marcha"):
        x = doc["marcha"]
        doc["fallas"].append({"id": "marcha|" + x["de"][:8], "txt": f"La página volvió sola a la versión anterior porque el cambio {x['de'][:8]} la rompía ({x['txt'][:90]})"})
    return doc


def main():
    base = sys.argv[sys.argv.index("--base") + 1] if "--base" in sys.argv else V.SITIO
    doc = mirar(base)
    if "--seco" not in sys.argv:
        gh = V.Mundo().gh
        try:
            antes = V.bajar(f"https://raw.githubusercontent.com/{V.REPO}/ojo/ojo.json?{int(time.time())}")
        except Exception as e:  # noqa: BLE001
            print("sin vista anterior:", type(e).__name__)
            antes = {}

        def otra():
            time.sleep(90)
            return mirar(base)
        doc = decidir(doc, antes, version(gh), otra, volver)
    print(doc["mirado"])
    for f in doc["fallas"]:
        print("  -", f["txt"])
    if "--seco" not in sys.argv:
        V.guardar(doc, "ojo", "ojo.json")
    print(json.dumps(doc, ensure_ascii=False)[:300])


if __name__ == "__main__":
    main()
