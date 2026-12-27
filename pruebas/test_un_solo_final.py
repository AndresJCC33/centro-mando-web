"""27-dic-2026: un juego terminado tiene que decir «Final» en TODAS las pantallas (en «Ayer» quedaban como empezados)."""
import json, os, sys, tempfile, unittest
from unittest import mock
RAIZ = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(RAIZ, "herramientas"))
import marcadores as M
import reloj as R


def mlb(estado, h, a):
    return {"dates": [{"games": [{"status": {"abstractGameState": estado, "detailedState": estado}, "teams": {"home": {"score": h}, "away": {"score": a}}}]}]}


def espn(nombre, h, a, fin=True):
    return {"competitions": [{"status": {"type": {"name": nombre, "state": "post" if fin else "in", "completed": fin}},
                              "competitors": [{"homeAway": "home", "score": str(h)}, {"homeAway": "away", "score": str(a)}]}]}


class Final(unittest.TestCase):
    def fin(self, hist, enl, marc):
        D = {"marcadores": {"juegos": {k: {"t": 1, "j": j} for k, j in marc.items()}}, "vivo_enlaces": {"juegos": enl}}
        with mock.patch.object(R, "leer", lambda n: D[n]):
            return {x["id"]: x for x in R.con_finales({"juegos": hist})["juegos"] if x.get("res")}

    def test_lvbp_sin_calificar(self):
        H = self.fin([{"id": "LVBP|A|B|d"}], {"LVBP|A|B|d": "mlb/1", "LVBP|C|D|d": "mlb/2"}, {"mlb/1": mlb("Final", 6, 5), "mlb/2": mlb("Live", 6, 4)})
        self.assertEqual({k: v["res"] for k, v in H.items()}, {"LVBP|A|B|d": [6, 5]})   # el que sigue en juego no

    def test_manda_el_historial_y_local_al_reves(self):
        k = "basketball/nba/9"
        self.assertEqual(self.fin([{"id": "x", "res": [1, 0]}], {"x": k}, {k: espn("STATUS_FINAL", 90, 80)})["x"]["res"], [1, 0])
        self.assertEqual(self.fin([], {"x": "!" + k}, {k: espn("STATUS_FINAL", 90, 80)})["x"]["res"], [80, 90])

    def test_prorroga_de_futbol(self):
        k = "soccer/eng.fa/9"
        self.assertTrue(self.fin([], {"x": k}, {k: espn("STATUS_FINAL_AET", 2, 1)})["x"]["prorroga"])

    def test_la_pagina_usa_un_solo_final(self):
        s = open(os.path.join(RAIZ, "app.js"), encoding="utf-8").read()
        self.assertIn("|| finalMarcador(id)", s)

    def test_sigue_pasadas_las_4_horas(self):
        with tempfile.TemporaryDirectory() as d:
            for n, x in (("vivo_enlaces", {"juegos": {"a": "mlb/1", "b": "mlb/2"}}), ("marcadores", {"juegos": {"mlb/1": {"t": 1, "j": mlb("Live", 1, 0)}, "mlb/2": {"t": 1, "j": mlb("Final", 1, 0)}}})):
                json.dump(x, open(os.path.join(d, n + ".json"), "w"))
            with mock.patch.object(R, "DATOS", d), mock.patch.object(M, "ARCHIVO", os.path.join(d, "marcadores.json")):
                self.assertTrue(M.sigue("a", 0, 5 * 3600)); self.assertFalse(M.sigue("b", 0, 5 * 3600)); self.assertFalse(M.sigue("a", 0, 9 * 3600))


if __name__ == "__main__":
    unittest.main()
