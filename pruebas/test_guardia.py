"""La guardia relanza lo que toca en cada franja (26-dic)."""
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "herramientas"))
import guardia as G  # noqa: E402


class Guardia(unittest.TestCase):
    def lanzados(self, hora, hace):
        ahora, out = datetime(2026, 12, 26, hora, 0, tzinfo=timezone.utc), []

        def api(ruta, datos=None, **_):
            if datos is not None:
                out.append(ruta.split("/")[2])
                return {}
            return {"workflow_runs": [{"status": "completed", "created_at": (ahora - timedelta(minutes=hace)).strftime("%Y-%m-%dT%H:%M:%SZ")}]}
        antes, G.api = G.api, api
        try:
            G.revisar(ahora)
        finally:
            G.api = antes
        return set(out)

    def test_de_dia(self):
        self.assertEqual(self.lanzados(15, 30), {"tb_rapido.yml", "lvbp_abridores.yml", "centrobet.yml", "revisor.yml"})

    def test_de_11pm_a_2am_siguen_las_cuotas(self):
        self.assertEqual(self.lanzados(4, 30), {"tb_rapido.yml"})

    def test_de_madrugada(self):
        self.assertEqual(self.lanzados(8, 30), set())


if __name__ == "__main__":
    unittest.main()
