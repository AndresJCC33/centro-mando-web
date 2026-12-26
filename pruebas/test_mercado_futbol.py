import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "herramientas"))
import reloj_juego as J  # noqa: E402
from mercado import _parecido  # noqa: E402


class Mercado(unittest.TestCase):
    def test_nombres_de_draftkings_y_espn(self):
        for a, b in (("Man City", "Manchester City"), ("Hearts", "Heart of Midlothian"), ("SK Beveren", "Waasland-Beveren")):
            self.assertEqual(_parecido(a, b), 1.0)
        self.assertLess(_parecido("Man City", "Manchester United"), 1.0)

    def ficha(self, **f):
        x = J.Ficha.__new__(J.Ficha)
        x.g, x.f, x.L, x.V = {"tres": True, "local": "A", "visita": "B", "liga": "Escocia · Premiership"}, f, "A", "B"
        return x

    def test_sin_draftkings_sale_de_pinnacle(self):
        pr = {"lados": [{"clave": "A", "p": .5, "p_apertura": .45}, {"clave": "Draw", "p": .25, "p_apertura": .27}, {"clave": "B", "p": .25, "p_apertura": .28}]}
        m = self.ficha(pr=pr).mk()
        self.assertEqual((m["hacia"], round(m["dp"], 2), m["casa"]), ("l", .05, "Pinnacle"))
        self.assertIsNone(self.ficha(pr={"lados": pr["lados"][:2]}).mk())
        self.assertIn("Pinnacle abrió", self.ficha(pr=pr).fuentes())
        self.assertEqual(self.ficha().fuentes(), "")


if __name__ == "__main__":
    unittest.main()
