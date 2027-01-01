import os
import sys
import unittest
from datetime import date, datetime
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "herramientas"))
import analisis_juego as A  # noqa: E402

A_MANO = A.LVBP_ANUNCIADOS
T, M = "Tiburones de La Guaira", "Navegantes del Magallanes"


class Calendario(unittest.TestCase):
    """28-dic: el comodín no salía porque la página esperaba a que el motor lo corriera."""

    def setUp(self):
        p = mock.patch.object(A, "LVBP_ANUNCIADOS", [(T, M, "2026-12-29T19:00-04:00")])
        p.start()
        self.addCleanup(p.stop)

    def sale(self, horas, ahora="2026-12-28T09:00-04:00", sal=(), sen=()):
        return A._lvbp_sin_motor(list(sal), horas, {"2026-12-28", "2026-12-29"}, {}, list(sen), 6.0, datetime.fromisoformat(ahora))

    def test_anunciado(self):
        g, = self.sale({})
        self.assertEqual((g["id"], g["inicio"], g.get("mlb"), g["abr"]), ("LVBP|Tiburones|Navegantes|2026-12-29", "2026-12-29T19:00-04:00", None, None))
        self.assertNotIn("Motor LVBP", [f["n"] for f in g["fuentes"]])
        self.assertTrue(0.5 < g["p_fav"] < 0.62)
        self.assertFalse(g["apostar"])

    def test_lista_de_verdad(self):
        """Lo que se escribe a mano: equipos de la liga y fecha con hora."""
        with mock.patch.object(A, "LVBP_ANUNCIADOS", A_MANO):
            for l, v, t in A_MANO:  # noqa: E741
                self.assertEqual((A.beisbol.liga_de(l), A.beisbol.liga_de(v)), ("LVBP", "LVBP"))
                self.assertIsNotNone(datetime.fromisoformat(t).tzinfo)

    def test_manda_el_oficial(self):
        g, = self.sale({(T, M, "2026-12-29"): [("2026-12-29T18:30-04:00", "999")]})
        self.assertEqual((g["inicio"], g["mlb"]), ("2026-12-29T18:30-04:00", "999"))
        self.assertEqual(self.sale({(T, M, "2026-12-29"): [("2026-12-29T18:30-04:00", "999")]}, sal=[g]), [])

    def test_ya_empezo(self):
        self.assertEqual(self.sale({}, "2026-12-29T19:01-04:00"), [])

    def test_con_abridores(self):
        s = {"game_pk": "999", "local": T, "visita": M, "inicio": "2026-12-29T23:00:00Z", "sp_local": "A", "sp_visita": "B", "generado": "x",
             "mercados": [{"mercado": "moneyline", "lado": "local", "p_final": .6, "p_mezcla": .57}, {"mercado": "total", "lado": "over", "linea": 11.5, "p_final": .5, "p_mezcla": .5}]}
        g, = self.sale({(T, M, "2026-12-29"): [("2026-12-29T19:00-04:00", "999")]}, sen=[s])
        self.assertIn("Motor LVBP", [f["n"] for f in g["fuentes"]])
        self.assertEqual(g["abr"]["l"], "A")


if __name__ == "__main__":
    unittest.main()
