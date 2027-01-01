"""Pruebas de las reglas de los picks (25-dic): python -m unittest discover pruebas"""
import json, os, subprocess, sys, tempfile, unittest, unittest.mock
from datetime import datetime, timedelta, timezone
AQUI = os.path.dirname(os.path.abspath(__file__)); HER = os.path.join(AQUI, "..", "herramientas"); sys.path.insert(0, HER)
import emparejar as E, pick_dale as D, pin_fresco as PF, precios as P, publicar as PU, triunfobet as TB
CCS = timezone(timedelta(hours=-4)); T0 = datetime(2026, 12, 24, 22, 0, tzinfo=timezone.utc)
iso = lambda d: d.astimezone(CCS).isoformat(timespec="minutes")


def juego(**k):
    g = {"id": "NBA|LAL|PHI|2026-12-25", "deporte": "NBA", "liga": "NBA", "inicio": iso(T0 + timedelta(hours=20)), "local": "Los Angeles Lakers", "visita": "Philadelphia 76ers",
         "pin_t": {q: iso(T0) for q in ("ml", "hcp", "tot")}, "fuentes": [{"n": "FINAL", "p": [0.5]}],
         "valor": [{"apuesta": "Los Angeles Lakers gana", "casa": "TriunfoBet", "tb": True, "cuota": 2.1, "p": 0.5, "ev": 0.05, "mercado_ok": True, "meta": {"m": "ml", "lado": "l"}}],
         "tb": {"ref": "Pinnacle", "op": [{"m": "ml", "lado": "l", "linea": None, "apuesta": "Los Angeles Lakers gana", "cuota": 2.1, "ev": 0.05, "cmp": "="}]}}
    g.update(k); return g


def dk(p, t):   # DraftKings con probabilidad p para el local, 5 % de margen
    a = lambda q: round(-100 * q / (1 - q)) if q > .5 else round(100 * (1 - q) / q)
    return {"dk": {"NBA|LAL|PHI|2026-12-25": {"local": "LA Lakers", "visita": "PHI 76ers", "mercados": {"ml": [["LA Lakers", a(p * 1.025), 50, 50], ["PHI 76ers", a((1 - p) * 1.025), 50, 50]]}}}, "dk_t": iso(t)}


class Confirmar(unittest.TestCase):
    def rev(self, g, t, F, d): PF.revisar([g], t, F, d); return g["tb_conf"]["ml|l"]
    def test_dos_lecturas(self):
        F, g = {}, juego(); r = self.rev(g, T0 + timedelta(minutes=2), F, dk(.5, T0 + timedelta(minutes=1)))
        self.assertFalse(r["ok"]); self.assertIn("segunda lectura", r["falta"])
        r = self.rev(g, T0 + timedelta(minutes=17), F, dk(.5, T0 + timedelta(minutes=16))); self.assertFalse(r["ok"], "Pinnacle no es nuevo")
        g["pin_t"]["ml"] = iso(T0 + timedelta(minutes=17))
        r = self.rev(g, T0 + timedelta(minutes=17), F, dk(.5, T0 + timedelta(minutes=16))); self.assertTrue(r["ok"])
    def test_lakers(self):   # el caso real: Pinnacle atrasado, DraftKings ya lo sabía
        r = self.rev(juego(), T0 + timedelta(minutes=2), {}, dk(.45, T0 + timedelta(minutes=1))); self.assertFalse(r["ok"]); self.assertIn("DraftKings no lo ve", r["falta"])
    def test_se_corta(self):
        F, g = {}, juego(); self.rev(g, T0 + timedelta(minutes=2), F, dk(.5, T0)); self.assertEqual(len(F["senal"]), 1)
        self.rev(g, T0 + timedelta(minutes=15), F, dk(.45, T0 + timedelta(minutes=14))); self.assertEqual(F["senal"], {})
    def test_viejo_y_sin_testigo(self):
        self.assertIn("precio nuevo", self.rev(juego(), T0 + timedelta(minutes=50), {}, dk(.5, T0 + timedelta(minutes=49)))["falta"])
        self.assertIn("no hay otro precio", self.rev(juego(), T0 + timedelta(minutes=2), {}, {})["falta"])
    def test_linea_distinta(self):
        d = {"dk": {"x": {"local": "CHI Bears", "visita": "GB Packers", "mercados": {"spread": [["CHI Bears -3", -110, 1, 1], ["GB Packers +3", -110, 1, 1]], "total": [["Over 47.5", -110, 1, 1], ["Under 47.5", -110, 1, 1]]}}}, "dk_t": "t"}
        g = {"id": "x", "deporte": "NFL", "local": "Chicago Bears", "visita": "Green Bay Packers"}
        self.assertAlmostEqual(PF.testigo(g, {"m": "hcp", "lado": "l", "linea": -3.0}, d)[1], .5, 3); self.assertGreater(PF.testigo(g, {"m": "hcp", "lado": "l", "linea": -2.5}, d)[1], .5)
        self.assertGreater(PF.testigo(g, {"m": "tot", "lado": "u", "linea": 48.5}, d)[1], .5); self.assertLess(PF.testigo(g, {"m": "tot", "lado": "o", "linea": 48.5}, d)[1], .5)
    def test_no_gasta_si_draftkings_dice_que_no(self):
        pedidos = []; pedir = lambda k, m, i: (pedidos.append((k, m)), ([], 1, 5000))[1]
        idx = PF.Indice({"ev": {}}, {"ligas": [{"clave": "basketball_nba", "deporte": "NBA", "partidos": [{"id": "e", "inicio": juego()["inicio"], "local": "Los Angeles Lakers", "visita": "Philadelphia 76ers", "lados": []}]}]})
        t = T0 + timedelta(minutes=25)
        for p, n in ((.45, 0), (.5, 1)):
            F = {"ev": {}, "gastado": 0}; idx.F = F; pedidos.clear(); PF.confirmar([juego()], {"eventos": []}, t, idx, F, pedir, {}, dict(dk(p, t), idx=idx)); self.assertEqual(len(pedidos), n, p)
    def test_consenso(self):
        t = "2026-12-24T22:00:00Z"; b = lambda k, x, y: {"key": k, "title": k, "last_update": t, "markets": [{"key": "h2h", "last_update": t, "outcomes": [{"name": "A", "price": x}, {"name": "B", "price": y}]}]}
        e = {"id": "1", "commence_time": "2026-12-25T01:00:00Z", "home_team": "A", "away_team": "B", "bookmakers": [b("pinnacle", 2.4, 1.6)] + [b(f"c{i}", 1.9, 1.9) for i in range(5)]}
        a = P.analizar_evento(e, T0 + timedelta(seconds=30)); self.assertAlmostEqual(a["cons"]["ml"]["A"], .5, 3); self.assertTrue(a["lu"]["ml"].startswith("2026-12-24T18:00:00"))
        self.assertNotIn("cons", P.analizar_evento(e, T0 + timedelta(minutes=9)))


class Ciclo(unittest.TestCase):
    """pick_dale.correr con archivos de mentira."""
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.v = (D.DATOS, D.SALIDA, D.PROPS); D.DATOS, D.SALIDA, D.PROPS = self.d, os.path.join(self.d, "pick_dale.json"), self.d
        self.g = {"id": "NFL|CHI|GB|2026-12-24", "deporte": "NFL", "liga": "NFL", "inicio": iso(T0 + timedelta(hours=5.5)), "local": "Chicago Bears", "visita": "Green Bay Packers", "total": {"linea": 48.5},
                  "valor": [{"apuesta": "Under 48.5", "casa": "Bet", "cuota": 1.9, "p": .5, "ev": -.05, "mercado_ok": True, "meta": {"m": "tot", "lado": "u", "linea": 48.5}}], "pin_t": {"tot": iso(T0)}}
    def tearDown(self): D.DATOS, D.SALIDA, D.PROPS = self.v
    def pon(self, n, x): json.dump(x, open(os.path.join(self.d, n), "w"))
    def dia(self, t, viento, juegos=None, tc=None):
        self.pon("juegos_analisis.json", {"juegos": [self.g] if juegos is None else juegos, "generado": iso(t)})
        self.pon("clima.json", {"generado": iso(tc or t), "juegos": {f"NFL|Chicago Bears|Green Bay Packers|{self.g['inicio'][:10]}": {"viento": viento, "rafagas": 30, "techado": False}}})
        D.correr(t); return json.load(open(D.SALIDA))["hist"]["NFL|CHI|GB|2026-12-24|viento"]
    def test_viento(self):
        m = lambda n: T0 + timedelta(minutes=n)
        self.assertEqual(self.dia(m(0), 25)["estado"], "vivo"); self.assertEqual(self.dia(m(15), 10)["estado"], "vivo", "un solo pronóstico no lo tumba")
        self.assertEqual(self.dia(m(30), 10, tc=m(15))["estado"], "vivo", "el mismo pronóstico no cuenta dos veces")
        h = self.dia(m(80), 10); self.assertEqual(h["estado"], "retirado"); self.assertIn("dos lecturas", h["motivo"])
        h = self.dia(m(140), 25); self.assertEqual(h["estado"], "vivo"); self.assertNotIn("motivo", h); self.assertEqual(h["primero"]["t"], iso(m(0)))
    def test_viento_lejos_no_es_pick(self):
        """1-ene-2027: a más de 6 horas solo se vigila; los ya avisados siguen, «por confirmar», y avisan al confirmarse."""
        k = "NFL|CHI|GB|2026-12-24|viento"; m = lambda h: T0 - timedelta(hours=h); doc = lambda: json.load(open(D.SALIDA))
        with self.assertRaises(KeyError): self.dia(m(30), 25)
        self.assertEqual([(v["juego"], v["mph"]) for v in doc()["vientos"]], [("NFL|CHI|GB|2026-12-24", 16)])
        h = self.dia(m(0), 25); self.assertEqual(h["estado"], "vivo"); self.assertNotIn("por_confirmar", h); self.assertEqual(doc()["vientos"], [])
        import avisar
        d = doc(); d["hist"][k]["avisado"] = iso(m(30)); self.pon("pick_dale.json", d)
        with unittest.mock.patch.object(avisar, "viento_confirmado") as v:
            h = self.dia(m(20), 25); self.assertEqual(h["estado"], "vivo"); self.assertEqual(h["por_confirmar"], iso(T0 - timedelta(hours=.5))); v.assert_not_called()
            h = self.dia(m(0), 25); self.assertNotIn("por_confirmar", h); v.assert_called_once()
            self.dia(T0 + timedelta(minutes=15), 25); v.assert_called_once()
    def test_fuente_vacia(self):
        m = lambda n: T0 + timedelta(minutes=n); self.dia(m(0), 25)
        self.assertEqual(self.dia(m(15), 25, [])["estado"], "vivo"); self.assertNotIn("sin_carta", self.dia(m(30), 25)); self.assertEqual(self.dia(m(45), 25, [])["estado"], "vivo")
        self.assertEqual(self.dia(m(140), 25, [])["estado"], "retirado")
    def test_no_se_borra(self):
        v = {"id": "a", "cat": "dale", "tipo": "precio", "juego": "z", "deporte": "NBA", "inicio": "2026-09-01T20:00-04:00", "local": "A", "visita": "B", "estado": "jugado", "resultado": "GANADO", "unidades": 1.0, "por_que": ["x"], "meta": {"m": "ml", "lado": "l"}, "cierre_rev": True,
             "primero": {"t": "2026-09-01T10:00-04:00", "cuota": 2.0, "p": .5, "ev": 0}, "ultimo": {"t": "2026-09-01T10:00-04:00", "cuota": 2.0, "p": .5, "ev": 0}, "cuota": 2.0, "p": .5, "ev": 0}
        self.pon("pick_dale.json", {"hist": {"a": v}}); self.pon("juegos_analisis.json", {"juegos": []}); D.correr(T0); h = json.load(open(D.SALIDA))["hist"]["a"]; self.assertEqual(h["unidades"], 1.0); self.assertNotIn("por_que", h)
    def test_cierre(self):
        h = {"cat": "dale", "tipo": "precio", "deporte": "NBA", "inicio": "2026-12-20T20:00-04:00", "primero": {"t": "2026-12-20T18:00-04:00"}, "cierre": {"t": "2026-12-20T17:59-04:00", "p": .5}}
        self.assertIsNone(D._clv(h, 2.1)); h["cierre"]["t"] = "2026-12-20T19:10-04:00"; self.assertAlmostEqual(D._clv(h, 2.1), .05)
    def test_empate(self):
        self.assertEqual(D._calificar({"m": "ml", "lado": "l"}, 13, 13), "PUSH"); self.assertEqual(D._calificar({"m": "1x2", "lado": "l"}, 1, 1), "PERDIDO")


class Datos(unittest.TestCase):
    def test_al_reves(self):
        e = {"tl": "150", "tv": "2641", "invertido": False}
        self.assertTrue(E.al_reves({"tl": "2641", "tv": "150"}, e)); self.assertFalse(E.al_reves({"tl": "150", "tv": "2641"}, dict(e, invertido=True))); self.assertTrue(E.al_reves({"tl": "9", "tv": "8"}, dict(e, invertido=True)))
    def test_lsu(self):
        ev = lambda a, b: {"dep": "Baloncesto", "torneo": "NCAA", "pais": "USA", "inicio": "2026-12-22T20:00-04:00", "local": a, "visita": b, "id": 1}
        TB_ = TB.BUSCAR["NCAAB"]; mk = lambda a, b: dict(ev(a, b), dep=TB_[0], torneo=(TB_[1] or ("",))[0])
        j = {"deporte": "NCAAB", "local": "LSU Tigers", "visita": "Louisiana Ragin' Cajuns", "inicio": "2026-12-22T20:00-04:00"}
        self.assertIsNone(TB.buscar(j, [mk("Louisiana Tech Bulldogs", "Jackson State Tigers")])[0]); self.assertIsNotNone(TB.buscar(j, [mk("LSU Tigers", "Louisiana Lafayette R. C.")])[0])


class Publicar(unittest.TestCase):
    def test_dos_a_la_vez(self):
        d = tempfile.mkdtemp(); sh = lambda c, w=d: subprocess.run(c, shell=True, cwd=w, check=True, capture_output=True, text=True).stdout
        p = lambda i, t, **k: dict({"id": i, "cat": "dale", "ev": .05, "estado": "vivo", "resultado": "PENDIENTE", "primero": {"t": t}, "ultimo": {"t": t}}, **k)
        sh("git init -q --bare o.git -b main && git clone -q o.git s"); s = os.path.join(d, "s"); os.makedirs(s + "/datos"); esc = lambda w, g, h: json.dump({"generado": g, "hist": h}, open(f"{w}/datos/pick_dale.json", "w"))
        cfg = "git config user.name x && git config user.email x@x"
        esc(s, "2026-12-24T20:00", {"a": p("a", "2026-12-24T19:00"), "b": p("b", "2026-12-24T19:00")}); sh(f"{cfg}; git add -A; git commit -qm 0; git push -q origin HEAD:main", s)
        w = {}
        for n in "mo": sh(f"git clone -q --depth 1 file://{d}/o.git {n}"); w[n] = os.path.join(d, n); sh(cfg, w[n])
        esc(w["o"], "2026-12-24T20:10", {"a": p("a", "2026-12-24T19:00", avisado="2026-12-24T20:10"), "b": p("b", "2026-12-24T19:00"), "lakers": p("lakers", "2026-12-24T20:10")}); sh("git add -A; git commit -qm o; git push -q origin HEAD:main", w["o"])
        esc(w["m"], "2026-12-24T20:12", {"a": dict(p("a", "2026-12-24T19:00", estado="retirado", retirado_t="2026-12-24T20:12"), ultimo={"t": "2026-12-24T19:00"}), "b": p("b", "2026-12-24T19:00", cuota=3)})
        r = subprocess.run([sys.executable, os.path.abspath(os.path.join(HER, "publicar.py")), "Prueba"], cwd=w["m"], env=dict(os.environ, GITHUB_REF_NAME="main"), capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr)
        x = json.loads(sh("git show main:datos/pick_dale.json", os.path.join(d, "o.git"))); self.assertEqual(set(x["hist"]), {"a", "b", "lakers"}); self.assertEqual(x["hist"]["a"]["estado"], "retirado"); self.assertEqual(x["hist"]["a"]["avisado"], "2026-12-24T20:10")
        self.assertEqual(x["hist"]["b"]["cuota"], 3); self.assertEqual({h["id"] for h in x["ahora"]}, {"b", "lakers"})


class Lvbp(unittest.TestCase):   # 25-dic: postemporada, Kalshi y Round Robin
    INI = "2027-01-03T23:00:00Z"
    def ev(self, torneo="LVBP Round Robin", dep="Béisbol"):
        return {"dep": dep, "torneo": torneo, "pais": "Venezuela", "local": "Leones Del Caracas", "visita": "Tigres de Aragua", "inicio": "2027-01-03T23:00:00Z", "ml": [1.8, None, 1.9],
                "tot": [{"linea": 11.5, "o": 1.87, "u": 1.83}]}
    def test_torneo_con_otro_nombre(self):
        import lvbp_abridores as A
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "datos")); viejo = A.DATOS if hasattr(A, "DATOS") else None
            for t, dep, hay in (("LVBP", "Béisbol", 1), ("LVBP Round Robin", "Béisbol", 1), ("Playoffs", "Béisbol", 1), ("NBA", "Baloncesto", 0)):
                doc = {"generado": "x", "eventos": [self.ev(t, dep)]}
                with unittest.mock.patch.object(A.json, "load", return_value=doc), unittest.mock.patch("builtins.open", unittest.mock.mock_open(read_data="{}")):
                    self.assertEqual(bool(A.cuota_tb("Leones del Caracas", "Tigres de Aragua", self.INI)), bool(hay), t)
    def test_kalshi(self):
        import kalshi as K
        e = [{"ev": "KXLVBPGAME-27JAN031800ARACAR", "serie": "KXLVBPGAME", "occ": "2027-01-04T03:00:00Z", "lados": [
            {"n": "Tigres de Aragua", "empate": False, "p": .44, "bid": .42, "ask": .46, "prev": .45, "vol": 300., "vol24": 300., "oi": 200.},
            {"n": "Leones de Caracas", "empate": False, "p": .58, "bid": .56, "ask": .6, "prev": .55, "vol": 500., "vol24": 500., "oi": 200.}]}]
        j = {"deporte": "LVBP", "local": "Leones", "visita": "Tigres", "inicio": "2027-01-03T18:00:00-05:00"}
        self.assertEqual(K.series_de([j]), ["KXLVBPGAME"]); r = K.emparejar(j, e); self.assertEqual(r[1]["n"], "Leones de Caracas")
        k = K.resumen(*r); self.assertAlmostEqual(k["p"][0], .5686, 3)
        self.assertEqual(D._kalshi_lvbp({"kalshi": k}, {"m": "ml", "lado": "v"}), ["Kalshi le da 43% (800 contratos)."]); self.assertEqual(D._kalshi_lvbp({"kalshi": k}, {"m": "tot", "lado": "o"}), [])
    def test_round_robin(self):
        import tabla as TA
        g = lambda f, h, a, ph, pa, s="F": {"gameDate": f, "status": {"codedGameState": s}, "teams": {"home": {"team": {"name": h}, "score": ph}, "away": {"team": {"name": a}, "score": pa}}}
        L, C, T = "Cardenales de Lara", "Leones del Caracas", "Tiburones de La Guaira"
        d = {"dates": [{"games": [g("2027-01-02", L, C, 5, 3), g("2027-01-03", C, T, 9, 2), g("2027-01-04", T, L, 1, 4), g("2027-01-05", L, C, None, None, "S")]}]}
        t = TA.round_robin(d, lambda n: n[:3]); self.assertEqual([(x[0], x[2], x[3], x[4], x[5], x[7]) for x in t["filas"]],
            [("Cardenales", "b", "2-0", "–", "+5", "G2"), ("Leones", "b", "1-1", "1", "+5", "G1"), ("La Guaira", None, "0-2", "2", "-10", "P2")])
        self.assertIsNone(TA.round_robin({"dates": [{"games": [g("2027-01-02", L, C, None, None, "S")]}]}, str))
        st = {"records": [{"teamRecords": [{"team": {"name": f"Equipo{i} de X"}, "wins": 30 - i, "losses": 26 + i, "leagueRank": str(i + 1)} for i in range(8)]}]}
        x = TA.lvbp(lambda u: d if "schedule" in u else st, datetime(2027, 1, 6)); self.assertEqual([y["nombre"] for y in x], ["Round Robin", "Ronda regular"])
        self.assertEqual([f[2] for f in x[1]["filas"]], ["b"] * 4 + ["r"] * 2 + [None] * 2)
        x = TA.lvbp(lambda u: {} if "schedule" in u else st, datetime(2026, 12, 26)); self.assertEqual([y["nombre"] for y in x], [""])


if __name__ == "__main__":
    unittest.main()
