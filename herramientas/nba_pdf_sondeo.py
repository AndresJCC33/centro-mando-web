import base64, urllib.request
for f in ("2026-12-23_05_30PM", "2026-12-23_05_45PM", "2026-12-23_06_30PM", "2026-12-22_05_30PM"):
    try:
        b = urllib.request.urlopen(urllib.request.Request(f"https://ak-static.cms.nba.com/referee/injury/Injury-Report_{f}.pdf", headers={"User-Agent": "Mozilla/5.0"}), timeout=25).read()
        print("PDF", f, base64.b64encode(b).decode())
    except Exception as e: print("ERR", f, e)
