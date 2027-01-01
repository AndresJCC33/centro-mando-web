"""1-ene-2027 (Andrés): parley recomendado en el Radar, con cuotas de TriunfoBet y fuera del historial."""
import json, os, sys, tempfile, unittest
from datetime import timedelta
RAIZ = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(RAIZ, "herramientas"))
import parley as P  # noqa: E402

T0 = P._ini("2027-01-01T12:00:00-04:00")


def juego(n, cuota, p, mot, horas=5, dep="NBA", act=0, **k):
    g = {"id": f"{dep}|{n}", "deporte": dep, "liga": dep, "inicio": (T0 + timedelta(hours=horas)).isoformat(), "local": f"Local {n}", "visita": f"Visita {n}", "tres": False,
         "fuentes": [{"n": "Mercado", "p": [p]}, {"n": f"Motor {dep}", "p": [mot]}],
         "tb": {"act": (T0 - timedelta(minutes=act)).isoformat(), "op": [{"m": "ml", "lado": "l", "apuesta": f"Local {n} gana", "cuota": cuota, "ev": round(p * cuota - 1, 4), "cmp": "="}]}}
    return {**g, **k}


BUENOS = [juego("A", 1.28, .76, .80), juego("B", 1.22, .80, .81, 6), juego("C", 1.245, .77, .78, 7)]
uno = lambda o, g="Todos", d="2027-01-01": {k["tipo"]: k for k in (o["dias"].get(d) or {}).get(g, [])}


class Parley(unittest.TestCase):
    def test_arma_con_lo_que_cumple(self):
        k = uno(P.calcular([dict(g, tb=dict(g["tb"], act=(T0 - timedelta(minutes=10)).isoformat())) for g in BUENOS], {}, T0))["probable"]
        self.assertEqual([x["juego"] for x in k["juegos"]], ["NBA|A", "NBA|B"])
        self.assertEqual(k["act"], "2027-01-01T11:50:00-04:00")                       # la hora de las cuotas
        self.assertAlmostEqual(k["cuota"], 1.28 * 1.22, 2); self.assertAlmostEqual(k["p"], .76 * .80, 3)

    def test_lo_que_no_entra(self):
        baja = juego("D", 1.30, .77, .80, bajas_graves={"l": ["Estrella (G): fuera"], "v": []})
        for malo in (baja, juego("D", 1.30, .77, .60), juego("D", 1.18, .77, .80), juego("D", 1.30, .77, .80, dep="NCAAB"), juego("D", 1.30, .77, .80, act=90), juego("D", 1.30, .77, .80, -1)):
            self.assertEqual(P.calcular([BUENOS[0], malo], {}, T0)["dias"], {}, malo["id"])
        rival = dict(baja, bajas_graves={"l": [], "v": ["Otro (G): fuera"]})   # si la baja es del rival, sirve
        self.assertIn("probable", uno(P.calcular([BUENOS[0], rival], {}, T0)))

    def test_no_repite_juego(self):
        g = BUENOS[0]; g = dict(g, tb=dict(g["tb"], op=g["tb"]["op"] * 2))
        self.assertEqual(P.calcular([g], {}, T0)["dias"], {})

    def test_no_cambia_por_poco(self):
        o = P.calcular(BUENOS, {}, T0)
        js = [juego("A", 1.27, .76, .80), BUENOS[1], juego("C", 1.27, .77, .78, 7)]   # C quedó apenas mejor
        k = uno(P.calcular(js, o, T0 + timedelta(minutes=10)))["probable"]
        self.assertEqual([x["juego"] for x in k["juegos"]], ["NBA|A", "NBA|B"]); self.assertEqual(k["juegos"][0]["cuota"], 1.27)
        js = [dict(BUENOS[0], bajas_graves={"l": ["X (G): fuera"], "v": []}), *BUENOS[1:]]   # baja importante: se cambia
        self.assertEqual([x["juego"] for x in uno(P.calcular(js, o, T0))["probable"]["juegos"]], ["NBA|B", "NBA|C"])

    def test_baja_de_ultima_hora(self):
        """1-ene (Andrés): «si Tatum no juega con Boston, ¿igual se actualiza?». También a minutos del juego."""
        o = P.calcular(BUENOS, {}, T0); t = T0 + timedelta(hours=4, minutes=50)
        js = [dict(g, tb=dict(g["tb"], act=t.isoformat())) for g in BUENOS]
        js[0]["bajas_graves"] = {"l": ["Jayson Tatum (clave): fuera"], "v": []}
        k = uno(P.calcular(js, o, t))["probable"]
        self.assertEqual([x["juego"] for x in k["juegos"]], ["NBA|B", "NBA|C"]); self.assertEqual(k["cambio"], "Local A: Jayson Tatum no está")
        self.assertEqual(uno(P.calcular(js, {"dias": {"2027-01-01": {"Todos": [k]}}}, t))["probable"]["cambio"], k["cambio"])

    def test_sin_triunfobet_se_queda(self):
        o = P.calcular(BUENOS, {}, T0)
        self.assertEqual(uno(P.calcular([], o, T0 + timedelta(hours=1))), uno(o))

    def test_empezo_y_se_sigue(self):
        o = P.calcular(BUENOS, {}, T0); t = T0 + timedelta(hours=5, minutes=5)
        js = [dict(g, tb=dict(g["tb"], act=t.isoformat())) for g in BUENOS]
        o = P.calcular(js, o, t, {"NBA|A": (100, 90, False)})
        self.assertEqual([[x.get("r") for x in k["juegos"]] for k in o["empezados"]], [["G", None]])
        self.assertEqual([x["juego"] for x in uno(o)["probable"]["juegos"]], ["NBA|B", "NBA|C"])   # y queda uno nuevo para jugar
        o = P.calcular(js, o, t, {"NBA|A": (100, 90, False), "NBA|B": (80, 99, False)})
        self.assertEqual([[x.get("r") for x in k["juegos"]] for k in o["empezados"]], [["G", "P"]])
        self.assertEqual(P.calcular([], o, t + timedelta(days=2))["empezados"], [])                # no es historial

    def test_no_repite_juegos_de_uno_que_empezo(self):
        """1-ene, 17:31: el mismo juego salía en cuatro tickets. En «Todos», uno nuevo no lleva juegos de otro que ya empezó."""
        xs = [juego("A", 1.28, .76, .80, 1), juego("B", 1.22, .80, .81, 6), juego("C", 1.245, .77, .78, 7), juego("D", 1.27, .76, .78, 8)]
        a = P.calcular(xs[:2], {}, T0); self.assertEqual([x["juego"] for x in uno(a)["probable"]["juegos"]], ["NBA|A", "NBA|B"])
        t1 = T0 + timedelta(hours=2); xs = [dict(g, tb=dict(g["tb"], act=t1.isoformat())) for g in xs]; b = P.calcular(xs, a, t1)
        self.assertEqual(len(b["empezados"]), 1); self.assertEqual({x["juego"] for x in uno(b)["probable"]["juegos"]}, {"NBA|C", "NBA|D"})
        c = P.calcular(xs, b, t1 + timedelta(minutes=10)); self.assertEqual({x["juego"] for x in uno(c)["probable"]["juegos"]}, {"NBA|C", "NBA|D"})

    def test_futbol(self):
        g = {"tres": True, "fuentes": [{"n": "Motor (Poisson)", "p": [.5, .3, .2]}]}
        self.assertAlmostEqual(P._p_motor(g, "dnb", "l"), .5 / .7); self.assertAlmostEqual(P._p_motor(g, "dc", "le"), .8)

    def test_altas_y_handicap(self):
        """1-ene (Andrés): «no solo tiene que ser moneyline, pueden ser altas u otra cosa»."""
        tr = [{"c": "l", "p": .30}, {"c": "vc", "p": .25}, {"c": "push", "p": .05}, {"c": "v", "p": .40}]
        g = {"hcp": {"linea": 4.5, "tramos": tr}, "total": {"linea": 220.5, "over": .55, "under": .45}}
        self.assertAlmostEqual(P._p_motor(g, "hcp", "l", 4.5), .55 / .95); self.assertAlmostEqual(P._p_motor(g, "hcp", "v", 4.5), .40 / .95)
        self.assertIsNone(P._p_motor(g, "hcp", "l", 7.5)); self.assertIsNone(P._p_motor(g, "hcp", "l", None))      # con otra línea no vale
        self.assertAlmostEqual(P._p_motor(g, "tot", "u", 221.5), .45); self.assertIsNone(P._p_motor(g, "tot", "u", 224.5))
        f = {"tres": True, "extras": {"o25": .56, "ambos": .52}}
        self.assertAlmostEqual(P._p_motor(f, "tot", "o", 2.5), .56); self.assertAlmostEqual(P._p_motor(f, "ambos", "no"), .48)
        alta = juego("T", 1.9, .5, .5, total={"linea": 220.5, "over": .55, "under": .45})
        alta["tb"]["op"] = [{"m": "tot", "lado": "o", "linea": 220.5, "apuesta": "Over 220.5", "cuota": 1.94, "ev": -.03, "cmp": "="}]
        k = uno(P.calcular([*BUENOS, alta], {}, T0))["mixto"]
        self.assertIn({"m": "tot", "lado": "o", "linea": 220.5}, [x["meta"] for x in k["juegos"]])
        self.assertNotIn("mixto", uno(P.calcular(BUENOS, {}, T0)))                                              # sin una de esas, no hay mixto
        alta["total"] = {"linea": 220.5, "over": .40, "under": .60}
        self.assertNotIn("mixto", uno(P.calcular([*BUENOS, alta], {}, T0)))                                     # el motor va en contra

    def test_no_toca_el_historial(self):
        d = tempfile.mkdtemp(); json.dump({"juegos": BUENOS}, open(os.path.join(d, "juegos_analisis.json"), "w")); P.correr(T0, d)
        self.assertEqual(sorted(os.listdir(d)), ["juegos_analisis.json", "parley.json"])


if __name__ == "__main__":
    unittest.main()
