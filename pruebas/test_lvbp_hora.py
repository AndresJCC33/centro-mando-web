import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "herramientas"))
import analisis_juego as A  # noqa: E402


class HoraLvbp(unittest.TestCase):
    def test_doble_juego(self):
        hr = [("2026-12-27T16:00-04:00", "1"), ("2026-12-27T16:05-04:00", "2")]
        self.assertEqual(A._hora_lvbp(hr, 0), {"inicio": "2026-12-27T16:00-04:00", "sin_hora": False, "mlb": "1"})
        self.assertEqual(A._hora_lvbp(hr, 1), {"inicio": "2026-12-27T18:30-04:00", "sin_hora": False, "mlb": "2", "doble": 2})
        self.assertEqual(A._hora_lvbp([hr[0], ("2026-12-27T20:15-04:00", "2")], 1)["inicio"], "2026-12-27T20:15-04:00")
        self.assertIsNone(A._hora_lvbp([], 0))
        self.assertTrue(A._es_segundo("LVBP|A|B|2026-12-27|2"))
        self.assertFalse(A._es_segundo("LVBP|A|B|2026-12-27"))

    def test_marcador_de_cada_uno(self):
        A._LV.clear()
        A._LV.update({"": [], ("Caribes", "Bravos", "2026-12-27"): [("2026-12-27T20:05:00Z", None), ("2026-12-27T20:00:00Z", (3, 2))]})
        try:
            self.assertEqual(A._lvbp_final("Caribes de Anzoategui", "Bravos de Margarita", "2026-12-27"), (3, 2))
            self.assertIsNone(A._lvbp_final("Caribes de Anzoategui", "Bravos de Margarita", "2026-12-27", n=1))
        finally:
            A._LV.clear()


if __name__ == "__main__":
    unittest.main()
