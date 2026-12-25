"""Motor de fuerza: aprende solo de juegos anteriores, mueve la simulación sin deformarla y devuelve los goles del cierre."""
import math
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "herramientas"))
import fuerza as Z  # noqa: E402


def fila(dia, l, v, hcp, tot=220, p=None):
    return [f"{dia}T23:00Z", l, v, 0, 110, 100, hcp, tot, p, None, None]


class Fuerza(unittest.TestCase):
    def test_aprende_el_signo(self):
        """A cierra de favorito por 10 en casa contra B: después A tiene que salir por encima de B en los dos campos."""
        L = {str(i): fila(f"2026-11-{i + 1:02d}", "A", "B", -10.0) for i in range(8)}
        F, G = Z.correr("NBA", L)
        self.assertGreater(F.pron("A", "B"), 7)
        self.assertLess(F.pron("B", "A"), 0)
        self.assertAlmostEqual(G.pron("A", "B"), 220, delta=2)

    def test_no_mira_el_futuro(self):
        L = {"1": fila("2026-11-01", "A", "B", -4.0), "2": fila("2026-11-05", "A", "B", -20.0)}
        a = Z.correr("NBA", L, hasta="2026-11-05")[0].pron("A", "B")
        b = Z.correr("NBA", {"1": L["1"]})[0].pron("A", "B")
        self.assertEqual(a, b)

    def test_temporada_nueva(self):
        """Tras el receso largo la ventaja se encoge y los juegos se cuentan de cero, sin tocar nada a mano."""
        L = {str(i): fila(f"2026-11-{i + 1:02d}", "A", "B", -10.0) for i in range(8)}
        a = Z.correr("NBA", L)[0]
        L["9"] = fila("2027-10-20", "C", "D", -1.0)
        b = Z.correr("NBA", L)[0]
        self.assertLess(b.R["A"] - b.R["B"], 0.6 * (a.R["A"] - a.R["B"]))
        self.assertEqual(b.n.get("A", 0), 0)

    def test_mover_llega_y_conserva_numeros(self):
        rng = np.random.default_rng(1)
        M = np.rint(rng.normal(2, 12, 200_000))
        M = M[M != 0]
        N = Z.mover(M, 6.0)
        self.assertAlmostEqual(N.mean(), 6.0, delta=0.15)
        self.assertEqual(len(N), len(M))
        self.assertFalse((N == 0).any())
        self.assertAlmostEqual(N.std(), M.std(), delta=0.5)

    def test_goles_del_cierre(self):
        """Con 2,7 goles esperados y ventaja de 0,6, la ida y vuelta por la cuota devuelve lo mismo."""
        x, y, k = 1.65, 1.05, range(11)
        P = [math.exp(-x) * x ** i / math.factorial(i) for i in k]
        Q = [math.exp(-y) * y ** i / math.factorial(i) for i in k]
        h = sum(P[i] * Q[j] for i in k for j in k if i > j)
        a = sum(P[i] * Q[j] for i in k for j in k if i < j)
        e = 1.08 * sum(P[i] * Q[i] for i in k)
        o = 1 - math.exp(-2.7) * (1 + 2.7 + 2.7 ** 2 / 2)
        l, v = Z.goles_cierre([h / (h + a + e)], [a / (h + a + e)], [o])
        self.assertAlmostEqual(l[0], x, delta=0.01)
        self.assertAlmostEqual(v[0], y, delta=0.01)

    def test_sin_datos_no_cambia_nada(self):
        M, T = np.array([1.0, -2.0, 3.0]), np.array([200.0, 210.0, 220.0])
        r = Z.aplicar("NBA", {"local": "Equipo Inventado", "visita": "Otro"}, [("Motor NBA", 0.6)], M, T)
        self.assertEqual((r[0], r[3]), ([("Motor NBA", 0.6)], None))
        self.assertIs(r[1], M)

    def test_aplicar_mueve_ganador_y_margen_juntos(self):
        Z._CACHE.clear()
        L = {str(i): fila(f"2026-11-{i + 1:02d}", "1", "2", -10.0) for i in range(8)}
        Z._CACHE.update(F={"NBA": Z.correr("NBA", L)}, N={"NBA": {"alfa": "1", "beta": "2"}})
        try:
            rng = np.random.default_rng(2)
            M, T = np.rint(rng.normal(0.5, 12.7, 100_000)), np.rint(rng.normal(230, 18, 100_000))
            mot, M2, T2, fz = Z.aplicar("NBA", {"local": "Alfa", "visita": "Beta"}, [("Motor NBA", 0.51), ("Elo", 0.5)], M, T)
            self.assertGreater(M2.mean(), 4)
            self.assertGreater(mot[0][1], 0.6)
            self.assertEqual(mot[1], ("Elo", 0.5))   # la segunda opinión no se toca
            self.assertLess(T2.mean(), 223)
            self.assertAlmostEqual(fz["m0"], 0.5, delta=0.1)
        finally:
            Z._CACHE.clear()


if __name__ == "__main__":
    unittest.main()
