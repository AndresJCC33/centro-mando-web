import subprocess, sys, urllib.request, io, re
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pypdf", "pdfplumber"], check=False)
import pdfplumber
from datetime import datetime, timedelta, timezone
def g(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=25); return r.status, r.read()
    except Exception as e:
        return getattr(e, "code", type(e).__name__), b""
et = datetime.now(timezone.utc) - timedelta(hours=5)
print("ET", et)
t = datetime(2026, 12, 23, 16, 45); ult = None; prev = None
while t <= et.replace(tzinfo=None) + timedelta(minutes=15):
    u = f"https://ak-static.cms.nba.com/referee/injury/Injury-Report_{t:%Y-%m-%d_%I_%M%p}.pdf"
    s, b = g(u)
    if b:
        with pdfplumber.open(io.BytesIO(b)) as p: txt = "\n".join(x.extract_text() or "" for x in p.pages)
        ln = [x for x in txt.split("\n") if "Brunson" in x or "Lillard" in x or "Sabonis" in x or "Curry, S" in x]
        print(t.strftime("%H:%M"), s, len(b), ln if ln != prev else "igual"); prev = ln; ult = (t, b, txt)
    else: print(t.strftime("%H:%M"), s)
    t += timedelta(minutes=15)
print(ult[2][:6000])
with pdfplumber.open(io.BytesIO(ult[1])) as p:
    pg = p.pages[0]; print(pg.width, pg.height); print([(w["text"], round(w["x0"]), round(w["top"])) for w in pg.extract_words()[:150]])
