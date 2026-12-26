"""La tabla de la LVBP dentro de cada juego (26-dic)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "herramientas"))
import tabla as T  # noqa: E402

eq = lambda n, g, p, d: {"team": {"name": n}, "wins": g, "losses": p, "runDifferential": d, "streak": {"streakCode": "W2"},  # noqa: E731
                         "records": {"splitRecords": [{"type": "home", "wins": 5, "losses": 1}, {"type": "away", "wins": 2, "losses": 4}, {"type": "lastTen", "wins": 6, "losses": 4}]}}
D = {"records": [{"teamRecords": [eq("Tigres de Aragua", 6, 4, 10), eq("Navegantes del Magallanes", 4, 6, -5)]}]}
J = [{"id": "x", "deporte": "LVBP", "local": "Tigres de Aragua", "visita": "Navegantes del Magallanes", "inicio": "2026-12-26T16:00-04:00"}, {"id": "y", "deporte": "NBA"}]
j = lambda t, est="Preview", tbd=False: {"gameDate": t, "officialDate": t[:10], "status": {"abstractGameState": est, "startTimeTBD": tbd},  # noqa: E731
                                         "teams": {"home": {"team": {"name": "Navegantes del Magallanes"}}, "away": {"team": {"name": "Tigres de Aragua"}}}}
CAL = {"dates": [{"games": [j("2026-12-26T20:00:00Z"), j("2026-12-27T22:00:00Z"), j("2026-12-28T04:00:00Z", tbd=True)]}]}
FILAS = [["Tigres", None, "b", "6-4", "–", "+10", "6-4", "G2"], ["Magallanes", None, None, "4-6", "2", "-5", "6-4", "G2"]]
REG = {"nombre": "", "cab": ["G-P", "JD", "Dif", "U10", "Racha"], "filas": FILAS, "zonas": [["Round Robin", "b"]]}


class TablaLVBP(unittest.TestCase):
    def test_ficha(self):
        o = T.fichas_lvbp(J, [REG], D, CAL)
        self.assertEqual(o["juegos"], {"x": {"l": "x|l", "v": "x|v"}})
        e = o["equipos"]["x|l"]
        self.assertEqual((e["pos"], e["rec"], e["casa"], e["fuera"], e["dif"], e["zona"], e["tabla"]), (1, "6-4", "5-1", "2-4", 1.0, ["Round Robin", "b"], "lvbp|Ronda regular"))
        self.assertEqual([(x["f"], x["casa"], x["rec"]) for x in e["prox"]], [("2026-12-27T18:00-04:00", False, "4-6"), ("2026-12-28", False, "4-6")])   # el de hoy no cuenta

    def test_round_robin_manda(self):
        rr = {**REG, "nombre": "Round Robin", "filas": [["Tigres", None, "b", "1-0", "–", "+3", "1-0", "G1"]]}
        o = T.fichas_lvbp(J, [rr, {**REG, "nombre": "Ronda regular"}], D, None)
        self.assertEqual((o["equipos"]["x|l"]["tabla"], o["equipos"]["x|l"]["rec"], "casa" in o["equipos"]["x|l"]), ("lvbp|Round Robin", "1-0", False))
        self.assertEqual((o["equipos"]["x|v"]["tabla"], o["equipos"]["x|v"]["sin_cal"]), ("lvbp|Ronda regular", True))


if __name__ == "__main__":
    unittest.main()
