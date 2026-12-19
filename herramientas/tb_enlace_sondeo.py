"""Sondeo (solo lectura): ¿qué enlace de TriunfoBet abre un partido directo? Abre la página con un navegador sin cabeza."""
import json, sys, urllib.request, asyncio
sys.path.insert(0, "herramientas")
import triunfobet as TB

d = TB._j(f"{TB.API}/GetEvents?{TB.Q}&eventCount=0&sportId=66&period=0")
comp = {c["id"]: c.get("name", "") for c in d.get("competitors") or []}
evs = [e for e in d.get("events") or [] if e.get("status", 0) == 0]
ev = evs[min(5, len(evs) - 1)]
print("evento:", ev["id"], ev.get("name"), "cat", ev.get("catId"), "champ", ev.get("champId"), "sport", ev.get("sportId"))
base = "https://triunfobet.com/altenar"
urls = {
    "A_ruta_completa": f"{base}#/sport/66/category/{ev['catId']}/championship/{ev['champId']}/event/{ev['id']}",
    "B_event": f"{base}#/event/{ev['id']}",
    "C_liga": f"{base}#/sport/66/category/{ev['catId']}/championship/{ev['champId']}",
}
from playwright.async_api import async_playwright


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for k, u in urls.items():
            pg = await b.new_page(viewport={"width": 400, "height": 900}, user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1")
            try:
                await pg.goto(u, wait_until="domcontentloaded", timeout=60000)
                await pg.wait_for_timeout(15000)
                txt = ""
                for fr in pg.frames:
                    try:
                        txt += " " + (await fr.inner_text("body"))[:20000]
                    except Exception:  # noqa: BLE001
                        pass
                nombre = (ev.get("name") or "")
                partes = [x.strip() for x in nombre.replace(" vs. ", " vs ").split(" vs ")]
                print(f"\n{k}: {u}\n  url final: {pg.url}\n  contiene equipos: {[x for x in partes if x and x.lower() in txt.lower()]}\n  largo texto: {len(txt)}\n  extracto: {' '.join(txt.split())[:700]}")
            except Exception as e:  # noqa: BLE001
                print(k, "error", type(e).__name__, e)
            await pg.close()
        await b.close()

asyncio.run(main())
