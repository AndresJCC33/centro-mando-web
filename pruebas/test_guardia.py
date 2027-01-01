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
        self.assertEqual(self.lanzados(4, 30), {"tb_rapido.yml", "lvbp_abridores.yml"})   # en México se juega hasta esa hora

    def test_de_madrugada(self):
        self.assertEqual(self.lanzados(8, 30), set())

    def test_corrida_que_github_no_arranca(self):
        """28-dic: GitHub tuvo 22 min en cola una corrida del revisor y la guardia la esperaba; una nueva sí arrancaba."""
        ahora = datetime(2026, 12, 29, 2, 27, tzinfo=timezone.utc)
        r = lambda hace, st="completed", fin="success": {"status": st, "conclusion": fin, "created_at": (ahora - timedelta(minutes=hace)).strftime("%Y-%m-%dT%H:%M:%SZ")}  # noqa: E731
        cola = lambda hace: r(hace, "queued", None)  # noqa: E731

        def lanza(revisor, otras):
            out = []

            def api(ruta, datos=None, **_):
                if datos is not None:
                    out.append(ruta.split("/")[2])
                    return {}
                return {"workflow_runs": otras if ruta.startswith("actions/runs?") else revisor if "/revisor.yml/" in ruta else [r(1)]}
            viejo = G.api, G._raw
            G.api, G._raw = api, lambda ruta: {}
            try:
                G.revisar(ahora)
            finally:
                G.api, G._raw = viejo
            return out
        self.assertEqual(lanza([cola(15), r(31)], [r(4)]), ["revisor.yml"])
        self.assertEqual(lanza([cola(15), r(31)], [r(4, "in_progress", None)]), ["revisor.yml"])
        self.assertEqual(lanza([r(5), cola(20), r(36)], [r(4)]), [])                          # ya se lanzó otra
        self.assertEqual(lanza([cola(8), r(24)], [r(4)]), [])                                 # todavía puede arrancar
        self.assertEqual(lanza([cola(15), r(31)], [cola(4), r(3, fin="cancelled"), r(31)]), [])   # nada arranca: es cola de verdad
        self.assertEqual(lanza([r(15, "in_progress", None), r(31)], [r(4)]), [])              # está corriendo


if __name__ == "__main__":
    unittest.main()
