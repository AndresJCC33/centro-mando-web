"""1-ene-2027: otros mercados de TriunfoBet como pick."""
import json, os, sys, tempfile, unittest, unittest.mock
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "herramientas"))
import mercados_tb as M, pick_dale as D, tb_extra as X  # noqa: E402

T0 = datetime(2027, 1, 2, 18, 0, tzinfo=timezone.utc)
iso = lambda d: d.isoformat()
L, V = "Boston Celtics", "Utah Jazz"


def det(c_tt=2.0, c_h1=1.9):
    o = [(1, "Más de 118.5", c_tt, 12, "118.5"), (2, "Menos de 118.5", 1.75, 13, "118.5"), (3, "BOS Celtics (-4.5)", c_h1, 1714, "-4.5"), (4, "UTA Jazz (+4.5)", 1.9, 1715, "-4.5"),
         (5, "Más de 112.25", 2.5, 12, "112.25"), (6, "UTA Jazz (-4.5)", 9.0, 1715, "-4.5")]
    return {"odds": [dict(id=i, name=n, price=p, typeId=t, sv=s) for i, n, p, t, s in o],
            "markets": [dict(typeId=227, name="BOS", sv="118.5", desktopOddIds=[[1, 2]]), dict(typeId=66, name="1ª Mitad - Hándicap", sv="-4.5", desktopOddIds=[[3, 4]]), dict(typeId=68, name="x", sv="1", desktopOddIds=[[5]])]}


def casa(k, tt=(1.80, 2.02), t=T0):
    lu = iso(t)
    return {"key": k, "markets": [{"key": "team_totals", "last_update": lu, "outcomes": [dict(name="Over", description=L, point=118.5, price=tt[0]), dict(name="Under", description=L, point=118.5, price=tt[1])]},
                                  {"key": "spreads_h1", "last_update": lu, "outcomes": [dict(name=L, point=-4.5, price=1.95), dict(name=V, point=4.5, price=1.87)]}]}


class Lectura(unittest.TestCase):
    def test_cuotas(self):
        c = M.cuotas_tb(det(), "NBA")
        self.assertEqual((c[("tt", "o", 118.5, "l")], c[("h1hcp", "l", -4.5, None)], c[("h1hcp", "v", -4.5, None)]), (2.0, 1.9, 1.9))
        i = M.cuotas_tb(det(), "NBA", True); self.assertIn(("tt", "o", 118.5, "v"), i); self.assertEqual(i[("h1hcp", "v", 4.5, None)], 1.9)

    def test_justas(self):
        p = M.justas(casa("pinnacle"), "NBA", L, V); self.assertAlmostEqual(p[("tt", "o", 118.5, "l")] + p[("tt", "u", 118.5, "l")], 1); self.assertIn(("h1hcp", "l", -4.5, None), p)
        self.assertEqual(M.justas(casa("pinnacle"), "NBA", L, V, T0 + timedelta(minutes=9)), {}, "suspendido")
        tres = {"markets": [{"key": "h2h_h1", "outcomes": [dict(name=L, price=2), dict(name=V, price=3), dict(name="Draw", price=9)]}]}
        self.assertEqual(M.justas(tres, "NBA", L, V), {}, "a tres vías no se compara")

    def test_nombres(self):
        g = {"local": L, "visita": V}
        self.assertEqual([M.nombre(q, g) for q in (("tt", "o", 118.5, "l"), ("h1tot", "u", 110.5, None), ("h1hcp", "v", -4.5, None), ("h1ml", "l", None, None), ("hcp", "l", -7.0, None))],
                         [f"{L}: más de 118.5", "Under 110.5 (1.ª mitad)", f"{V} +4.5 (1.ª mitad)", f"{L} gana (1.ª mitad)", f"{L} -7"])

    def test_reglas(self):
        g = {"deporte": "NBA", "tb": {"op": [{"m": "tot", "linea": 224.5}]}}; q = ("tt", "o", 118.5, "l")
        self.assertTrue(M._ok(q, 2.0, .52, .52, 2, g)); self.assertFalse(M._ok(q, 2.0, .52, .50, 2, g), "las otras casas no lo ven"); self.assertFalse(M._ok(q, 2.0, .52, .52, 1, g))
        self.assertFalse(M._ok(("hcp", "l", -4.25, None), 2.0, .52, .52, 3, g)); self.assertFalse(M._ok(("tot", "o", 224.5, None), 2.0, .52, .52, 3, g), "la principal va por precio")
        b = dict(g, bajas_graves={"l": ["X (G): fuera"]}); self.assertFalse(M._ok(q, 2.0, .52, .52, 3, b)); self.assertTrue(M._ok(("tt", "u", 118.5, "l"), 2.0, .52, .52, 3, b))


class Ciclo(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.v = (M.TB.DATOS, M.SALIDA, D.DATOS, D.SALIDA, D.PROPS)
        M.TB.DATOS, M.SALIDA = self.d, os.path.join(self.d, "mercados_tb.json"); D.DATOS, D.SALIDA, D.PROPS = self.d, os.path.join(self.d, "pick_dale.json"), self.d
        self.g = {"id": "NBA|BOS|UTA|2027-01-02", "deporte": "NBA", "liga": "NBA", "inicio": iso(T0 + timedelta(hours=3)), "local": L, "visita": V, "valor": [], "fuentes": [],
                  "tb": {"url": "u", "op": [{"m": "ml", "lado": "l", "ev": .01, "cmp": "=", "cuota": 1.3}]}}
        self.ev = [{"id": 9, "dep": "Baloncesto", "torneo": "NBA", "pais": "", "inicio": self.g["inicio"], "local": "BOS Celtics", "visita": "UTA Jazz"}]; self.pedidos = []
        self.addCleanup(self.vuelve); p = unittest.mock.patch.dict(os.environ); p.start(); self.addCleanup(p.stop); os.environ.pop("GITHUB_ACTIONS", None)

    def vuelve(self): M.TB.DATOS, M.SALIDA, D.DATOS, D.SALIDA, D.PROPS = self.v

    def una(self, minuto, tt=(1.80, 2.02), **k):
        t = T0 + timedelta(minutes=minuto); json.dump({"juegos": [self.g]}, open(os.path.join(self.d, "juegos_analisis.json"), "w"))
        def pedir(liga, i, mers): self.pedidos.append(mers); return {"home_team": L, "away_team": V, "bookmakers": [casa(c, tt, t) for c in ("pinnacle", "draftkings", "fanduel")]}, len(mers), 15000
        idx = type("I", (), {"crudo": lambda s, j: {"id": "e", "_clave": "basketball_nba"}})()
        return M.correr(t, lambda e: det(**k), pedir, idx, self.ev)

    def test_dos_lecturas_y_caida(self):
        E = self.una(0); self.assertEqual((len(E["senal"]), len(E["picks"])), (1, 0)); self.assertEqual(len(self.pedidos[0]), 6)
        self.una(4); self.assertEqual(len(self.pedidos), 1, "antes de 8 minutos no se vuelve a gastar")
        E = self.una(15); self.assertEqual(self.pedidos[1:], [["team_totals"]]); self.assertEqual(list(E["picks"]), [f"{self.g['id']}|{L}: más de 118.5"])
        c = M.candidatos([self.g])[0]; self.assertEqual((c["cat"], c["tipo"], c["casa"], c["meta"]), ("dale", "mercado", "TriunfoBet", {"m": "tt", "lado": "o", "linea": 118.5, "eq": "l"}))
        import avisar
        with unittest.mock.patch.object(avisar, "enviar", return_value=True) as av, unittest.mock.patch.object(avisar, "lo_avisa_el_externo", return_value=True):
            D.correr(T0 + timedelta(minutes=15)); self.assertIn("Boston Celtics: más de 118.5", av.call_args[0][1])
        h = json.load(open(D.SALIDA))["hist"][c["id"]]; self.assertEqual((h["estado"], h["cuota"]), ("vivo", 2.0)); self.assertTrue(h["avisado"])
        E = self.una(30); self.assertEqual(len(self.pedidos), 2, "con el precio reciente no gasta"); self.assertEqual(len(E["picks"]), 1)
        E = self.una(35, c_tt=1.85); self.assertEqual(E["picks"], {})
        with unittest.mock.patch.object(avisar, "enviar", return_value=True): D.correr(T0 + timedelta(minutes=35))
        h = json.load(open(D.SALIDA))["hist"][c["id"]]; self.assertEqual(h["estado"], "retirado"); self.assertIn("1.85", h["motivo"])

    def test_no_mira_sin_motivo(self):
        self.g["tb"]["op"][0]["ev"] = -.04; self.g["inicio"] = iso(T0 + timedelta(hours=5)); E = self.una(0); self.assertEqual((self.pedidos, E["gastado"]), ([], 0))

    def test_sin_segunda_lectura_no_hay_pick(self):
        self.una(0); E = self.una(15, tt=(2.0, 1.83)); self.assertEqual((E["senal"], E["picks"]), ({}, {}))


class Calificar(unittest.TestCase):
    def test_todo(self):
        c = D._calificar
        self.assertEqual([c({"m": "tt", "lado": "o", "linea": 118.5, "eq": "l"}, 120, 90), c({"m": "tt", "lado": "u", "linea": 90, "eq": "v"}, 120, 90), c({"m": "h1hcp", "lado": "l", "linea": -4.5}, 60, 55),
                          c({"m": "h1ml", "lado": "l"}, 50, 50), c({"m": "p1tot", "lado": "u", "linea": 1.5}, 0, 0), c({"m": "h1hcp", "lado": "v", "linea": -4.5}, 60, 57)], ["GANADO", "PUSH", "GANADO", "PUSH", "GANADO", "GANADO"])

    def test_partes(self):
        eq = lambda n, h, l: {"homeAway": h, "team": {"displayName": n}, "linescores": [{"value": x} for x in l]}
        sb = {"events": [{"competitions": [{"status": {"type": {"completed": True}}, "competitors": [eq(L, "home", [30, 28, 20, 20]), eq(V, "away", [25, 20, 30, 30])]}]}]}
        self.assertEqual(X.marcador({"deporte": "NBA", "local": L, "visita": V, "inicio": iso(T0), "mercado": "h1"}, lambda u: sb), (58, 45))


class Estudio(unittest.TestCase):
    def test_anota_y_sigue_hasta_el_cierre(self):
        import estudio_ligas as S
        d = tempfile.mkdtemp(); ini = iso(T0 + timedelta(hours=20)); tb = [{"dep": "Hockey", "inicio": ini, "local": "Skelleftea", "visita": "Orebro HK", "ml": [1.50, None, 2.6]}]
        pin = lambda a, b: lambda k: [{"id": "e", "commence_time": ini, "home_team": "Skellefteå AIK", "away_team": "Örebro HK", "bookmakers": [{"markets": [{"key": "h2h", "outcomes": [{"name": "Skellefteå AIK", "price": a}, {"name": "Örebro HK", "price": b}]}]}]}] if k.endswith("hockey_league") else []
        with unittest.mock.patch.object(S, "SALIDA", os.path.join(d, "x.json")):
            E = S.correr(T0, pin(1.38, 3.1), tb); self.assertEqual([f["apuesta"] for f in E["filas"].values()], ["Skellefteå AIK"])
            self.assertIsNone(S.correr(T0 + timedelta(hours=2), pin(1.38, 3.1), tb), "tres veces al día")
            f = list(S.correr(T0 + timedelta(hours=8), pin(1.33, 3.4), tb)["filas"].values())[0]; self.assertGreater(f["ultimo"]["ev_toma"], f["ev"]); self.assertEqual(f["cuota"], 1.5)

    def test_lee_la_lista_completa(self):
        """1-ene-2027: leía triunfobet.json, que solo guarda los juegos que ya seguimos, y daba siempre 0."""
        import estudio_ligas as S
        d = tempfile.mkdtemp()
        with unittest.mock.patch.object(S, "SALIDA", os.path.join(d, "x.json")), unittest.mock.patch.object(S.TB, "bajar", return_value={"eventos": []}) as b, unittest.mock.patch.object(S.TB, "cargar") as c:
            S.correr(T0, lambda k: []); b.assert_called_once_with(guardar=False); c.assert_not_called()
        with open(os.path.join(os.path.dirname(S.__file__), "tb_rapido.py"), encoding="utf-8") as f:
            self.assertIn("estudio_ligas.correr(ahora, eventos=tb_todos)", f.read())


class Utah(unittest.TestCase):
    def test_nombre_de_ahora(self):
        """1-ene-2027: la NHL llega con su «forma» hecha (motores_eeuu) y ahí seguía el nombre viejo."""
        import analisis_juego as A
        g = {"id": "x", "deporte": "NHL", "inicio": "2027-01-02T23:00-04:00", "local": "Utah Mammoth", "visita": "B", "forma": {"l": [{"rival": "Utah Hockey Club"}], "h2h": [{"local": "Utah Hockey Club"}]}}
        with unittest.mock.patch.object(A, "_fd_viejo", side_effect=OSError("sin red")):
            A.poner_forma([g], "2027-01-01")
        self.assertEqual((g["forma"]["l"][0]["rival"], g["forma"]["h2h"][0]["local"]), ("Utah Mammoth", "Utah Mammoth"))


if __name__ == "__main__":
    unittest.main()
