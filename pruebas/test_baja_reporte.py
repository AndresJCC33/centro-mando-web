"""1-ene-2027: a las 3:15 el reporte sacó a Tatum; a las 3:16 entró una lista que aún lo tenía en duda y Boston volvió a un parley."""
import os, sys, unittest
from datetime import datetime, timezone
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "herramientas"))
import reportes as R  # noqa: E402

AHORA = datetime(2027, 1, 1, 19, 47, tzinfo=timezone.utc)
INI = "2027-01-02T02:30Z"
JUG = [{"deporte": "NBA", "local": "Utah Jazz", "visita": "Boston Celtics", "inicio": INI, "l": {"claves": []}, "v": {"claves": ["Jayson Tatum", "Derrick White"]}}]


def juego(**b):
    return {"deporte": "NBA", "local": "Utah Jazz", "visita": "Boston Celtics", "inicio": "2027-01-01T22:30-04:00", "bajas_graves": {"l": [], "v": [], **b},
            "valor": [{"apuesta": "Boston Celtics gana", "meta": {"m": "ml", "lado": "v"}}]}


def doc(estado):
    return {"cambios": [{"t": "2027-01-01T15:15-04:00", "juego": f"NBA|Utah Jazz|Boston Celtics|{INI}", "lado": "v", "eq": "Boston Celtics", "nombre": "Jayson Tatum", "de": "Duda", "a": estado, "motivo": "", "fuente": "NBA"}],
            "estados": {"NBA|2027-01-01|celtics": {"jaysontatum": ["Jayson Tatum", estado, ""]}}}


class Reporte(unittest.TestCase):
    def test_manda_aunque_la_lista_sea_mas_nueva(self):
        g = juego(); R.aplicar([g], AHORA, doc("Fuera"), "2027-01-01T15:16-04:00", JUG)
        self.assertEqual(g["bajas_graves"]["v"], ["Jayson Tatum (clave): fuera"]); self.assertEqual(g["valor"][0]["freno_baja"], "Jayson Tatum")

    def test_si_juega_se_quita(self):
        g = juego(v=["Jayson Tatum (F): fuera"]); g["valor"][0]["freno_baja"] = "Jayson Tatum"
        R.aplicar([g], AHORA, doc("Disponible"), "2027-01-01T15:16-04:00", JUG)
        self.assertEqual(g["bajas_graves"]["v"], []); self.assertNotIn("freno_baja", g["valor"][0])

    def test_lo_que_ya_estaba_no_se_toca(self):
        g = juego(v=["Jayson Tatum (F): fuera"]); R.aplicar([g], AHORA, doc("Fuera"), "2027-01-01T15:16-04:00", JUG)
        self.assertEqual(g["bajas_graves"]["v"], ["Jayson Tatum (F): fuera"])


if __name__ == "__main__":
    unittest.main()
