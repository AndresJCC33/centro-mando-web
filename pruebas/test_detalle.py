"""El detalle de cada juego: quién anotó, tarjetas y estadísticas (26-dic)."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "herramientas"))
import detalle as T  # noqa: E402

K = "soccer/eng.1/1"


def ev(tipo, cu, eq, *quien, gol=False, **mas):
    return {"type": {"text": tipo}, "clock": {"displayValue": cu}, "team": {"id": eq, "sobra": 1}, "participants": [{"athlete": {"displayName": q}} for q in quien], "scoringPlay": gol, **mas}


J = {"header": {"competitions": [{"competitors": [{"id": "9", "homeAway": "home"}, {"id": "8", "homeAway": "away"}]}]}, "news": ["no va"],
     "boxscore": {"teams": [{"team": {"id": q}, "statistics": [{"name": "possessionPct", "displayValue": v}, {"name": "tacklePct", "displayValue": "1"}]} for q, v in (("9", "58.9"), ("8", "41.1"))]},
     "keyEvents": [ev("Kickoff", "", ""), ev("Goal", "6'", "8", "Ana", "Eva", gol=True), ev("Own Goal", "20'", "9", "Ana", "Eva", gol=True), ev("Yellow Card", "30'", "9", "Luz"), ev("Red Card", "31'", "8", "Sol"),
                   ev("Substitution", "50'", "9", "Mar", "Luz"), ev("Penalty - Scored", "120'", "9", "Mar", gol=True, shootout=True)]}


class Detalle(unittest.TestCase):
    def test_futbol(self):
        j = T.minimo(K, J)
        self.assertNotIn("news", j)
        w = T.reloj(K, j)
        self.assertEqual(w["an"], [["6'", "v", "Ana", "Asist.: Eva", [0, 1]], ["20'", "l", "Ana (en contra)", "", [1, 1]]])   # la tanda de penales no suma
        self.assertEqual(w["tar"], [["30'", "l", "a", "Luz"], ["31'", "v", "r", "Sol"]])
        self.assertEqual(w["est"], [["Posesión (%)", "59", "41"]])

    def test_local_al_reves(self):
        w = T.reloj(K, T.minimo(K, J), inv=True)
        self.assertEqual([(a[1], a[4]) for a in w["an"]], [("l", [1, 0]), ("v", [1, 1])])
        self.assertEqual(w["est"], [["Posesión (%)", "41", "59"]])

    def test_lvbp(self):
        j = {"dates": [{"games": [{"decisions": {"winner": {"fullName": "Nick"}}, "scoringPlays": [
            {"result": {"event": "Home Run", "homeScore": 0, "awayScore": 2}, "about": {"halfInning": "top", "inning": 4}, "matchup": {"batter": {"fullName": "Yon"}}}]}]}]}
        w = T.reloj("mlb/1", T.minimo("mlb/1", j))
        self.assertEqual((w["an"], w["jug"]), ([["↑4", "v", "Yon", "jonrón", [0, 2]]], [["Ganó", "Nick"]]))

    def test_un_final_no_se_vuelve_a_pedir_y_lo_viejo_se_borra(self):
        marca = lambda e: {K: {"t": 1, "j": {"competitions": [{"status": {"type": {"state": e}}}]}}}  # noqa: E731
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, "viejo.json"), "w").close()
            self.assertEqual(T.actualizar(marca("in"), set(), d, 100, lambda u: J), (1, 0))
            self.assertEqual(os.listdir(d), ["soccer-eng.1-1.json"])
            self.assertEqual(T.actualizar(marca("post"), set(), d, 200, lambda u: J), (1, 0))
            self.assertEqual(json.load(open(os.path.join(d, "soccer-eng.1-1.json")))["fin"], 1)
            self.assertEqual(T.actualizar(marca("post"), set(), d, 300, lambda u: self.fail("ya estaba")), (0, 0))


if __name__ == "__main__":
    unittest.main()
