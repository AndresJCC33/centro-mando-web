"""LVBP, LIDOM y LMP (1-ene-2027): el motor de caribe.py, los nombres que se repiten entre ligas, las series y su lugar en la página."""
import gzip
import json
import os
import re
import sys
import tempfile
import unittest
from datetime import date, datetime, timezone
from unittest import mock

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "herramientas"))
import beisbol as B  # noqa: E402
import caribe as K  # noqa: E402
import kalshi  # noqa: E402
import tabla as T  # noqa: E402
import triunfobet as TB  # noqa: E402

BASE = json.loads(gzip.open(K.BASE).read())
N = [0] * 9


class Motor(unittest.TestCase):
    def setUp(self):
        self.E = K.Estado(json.loads(json.dumps(BASE)))
        self.t = K.dia("2027-01-02")

    def j(self, al=None, av=None, lg=131, l=672, v=667, est=3049, nl=N, nv=N):  # noqa: E741
        return self.E.juego(lg, l, v, est, nl, nv, al, av, self.t)

    def test_dos_iguales_gana_mas_el_de_casa(self):
        self.E.bull = {}
        for lg in K.LIGAS:
            o = self.j(lg=lg)
            self.assertTrue(.52 < o["p"] < .58, o["p"])
            self.assertGreater(o["ml"], o["mv"])

    def test_un_abridor_que_poncha_ayuda_a_su_equipo(self):
        # los dos abridores con más ponches y más boletos de la base
        xs = [(k, self.E.nivel("p", k, 1, self.t)) for k, q in list(self.E.j["p"].items()) if q[3][0] + .35 * q[5][0] > 25]
        bueno, malo = max(xs, key=lambda x: x[1][0] - x[1][1])[0], min(xs, key=lambda x: x[1][0] - x[1][1])[0]
        a, b = self.j(bueno, malo), self.j(malo, bueno)
        self.assertGreater(a["p"], b["p"] + .05)
        self.assertLess(a["mv"], b["mv"])

    def test_desconocido_es_promedio(self):
        self.assertTrue(all(.8 < x < 1.25 for x in self.E.nivel("p", 1, 1, self.t)))

    def test_aprende_sin_adelantarse(self):
        antes = self.E.nivel("b", 7, 3, self.t)
        g = dict(lg=132, temp=2026, dia=self.t, hora="x", l=674, v=678, est=4710, cl=9, cv=8, inn=9, b=[["h", 7, 300, 40, 2, 10, 9, 5, 8]], p=[["h", 8, 1, 20, 9, 1, 0, 2, 3], ["h", 9, 2, 12, 3, 1, 0, 0, 2]])
        env = self.E.ambiente(132)
        self.E.aprende(g)
        self.assertGreater(self.E.nivel("b", 7, 3, self.t)[2], antes[2] * 1.3)
        self.assertEqual(self.E.ambiente(132), env)           # las carreras de hoy cuentan desde mañana
        self.E.cierra_dia(132, self.t + 1)
        self.assertGreater(self.E.ambiente(132), env)
        self.assertEqual(self.E.bull[674][-1][:2], [self.t, 12])

    def test_marcadores(self):
        ml, mv = K.cuadrar(.61, 9.4, 3.3)
        P = K.marcadores(ml, mv, 3.3)
        self.assertAlmostEqual(sum(P.values()), 1, 6)
        self.assertAlmostEqual(sum(p for (i, j), p in P.items() if i > j), .61, 2)
        self.assertEqual(sum(p for (i, j), p in P.items() if i == j), 0)      # nunca queda empatado
        self.assertTrue(.3 < K.over(P, 9.5) < .55 and K.over(P, 7.5) > K.over(P, 9.5))

    def test_senal(self):
        tb = {"ml": [2.3, None, 1.6], "tot": [{"linea": 9.5, "o": 1.87, "u": 1.87}]}
        o = {"p": .55, "ml": 5., "mv": 4.5}
        for liga in K.LIGAS.values():
            ms, pf = K.mercados(liga, o, tb, 3.3)
            f = {(m["mercado"], m["lado"]): m for m in ms}
            self.assertTrue(f["moneyline", "local"]["p_mercado"] < pf < .55)
            self.assertAlmostEqual(f["moneyline", "local"]["ev_mezcla"], pf * 2.3 - 1, 3)
            self.assertEqual(f["total", "over"]["ev_mezcla"] is not None, liga in K.CON_TOTAL)
        self.assertEqual(len(K.mercados("LIDOM", o, None, 3.3)[0]), 2)   # sin cuotas: solo el ganador

    def test_corrida_de_punta_a_punta(self):
        def api(u):
            if "schedule" in u and "leagueId=131" in u and "startDate=2027-01-02" in u:
                eq = lambda i, n: {"team": {"id": i, "name": n}}  # noqa: E731
                return {"dates": [{"date": "2027-01-02", "games": [
                    {"gamePk": 1, "gameDate": "2027-01-02T23:30:00Z", "officialDate": "2027-01-02", "status": {"abstractGameState": "Preview"}, "venue": {"id": 3054}, "teams": {"home": eq(669, "Estrellas Orientales"), "away": eq(671, "Leones del Escogido")}},
                    {"gamePk": 2, "gameDate": "2027-01-02T23:30:00Z", "status": {"abstractGameState": "Preview"}, "venue": {"id": 3049}, "teams": {"home": eq(1, "To Be Determined"), "away": eq(2, "To Be Determined")}}]}]}
            return {"dates": []} if "schedule" in u else {"stats": []}
        with tempfile.TemporaryDirectory() as d, mock.patch.multiple(K, CAJAS=os.path.join(d, "c", "x.json"), PREVIA=os.path.join(d, "p.json"), SENAL=os.path.join(d, "s.json")):
            self.assertTrue(K.correr({}, date(2027, 1, 2), api))
            p = json.load(open(K.PREVIA))["juegos"]
            self.assertEqual((list(p), p["1"]["abr"], json.load(open(K.SENAL))["juegos"]), (["1"], False, {}))
            r = {"1": {"sp_id": [5, 6], "sp_local": "A", "sp_visita": "B", "tb_ultima": {"t": "x", "ml": [1.8, None, 1.9]}}}
            self.assertTrue(K.correr(r, date(2027, 1, 2), api))
            s = json.load(open(K.SENAL))["juegos"]["1"]
            self.assertEqual((s["liga"], s["sp_local"], len(s["mercados"])), ("LIDOM", "A", 2))
            self.assertFalse(K.correr(r, date(2027, 1, 2), api))      # nada nuevo: no se vuelve a publicar


    def test_las_tres_ligas_y_ninguna_arrastra_a_otra(self):
        self.assertEqual({v: k for k, v in K.LIGAS.items()}, {d: x["id"] for d, x in B.LIGAS.items()})
        eq = lambda i, n: {"team": {"id": i, "name": n}}  # noqa: E731
        g = lambda pk, a, b, **x: {"gamePk": pk, "gameDate": "2027-01-02T23:00:00Z", "officialDate": "2027-01-02", "status": {"abstractGameState": "Preview"}, "venue": {"id": 1}, "teams": {"home": a, "away": b}, **x}  # noqa: E731
        J = {135: [g(1, eq(695, "Leones del Caracas"), eq(696, "Tiburones de La Guaira")), g(2, eq(692, "Cardenales de Lara"), eq(699, "Tigres de Aragua"))],
             131: [g(3, eq(669, "Estrellas Orientales"), eq(672, "Leones del Escogido"))]}
        mala, rotas = [], []

        def api(u):
            if "schedule" not in u:
                return {"stats": []}
            lg = int(re.search(r"leagueId=(\d+)", u)[1])
            if lg in mala:
                raise OSError("no contesta")
            return {"dates": [{"date": "2027-01-02", "games": [dict(x, venue=None, scheduledInnings="x") if x["gamePk"] in rotas else x for x in J.get(lg, [])]}] if "startDate=2027-01-02&endDate=2027-01-04" in u else []}
        r = {"1": {"sp_id": [5, 6], "sp_local": "A", "sp_visita": "B", "tb_ultima": {"t": "x", "ml": [1.8, None, 1.9], "tot": [{"linea": 10.5, "o": 1.87, "u": 1.83}]}}}
        with tempfile.TemporaryDirectory() as d, mock.patch.multiple(K, CAJAS=os.path.join(d, "c", "x.json"), PREVIA=os.path.join(d, "p.json"), SENAL=os.path.join(d, "s.json")):
            leer = lambda: set(json.load(open(K.PREVIA))["juegos"])  # noqa: E731
            K.correr(r, date(2027, 1, 2), api)
            s = json.load(open(K.SENAL))["juegos"]["1"]
            self.assertEqual((leer(), s["liga"], len(s["mercados"]), all(m["ev_mezcla"] is not None for m in s["mercados"])), ({"1", "2", "3"}, "LVBP", 4, True))
            rotas.append(2)                                        # un juego con datos raros: los demás siguen
            K.correr(r, date(2027, 1, 2), api)
            self.assertEqual(leer(), {"1", "3"})
            rotas.clear(); K.correr(r, date(2027, 1, 2), api); mala.append(131)      # noqa: E702  una liga que no contesta conserva su previa
            K.correr(r, date(2027, 1, 2), api)
            self.assertEqual(leer(), {"1", "2", "3"})


class Nombres(unittest.TestCase):
    def test_el_apodo_no_basta(self):
        xs = list(B.SEDE)
        self.assertEqual([(a, b) for a in xs for b in xs if a < b and B.mismo(a, b)], [])
        self.assertTrue(B.mismo("Águilas Cibaeñas", "Aguilas Cibaenas") and B.nombre("Caneros de los Mochis") == "Cañeros de Los Mochis" and B.nombre("Aguilas del Zulia") == "Aguilas del Zulia")
        self.assertEqual({B.liga_de(n) for n in xs}, set(B.DEPS))
        self.assertEqual({n for n in xs if B.liga_de(n) != "LVBP"}, set(B.ESCUDOS))
        self.assertEqual(set(B.ESCUDOS), set(B.COLORES))

    def test_triunfobet_no_cruza_ligas(self):
        ini = "2027-01-03T00:00:00+00:00"
        ev = lambda i, a, b: {"id": i, "dep": "Béisbol", "torneo": "x", "pais": "y", "inicio": ini, "local": a, "visita": b}  # noqa: E731
        es = [ev(1, "Tigres de Aragua", "Leones Del Caracas"), ev(2, "Leones Del Escogido", "Tigres Del Licey")]
        j = {"deporte": "LIDOM", "local": "Tigres del Licey", "visita": "Leones del Escogido", "inicio": ini}
        e, inv = TB.buscar(j, es)
        self.assertEqual((e["id"], inv), (2, True))
        self.assertIsNone(TB.buscar(j, es[:1])[0])

    def test_kalshi_no_cruza_ligas(self):
        e = [{"ev": "x", "serie": "KXLVBPGAME", "occ": "2027-01-03T03:00:00Z", "lados": [{"n": n, "empate": False, "p": .5} for n in ("Leones del Caracas", "Tigres de Aragua")]}]
        bien = [dict(e[0], serie="KXLIDOMGAME", lados=[{"n": n, "empate": False, "p": .5} for n in ("Leones del Escogido", "Tigres del Licey")])]
        j = {"deporte": "LIDOM", "local": "Leones del Escogido", "visita": "Tigres del Licey", "inicio": "2027-01-03T00:00:00+00:00"}
        self.assertEqual(kalshi.series_de([j]), ["KXLIDOMGAME"])
        self.assertIsNone(kalshi.emparejar(j, e))
        self.assertIsNotNone(kalshi.emparejar(j, bien))


class Series(unittest.TestCase):
    def test_playoffs_de_mexico(self):
        g = lambda h, a, x, y, t="D", s="F": {"gameType": t, "gameDate": "2027-01-02T20:00Z", "status": {"codedGameState": s}, "teams": {"home": {"team": {"name": h}, "score": x}, "away": {"team": {"name": a}, "score": y}}}  # noqa: E731
        n, m = "Naranjeros de Hermosillo", "Venados de Mazatlan"
        d = {"dates": [{"games": [g(n, m, 5, 2), g(n, m, 1, 3), g(m, n, 2, 4), g(n, m, None, None, s="S"), g("To Be Determined", m, None, None, "L", "S")]}]}
        t, = T.series(d, lambda n: None, T.SERIES["LMP"])
        self.assertEqual((t["nombre"], t["filas"]), ("Primera ronda", [["Naranjeros", None, None, "2-1", "Venados", "+3"], ["Venados", None, None, "1-2", "Naranjeros", "-3"]]))

    def test_tabla_con_series_arriba(self):
        st = {"records": [{"teamRecords": [{"team": {"name": n}, "wins": 40 - i, "losses": 28 + i, "leagueRank": str(i + 1)} for i, n in enumerate(("Naranjeros de Hermosillo", "Mayos de Navojoa", "Venados de Mazatlan"))]}]}
        x = T.lvbp(lambda u: {} if "schedule" in u else st, datetime(2027, 1, 2, tzinfo=timezone.utc), liga="LMP")
        self.assertEqual([f[2] for f in x[0]["filas"]], ["b", None, "b"])      # pasan por puntos, no por récord


class Pagina(unittest.TestCase):
    def test_todo_lo_de_la_lvbp_vale_para_las_tres(self):
        a = open(os.path.join(RAIZ, "app.js"), encoding="utf-8").read()
        self.assertEqual(re.findall(r"(?:deporte|\bdep) [!=]== 'LVBP'", a), [])
        h = open(os.path.join(RAIZ, "index.html"), encoding="utf-8").read()
        for d in B.DEPS:
            self.assertIn(f'data-dep="{d}"', h)
            self.assertTrue(os.path.exists(os.path.join(RAIZ, "iconos", "ligas", d.lower() + ".png")), d)
        for n in B.SEDE:
            self.assertRegex(a, rf"[ {{]{B.llano(n.split()[-1]).title()}: '", n)     # su estadio
        lista = {x[0] for x in re.findall(r"'([^']+)': \['([^']+)', '([^']+)', (?:\d+|null)", a)}
        for pq in re.findall(r"'([^']+)'", a[a.index("const PARQUE_DE = "):a.index("// por la última palabra")]):
            self.assertIn(pq, lista)


if __name__ == "__main__":
    unittest.main()
