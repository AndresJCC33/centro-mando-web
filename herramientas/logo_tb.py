"""Sondeo (solo lee): los iconos que publica la página de TriunfoBet, para ponerlo junto a su nombre en la página."""
import base64
import re
import urllib.request
from urllib.parse import urljoin

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120 Safari/537.36"}
BASE = "https://triunfobet.com/"


def bajar(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25) as r:
        return r.read(600000), r.headers.get("content-type", "")


html = bajar(BASE)[0].decode("utf-8", "ignore")
urls = []
for m in re.finditer(r"<link[^>]+>", html):
    if re.search(r'rel="[^"]*(icon|manifest)', m.group(0)):
        print("LINK", m.group(0)[:300])
        h = re.search(r'href="([^"]+)"', m.group(0))
        if h:
            urls.append(urljoin(BASE, h.group(1)))
for m in re.finditer(r'(?:src|content|href)="([^"]*logo[^"]*\.(?:png|svg|webp|jpg)[^"]*)"', html, re.I):
    urls.append(urljoin(BASE, m.group(1)))
urls += [BASE + "favicon.ico", BASE + "apple-touch-icon.png"]
for u in list(dict.fromkeys(urls))[:14]:
    try:
        b, t = bajar(u)
        print("ICONO", u, t, len(b))
        if len(b) < 45000 and ("image" in t or u.endswith(".svg")):
            print("B64", u, base64.b64encode(b).decode())
        elif "json" in t:
            print("MANIFEST", b.decode("utf-8", "ignore")[:1500].replace("\n", " "))
    except Exception as e:  # noqa: BLE001
        print("NO", u, type(e).__name__, str(e)[:100])
