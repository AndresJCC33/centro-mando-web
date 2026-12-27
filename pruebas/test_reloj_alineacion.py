"""27-dic-2026 (Andrés): en el reloj la cancha lleva solo números y los nombres completos van en la lista, sin cortarse."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "herramientas"))
import reloj_juego as J

F = [["G", "Senne Lammens", "", "1", "16 PJ"], ["CD-L", "Morgan Gibbs-White", "3/5", "10", "3 G"], ["CF-R", "Dan Ndoye", "duda", "14"], ["SUB", "Otro Más", "", ""]]


class Alineacion(unittest.TestCase):
    def test_lista(self):
        h = J.lista("Fútbol", F)
        for t in ("<u>10</u><span>Morgan Gibbs-White<small>Defensa · 3 G</small>", "Portero · 16 PJ", 'Delantero · <i class="dud">en duda</i>', "<span>Otro Más<small></small>"):
            self.assertIn(t, h)
        self.assertNotIn("3/5", h)

    def test_cancha_sin_nombres(self):
        h = J.dibujo("Fútbol", [F[:1], F[1:]])
        self.assertIn(">10</text>", h); self.assertNotIn("Gibbs", h)
        self.assertEqual([J.puesto(*x) for x in (("LVBP", "SS"), ("NBA", "C"), ("NHL", "C"), ("NFL", "QB"), ("Fútbol", "AM-L"), ("Fútbol", "D"))],
                         ["Campocorto", "Pívot", "Centro", "QB", "Medio", "Defensa"])


if __name__ == "__main__":
    unittest.main()
