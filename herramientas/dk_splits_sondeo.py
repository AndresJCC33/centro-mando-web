"""Sondeo (solo lectura): estructura de la página de splits de DraftKings Network."""
import re, urllib.request, html as H
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30).read().decode("utf-8", "ignore")
h = get("https://dknetwork.draftkings.com/draftkings-sportsbook-betting-splits/")
# opciones de liga y de fecha
for m in re.finditer(r'<(?:a|option)[^>]*(?:href|value)="([^"]*tb_eg=\d+[^"]*)"[^>]*>(.*?)</(?:a|option)>', h, re.S):
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", m.group(2))).strip()
    if t: print("OPC", H.unescape(m.group(1))[:120], "|", t)
txt = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " | ", h)))
i = txt.find("NE Patriots")
print(txt[i - 200:i + 2500])
print("PAGINAS:", re.findall(r'tb_page=(\d+)', h)[:20])
