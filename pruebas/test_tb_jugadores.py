"""Líneas por jugador de TriunfoBet: la principal, del equipo correcto, y congeladas cuando el juego empieza."""
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "herramientas"))
import tb_jugadores as J  # noqa: E402


def det(price=1.8):
    return {"competitors": [{"id": 1}, {"id": 2}],
            "odds": [{"id": 10, "typeId": 2501, "price": price, "sv": "24.5"}, {"id": 11, "typeId": 2502, "price": 1.87, "sv": "24.5"},
                     {"id": 12, "typeId": 2501, "price": 1.2, "sv": "9.5"}, {"id": 13, "typeId": 2501, "price": 1.9, "sv": "5.5", "oddStatus": 1},
                     {"id": 14, "typeId": 2502, "price": 1.9, "sv": "5.5"}],
            "childMarkets": [{"typeId": 768, "childName": "Deni Avdija", "competitorId": 2, "desktopOddIds": [[10], [11]], "sv": "24.5|x|POR"},
                             {"typeId": 18625, "childName": "Anthony Davis", "competitorId": 1, "desktopOddIds": [[12]], "sv": "9.5|x|WAS"},
                             {"typeId": 772, "childName": "Trae Young", "competitorId": 1, "desktopOddIds": [[13], [14]], "sv": "5.5|x|WAS"}]}


class TBJugadores(unittest.TestCase):
    def test_lee_la_linea_y_el_equipo(self):
        self.assertEqual(J.leer_detalle(det(), "NBA"), {"l": [], "v": [["Deni Avdija", {"pts": [24.5, 1.8, 1.87]}]]})   # sin escaleras ni cerradas
        self.assertEqual(J.leer_detalle(det(), "NBA", True)["l"][0][0], "Deni Avdija")

    def test_se_congela_al_empezar_y_un_fallo_no_borra(self):
        g = {"id": "NBA|WAS|POR|x", "deporte": "NBA", "inicio": "2026-12-26T14:10-04:00", "local": "Washington Wizards", "visita": "Portland Trail Blazers"}
        ev = {"eventos": [{"id": 5, "dep": "Baloncesto", "torneo": "NBA", "pais": "", "inicio": "2026-12-26T18:00+00:00", "local": "WAS Wizards", "visita": "POR Trail Blazers"}]}
        h = lambda x, y: datetime(2026, 12, 26, x, y, tzinfo=timezone.utc)  # noqa: E731
        with tempfile.TemporaryDirectory() as d:
            json.dump({"juegos": [g]}, open(os.path.join(d, "juegos_analisis.json"), "w"))
            a = J.TB.DATOS, J.SALIDA, J.TB.cargar
            J.TB.DATOS, J.SALIDA, J.TB.cargar = d, os.path.join(d, "s.json"), lambda: ev
            try:
                L = lambda t, f: J.correr(t, f)[g["id"]]["v"][0][1]["pts"][1]  # noqa: E731
                self.assertEqual(L(h(17, 0), lambda e: det()), 1.8)
                self.assertEqual(L(h(17, 30), lambda e: 1 / 0), 1.8)
                self.assertEqual(L(h(18, 0), lambda e: det(1.95)), 1.95)
                self.assertEqual(L(h(18, 15), lambda e: det(3.0)), 1.95)   # ya empezó
            finally:
                J.TB.DATOS, J.SALIDA, J.TB.cargar = a


if __name__ == "__main__":
    unittest.main()
