"""Sondeo (solo lee e imprime): ¿las casas venezolanas responden desde GitHub y sobre qué plataforma corren?
python herramientas/casas_ve_sondeo.py juegaenlinea.com triunfobet.com apuestasroyal.com"""
import re
import sys
import urllib.request

PLATAFORMAS = ["altenar", "betconstruct", "sportsbook.betconstruct", "digitain", "kambi", "sbtech", "sportradar", "betradar",
               "biahosted", "sb2", "playtech", "gamingtec", "isoftbet", "pragmatic", "evolution", "vsports", "orbit", "goldenrace",
               "bettech", "sportsbet.io", "spinsports", "bc.game", "frontend.sportsbook", "widget", "iframe"]
for dom in sys.argv[1:]:
    for url in (f"https://{dom}/", f"https://www.{dom}/"):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120 Safari/537.36"})
            with urllib.request.urlopen(req, timeout=25) as r:
                html = r.read(400000).decode("utf-8", "ignore")
                print(f"{url} → {r.status} {r.geturl()} ({len(html)} car.)")
            vistos = sorted({p for p in PLATAFORMAS if p in html.lower()})
            print("   plataforma (pistas):", vistos)
            srcs = sorted(set(re.findall(r'(?:src|href)=["\'](https?://[^"\']+)', html)))
            hosts = sorted({re.sub(r"^https?://([^/]+).*", r"\1", s) for s in srcs})
            print("   hosts que carga:", hosts[:25])
            print("   título:", (re.search(r"<title>(.*?)</title>", html, re.S | re.I) or [None, ""])[1].strip()[:100])
            break
        except Exception as e:  # noqa: BLE001
            print(f"{url} → {type(e).__name__}: {str(e)[:120]}")
