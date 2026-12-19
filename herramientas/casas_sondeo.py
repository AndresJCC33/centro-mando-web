"""Sondeo (solo lectura): qué proveedor de cuotas usan otras casas venezolanas. Abre cada página con un navegador sin
cabeza y anota a qué servidores pide datos (sin iniciar sesión ni tocar nada)."""
import asyncio, collections, sys
from playwright.async_api import async_playwright

SITIOS = {
    "Apuestas Royal": ["https://app.apuestasroyal.com/", "https://app.apuestasroyal.com/sports", "https://app.apuestasroyal.com/deportes"],
    "Juega en Línea": ["https://www.juegaenlinea.com/", "https://www.juegaenlinea.com/apuestas-deportivas", "https://juegaenlinea.com/deportes"],
}


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for casa, urls in SITIOS.items():
            for u in urls:
                pg = await b.new_page(viewport={"width": 400, "height": 900},
                                      user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
                hosts = collections.Counter(); json_urls = []
                def req(r):
                    h = r.url.split("/")[2] if "://" in r.url else r.url
                    hosts[h] += 1
                    if r.resource_type in ("xhr", "fetch", "websocket") and len(json_urls) < 40:
                        json_urls.append(r.url[:180])
                pg.on("request", req)
                pg.on("websocket", lambda ws: json_urls.append("WS " + ws.url[:180]))
                try:
                    resp = await pg.goto(u, wait_until="domcontentloaded", timeout=45000)
                    await pg.wait_for_timeout(15000)
                    print(f"\n=== {casa} · {u} → estado {resp.status if resp else '?'} · final {pg.url}")
                    print("  título:", await pg.title())
                    print("  servidores:", hosts.most_common(25))
                    for x in json_urls: print("   ", x)
                    fr = [f.url[:150] for f in pg.frames if f.url and f.url != pg.url]
                    print("  marcos:", fr[:10])
                except Exception as e:  # noqa: BLE001
                    print(f"\n=== {casa} · {u}: {type(e).__name__} {str(e)[:200]}")
                await pg.close()
        await b.close()

asyncio.run(main())
