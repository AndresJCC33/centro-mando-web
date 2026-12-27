"""El respaldo del marcador (26-dic): misma forma que la fuente, un final no se vuelve a pedir y un fallo no borra lo que había."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "herramientas"))
import marcadores as M  # noqa: E402

K, H = "soccer/eng.1/1", 3600


def espn(estado, l=1, v=0):
    return {"extra": 1, "competitions": [{"status": {"period": 2, "displayClock": "67'", "type": {"name": "X", "state": estado, "completed": estado == "post"}},
                                          "competitors": [{"id": "1", "homeAway": "home", "score": str(l), "team": {}}, {"id": "2", "homeAway": "away", "score": str(v)}]}]}


class Marcadores(unittest.TestCase):
    def test_en_curso_y_final(self):
        a, n, mal = M.actualizar({}, {K: 0}, H, lambda u: espn("in"))
        self.assertEqual((M.fase(K, a[K]["j"]), n, mal), ("in", 1, 0))
        self.assertNotIn("extra", a[K]["j"])
        b, _, _ = M.actualizar(a, {K: 0}, 2 * H, lambda u: espn("post", 2))
        self.assertEqual(M.actualizar(b, {K: 0}, 3 * H, lambda u: self.fail("un final no se vuelve a pedir"))[0], b)

    def test_no_retrocede(self):   # 27-dic: ESPN contestó con lo de hace 45 min
        def e(p, c, l, nom="STATUS_IN_PROGRESS"):
            x = espn("in", l, 1); x["competitions"][0]["status"].update(period=p, displayClock=c); x["competitions"][0]["status"]["type"]["name"] = nom
            return x
        a = {K: {"t": H, "j": M.minimo(K, e(2, "50'", 1))}}
        va = lambda f, t=H + 900: M.actualizar(a, {K: 0}, t, f)[0][K]  # noqa: E731
        self.assertEqual(va(lambda u: e(1, "38'", 0)), a[K])                                                         # las dos viejas: queda lo que había
        self.assertEqual(M.avance(va(lambda u: {"header": e(2, "66'", 2)} if "summary" in u else e(1, "38'", 0))["j"]), 2066)
        self.assertEqual(M.avance(va(lambda u: e(2, "49'", 1))["j"]), 2049)                                           # un minuto menos es una corrección
        self.assertEqual(M.avance(va(lambda u: e(1, "38'", 0), H + 1500)["j"]), 1038)                                 # pasados 20 min se acepta
        v = [M.avance(e(*x)) for x in ((1, "12:00", 0), (1, "3:31", 0), (1, "0:00", 0, "STATUS_END_PERIOD"), (2, "11:59", 0), (4, "7.5", 0))]
        self.assertEqual(v, sorted(v))

    def test_un_suspendido_puede_seguir(self):
        s = espn("post")
        s["competitions"][0]["status"]["type"]["completed"] = False
        c, _, _ = M.actualizar({}, {K: 0}, H, lambda u: {"header": espn("in", 1, 1)} if "summary" in u else s)     # el resumen dice que ya se reanudó
        self.assertEqual(M.fase(K, c[K]["j"]), "in")
        a, _, _ = M.actualizar({}, {K: 0}, H, lambda u: s)
        self.assertFalse(M.termino(K, a[K]["j"]))
        b, n, _ = M.actualizar(a, {K: 0}, 2 * H, lambda u: espn("post", 2, 2))
        self.assertEqual((n, M.termino(K, b[K]["j"])), (1, True))
        m = lambda d: {"dates": [{"games": [{"status": {"abstractGameState": "Final", "detailedState": d}}]}]}  # noqa: E731
        self.assertEqual([M.termino("mlb/1", m(d)) for d in ("Final", "Postponed", "Suspended: Rain")], [True, False, False])

    def test_un_fallo_no_borra(self):
        a, _, _ = M.actualizar({}, {K: 0}, H, lambda u: espn("in"))

        def cae(u):
            raise OSError
        self.assertEqual(M.actualizar(a, {K: 0}, 2 * H, cae), (a, 1, 1))

    def test_ni_por_empezar_ni_viejos(self):
        self.assertEqual(M.actualizar({}, {K: 2 * H}, H, lambda u: self.fail("no ha empezado")), ({}, 0, 0))
        self.assertEqual(M.actualizar({K: {"t": 1, "j": {}}}, {K: 0}, 60 * H, None)[0], {})

    def test_lvbp(self):
        j = {"dates": [{"games": [{"status": {"abstractGameState": "Live"}, "teams": {"home": {"score": 3}, "away": {"score": 1}},
                                   "linescore": {"currentInning": 4, "inningState": "Top", "isTopInning": True, "outs": 1, "innings": [{"home": {"runs": 3}, "away": {"runs": 1}}],
                                                 "teams": {"home": {"hits": 5, "errors": 0, "leftOnBase": 2}, "away": {"hits": 2, "errors": 1, "leftOnBase": 1}}}}]}]}
        self.assertEqual(M.minimo("mlb/9", j), j)


if __name__ == "__main__":
    unittest.main()
