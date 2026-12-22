import io
import urllib.error

import pytest

from centrobet import origen_web
from centrobet.red import DatosMalos, Lector, SinConexion

TARJETA = ('<main data-generado="2026-12-20T12:00-04:00"><article class="pk pk-dale" data-ref="r1" data-juego="NBA|A|B|2026-12-20" data-cat="dale" data-deporte="NBA" '
           'data-liga="NBA" data-inicio="2026-12-20T15:00-04:00" data-local="Los Angeles Lakers" data-visita="Brooklyn Nets" data-m="hcp" data-lado="v" '
           'data-linea="{ln}" data-cuota="1.95" data-casa="TriunfoBet" data-p="0.55" data-url-tb=""><div class="pk-sel">{t}</div></article></main>')


def test_leer_la_pantalla():
    L = origen_web.interpretar(TARJETA.format(ln="-4.5", t="Brooklyn Nets +4.5"), ["dale"])
    assert [(r.mercado, r.lado, r.linea, r.cuota) for r in L.picks] == [("hcp", "v", -4.5, 1.95)] and L.generado
    L = origen_web.interpretar(TARJETA.format(ln="-4.5", t="Brooklyn Nets +5.5"), ["dale"])
    assert not L.picks and "no dicen lo mismo" in L.malos[0][1]
    assert not origen_web.interpretar(TARJETA.format(ln="-4.5", t="Brooklyn Nets +4.5"), ["oro"]).picks


def lector(respuestas, **k):
    pausas = []

    def abrir(url):
        r = respuestas.pop(0)
        if isinstance(r, Exception):
            raise r
        return r
    return Lector("https://ejemplo.test/", abrir=abrir, dormir=pausas.append, **k), pausas


def test_reintenta_y_espera_cada_vez_mas():
    L, pausas = lector([TimeoutError(), b'{"a": ', b'{"a": 1}'])
    assert L.json("x.json") == {"a": 1} and len(pausas) == 2 and pausas[1] > pausas[0]


def test_no_insiste_si_lo_niegan():
    L, pausas = lector([urllib.error.HTTPError("u", 403, "", {}, io.BytesIO())])
    with pytest.raises(SinConexion):
        L.json("x.json")
    assert not pausas


def test_solo_https_o_carpeta(tmp_path):
    with pytest.raises(ValueError):
        Lector("http://ejemplo.test")
    (tmp_path / "x.json").write_text("{")
    with pytest.raises(DatosMalos):
        Lector(str(tmp_path)).json("x.json")


@pytest.fixture
def api(tmp_path, monkeypatch, mundo):
    fastapi = pytest.importorskip("fastapi.testclient")
    from centrobet import api as A
    mundo.pick(), mundo.evento(), mundo.escribir()
    monkeypatch.setenv("CENTROBET_DB", str(tmp_path / "api.db"))
    monkeypatch.setenv("CENTROBET_ORIGEN", mundo.dir)
    monkeypatch.delenv("CENTROBET_TOKEN", raising=False)
    monkeypatch.setattr("centrobet.tiempo.ahora", mundo.reloj)
    return fastapi.TestClient(A.app), monkeypatch


def test_api(api):
    c, _ = api
    assert c.post("/bot/ciclo").json()["simuladas"] == 1
    r = c.get("/resumen").json()
    assert r["modo"] == "SIMULACION" and r["saldo"] == 990 and r["operaciones"][0]["piernas"]
    assert c.put("/config", json={"cambios": {"limites.operaciones_dia": 5}}).status_code == 200
    assert c.put("/config", json={"cambios": {"limites.operaciones_dia": 0}}).status_code == 422
    assert c.post("/bot/pausar").json()["estado"] == "PAUSADO" and c.post("/bot/reanudar").json()["estado"] == "ACTIVO"
    assert c.post("/simulador/reiniciar", json={}).status_code == 409      # hay una abierta
    pid = r and c.get("/operaciones").json()[0]["piernas"][0]["id"]
    assert c.post(f"/piernas/{pid}/resolver", json={"resultado": "ganada"}).json()["saldo"] == 1010
    for u in ("/salud", "/recomendaciones", "/movimientos", "/estadisticas", "/registro", "/config"):
        assert c.get(u).status_code == 200


def test_api_pide_token(api):
    c, mp = api
    mp.setenv("CENTROBET_TOKEN", "secreto")
    assert c.get("/resumen").status_code == 401 and c.get("/resumen", headers={"X-Token": "secreto"}).status_code == 200
    assert c.get("/resumen", headers={"X-Token": "secreto", "Host": "otro.com"}).status_code == 400


def test_config_yaml_igual_a_fabrica(monkeypatch):
    """El archivo que se entrega trae todas las opciones con su valor de fábrica."""
    from centrobet import config
    monkeypatch.delenv("CENTROBET_ORIGEN", raising=False)
    import yaml
    assert dict(config._aplanar(yaml.safe_load(open(config.RAIZ + "/config.yaml", encoding="utf-8")))) == config.FABRICA
