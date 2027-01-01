"""27-dic-2026: «Warmup» llega como «Live» hasta hora y media antes. Se dejaban de leer los abridores de esos juegos."""
import json, os, sys, tempfile, unittest
from datetime import datetime, timezone, timedelta
from unittest import mock
RAIZ = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(RAIZ, "herramientas"))
import caribe as K
import lvbp_abridores as L
import marcadores as M
import guardia as G

AL = [{"id": i, "fullName": f"J{i}", "primaryPosition": {"abbreviation": "C"}} for i in range(9)]


def juego(pk, det, abs_="Live", n=1, tbd=False, hora=None, al=True):
    h = hora or (datetime.now(timezone.utc) + timedelta(minutes=80)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"gamePk": pk, "gameDate": h, "gameNumber": n, "season": "2026", "status": {"abstractGameState": abs_, "detailedState": det, "startTimeTBD": tbd},
            "teams": {"home": {"team": {"id": 1, "name": "Tigres"}}, "away": {"team": {"id": 2, "name": "Magallanes"}}},
            "lineups": {"homePlayers": AL, "awayPlayers": AL} if al else {}}


class Calentando(unittest.TestCase):
    def corre(self, js, reg=None):
        def get(u):
            if "schedule" in u:
                return {"dates": [{"games": js}]} if str(datetime.now(L.CCS).date()) in u else {"dates": []}
            if "feed/live" in u:
                return {"liveData": {"boxscore": {"teams": {"home": {"pitchers": [11]}, "away": {"pitchers": [12]}}}},
                        "gameData": {"players": {"ID11": {"fullName": "A"}, "ID12": {"fullName": "B"}}, "status": {"detailedState": "Warmup"}}}
            raise OSError
        with tempfile.TemporaryDirectory() as d, mock.patch.object(L, "get", get), mock.patch.object(L, "ARCHIVO", d + "/a.json"), \
                mock.patch.object(L, "TB", d + "/t.json"), mock.patch.object(K, "correr") as p, mock.patch.object(L, "avisar_descanso"):
            json.dump(reg or {}, open(d + "/a.json", "w"))
            L.main()
            return json.load(open(d + "/a.json")), p.call_args[0][0]

    def test_calentando_se_lee_y_corre_el_motor(self):
        r, n = self.corre([juego(1, "Warmup")])
        self.assertEqual((r["1"]["sp_local"], r["1"]["sp_visita"], n["1"]["sp_id"]), ("A", "B", [11, 12]))   # en la misma vuelta
        self.assertEqual(len(r["1"]["alineacion"]["local"]["bateadores"]), 9)

    def test_registro_viejo_sin_numero(self):
        r, n = self.corre([juego(1, "Warmup")], {"1": {"fecha": str(datetime.now(L.CCS).date()), "local": "Tigres", "visita": "Magallanes", "sp_local": "A", "sp_visita": "B", "visto": "x"}})
        self.assertEqual((r["1"]["sp_id"], r["1"]["visto"]), ([11, 12], "x"))

    def test_ya_empezado_no(self):
        r, n = self.corre([juego(1, "In Progress")])
        self.assertNotIn("sp_local", r["1"]); self.assertNotIn("sp_id", n["1"])

    def test_segundo_del_doble(self):
        a, b = juego(1, "Scheduled", "Preview", hora="2026-12-27T20:00:00Z"), juego(2, "Scheduled", "Preview", 2, True, "2026-12-27T20:05:00Z")
        q = lambda h, m: L.hora_real(b, [a, b], datetime(2026, 12, 27, h, m, tzinfo=timezone.utc))  # noqa: E731
        self.assertEqual([q(18, 0), q(22, 0), q(22, 35)], ["2026-12-27T22:30:00Z", "2026-12-27T22:30:00Z", "2026-12-27T23:00:00Z"]); self.assertEqual(L.hora_real(a, [a, b]), "2026-12-27T20:00:00Z")
        b["status"]["startTimeTBD"] = False
        self.assertEqual(L.hora_real(b, [a, b]), "2026-12-27T20:05:00Z")

    def test_marcador_calentando_no_es_en_vivo(self):
        j = lambda d: {"dates": [{"games": [{"status": {"abstractGameState": "Live", "detailedState": d}}]}]}  # noqa: E731
        self.assertEqual([M.fase("mlb/1", j(d)) for d in ("Warmup", "In Progress")], ["pre", "in"])

    def test_cada_cinco_minutos_cerca_del_juego(self):
        t = datetime(2026, 12, 27, 18, tzinfo=timezone.utc); r = {"inicio": "2026-12-27T20:00:00Z"}
        self.assertTrue(G.lvbp_cerca({"1": r}, t))
        self.assertFalse(G.lvbp_cerca({"1": dict(r, sp_local="A", alineacion={"x": 1})}, t))
        self.assertFalse(G.lvbp_cerca({"1": r}, t - timedelta(hours=3))); self.assertFalse(G.lvbp_cerca({"1": dict(r, final=[1, 2])}, t))


if __name__ == "__main__":
    unittest.main()
