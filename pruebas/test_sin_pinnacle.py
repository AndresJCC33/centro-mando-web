"""28-dic: Capitals–Oilers no salía en la página porque Pinnacle no lo había abierto (Edmonton jugó anoche) y los juegos entraban solo con su precio.
Ahora entran con la línea de DraftKings, informativos; los picks siguen dependiendo solo de Pinnacle."""
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "herramientas"))
import analisis_juego as A  # noqa: E402
import dias as DI  # noqa: E402
import emparejar as E  # noqa: E402
import historial_motor as HM  # noqa: E402
import motores_eeuu as ME  # noqa: E402
import pick_dale as D  # noqa: E402
import pin_fresco as PF  # noqa: E402

CCS = timezone(timedelta(hours=-4))
iso = lambda t: t.astimezone(CCS).isoformat(timespec="minutes")  # noqa: E731
z = lambda t: t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")  # noqa: E731


class Base(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = self.t.name
        self.addCleanup(self.t.cleanup)
        self.ahora = datetime.now(timezone.utc)
        self.ini = (self.ahora + timedelta(hours=5)).replace(minute=0, second=0, microsecond=0)
        e = lambda i, dep, l, v, tl, tv, h=0, p=.5883, **k: dict({"id": i, "deporte": dep, "estado": "pre", "inicio": z(self.ini + timedelta(hours=h)), "local": l, "visita": v, "tl": tl, "tv": tv,  # noqa: E731
                                                                 "p": {"l": p, "v": round(1 - p, 4)}, "hcp": -1.5, "tot": 6.5, "casa": "Draft Kings"}, **k)
        self.pon("mercado", {"juegos": [
            e("15", "NHL", "Washington Capitals", "Edmonton Oilers", "23", "6"), e("17", "NHL", "Winnipeg Jets", "San Jose Sharks", "28", "18", 1),
            e("19", "NHL", "Montreal Canadiens", "Columbus Blue Jackets", "10", "29"), e("20", "NHL", "Dallas Stars", "Utah Mammoth", "9", "129764", estado="in"),
            dict(e("21", "NHL", "Boston Bruins", "Buffalo Sabres", "1", "2"), p=None),
            e("8", "NBA", "Boston Celtics", "Cleveland Cavaliers", "2", "5", p=.81, hcp=-10.5, tot=222.5), e("9", "NBA", "Phoenix Suns", "Golden State Warriors", "21", "9", hcp=-9.5, tot=218.5)]})
        n = lambda dep, l, v, tl, tv: {"deporte": dep, "n_local": l, "n_visita": v, "tl": tl, "tv": tv, "inicio": z(self.ahora - timedelta(days=3))}  # noqa: E731
        self.pon("espn_enlaces", {"1": n("NHL", "Montréal Canadiens", "Dallas Stars", "10", "9"), "2": n("NBA", "Boston Celtics", "LA Clippers", "2", "12")})
        # Pinnacle: Jets–Sharks (a su hora; ESPN lo tenía una hora tarde) y Suns–Warriors
        self.pin = {"NHL": [{"local": "Winnipeg Jets", "visita": "San Jose Sharks", "inicio": iso(self.ini + timedelta(minutes=10))}],
                    "NBA": [{"local": "Phoenix Suns", "visita": "Golden State Warriors", "inicio": iso(self.ini + timedelta(minutes=10)), "tot": {"linea": 218.5}, "hcp": {"linea": -9.5},
                             "lados": [{"nombre": n_, "clave": n_, "p": p_, "mejor": None, "casa": None} for n_, p_ in (("Phoenix Suns", .8), ("Golden State Warriors", .2))]}]}

    def pon(self, n, x):
        with open(os.path.join(self.d, n + ".json"), "w", encoding="utf-8") as f:
            json.dump(x, f)


class Entran(Base):
    def test_los_que_pinnacle_no_abre(self):
        xs = E.solo_draftkings("NHL", self.pin["NHL"], self.ahora, self.d)
        self.assertEqual([(x["local"], x["visita"]) for x in xs], [("Washington Capitals", "Edmonton Oilers"), ("Montréal Canadiens", "Columbus Blue Jackets")])   # con el nombre de la página
        self.assertEqual((xs[0]["inicio"], [q["p"] for q in xs[0]["lados"]], xs[0]["_mercado"]), (iso(self.ini), [.5883, .4117], "DraftKings"))
        self.assertEqual(E.solo_draftkings("NHL", self.pin["NHL"], self.ahora, self.d + "/nada"), [])   # sin archivos no se cae

    def test_la_hora_la_pone_la_liga(self):                   # ESPN tenía Jets–Sharks una hora tarde
        hoy = self.ahora.astimezone(CCS).date()
        x = lambda: [p for p in E.solo_draftkings("NHL", [], self.ahora, self.d) if p["local"] == "Winnipeg Jets"]  # noqa: E731
        juego = {"startTimeUTC": z(self.ini), "homeTeam": {"commonName": {"default": "Jets"}}, "awayTeam": {"commonName": {"default": "Sharks"}}}
        self.assertEqual(x()[0]["inicio"], iso(self.ini + timedelta(hours=1)))
        with mock.patch.object(ME, "bajar", lambda u, **k: json.dumps({"gameWeek": [{"games": [juego]}]}).encode()):
            self.assertEqual(ME.con_hora_nhl(x(), hoy)[0]["inicio"], iso(self.ini))
        with mock.patch.object(ME, "bajar", mock.Mock(side_effect=OSError)), mock.patch.object(ME, "AVISOS", []):
            self.assertEqual(ME.con_hora_nhl(x(), hoy)[0]["inicio"], iso(self.ini + timedelta(hours=1)))   # la liga no contesta: queda la de ESPN

    def test_tarjeta_nhl_sin_valor_ni_pick(self):
        j = {"local": "Washington Capitals", "visita": "Edmonton Oilers", "inicio": iso(self.ini), "p_motor": .55, "p_mercado": .5883, "p_final": .5883, "pts_local": 3.2, "pts_visita": 2.9, "lados": [], "mercado": "DraftKings"}
        self.pon("motores_eeuu", {"deportes": {"NHL": {"juegos": [j, dict(j, local="Winnipeg Jets", visita="San Jose Sharks", mercado=None)]}}})
        with mock.patch.object(A, "DATOS", self.d), mock.patch.object(A, "PRE", {}):
            g, normal = A.nhl(self.ahora.astimezone(CCS).date())
        self.assertEqual(g["id"], f"NHL|Washington|Edmonton|{iso(self.ini)[:10]}")      # el mismo que tendrá con el precio de Pinnacle: no se duplica
        self.assertEqual([f["n"] for f in g["fuentes"]], ["Mercado (DraftKings)", "Motor NHL", "FINAL"])
        self.assertEqual((g["sin_pinnacle"], g["valor"], g["mejor"], g["apostar"], g["razon"]), (True, [], None, False, A.TXT_SIN_ABRIR))
        self.assertIn("según DraftKings", g["pocas"][0])
        self.assertNotIn("Pinnacle", " ".join(g["pocas"]))
        self.assertEqual((normal.get("sin_pinnacle"), normal["fuentes"][0]["n"]), (None, "Mercado"))

    def test_nba_de_madrugada(self):
        self.pon("vitrina", {"tablas": {"previa": {"cols": ["deporte", "fecha", "local", "visitante"], "data": []}}})
        with mock.patch.object(A, "DATOS", self.d), mock.patch.object(A, "PRE", {("NBA", iso(self.ini)[:10]): self.pin["NBA"]}), mock.patch.object(A, "cartelera", lambda f: {}):
            G = {g["cod"][0]: g for g in A.nba(self.ahora.astimezone(CCS).date(), self.ahora)}
        self.assertEqual(set(G), {"BOS", "PHX"})
        self.assertEqual((G["BOS"]["sin_pinnacle"], G["BOS"]["fuentes"][0], G["BOS"]["hcp"]["linea"], G["BOS"]["total"]["linea"]), (True, {"n": "Mercado (DraftKings)", "p": [.81]}, -10.5, 222.5))
        self.assertEqual((G["PHX"].get("sin_pinnacle"), G["PHX"]["fuentes"][0]["n"]), (None, "Mercado"))


class SinGanador(Base):
    """29-dic: en una paliza anunciada Pinnacle no publica ganador y se estima de su hándicap. Con Vanderbilt -48.5 sobre Alcorn St el redondeo daba 1.0:
    un 100 % seguro, que no existe, y el revisor lo marcó. Pasa desde unos 43 puntos (el 21-dic, Florida–Florida A&M con -47.5)."""
    def tarjeta(self, linea, p_local=.5069):
        l, v, ini = "Vanderbilt Commodores", "Alcorn St Braves", iso(self.ini)
        self.pon("motores_eeuu", {"deportes": {"NCAAB": {"juegos": [{"local": l, "visita": v, "inicio": ini, "id_local": 238, "id_visita": 2016, "p_motor": .9, "p_mercado": None, "p_final": .9,
                                                                     "pts_local": 101.4, "pts_visita": 61.0, "lados": []}]}}})
        pre = {("NCAAB", ini[:10]): [{"local": l, "visita": v, "inicio": ini, "lados": [], "hcp": {"linea": linea, "p_local": p_local}}]}
        with mock.patch.object(A, "DATOS", self.d), mock.patch.object(A, "PRE", pre), mock.patch.object(A.fuerza, "aplicar", lambda dep, p, mot, M, T, ids=None: (mot, M, T, None)):
            g, = A.ncaab(self.ahora.astimezone(CCS).date())
        self.assertEqual([f["n"] for f in g["fuentes"]], ["Mercado (≈ por hándicap)", "Motor NCAAB", "FINAL"])
        return g

    def test_ningun_juego_es_seguro(self):
        for linea in (-48.5, -43, 43, 48.5, 70):
            p, = self.tarjeta(linea)["fuentes"][0]["p"]
            self.assertTrue(0 < p < 1, f"{linea:+g}: {p}")
            self.assertEqual(p > .5, linea < 0)
        g = self.tarjeta(-48.5)
        self.assertEqual((g["fuentes"][1]["p"], g["fuentes"][2]["p"], g["apostar"]), ([.9], [.9], False))      # solo se muestra: no toca FINAL ni da pick

    def test_los_demas_quedan_igual(self):
        for linea, p in ((-39.5, .9998), (-20, .9668), (-15.5, .9231), (20, .0359)):
            self.assertAlmostEqual(self.tarjeta(linea)["fuentes"][0]["p"][0], p, 4)


class Picks(Base):
    """Que Pinnacle cierre un juego un rato no cambia nada en los picks: es como cuando el juego no venía."""
    def setUp(self):
        super().setUp()
        v = [{"apuesta": "Phoenix Suns gana", "casa": "Bet", "cuota": 2.1, "p": .5, "ev": .05, "mercado_ok": True, "meta": {"m": "ml", "lado": "l"}}]
        self.g = {"id": "NBA|PHX|GSW|x", "deporte": "NBA", "liga": "NBA", "inicio": iso(self.ini), "local": "Phoenix Suns", "visita": "Golden State Warriors", "valor": v, "mejor": v[0], "apostar": True, "razon": "",
                  "fuentes": [{"n": "Mercado", "p": [.5]}, {"n": "FINAL", "p": [.5]}], "pocas": ["Gana Phoenix Suns con 50% según Pinnacle."], "pin_t": {"ml": iso(self.ahora)}}
        self.dk = json.loads(json.dumps(self.g))
        A.informativo(self.dk, "Draft Kings", A.TXT_SIN_ABRIR)

    def test_ctf_espera_90_minutos(self):
        with mock.patch.multiple(D, DATOS=self.d, SALIDA=os.path.join(self.d, "pick_dale.json"), PROPS=self.d):
            def h(g, n):
                self.pon("juegos_analisis", {"juegos": [g]})
                D.correr(self.ahora + timedelta(minutes=n))
                return json.load(open(D.SALIDA, encoding="utf-8"))["hist"]["NBA|PHX|GSW|x|Phoenix Suns gana"]
            self.assertEqual(h(self.g, 0)["estado"], "vivo")
            self.assertEqual(h(self.dk, 15)["estado"], "vivo")
            self.assertEqual(h(self.g, 30)["estado"], "vivo")
            self.assertEqual(h(self.dk, 45)["estado"], "vivo")
            self.assertIn("hora y media", h(self.dk, 140)["motivo"])

    def test_verde_no_nace_ni_se_cae(self):
        with mock.patch.object(A, "HIST", os.path.join(self.d, "h.json")), mock.patch.object(A, "Resultados", lambda: None):
            self.assertEqual([p["estado"] for p in A.picks_historial([self.g], self.ahora)], ["vivo"])
            self.assertEqual([p["estado"] for p in A.picks_historial([self.dk], self.ahora)], ["vivo"])

    def test_no_se_piden_precios(self):
        self.assertTrue(PF._por_empezar(self.g, self.ahora))
        self.assertFalse(PF._por_empezar(self.dk, self.ahora))

    def test_la_foto_con_pinnacle_vale_mas(self):
        r, nada = os.path.join(self.d, "a.json"), type("R", (), {"buscar": lambda *a: None, "buscar_exacto": lambda *a: None})()
        f = lambda g: HM.actualizar([g], self.ahora, nada, None, r)  # noqa: E731
        self.assertEqual(f(self.dk)[0]["pm"], None)
        json.dump({"juegos": f(self.g)}, open(r, "w"))
        self.assertEqual(f(self.dk)[0]["pm"], [.5])

    def test_ayer_guarda_la_de_pinnacle(self):
        with mock.patch.multiple(DI, DATOS=self.d, CARPETA=os.path.join(self.d, "dias")):
            for g, h, n in ((self.dk, 40, "Mercado (DraftKings)"), (self.g, 30, "Mercado"), (self.dk, 15, "Mercado")):
                self.pon("juegos_analisis", {"juegos": [g], "generado": iso(self.ahora)})
                DI.correr(self.ini - timedelta(minutes=h))
                self.assertEqual(DI.abrir(iso(self.ini)[:10])["juegos"][g["id"]]["g"]["fuentes"][0]["n"], n)


if __name__ == "__main__":
    unittest.main()
