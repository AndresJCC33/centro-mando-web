"""Sondeo (solo lectura): ¿se puede leer la página de «betting splits» de DraftKings Network desde GitHub?"""
import re, urllib.request
for url in ["https://dknetwork.draftkings.com/draftkings-sportsbook-betting-splits/",
            "https://dknetwork.draftkings.com/draftkings-sportsbook-betting-splits/?tb_eg=42648&tb_edate=n7days&tb_emt=0"]:
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36", "Accept": "text/html"}), timeout=30)
        h = r.read().decode("utf-8", "ignore")
        print(url, r.status, len(h))
        print(" tb_eg opciones:", re.findall(r'tb_eg=(\d+)[^>]*>([^<]{2,40})<', h)[:30])
        i = h.find("tb-se-title")
        print(" trozo:", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " | ", h[i:i + 4000]))[:2500])
    except Exception as e:
        print(url, "ERROR", type(e).__name__, e)
