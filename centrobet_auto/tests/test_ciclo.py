"""El recorrido completo y cada freno."""
import pytest

from centrobet import publicar
from centrobet.db import Ocupado


def test_de_punta_a_punta(mundo):
    x = mundo.pick(cuota=2.0, p=0.55)
    mundo.evento()
    R = mundo.ciclo()
    assert (R["ok"], R["nuevas"], R["simuladas"]) == (True, 1, 1)
    assert mundo.sim.saldo() == 990 and mundo.sim.en_juego() == 10 and mundo.op()["modo"] == "SIMULACION"
    mundo.reloj.pasa(hours=6)
    mundo.final(x, 110, 100)
    assert mundo.ciclo()["liquidadas"] == 1
    assert mundo.op()["estado"] == "GANADA" and mundo.sim.saldo() == 1010 == mundo.sim.total()
    assert publicar.resumen(mundo.db)["estadisticas"]["resumen"]["neto"] == 10


def test_nunca_se_repite(mundo):
    mundo.pick()
    mundo.pick(cat="oro")                       # la misma apuesta como dorado
    mundo.evento()
    for _ in range(4):
        mundo.ciclo()
    assert mundo.db.valor("SELECT COUNT(*) FROM operaciones") == 1 and mundo.rec()["cat"] == "oro"
    # si el pick se retira y vuelve, tampoco
    guardado, mundo.picks = mundo.picks, []
    mundo.ciclo()
    mundo.picks = guardado
    mundo.ciclo()
    assert mundo.db.valor("SELECT COUNT(*) FROM operaciones") == 1 and mundo.sim.saldo() == 990


def test_un_partido_una_operacion(mundo):
    mundo.pick()
    mundo.pick(m="tot", lado="o", linea=220.5, texto="Over 220.5")
    mundo.evento(ml=[2.0, None, 1.85], tot=[{"linea": 220.5, "o": 2.0, "u": 1.85}])
    mundo.ciclo()
    assert mundo.db.valor("SELECT COUNT(*) FROM operaciones") == 1 and "ya hay una operación" in mundo.rec(1)["motivo"]


@pytest.mark.parametrize("cambia,frase", [
    (dict(ev_local="GS Warriors"), "Mismo partido"),                      # otro partido
    (dict(horas=6), "Mismo partido"),                                    # mismos equipos a otra hora
    (dict(i=99), "Mismo partido"),                                       # el pick apunta a otro evento
    (dict(ml=[1.86, None, 2.0]), "Valor suficiente"),                    # bajó la cuota
    (dict(ml=[2.9, None, 1.5]), "Cuota parecida"),                       # paga demasiado: sospechoso
    (dict(ml=[2.0, None, 1.05]), "Precio normal"),                       # cuotas sin sentido
    (dict(tot=[{"linea": 220.5, "o": 1.9, "u": 1.9}]), "Mercado y línea"),   # mercado cerrado
])
def test_frenos(mundo, cambia, frase):
    mundo.pick()
    k = dict(cambia)
    if "ev_local" in k:
        k["local"] = k.pop("ev_local")
    mundo.evento(**({"ml": [2.0, None, 1.85]} if "tot" not in k else {}), **{a: b for a, b in k.items() if a != "ml"}) if "ml" not in k else mundo.evento(**k)
    assert mundo.ciclo()["simuladas"] == 0
    r = mundo.rec()
    assert r["estado"] == "EN_ESPERA" and r["motivo"].startswith(frase), r["motivo"]


def test_linea_distinta_no_es_la_misma_apuesta(mundo):
    mundo.pick(m="hcp", lado="v", linea=-4.5, texto="Brooklyn Nets +4.5")
    mundo.evento(hcp=[{"linea": -3.5, "l": 1.9, "v": 2.0}])
    mundo.ciclo()
    assert "ofrece +3.5" in mundo.rec()["motivo"]
    mundo.eventos[0]["hcp"] = [{"linea": -4.5, "l": 1.9, "v": 2.0}]
    assert mundo.ciclo()["simuladas"] == 1 and mundo.op()["cuota"] == 2.0


def test_local_y_visita_al_reves(mundo):
    mundo.pick(m="hcp", lado="v", linea=-4.5, texto="Brooklyn Nets +4.5")
    mundo.evento(local="BKN Nets", visita="LA Lakers", hcp=[{"linea": 4.5, "l": 2.0, "v": 1.85}])
    assert mundo.ciclo()["simuladas"] == 1 and mundo.op()["cuota"] == 2.0


def test_nombre_raro_con_el_enlace_del_pick(mundo):
    """Un equipo coincide del todo, el otro a medias, y el enlace del pick lleva a ese evento."""
    mundo.pick(local="Austin Peay Governors", visita="Bellarmine Knights", dep="NCAAB")
    mundo.evento(local="Austin Peay State", visita="Bellarmine Knights", torneo="NCAAB")
    assert mundo.ciclo()["simuladas"] == 1
    mundo.pick(local="Seattle Redhawks", visita="Washington St Cougars", dep="NCAAB", ev=None)      # sin enlace no alcanza
    mundo.evento(i=2, local="Seattle University", visita="Washington St Cougars", torneo="NCAAB")
    assert mundo.ciclo()["simuladas"] == 0 and mundo.rec(1)["motivo"].startswith("Mismo partido")


def test_dos_partidos_parecidos_es_dudoso(mundo):
    mundo.pick(local="Tigres", visita="Leones", dep="LVBP", ev=None)
    for i in (1, 2):   # doble cartelera
        mundo.evento(i=i, local="Tigres de Aragua", visita="Leones del Caracas", dep="Béisbol", torneo="LVBP", horas=3)
    mundo.ciclo()
    assert "dudoso" in mundo.rec()["motivo"]


def test_empezado_no_se_opera(mundo):
    mundo.pick(horas=-0.1)
    mundo.evento(horas=-0.1)
    mundo.ciclo()
    assert mundo.rec()["estado"] == "DESCARTADA" and mundo.sim.saldo() == 1000


def test_cuotas_viejas_y_picks_viejos(mundo):
    from datetime import timedelta
    mundo.pick()
    mundo.evento()
    mundo.escribir(tb=mundo.reloj.t - timedelta(minutes=45))
    mundo.ciclo(escribir=False)
    assert mundo.rec()["motivo"].startswith("Cuotas frescas")
    mundo.escribir(generado=mundo.reloj.t - timedelta(hours=3))
    R = mundo.ciclo(escribir=False)
    assert not R["ok"] and "hace 180 min" in R["error"]


def test_texto_y_datos_que_no_coinciden(mundo):
    mundo.pick(texto="Brooklyn Nets gana", lado="l")
    mundo.evento()
    mundo.ciclo()
    assert not mundo.db.filas("SELECT 1 FROM recomendaciones") and "no dicen lo mismo" in mundo.db.leer("malos")[0]


def test_pick_retirado_no_se_opera(mundo):
    mundo.pick()
    mundo.ciclo()                                # todavía no está en TriunfoBet
    mundo.picks = []
    mundo.evento()
    mundo.ciclo()
    assert mundo.rec()["estado"] == "RETIRADA" and mundo.sim.saldo() == 1000


def test_resultado_dudoso_queda_abierto(mundo):
    x = mundo.pick()
    mundo.evento()
    mundo.ciclo()
    mundo.reloj.pasa(hours=6)
    mundo.final(x, 110, 100)
    mundo.hist = {x["id"]: {"resultado": "PERDIDO"}}
    mundo.ciclo()
    mundo.ciclo()
    assert mundo.op()["estado"] == "ABIERTA"
    assert mundo.db.valor("SELECT COUNT(*) FROM registro WHERE tipo = 'resultado' AND nivel = 'aviso'") == 1


def test_sin_marcador_se_devuelve(mundo):
    mundo.pick()
    mundo.evento()
    mundo.ciclo()
    mundo.reloj.pasa(hours=80)
    mundo.ciclo()
    assert mundo.op()["estado"] == "ANULADA" and mundo.sim.saldo() == 1000


def test_un_marcador_antes_de_tiempo_no_liquida(mundo):
    x = mundo.pick(horas=1)
    mundo.evento(horas=1)
    mundo.ciclo()
    mundo.final(x, 30, 20)
    mundo.reloj.pasa(hours=2)                    # apenas va una hora de juego
    mundo.ciclo()
    assert mundo.op()["estado"] == "ABIERTA"


def test_se_cae_y_vuelve(mundo):
    import os
    mundo.pick()
    mundo.evento()
    mundo.escribir()
    os.rename(mundo.dir + "/datos", mundo.dir + "/x")
    for _ in range(3):
        assert not mundo.ciclo(escribir=False)["ok"]
    assert mundo.db.leer("fallos") == 3
    os.rename(mundo.dir + "/x", mundo.dir + "/datos")
    assert mundo.ciclo(escribir=False)["simuladas"] == 1 and mundo.db.leer("fallos") == 0
    assert mundo.db.valor("SELECT COUNT(*) FROM registro WHERE texto LIKE 'Volvió la conexión%'") == 1


def test_archivo_danado_no_rompe_nada(mundo):
    mundo.pick()
    mundo.evento()
    mundo.escribir()
    open(mundo.dir + "/datos/triunfobet.json", "w").write('{"eventos": [')
    R = mundo.ciclo(escribir=False)
    assert "TriunfoBet" in R["error"] and mundo.sim.saldo() == 1000


def test_dos_corridas_a_la_vez(mundo):
    mundo.ciclo()
    with mundo.db.turno():
        with pytest.raises(Ocupado):
            mundo.ciclo()
    assert mundo.ciclo()["ok"]
