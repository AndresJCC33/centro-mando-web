import pytest

from centrobet import mercados as M
from centrobet.nombres import parecido, puntaje


@pytest.mark.parametrize("a,b", [
    ("Los Angeles Lakers", "LA Lakers"), ("Brooklyn Nets", "BKN Nets"), ("Paris Saint-Germain", "PSG"), ("Internazionale", "Inter Milan"), ("AC Milan", "Milan"),
    ("1. FC Köln", "Cologne"), ("Atlético Madrid", "Atletico Madrid"), ("Córdoba", "Cordoba"), ("Real Valladolid CF", "Valladolid"),
    ("Gazişehir Gaziantep", "Gaziantep"), ("Saint-Ouen-l'Aumône", "St Ouen Aumone"), ("Les Genêts d'Anglet", "Les Genets d`Anglet"),
    ("Tampa Bay Buccaneers", "TB Buccaneers"), ("Michigan State Spartans", "Michigan St Spartans"), ("Wolverhampton Wanderers", "Wolves")])
def test_mismo_equipo(a, b):
    assert parecido(a, b) >= 0.74, parecido(a, b)


@pytest.mark.parametrize("a,b", [
    ("Manchester United", "Manchester City"), ("Real Madrid", "Real Sociedad"), ("New York Giants", "New York Jets"), ("LA Lakers", "LA Clippers"),
    ("Sheffield United", "Sheffield Wednesday"), ("Inter Milan", "AC Milan"), ("Internazionale", "Milan"), ("Real Sociedad", "Real Sociedad B"), ("Arsenal", "Arsenal Women"), ("Borussia Dortmund", "Dortmund II"), ("North Carolina Tar Heels", "South Carolina Gamecocks"),
    ("Atlético Madrid", "Real Madrid"), ("Leones del Caracas", "Tigres de Aragua"), ("Michigan Wolverines", "Michigan State Spartans")])
def test_equipos_distintos(a, b):
    assert parecido(a, b) < 0.74, parecido(a, b)


def test_manda_el_que_menos_se_parece():
    assert puntaje("Arsenal", "Chelsea", "Arsenal", "Everton")[0] < 0.5
    assert puntaje("Lakers", "Nets", "BKN Nets", "LA Lakers")[2] is True


@pytest.mark.parametrize("texto,esperado", [
    ("Arsenal gana", ("ml", "l", None)), ("Chelsea", ("ml", "v", None)), ("Empate", ("ml", "e", None)), ("Arsenal o empate", ("dc", "le", None)),
    ("Chelsea o empate", ("dc", "ev", None)), ("Arsenal o Chelsea", ("dc", "lv", None)), ("Chelsea (sin empate)", ("dnb", "v", None)),
    ("Más de 2.5 goles", ("tot", "o", 2.5)), ("Menos de 3 goles", ("tot", "u", 3.0)), ("Over 221,5", ("tot", "o", 221.5)), ("Baja 48.5", ("tot", "u", 48.5)),
    ("Ambos marcan: sí", ("ambos", "si", None)), ("Ambos marcan: no", ("ambos", "no", None)), ("Arsenal -1.5", ("hcp", "l", -1.5)),
    ("Chelsea +3.5", ("hcp", "v", -3.5)), ("Chelsea -2", ("hcp", "v", 2.0))])
def test_leer_texto(texto, esperado):
    assert M.leer_texto(texto, "Arsenal", "Chelsea") == esperado


@pytest.mark.parametrize("texto", ["Primer gol: Saka", "Everton gana", "", "Ambos marcan"])
def test_texto_que_no_se_entiende(texto):
    with pytest.raises(M.MercadoDesconocido):
        M.leer_texto(texto, "Arsenal", "Chelsea")


def test_ida_y_vuelta():
    for m, lados in M.LADOS.items():
        for lado in lados:
            for ln in ((-3.5, 0.0, 4.0) if m == "hcp" else (2.5,) if m == "tot" else (None,)):
                assert M.leer_texto(M.escribir(m, lado, ln, "Arsenal", "Chelsea"), "Arsenal", "Chelsea") == (m, lado, ln)


EV = {"ml": [1.5, 4.0, 6.0], "dnb": [1.2, 4.5], "dc": [1.1, 1.25, 2.4], "ambos": [1.8, 1.95], "hcp": [{"linea": -1.5, "l": 2.4, "v": 1.55}],
      "tot": [{"linea": 2.5, "o": 1.9, "u": 1.9}]}


def test_cuotas_directo_e_invertido():
    a, b = M.cuotas(EV), M.cuotas(EV, invertido=True)
    assert a[("ml", "l", None)] == b[("ml", "v", None)] == 1.5
    assert a[("dc", "le", None)] == b[("dc", "ev", None)] == 1.1 and a[("dc", "lv", None)] == b[("dc", "lv", None)] == 1.25
    assert a[("hcp", "l", -1.5)] == b[("hcp", "v", 1.5)] == 2.4      # el mismo equipo con −1.5
    assert a[("tot", "o", 2.5)] == b[("tot", "o", 2.5)]
    assert 0 < M.margen(a, "ml", None) < 0.1 and M.margen(a, "dc", None) is None


@pytest.mark.parametrize("sel,gl,gv,r", [
    (("ml", "l", None), 2, 1, "GANADA"), (("ml", "e", None), 1, 1, "GANADA"), (("ml", "v", None), 1, 1, "PERDIDA"),
    (("dc", "le", None), 1, 1, "GANADA"), (("dc", "lv", None), 1, 1, "PERDIDA"), (("dc", "ev", None), 2, 1, "PERDIDA"),
    (("dnb", "l", None), 0, 0, "DEVUELTA"), (("dnb", "v", None), 0, 1, "GANADA"), (("ambos", "si", None), 2, 1, "GANADA"), (("ambos", "no", None), 2, 0, "GANADA"),
    (("hcp", "l", -4.5), 110, 105, "GANADA"), (("hcp", "v", -4.5), 110, 106, "GANADA"), (("hcp", "l", -4.0), 110, 106, "DEVUELTA"),
    (("tot", "o", 2.5), 2, 1, "GANADA"), (("tot", "u", 3.0), 2, 1, "DEVUELTA"), (("tot", "u", 2.5), 2, 1, "PERDIDA"), (("tot", "o", 2.75), 2, 1, "ANULADA")])
def test_calificar(sel, gl, gv, r):
    assert M.calificar(*sel, gl, gv) == r


def test_futbol_con_prorroga_se_califica_a_los_90():
    assert M.calificar("ml", "e", None, 2, 1, True) == "GANADA" and M.calificar("ml", "l", None, 2, 1, True) == "PERDIDA"
    assert M.calificar("dnb", "l", None, 2, 1, True) == "DEVUELTA" and M.calificar("tot", "o", 2.5, 2, 1, True) == "ANULADA"
