"""Sondeo (solo lee): busca cómo carga TriunfoBet su sportsbook de Altenar y prueba la API pública del widget."""
import json
import re
import sys
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120 Safari/537.36"}


def bajar(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25) as r:
        return r.read(600000).decode("utf-8", "ignore")


html = bajar("https://triunfobet.com/")
for m in re.finditer(r"altenar", html, re.I):
    print("…", html[max(0, m.start() - 160):m.end() + 160].replace("\n", " "), "…\n")
integ = sorted(set(re.findall(r"integration['\"]?\s*[:=]\s*['\"]([\w-]+)", html, re.I)))
print("integration:", integ)
for i in (integ or []) + sys.argv[1:]:
    for base in ("https://sb2frontend-altenar2.biahosted.com", "https://sb2frontend-1-altenar2.biahosted.com"):
        url = f"{base}/api/widget/GetSportMenu?culture=es-ES&timezoneOffset=240&integration={i}&deviceType=1&numFormat=en-GB&countryCode=VE&period=0"
        try:
            t = bajar(url)
            print(i, base, "→", len(t), t[:300])
        except Exception as e:  # noqa: BLE001
            print(i, base, "→", type(e).__name__, str(e)[:120])
