import sqlite3

import pytest

from centrobet import simulador as S
from centrobet.config import ValorInvalido, validar


def llenar(mundo, n, **k):
    """n picks NBA distintos, a la misma hora."""
    eq = ["Atlanta Hawks", "Boston Celtics", "Chicago Bulls", "Dallas Mavericks", "Denver Nuggets", "Detroit Pistons", "Houston Rockets", "Miami Heat",
          "Milwaukee Bucks", "Orlando Magic", "Phoenix Suns", "Utah Jazz", "Toronto Raptors", "Washington Wizards", "Sacramento Kings", "Memphis Grizzlies"]
    xs = []
    for i in range(n):
        a, b = eq[2 * i], eq[2 * i + 1]
        xs.append(mundo.pick(local=a, visita=b, ev=i + 1, **k))
        mundo.evento(i=i + 1, local=a, visita=b)
    return xs


def terminar(mundo, xs, ganan):
    mundo.reloj.pasa(hours=6)
    for x in xs:
        mundo.final(x, *((110, 100) if ganan else (100, 110)))
    mundo.picks, mundo.eventos = [], []
    return mundo.ciclo()


def test_limites_del_dia(mundo):
    mundo.db.cambiar_config({"limites.operaciones_dia": 3})
    llenar(mundo, 5)
    assert mundo.ciclo()["simuladas"] == 3 and mundo.sim.saldo() == 970


def test_tope_de_exposicion_y_de_creditos(mundo):
    mundo.db.cambiar_config({"simulador.monto_fijo": 50, "limites.exposicion_pct": 12})
    llenar(mundo, 4)
    assert mundo.ciclo()["simuladas"] == 2
    mundo.db.cambiar_config({"limites.exposicion_pct": 100, "limites.creditos_dia": 150})
    assert mundo.ciclo()["simuladas"] == 1


def test_para_por_perdida_del_dia_y_sigue_manana(mundo):
    mundo.db.cambiar_config({"paradas.perdida_dia": 30})
    xs = llenar(mundo, 3)
    mundo.ciclo()
    terminar(mundo, xs, False)
    assert mundo.sim.estado()["estado"] == S.PAUSA_DIA
    llenar(mundo, 1)
    mundo.reloj.pasa(minutes=5)
    assert mundo.ciclo()["simuladas"] == 0
    mundo.picks, mundo.eventos = [], []
    mundo.reloj.pasa(hours=12)
    llenar(mundo, 1)
    assert mundo.ciclo()["simuladas"] == 1 and mundo.sim.estado()["estado"] == S.ACTIVO


def test_se_detiene_por_caida_y_espera_a_la_persona(mundo):
    mundo.db.cambiar_config({"simulador.monto_fijo": 50, "paradas.caida_maxima_pct": 10, "paradas.perdida_dia": 0, "limites.creditos_dia": 1000})
    xs = llenar(mundo, 2)
    mundo.ciclo()
    terminar(mundo, xs, False)
    assert mundo.sim.estado()["estado"] == S.DETENIDO
    mundo.reloj.pasa(days=2)
    llenar(mundo, 1)
    assert mundo.ciclo()["simuladas"] == 0
    mundo.sim.reanudar()
    assert mundo.ciclo()["simuladas"] == 1


def test_racha_y_saldo_minimo(mundo):
    mundo.db.cambiar_config({"paradas.racha_perdidas": 3, "paradas.perdida_dia": 0})
    xs = llenar(mundo, 3)
    mundo.ciclo()
    terminar(mundo, xs, False)
    assert mundo.sim.estado()["motivo"] == "3 pérdidas seguidas"
    mundo.reloj.pasa(days=1)
    mundo.ciclo()
    assert mundo.sim.estado()["estado"] == S.ACTIVO
    mundo.db.cambiar_config({"paradas.saldo_minimo": 980})
    mundo.ciclo()
    assert mundo.sim.estado()["estado"] == S.DETENIDO


def test_pausa_a_mano(mundo):
    mundo.ciclo()
    mundo.sim.pausar()
    llenar(mundo, 1)
    assert mundo.ciclo()["simuladas"] == 0 and "PAUSADO" in mundo.rec()["motivo"]
    mundo.sim.reanudar()
    assert mundo.ciclo()["simuladas"] == 1


@pytest.mark.parametrize("modo,monto", [("fijo", 10), ("porcentaje", 10), ("kelly", 25)])
def test_montos(mundo, modo, monto):
    mundo.db.cambiar_config({"simulador.modo_monto": modo})
    mundo.ciclo()
    assert mundo.sim.monto(0.55, 2.0) == monto       # Kelly: 10 % del saldo × 0.25
    assert mundo.sim.monto(0.9, 2.0) <= 50


def test_combinada(mundo):
    mundo.db.cambiar_config({"combinadas.activas": "si", "combinadas.patas": 3})
    xs = llenar(mundo, 3)
    mundo.ciclo()
    mundo.ciclo()
    c = [o for o in mundo.db.filas("SELECT * FROM operaciones") if o["tipo"] == "combinada"]
    assert len(c) == 1 and c[0]["cuota"] == 8 and mundo.sim.saldo() == 965
    mundo.reloj.pasa(hours=6)
    mundo.final(xs[0], 110, 100), mundo.final(xs[1], 110, 100)
    mundo.ciclo()
    assert mundo.db.valor("SELECT estado FROM operaciones WHERE tipo = 'combinada'") == "ABIERTA"
    # la tercera se anula: no cuenta para el pago (2 × 2 en vez de 2 × 2 × 2)
    pid = mundo.db.valor("SELECT p.id FROM piernas p JOIN operaciones o ON o.id = p.operacion_id WHERE o.tipo = 'combinada' AND p.estado = 'ABIERTA'")
    assert mundo.sim.calificar_pierna(pid, "ANULADA") == "GANADA"
    assert mundo.db.valor("SELECT pago FROM operaciones WHERE tipo = 'combinada'") == 20


def test_el_libro_cuadra_y_no_se_toca(mundo):
    xs = llenar(mundo, 4)
    mundo.ciclo()
    terminar(mundo, xs[:2], True)
    d = mundo.db
    assert mundo.sim.saldo() == round(d.valor("SELECT SUM(monto) FROM movimientos"), 2)
    assert mundo.sim.total() == 1000 + d.valor("SELECT SUM(neto) FROM operaciones WHERE estado <> 'ABIERTA'")
    for q in ("UPDATE movimientos SET monto = 99999", "DELETE FROM movimientos"):
        with pytest.raises(sqlite3.IntegrityError):
            d.c.execute(q)
    with pytest.raises(sqlite3.IntegrityError):
        d.c.execute("UPDATE operaciones SET modo = 'REAL'")


def test_si_algo_falla_a_mitad_no_queda_nada(mundo, monkeypatch):
    mundo.ciclo()
    llenar(mundo, 1)
    monkeypatch.setattr(S.Simulador, "_mover", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("se fue la luz")))
    with pytest.raises(RuntimeError):
        mundo.ciclo()
    assert mundo.db.valor("SELECT COUNT(*) FROM operaciones") == 0 == mundo.db.valor("SELECT COUNT(*) FROM piernas")


def test_reiniciar(mundo):
    xs = llenar(mundo, 1)
    mundo.ciclo()
    with pytest.raises(S.NoOperar):
        mundo.sim.reiniciar()
    terminar(mundo, xs, True)
    mundo.sim.reiniciar(creditos=500)
    assert mundo.sim.saldo() == 500 and mundo.sim.ronda == 2 and mundo.db.valor("SELECT COUNT(*) FROM operaciones") == 1


@pytest.mark.parametrize("k,v", [("limites.operaciones_dia", 0), ("limites.operaciones_dia", "mil"), ("simulador.modo_monto", "todo"), ("no.existe", 1),
                                 ("origen.categorias", "dale,otra"), ("validacion.parecido_minimo", 0.1), ("simulador.monto_fijo", "nan"), ("combinadas.activas", "quizás")])
def test_configuracion_invalida(mundo, k, v):
    with pytest.raises(ValorInvalido):
        validar(k, v)
    with pytest.raises(ValorInvalido):
        mundo.db.cambiar_config({"bot.reintentos": 5, k: v})
    assert mundo.db.config()["bot.reintentos"] == 3      # o todo o nada
