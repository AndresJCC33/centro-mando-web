import os
import sys
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "herramientas"))
import guardia as G  # noqa: E402
import lvbp_abridores as L  # noqa: E402


class Motores(unittest.TestCase):
    def test_dos_corridas_al_dia(self):
        q = lambda *h: [(w, c.hour) for w, c in G.tocan_motores(datetime(*h))]  # noqa: E731
        self.assertEqual(q(2026, 12, 27, 5), [])
        self.assertEqual(q(2026, 12, 27, 9), [("correr_todo.yml", 6)])
        self.assertEqual(q(2026, 12, 27, 17, 30), [("correr_todo.yml", 6)])
        self.assertEqual(q(2026, 12, 27, 21), [("correr_todo.yml", 6)])
        self.assertEqual(q(2027, 1, 2, 7), [("correr_todo.yml", 6)])
        self.assertEqual(q(2027, 1, 2, 13), [("correr_todo.yml", 12)])
        self.assertEqual(q(2027, 1, 2, 19), [("correr_todo.yml", 17)])
        self.assertEqual(q(2027, 1, 2, 23), [("correr_todo.yml", 20), ("hub.yml", 19)])

    def test_baja_nba(self):
        t = lambda s: datetime.fromisoformat(s)  # noqa: E731
        c = {"t": "2026-12-26T17:15-04:00", "juego": "NBA|Utah Jazz|Indiana Pacers|2026-12-26T23:00Z", "nombre": "M", "de": "Duda", "a": "Fuera"}
        ah = t("2026-12-26T21:20:00+00:00")       # 5:20 pm, el juego es a las 7
        f = lambda c, u, a=ah: bool(G.baja_que_pide_motor([c], t(u), a))  # noqa: E731
        self.assertTrue(f(c, "2026-12-26T16:00:00+00:00"))
        self.assertFalse(f(c, "2026-12-26T21:16:00+00:00"))                       # ya corrió con eso
        self.assertFalse(f(c, "2026-12-26T21:10:00+00:00"))                       # se junta con lo que venga
        self.assertTrue(f(c, "2026-12-26T21:10:00+00:00", t("2026-12-26T21:31:00+00:00")))
        self.assertFalse(f(c, "2026-12-26T16:00:00+00:00", t("2026-12-26T22:55:00+00:00")))   # ya casi empieza
        self.assertFalse(f(dict(c, de="Probable", a="Disponible"), "2026-12-26T16:00:00+00:00"))
        self.assertFalse(f(dict(c, juego=c["juego"].replace("NBA", "NHL", 1)), "2026-12-26T16:00:00+00:00"))
        self.assertFalse(f(dict(c, juego=c["juego"].replace("26T23", "28T01")), "2026-12-26T16:00:00+00:00"))

    def test_precios_completos_de_noche(self):
        t = lambda s: datetime.fromisoformat(s + ":00+00:00")  # noqa: E731
        f = lambda a, u, c: G.modo_precios(t(a), t(u), t(c))  # noqa: E731
        # 27-dic: completa a las 7:15 pm, cierre a las 9:43 pm y GitHub se saltó la de las 9:40
        self.assertEqual(f("2026-12-28T02:20", "2026-12-28T01:43", "2026-12-27T23:15"), "")
        self.assertIsNone(f("2026-12-28T02:05", "2026-12-28T01:43", "2026-12-27T23:15"))   # recién corrió
        self.assertIsNone(f("2026-12-28T04:40", "2026-12-28T02:20", "2026-12-28T02:21"))   # ya está la de la noche
        self.assertIsNone(f("2026-12-28T05:30", "2026-12-28T01:43", "2026-12-27T23:15"))   # de madrugada no
        self.assertEqual(f("2026-12-27T18:00", "2026-12-27T16:20", "2026-12-27T16:00"), "cierre")
        self.assertEqual(f("2026-12-27T19:00", "2026-12-27T17:20", "2026-12-27T16:00"), "")

    def test_cancelada_no_cuenta(self):
        r = lambda c, k, s="completed": {"created_at": c, "conclusion": k, "status": s}  # noqa: E731
        viejo, G.api = G.api, lambda *a, **k: {"workflow_runs": [r("2026-12-26T22:34:00Z", "cancelled"), r("2026-12-26T21:05:00Z", "success")]}
        try:
            self.assertEqual(G._ultimo("precios.yml", "x", "y")[1].hour, 21)
        finally:
            G.api = viejo

    def test_minutos_reservados_para_la_lvbp(self):
        lanzados, viejo, tok = [], G.api, G.TOKEN_PRIV

        def falsa(largo):
            def api(ruta, datos=None, repo=None, token=None):
                if datos is not None:
                    lanzados.append((ruta.split("/")[2], datos["inputs"]["fecha"]))
                    return {}
                x = {"created_at": "2026-12-27T01:00:00Z", "run_started_at": "2026-12-27T00:00:00Z", "conclusion": "success", "status": "completed",
                     "updated_at": (datetime(2026, 12, 27) + timedelta(minutes=largo)).isoformat() + "Z"}
                return {"workflow_runs": [x]}
            return api
        try:
            G.TOKEN_PRIV = "x"
            # 28-dic: con 1.948 minutos la cartelera de la mañana no salía y la NBA quedaba sin motor. La primera del día sale (solo la de hoy)
            for largo, sale in ((1000, [("cartelera_auto.yml", ""), ("correr_todo.yml", "")]), (1900, [("cartelera_auto.yml", "2026-12-27")]), (1940, [])):
                lanzados.clear()
                G.api = falsa(largo)
                G.revisar_privado(datetime(2026, 12, 27, 13, tzinfo=timezone.utc))
                self.assertEqual(lanzados, sale)
        finally:
            G.api, G.TOKEN_PRIV = viejo, tok

    def test_bajas_despues_de_la_cartelera(self):
        """28-dic: dos bajas de madrugada corrieron el motor en vano: la cartelera del día sale en la mañana."""
        t = lambda s: datetime.fromisoformat(s + ":00+00:00")  # noqa: E731
        corr = {"cartelera_auto.yml": "2026-12-27T10:28", "correr_todo.yml": "2026-12-27T18:34", "nba_bajas.yml": "2026-12-28T01:42", "actualizar.yml": "2026-12-28T23:00"}
        lanzados, viejo = [], (G.api, G._raw, G.TOKEN_PRIV)

        def api(ruta, datos=None, repo=None, token=None):
            wf = ruta.split("/")[2] if "/workflows/" in ruta else ""
            if datos is not None:
                lanzados.append(wf)
                return {}
            return {"workflow_runs": [{"created_at": corr[wf] + ":00Z", "updated_at": corr[wf] + ":00Z", "status": est.get(wf, "completed"), "conclusion": "success"}] if wf else []}

        def corre(a, **e):
            est.clear()
            est.update({k + ".yml": v for k, v in e.items()})
            lanzados.clear()
            G.revisar_bajas(t(a))
            return lanzados
        est = {}
        G.api, G.TOKEN_PRIV = api, "x"
        G._raw = lambda r: {"cambios": [{"t": "2026-12-27T23:50-04:00", "juego": "NBA|Toronto Raptors|New Orleans Pelicans|2026-12-29T00:30Z", "nombre": "Scottie Barnes", "de": "Sin reporte", "a": "Fuera"}]}
        try:
            self.assertEqual(corre("2026-12-28T04:01"), [])                      # 12:01 am: sin cartelera del 28
            corr["cartelera_auto.yml"] = "2026-12-28T12:37"
            self.assertEqual(corre("2026-12-28T12:38", cartelera_auto="in_progress"), [])   # se está armando: después corre todo
            self.assertEqual(corre("2026-12-28T13:30"), ["nba_bajas.yml"])
        finally:
            G.api, G._raw, G.TOKEN_PRIV = viejo


class Senal(unittest.TestCase):
    def test_se_vuelve_a_pedir_y_luego_avisa(self):
        t = datetime.fromisoformat("2026-12-27T15:00-04:00")
        r = {"sp_local": "A", "sp_visita": "B", "visto": "2026-12-27T14:30", "inicio": "2026-12-27T21:30:00Z", "tb_ultima": {"ml": [1, 2]}}
        self.assertEqual(L.falta_senal(r, None, t), "pedir")
        self.assertIsNone(L.falta_senal(r, {"generado": "2026-12-27T14:32-04:00"}, t))
        self.assertIsNone(L.falta_senal(dict(r, visto="2026-12-27T14:50"), None, t))
        self.assertIsNone(L.falta_senal(dict(r, repedido=["2026-12-27T14:50"]), None, t))
        self.assertEqual(L.falta_senal(dict(r, repedido=["2026-12-27T14:10", "2026-12-27T14:35"]), None, t), "avisar")
        self.assertIsNone(L.falta_senal(dict(r, inicio="2026-12-27T19:05:00Z"), None, t))


if __name__ == "__main__":
    unittest.main()
