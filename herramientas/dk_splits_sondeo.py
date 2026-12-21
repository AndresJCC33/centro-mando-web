import re, urllib.request, html as H
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30).read().decode("utf-8", "ignore")
h = get("https://dknetwork.draftkings.com/draftkings-sportsbook-betting-splits/")
print(sorted(set(re.findall(r'tb_eg=(\d+)&(?:amp;)?itm_content=([A-Za-z0-9%+ ._-]+)', h))))
print(sorted(set(re.findall(r'data-value="(\d+)"[^>]*>\s*([^<]{2,40})<', h)))[:60])
for m in re.finditer(r'<option[^>]*value="([^"]*)"[^>]*>([^<]*)</option>', h): print("OPTION", m.group(1)[:80], "|", m.group(2).strip())
for eg in ("42648", "92483", "84240", "4", "40253", "88670561"):
    try:
        x = get(f"https://dknetwork.draftkings.com/draftkings-sportsbook-betting-splits/?tb_eg={eg}&tb_edate=n7days&tb_emt=0")
        t = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " | ", x)))
        i = t.find("% Bets"); print("EG", eg, t[i:i+300])
    except Exception as e: print("EG", eg, e)
