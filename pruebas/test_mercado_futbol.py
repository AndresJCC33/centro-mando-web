import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "herramientas"))
import reloj_juego as J  # noqa: E402
from mercado import _parecido, unir  # noqa: E402


class Mercado(unittest.TestCase):
    def test_nombres_de_draftkings_y_espn(self):
        for a, b in (("Man City", "Manchester City"), ("Hearts", "Heart of Midlothian"), ("SK Beveren", "Waasland-Beveren")):
            self.assertEqual(_parecido(a, b), 1.0)
        self.assertLess(_parecido("Man City", "Manchester United"), 1.0)

    def test_equipo_que_espn_llama_de_otra_forma(self):      # 2-ene: Troyes–Rennes («Stade Rennais» en ESPN) no tenía enlace con la liga
        nuestros = [("Fútbol", "2027-01-02T14:00-04:00", "Rodez AF", "Red Star"), ("Fútbol", "2027-01-02T16:00-04:00", "AS Monaco", "Nice"),
                    ("Fútbol", "2027-01-02T16:00-04:00", "Troyes", "Rennes"), ("Fútbol", "2027-01-02T16:30-04:00", "Sporting Lisbon", "Santa Clara"),
                    ("NCAAB", "2027-01-02T14:00-04:00", "LIU Sharks", "Le Moyne Dolphins")]
        u = lambda l, v, h="2027-01-02T20:00Z", d="Fútbol": unir({"deporte": d, "inicio": h, "local": l, "visita": v}, nuestros)  # noqa: E731
        self.assertEqual(u("Troyes", "Stade Rennais"), ("Troyes", "Rennes", False))
        self.assertEqual(u("Stade Rennais", "Troyes"), ("Troyes", "Rennes", True))      # cancha neutral: ESPN los tiene al revés
        self.assertEqual(u("Rodez Aveyron", "Red Star FC 93"), ("Rodez AF", "Red Star", False))
        self.assertEqual(u("Sporting CP", "Santa Clara"), ("Sporting Lisbon", "Santa Clara", False))
        self.assertEqual(u("Long Island University Sharks", "Le Moyne Dolphins", d="NCAAB"), ("LIU Sharks", "Le Moyne Dolphins", False))
        self.assertIsNone(u("Troyes", "Lyon"))                                          # un equipo igual no basta si el otro no se parece
        self.assertIsNone(u("Troyes", "Stade Rennais", "2027-01-04T20:00Z"))            # ni otro día
        self.assertIsNone(u("Troyes", "Stade Rennais", d="NCAAB"))                      # ni otro deporte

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
