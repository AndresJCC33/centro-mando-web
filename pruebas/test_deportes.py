"""1-ene-2027 (Andrés): «vamos a organizar arriba por deportes». Cada liga debe tener su deporte en la página y en el reloj."""
import os, re, sys, unittest
RAIZ = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(RAIZ, "herramientas"))
import reloj as R  # noqa: E402

KS = ["NFL", "NBA", "LVBP", "LIDOM", "LMP", "Fútbol", "NCAAF", "NHL"]


class Deportes(unittest.TestCase):
    def test_ninguna_liga_queda_sin_boton(self):
        a, h = (open(os.path.join(RAIZ, f), encoding="utf-8").read() for f in ("app.js", "index.html"))
        fam = a[a.index("const FAMILIA = "):a.index("const famDe")]
        arriba = re.findall(r'data-dep="([^"]+)" aria-pressed', h)
        self.assertEqual(len(arriba), 6)
        for k in R.ORDEN:
            self.assertTrue(k in arriba or f"'{k}'" in fam, k)
        for f, (_, ks) in R.FAMILIA.items():
            self.assertIn(f, arriba)
            self.assertTrue(all(f"'{k}'" in fam for k in ks))

    def test_reloj_agrupa_y_suma(self):
        t = R.chips(KS, {"LVBP": 2, "LMP": 4, "Fútbol": 3}, {})
        uno = dict(re.findall(r'for="f-(\w+)"(?:(?!</label>).)*<small>(\d*)</small>', t))
        self.assertEqual((uno["gbei"], uno["lvbp"], uno["futbol"]), ("6", "2", "3"))
        self.assertNotIn("f-gbas", t)                                    # solo NBA: no hace falta agrupar
        self.assertRegex(t, r'for="f-lidom" class="sb s-gbei ce"')
        self.assertRegex(t, r'for="f-game" class="ce"')


if __name__ == "__main__":
    unittest.main()
