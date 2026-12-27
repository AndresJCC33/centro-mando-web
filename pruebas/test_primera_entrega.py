"""27-dic-2026: un equipo que entrega su reporte después de que corrió el motor también lo pone a correr."""
import os, sys, unittest
from datetime import datetime, timezone, timedelta
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "herramientas"))
import guardia as G
import reportes as R

T = datetime(2026, 12, 27, 17, 20, tzinfo=timezone.utc)
JUG = [{"deporte": "NBA", "local": "Detroit Pistons", "visita": "Portland Trail Blazers", "inicio": "2026-12-28T00:00:00Z", "tl": 1, "tv": 2,
        "l": {"claves": ["Cade Cunningham", "Jalen Duren"]}, "v": {"claves": ["Shaedon Sharpe"]}}]


class Entrega(unittest.TestCase):
    def test_primera_vez(self):
        rep = {"2026-12-27|pistons": {"cadecunningham": ["Cade Cunningham", "Fuera", "x"], "jalenduren": ["Jalen Duren", "Disponible", ""]}}
        d = R.comparar(JUG, {}, T, nba=rep, hora_nba="2026-12-27T13:15-04:00")
        self.assertEqual([(c["nombre"], c["a"]) for c in d["entregas"]], [("Cade Cunningham", "Fuera")]); self.assertEqual(d["cambios"], [])
        n = len(R.comparar(JUG, d, T, nba=rep, hora_nba="2026-12-27T13:30-04:00")["entregas"]); self.assertEqual(n, 1)   # no se repite
        corrio = datetime(2026, 12, 27, 10, 28, tzinfo=timezone.utc)
        self.assertEqual(G.baja_que_pide_motor(d["entregas"], corrio, T)["nombre"], "Cade Cunningham")
        self.assertIsNone(G.baja_que_pide_motor(d["entregas"], T + timedelta(minutes=5), T + timedelta(minutes=30)))


if __name__ == "__main__":
    unittest.main()
