"""La alineación dibujada (26-dic): el último once con quien entra por las bajas, los dorsales y los dos lados de cada mercado en el reloj."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "herramientas"))
import alineaciones as A  # noqa: E402
import jugadores_datos as D  # noqa: E402
import jugadores_modelo as M  # noqa: E402
import reloj_juego as J  # noqa: E402

PUESTOS = ["G", "LB", "CD-L", "CD-R", "RB", "CM-L", "CM-R", "LM", "RM", "CF-L", "CF-R"]


class Liga:
    dep = "Fútbol"

    def __init__(self, *onces):
        self.c = {str(i): o for i, o in enumerate(onces)}
        self.jsx = [(f"2026-12-{10 + i}", str(i), "x") for i in range(len(onces))]   # del más viejo al más nuevo

    def caja(self, eid, tid):
        return {"pl": self.c[eid]}


def once(cambios=None, rojas=()):
    r = {p: f"j{i}" for i, p in enumerate(PUESTOS)}
    r.update(cambios or {})
    return [(n, f"Jugador {n}", p, True, {"rojas": 1 if n in rojas else 0}) for p, n in r.items()]


class Puestos(unittest.TestCase):
    """1-ene (Andrés): «revisemos si estas posiciones de los jugadores son las reales»."""
    def test_nba_esperada_en_el_puesto_que_juegan(self):
        C = {f"2026-12-{d}": {"BOS": {A.n_("Derrick White"): "PG", A.n_("Jordan Walsh"): "SG", A.n_("Paul George"): "SF", A.n_("Jayson Tatum"): "PF", A.n_("Neemias Queta"): "C"}} for d in range(20, 30)}
        f = [["PG", "Derrick White", ""], ["SG", "Jordan Walsh", ""], ["SF", "Jayson Tatum", "duda"], ["PF", "Paul George", ""], ["C", "Neemias Queta", ""]]
        self.assertEqual([x[:2] for x in A.repartir(f, C)][2:4], [["SF", "Paul George"], ["PF", "Jayson Tatum"]])
        self.assertEqual(A.repartir(f, C)[3][2], "duda")                 # la marca va con el jugador
        self.assertEqual(A.repartir(f, {}), f)                            # sin historial, lo que dice la fuente
        self.assertEqual(A.repartir(f[:4], C), f[:4])

    def test_beisbol_el_puesto_con_que_empezo(self):
        p = lambda i, *pos: {"person": {"id": i, "fullName": f"J{i}"}, "battingOrder": f"{i}00", "position": {"abbreviation": pos[-1]}, "allPositions": [{"abbreviation": x} for x in pos], "stats": {"batting": {"plateAppearances": 4}}}  # noqa: E731
        b = {"teams": {q: {"team": {"id": k}, "batters": [1, 2], "players": {"ID1": p(1, "3B"), "ID2": p(2, "CF", "3B")}} for q, k in (("home", 1), ("away", 2))}}
        e = D._leer_lvbp(b)
        self.assertEqual([x[2] for x in e["1"]["pl"]], ["3B", "CF"])
        vieja = {"eq": {"1": {"pl": [["1", "J1", "3B", True, {}], ["2", "J2", "3B", True, {}]]}}}
        self.assertEqual((D.repetidos(vieja), D.repetidos({**vieja, "p0": 1}), D.repetidos({"eq": e})), (True, False, False))


class Alineaciones(unittest.TestCase):
    def test_repite_el_ultimo_once(self):
        L = Liga(once({"RB": "viejo"}), once())
        self.assertEqual([x[0] for x in M.ultimo_once(L, "1", L.jsx, set())], [f"j{i}" for i in range(11)])

    def test_la_baja_la_cubre_quien_juega_ahi(self):
        L = Liga(once({"RB": "lateral"}), once({"CF-R": "punta"}), once())
        xs = {p: n for n, _, p in M.ultimo_once(L, "1", L.jsx, {M._ns("Jugador j4")})}
        self.assertEqual((xs["RB"], len(xs)), ("lateral", 11))

    def test_el_expulsado_no_sale(self):
        L = Liga(once({"CM-L": "medio"}), once(rojas=("j5",)))
        xs = [n for n, _, _ in M.ultimo_once(L, "1", L.jsx, set())]
        self.assertNotIn("j5", xs)
        self.assertIn("medio", xs)

    def test_el_portero_solo_lo_cubre_un_portero(self):
        L = Liga(once({"LM": "banda"}), once())
        self.assertEqual(len(M.ultimo_once(L, "1", L.jsx, {M._ns("Jugador j0")})), 10)

    def test_dorsal_y_dato(self):
        dor = A.plantel({"athletes": [{"displayName": "Ollie Watkins", "jersey": "11", "statistics": {"splits": {"categories": [
            {"stats": [{"name": "totalGoals", "value": 8}, {"name": "goalAssists", "value": 2}, {"name": "appearances", "value": 17}]}]}}}]})
        self.assertEqual(A.vestir([["F", "Ollie Watkins", ""]], dor, {}), [["F", "Ollie Watkins", "", "11", "8 G · 2 A"]])
        self.assertEqual(A.vestir([["F", "Otro", "duda"]], dor, {}), [["F", "Otro", "duda"]])


class Reloj(unittest.TestCase):
    def ficha(self, dk, L="Aston Villa", V="Leeds"):
        f = J.Ficha.__new__(J.Ficha)
        f.f, f.L, f.V = {"dk": dk}, L, V
        return f

    def test_varias_lineas_se_suman_por_equipo(self):
        d = {"local": "Aston Villa", "visita": "Leeds", "mercados": {"spread": [["Aston Villa -0.5", 105, 13, 25], ["Aston Villa 0", -190, 28, 25], ["Leeds 0", 135, 9, 10], ["Leeds +0.5", -130, 50, 40]],
                                                                    "total": [["Over 2.5", -125, 60, 70], ["Over 3", 140, 10, 5], ["Under 2.5", 100, 30, 25]]}}
        f = self.ficha(d)
        self.assertEqual(f.pares("spread"), [("Aston Villa", 41, 50), ("Leeds", 59, 50)])
        self.assertEqual(f.pares("total"), [("Más", 70, 75), ("Menos", 30, 25)])

    def test_dos_mercados_de_ganador(self):
        d = {"local": "FLA Panthers", "visita": "TB Lightning", "mercados": {"ml": [["TB Lightning", 105, 17, 37], ["FLA Panthers", -125, 83, 63], ["FLA Panthers -1.5", 200, 99, 47], ["TB Lightning +1.5", -245, 1, 53]]}}
        self.assertEqual([x[1:] for x in self.ficha(d, "Panthers", "Lightning").pares("ml")], [(83, 63), (17, 37)])

    def test_la_cancha_del_reloj(self):
        F = J.filas_ali("Fútbol", {"f": [[p, f"A {i}", ""] for i, p in enumerate(PUESTOS)]})
        self.assertEqual([len(f) for f in F], [1, 4, 4, 2])
        self.assertEqual([j[0] for j in F[1]], ["LB", "CD-L", "CD-R", "RB"])
        self.assertIsNone(J.filas_ali("NFL", {"f": [["QB", "x", ""]]}))


if __name__ == "__main__":
    unittest.main()
