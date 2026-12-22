"""Lectura de la pantalla del Centro de Mando: Playwright abre la página y BeautifulSoup entiende las tarjetas.

Cada tarjeta de pick lleva sus datos en atributos data-* (los pone app.js) y el texto que ve la persona. Se leen los dos y
tienen que coincidir. Solo se abre el Centro de Mando: nunca la página de una casa de apuestas.
"""
from bs4 import BeautifulSoup

from . import origen, tiempo

CAMPOS = ("juego", "deporte", "liga", "inicio", "local", "visita")


def interpretar(html, categorias):
    """HTML de la página → Lectura. Sin navegador, para poder probarla."""
    s = BeautifulSoup(html, "html.parser")
    L = origen.Lectura(fuente="pantalla")
    raiz = s.find(attrs={"data-generado": True})
    L.generado = tiempo.leer(raiz["data-generado"]) if raiz else None
    for c in s.select("article.pk[data-m]"):
        cat = c.get("data-cat")
        if cat not in categorias:
            continue
        visible = c.select_one(".pk-sel")
        texto = visible.get_text(" ", strip=True) if visible else ""
        try:
            if not texto:
                raise ValueError("la tarjeta no muestra la apuesta")
            L.picks.append(origen.crear({k: c.get("data-" + k) for k in CAMPOS} | {"sin_hora": c.get("data-sin-hora") == "1"}, cat, texto,
                                        {"m": c["data-m"], "lado": c.get("data-lado"), "linea": c.get("data-linea") or None},
                                        c.get("data-cuota"), c.get("data-casa"), c.get("data-p"), c.get("data-url-tb"),
                                        ref=c.get("data-ref") or "", fuente="pantalla"))
        except (ValueError, KeyError) as e:
            L.malos.append((texto or "tarjeta sin texto", str(e)))
    L.picks = origen._unicos(L.picks)
    return L


def descargar(base, espera_ms=45_000):
    """HTML ya pintado de la sección Picks."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise RuntimeError("Falta Playwright: pip install playwright && playwright install chromium") from None
    with sync_playwright() as p:
        nav = p.chromium.launch()
        try:
            pag = nav.new_page(viewport={"width": 1280, "height": 900}, locale="es-VE", timezone_id="America/Caracas")
            pag.goto(base.rstrip("/") + "/#picks", wait_until="domcontentloaded", timeout=espera_ms)
            pag.wait_for_selector("[data-generado]", state="attached", timeout=espera_ms)
            todos = pag.locator("#f-dia button", has_text="Todos")   # sin filtro de día: que se vean todas las tarjetas
            if todos.count():
                todos.first.click()
                pag.wait_for_timeout(300)
            return pag.content()
        finally:
            nav.close()


def leer(cfg):
    L = interpretar(descargar(cfg["origen.base"]), cfg["origen.categorias"])
    if L.generado is None:
        from .red import DatosMalos
        raise DatosMalos("La página abrió pero no trae los picks (¿cambió su diseño?)")
    return L
