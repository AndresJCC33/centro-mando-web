"""Garantía: no hay forma de que este proyecto apueste dinero ni de que entre a una cuenta."""
import ast
import glob
import os
import re

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODIGO = [f for f in glob.glob(os.path.join(RAIZ, "**", "*.py"), recursive=True) if os.sep + "tests" + os.sep not in f]


def leer(f):
    return open(f, encoding="utf-8").read()


def test_hay_codigo():
    assert len(CODIGO) >= 15


def test_ninguna_peticion_que_envie():
    """Solo se lee: ni POST ni formularios hacia afuera (las rutas @app.post son de la API propia, que recibe)."""
    for f in CODIGO:
        for n in ast.walk(ast.parse(leer(f))):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
                quien = ast.unparse(n.func.value)
                if n.func.attr in ("post", "put", "patch", "delete", "request"):
                    assert quien == "app", f"{f}:{n.lineno} {quien}.{n.func.attr}"
                assert n.func.attr not in ("fill", "type", "press", "set_input_files", "storage_state", "add_cookies"), f"{f}:{n.lineno}"
            if isinstance(n, ast.keyword) and n.arg == "data" and isinstance(getattr(n, "value", None), ast.AST):
                assert "urlopen" not in ast.unparse(n.value)


def test_no_se_abre_ninguna_casa_ni_se_piden_claves():
    for f in CODIGO:
        t = leer(f)
        assert not re.search(r"(password|contraseña|clave_tb|usuario_tb|TRIUNFOBET_(USER|PASS))\s*=", t, re.I), f
        for u in re.findall(r"https?://[^\s\"'`)]+", t):
            assert re.match(r"https://(andresjcc33\.github\.io|triunfobet\.com/altenar|ejemplo)|http://(127\.0\.0\.1|localhost)", u), (f, u)
    # la dirección de TriunfoBet solo se escribe como enlace: nunca se descarga ni se abre
    assert "triunfobet.com" not in leer(os.path.join(RAIZ, "centrobet", "red.py")) + leer(os.path.join(RAIZ, "centrobet", "origen_web.py"))


def test_playwright_solo_abre_el_centro_de_mando():
    for f in CODIGO:
        t = leer(f)
        if "playwright" in t:
            assert t.count(".goto(") == 1 and 'pag.goto(base.rstrip("/") + "/#picks"' in t, f
