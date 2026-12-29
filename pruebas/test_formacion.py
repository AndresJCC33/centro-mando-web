"""29-dic (Andrés: «salieron 4-2-3-1 pero esa formación no es la que muestra la página»)."""
import json
import os
import re
import sys
import unittest

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "herramientas"))
import alineaciones as A  # noqa: E402
import reloj_juego as J  # noqa: E402

# Tottenham, 29-dic, como lo manda ESPN: (lugar, puesto exacto, puesto antes del juego, nombre)
TOT = [(1, "G", "G", "Kinsky"), (6, "CD-L", "D", "van de Ven"), (5, "CD-R", "D", "van Hecke"), (3, "LB", "D", "Robertson"), (2, "RB", "D", "Gray"), (10, "AM", "M", "Bergvall"),
       (4, "LM", "M", "Fernandes"), (8, "RM", "M", "Gallagher"), (9, "F", "F", "Marmoush"), (11, "AM-L", "M", "Tel"), (7, "AM-R", "M", "Porro")]
BIEN = [["Kinsky"], ["Robertson", "van de Ven", "van Hecke", "Gray"], ["Fernandes", "Gallagher"], ["Tel", "Bergvall", "Porro"], ["Marmoush"]]


def espn(q, form="4-2-3-1", lugar=True):
    return {"rosters": [{"team": {"id": "367"}, "formation": form, "roster": [
        {"starter": True, "jersey": "1", "athlete": {"displayName": x[3]}, "position": {"abbreviation": x[q]}, **({"formationPlace": str(x[0])} if lugar else {})} for x in TOT]}]}


class Formacion(unittest.TestCase):
    def filas(self, j):
        return [[p[1] for p in f] for f in J.filas_ali("Fútbol", A.futbol_once(j)["367"])]

    def test_antes_y_durante_el_juego(self):
        self.assertEqual(self.filas(espn(2)), BIEN)   # solo defensa, medio y delantero
        self.assertEqual(self.filas(espn(1)), BIEN)

    def test_sin_lugar_igual_respeta_la_formacion(self):
        self.assertEqual([len(f) for f in self.filas(espn(2, lugar=False))], [1, 4, 2, 3, 1])

    def test_formacion_que_no_conocemos(self):
        self.assertEqual([len(f) for f in self.filas(espn(1, "4-2-1-3"))], [1, 4, 2, 1, 3])
        self.assertEqual(sum(map(len, self.filas(espn(1, "")))), 11)

    def test_tabla(self):
        js = dict(re.findall(r"^    '([\d-]+)': '([\d ]+)',$", open(os.path.join(R, "app.js"), encoding="utf-8").read(), re.M))
        self.assertEqual(js, A.ORDEN_FUT)   # la página y el reloj dibujan lo mismo
        for f, o in A.ORDEN_FUT.items():
            self.assertEqual((sum(map(int, f.split("-"))), sorted(map(int, o.split()))), (10, list(range(1, 12))), f)


if __name__ == "__main__":
    unittest.main()
