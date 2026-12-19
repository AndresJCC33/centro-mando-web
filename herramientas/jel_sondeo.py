"""Sondeo (solo lectura): ¿responden los servidores de Juega en Línea (.net) desde GitHub?"""
import urllib.request
for u in ["https://www.juegaenlinea.net/", "https://api.juegaenlinea.net/", "https://www.juegaenlinea.net/api/", "https://api.juegaenlinea.net/api/"]:
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json,text/html"}), timeout=20)
        b = r.read(400).decode("utf-8", "replace")
        print(u, r.status, r.headers.get("server"), r.headers.get("content-type"), "|", " ".join(b.split())[:200])
    except Exception as e:  # noqa: BLE001
        h = getattr(e, "headers", None)
        print(u, type(e).__name__, getattr(e, "code", ""), h.get("server") if h else "", h.get("cf-mitigated") if h else "")
