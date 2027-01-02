"""El revisor tiene que atrapar las fallas que ya pasaron (cada una con su caso) y no quejarse cuando todo está bien."""
import copy
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "herramientas"))
import ojo as O
import revisor as V

A = datetime(2026, 12, 27, 18, 0, tzinfo=timezone.utc)   # 2:00 pm de Caracas
c = lambda h, m=0, d=27: f"2026-12-{d}T{h:02d}:{m:02d}-04:00"  # noqa: E731
NBA, LV, AY = "NBA|DET|POR|2026-12-27", "LVBP|Tigres|Navegantes|2026-12-27", "NBA|CHI|DET|2026-12-26"


def espn(ev, fecha, estado="pre", a=0, b=0, nom="STATUS_SCHEDULED", odds=(), eq=("", "")):
    s = {"type": {"state": estado, "name": nom, "completed": estado == "post"}}
    return {"id": ev, "date": fecha, "shortName": "X @ Y", "status": s, "competitions": [{"status": s, "odds": list(odds), "competitors": [
        {"homeAway": "home", "score": str(a), "team": {"displayName": eq[0]}}, {"homeAway": "away", "score": str(b), "team": {"displayName": eq[1]}}]}]}


class Caso(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = os.path.join(self.t.name, "datos")
        os.makedirs(os.path.join(self.d, "dias"))
        os.makedirs(os.path.join(self.t.name, "reloj"))
        g = lambda i, dep, ini, fs, **k: dict(id=i, deporte=dep, liga=dep, inicio=ini, local=i.split("|")[1], visita=i.split("|")[2], fuentes=fs, **k)  # noqa: E731
        f = lambda n, *p: {"n": n, "p": list(p)}  # noqa: E731
        tb = lambda u, l, v: {"url": f"x/event/{u}", "op": [{"m": "ml", "lado": "l", "cuota": l}, {"m": "ml", "lado": "v", "cuota": v}]}  # noqa: E731
        self.D = {
            "juegos_analisis": {"generado": c(13, 40), "juegos": [g(NBA, "NBA", c(20), [f("Mercado", .58), f("Motor NBA", .6)], tb=tb(1, 1.65, 2.25), pin_t={"ml": c(12, 46)}),
                                                                 g(LV, "LVBP", c(16), [f("Mercado (TriunfoBet)", .5), f("Motor LVBP", .54)], tb=tb(2, 1.8, 1.9))]},
            "triunfobet": {"generado": c(13, 50), "eventos": [{"id": 1, "ml": [1.65, None, 2.25], "inicio": c(20), "local": "Detroit", "visita": "Portland"},
                                                                       {"id": 2, "ml": [1.8, None, 1.9], "inicio": c(12), "local": "Otro", "visita": "Juego"}]},
            "vivo_enlaces": {"juegos": {NBA: "basketball/nba/10", LV: "mlb/70", AY: "basketball/nba/9"}},
            "precios": {"completa": c(12, 46), "creditos_restantes": "6050"}, "vitrina": {"generado": "2026-12-27 12:48"},
            "reportes": {"generado": c(13, 50), "hora_nba": c(13, 30), "cambios": [], "entregas": []},
            "lvbp_abridores": {"70": {"inicio": "2026-12-27T20:00:00Z", "tb_ultima": 1}}, "caribe_senal": {"juegos": {}},
            "pick_dale": {"generado": c(13, 50), "hist": {}}, "parley": {"generado": c(13, 50)}, "analisis_historial": {"juegos": [{"id": AY, "res": [106, 112]}]}, "marcadores": {"juegos": {}},
            "dias/2026-12-26": {"juegos": {AY: {"g": g(AY, "NBA", c(20, d=26), [])}}}, "dias/2026-12-27": {"juegos": {}},
        }
        for n in ("mercado", "jugadores", "alineaciones", "tabla", "dk_splits", "motores_eeuu"):
            self.D[n] = {"generado": c(13, 30)}
        self.E = {("basketball/nba", 26): [espn("9", "2026-12-27T00:00Z", "post", 106, 112, "STATUS_FINAL")], ("basketball/nba", 27): [espn("10", "2026-12-28T00:00Z")]}
        self.box = {"home": {}, "away": {}}
        self.st = {"abstractGameState": "Preview", "detailedState": "Scheduled"}
        self.sitio, self.nhl = c(13, 50), {}
        self.antes, self.min, self.vence = {}, 1880, datetime(2027, 3, 1, tzinfo=timezone.utc)
        for n, k in V.HISTORIALES.items():
            self.D.setdefault(n, {}).setdefault(k, [])
        self.gh = lambda ruta, repo=None, cuerpo=None: ({"workflow_runs": [{"id": 1, "status": "completed", "conclusion": "success", "created_at": c(13, 50)}, {"id": 2, "status": "in_progress", "conclusion": None, "created_at": c(11)}]}
                                                        if "/runs?" in ruta else {"jobs": [{"id": 5}]} if ruta.endswith("/jobs") else [])

    def tearDown(self):
        self.t.cleanup()

    def bajar(self, u, *a):
        if "espn" in u:
            r, q = u.split("/sports/")[1].split("/scoreboard?dates=")
            return {"events": [e for (rr, _), es in self.E.items() if rr == r for e in es if f"{V.T(e['date']) - timedelta(hours=5):%Y%m%d}" == q[:8]]}   # por día del Este, como ESPN
        if "nhle.com" in u:
            if self.nhl is None:
                raise OSError
            return self.nhl
        if "schedule" in u:
            return {"dates": [{"games": [{"gamePk": 70, "gameDate": "2026-12-27T20:00:00Z", "status": self.st, "teams": {"home": {"team": {"name": "Tigres de Aragua"}}, "away": {"team": {"name": "Navegantes del Magallanes"}}}}]}]} if "2026-12-27" in u and "leagueId=135" in u else {}
        if "feed/live" in u:
            return {"liveData": {"boxscore": {"teams": self.box}}, "gameData": {"players": {"ID1": {"fullName": "Connor Curlis"}, "ID2": {"fullName": "Ricardo Sánchez"}}}}
        if "ojo.json" in u:
            return {"generado": c(12), "mirado": "x", "fallas": []}
        return {"generado": self.sitio, "t": c(13, 55)}

    def corre(self, *solo):
        for n, x in self.D.items():
            json.dump(x, open(os.path.join(self.d, n + ".json"), "w"))
        open(os.path.join(self.t.name, "reloj", "index.html"), "w").write(f'<html data-g="{int(A.timestamp()) - 600}">')
        m = V.Mundo(A, self.d, self.bajar, self.gh)
        m.antes, m.minutos, m.vence = self.antes, lambda: self.min, lambda: self.vence
        self.puntos, self.fallas = V.revisar(m, [r for r in V.REVISIONES if not solo or r[0] in solo])
        return [f["id"].split("|")[0] for f in self.fallas]

    def test_todo_bien(self):
        self.assertEqual(self.corre(), [])

    def test_abridores_publicados_y_no_leidos(self):          # 26-dic: Tigres–Magallanes, «calentando»
        self.box = {"home": {"pitchers": [1]}, "away": {"pitchers": [2]}}
        self.st = {"abstractGameState": "Live", "detailedState": "Warmup"}
        self.assertEqual(self.corre("lvbp"), ["lvbp_abr"])
        r = self.D["lvbp_abridores"]["70"]
        r.update(sp_local="Connor Curlis", sp_visita="Ricardo Sánchez", visto="2026-12-27T13:20")
        self.assertEqual(self.corre("lvbp"), ["lvbp_senal"])   # leídos, pero el motor no corrió con ellos
        self.D["caribe_senal"]["juegos"]["70"] = {"generado": c(13, 24)}
        self.assertEqual(self.corre("lvbp"), ["lvbp_pag"])     # corrió, pero la página no lo muestra
        self.D["juegos_analisis"]["juegos"][1]["abr"] = {"l": 1}
        self.assertEqual(self.corre("lvbp"), [])

    def test_empezo_sin_abridores(self):
        self.st = {"abstractGameState": "Live", "detailedState": "In Progress"}
        self.assertEqual(self.corre("lvbp"), ["lvbp_perdido"])

    def test_motor_anterior_a_la_baja(self):                  # 26-dic: Cunningham y McCollum
        self.D["reportes"]["entregas"] = [{"t": c(13), "juego": "NBA|Detroit Pistons|Portland Trail Blazers|2026-12-28T00:00Z", "nombre": "Cade Cunningham", "de": "Sin reporte", "a": "Fuera"}]
        self.assertEqual(self.corre("bajas"), ["nba_motor"])
        self.D["vitrina"]["generado"] = "2026-12-27 13:20"
        self.assertEqual(self.corre("bajas"), [])

    def test_resultado_que_falta_o_no_es(self):               # 26-dic: «Ayer» sin final
        self.D["analisis_historial"]["juegos"] = []
        self.assertEqual(self.corre("resultados"), ["final"])
        self.D["analisis_historial"]["juegos"] = [{"id": AY, "res": [106, 110]}]
        self.assertEqual(self.corre("resultados"), ["marca"])

    def test_juego_que_falta_o_a_otra_hora(self):
        self.E[("basketball/nba", 27)].append(espn("11", "2026-12-27T20:30Z"))
        self.E[("basketball/nba", 27)][0]["date"] = "2026-12-28T01:00Z"
        self.assertEqual(sorted(self.corre("calendario")), ["falta", "hora"])

    def test_juego_que_nadie_ha_abierto(self):                # 28-dic: Oilers–Capitals; el revisor pedía precios (con créditos) cada 75 min
        self.D["precios"]["completa"] = c(11)
        x = espn("11", "2026-12-27T23:00Z")
        self.E[("basketball/nba", 27)].append(x)
        self.assertEqual(self.corre("calendario"), [])        # ni DraftKings lo tiene y faltan 5 horas
        self.assertIn("1 sin cuotas", self.puntos[0]["t"])
        x["competitions"][0]["odds"] = [{"details": "X -3"}]  # ya tiene línea: tiene que entrar, sin gastar créditos
        self.assertEqual((self.corre("calendario"), self.fallas[0]["wf"]), (["por_entrar"], "mercado.yml"))
        self.D["mercado"]["juegos"] = [{"id": "11"}]
        self.assertEqual((self.corre("calendario"), self.fallas[0]["wf"]), (["por_entrar"], "motores_eeuu.yml"))
        x["competitions"][0]["competitors"][0]["team"]["displayName"], x["competitions"][0]["competitors"][1]["team"]["displayName"] = "Phoenix Suns", "Golden State Warriors"
        self.D["juegos_analisis"]["juegos"].append({"id": "s", "deporte": "NBA", "local": "Phoenix Suns", "visita": "Golden State Warriors", "inicio": c(19, 10), "fuentes": []})
        self.assertEqual(self.corre("calendario"), [])        # ya está en la página; su enlace se escribe un rato después

    def test_espn_con_la_hora_mala(self):                     # 28-dic: Jets–Sharks a las 8; ESPN decía 9
        self.E[("hockey/nhl", 27)] = [espn("17", "2026-12-28T01:00Z", eq=("Winnipeg Jets", "San Jose Sharks"))]
        self.D["juegos_analisis"]["juegos"].append({"id": "j", "deporte": "NHL", "local": "Winnipeg Jets", "visita": "San Jose Sharks", "inicio": c(20, 10), "fuentes": []})
        self.D["vivo_enlaces"]["juegos"]["j"] = "hockey/nhl/17"
        liga = lambda h: {"gameWeek": [{"games": [{"startTimeUTC": h, "homeTeam": {"commonName": {"default": "Jets"}}, "awayTeam": {"commonName": {"default": "Sharks"}}}]}]}  # noqa: E731
        self.nhl = liga("2026-12-28T00:00:00Z")
        self.assertEqual(self.corre("calendario"), [])
        self.nhl = liga("2026-12-28T01:00:00Z")               # la liga le da la razón a ESPN: la página está mal
        self.assertEqual(self.corre("calendario"), ["hora"])
        self.nhl = None                                       # la liga no contesta: queda lo que diga ESPN
        self.assertEqual(self.corre("calendario"), ["hora"])
        self.D["juegos_analisis"]["juegos"][-1]["inicio"] = c(21)   # la página copió la hora mala de ESPN: también se nota
        self.nhl = liga("2026-12-28T00:00:00Z")
        self.assertEqual(self.corre("calendario"), ["hora"])

    def test_motor_vacio_o_de_ayer(self):
        self.D["juegos_analisis"]["juegos"][0]["fuentes"].pop()
        self.D["vitrina"]["generado"] = "2026-12-26 21:00"
        self.assertEqual(sorted(self.corre("motores")), ["motor", "vitrina"])

    def test_probabilidad_imposible(self):                   # 29-dic: Vanderbilt–Alcorn St, «Mercado ≈» en 1.0
        f = self.D["juegos_analisis"]["juegos"][0]["fuentes"]
        for p, mal in (([1.0], ["prob"]), ([0.0], ["prob"]), ([None], ["prob"]), ([57.0], ["prob"]), ([.9999], []), ([.5, .3, .1], ["prob"]), ([.5, .3, .2], [])):
            f[0]["p"] = p
            self.assertEqual(self.corre("motores"), mal, p)

    def test_sin_minutos_se_dice_pero_no_es_falla(self):      # fin de mes: lo que queda es para la mañana
        self.D["juegos_analisis"]["juegos"][0]["fuentes"].pop()
        self.D["reportes"]["entregas"] = [{"t": c(13), "juego": "NBA|Detroit Pistons|Portland Trail Blazers|2026-12-28T00:00Z", "nombre": "Cade Cunningham", "de": "Sin reporte", "a": "Fuera"}]
        self.assertEqual(self.corre("motores", "bajas"), ["motor", "nba_motor"])
        self.min = 1990
        self.assertEqual(self.corre("motores", "bajas", "creditos"), ["sin_minutos"] * 3)
        d = {}
        for k in range(6):
            d = V.sumar(d, copy.deepcopy(self.puntos), copy.deepcopy(self.fallas), A + timedelta(hours=k))
        self.assertEqual((d["ok"], d["puntos"][0]["e"]), (True, "mira"))

    def test_cuota_en_vivo_vieja_o_ausente(self):             # 9-dic: la Champions entró con cuotas de 155
        g = self.D["juegos_analisis"]["juegos"]
        g[0]["tb"]["op"][0]["cuota"], g[0]["tb"]["op"][1]["cuota"] = 1.05, 12
        g[1]["tb"] = None
        g[1]["inicio"], g[0]["inicio"] = c(16), c(20)
        self.assertEqual(sorted(self.corre("cuotas")), ["tb_rara", "tb_vieja"])   # si la casa no lo ofrece, no es falla
        self.D["triunfobet"]["eventos"].append({"id": 3, "ml": [1.8, None, 1.9], "inicio": "2026-12-27T20:00+00:00", "local": "TIGRES de Aragua", "visita": "Navegantes Del Magallanes"})
        self.assertEqual(sorted(self.corre("cuotas")), ["sin_tb", "tb_rara", "tb_vieja"])

    def test_picks(self):
        self.D["pick_dale"]["hist"] = {"a": {"id": "a", "estado": "vivo", "apuesta": "x", "inicio": c(13), "resultado": "PENDIENTE", "juego": "z"},
                                       "b": {"id": "b", "estado": "jugado", "apuesta": "y", "inicio": c(20, d=26), "resultado": "PENDIENTE", "juego": AY}}
        self.assertEqual(sorted(self.corre("picks")), ["pick_cal", "pick_emp"])

    def test_datos_parados_y_pagina_atascada(self):
        self.D["jugadores"]["generado"], self.D["precios"]["completa"], self.sitio = c(9), c(8), c(12)
        self.assertEqual(sorted(self.corre("datos", "pagina")), ["jugadores", "pages", "precios"])

    def test_paso_roto_en_una_corrida_verde(self):
        g = self.gh
        self.gh = lambda ruta, repo=None, cuerpo=None: [{"annotation_level": "failure"}] if "annotations" in ruta else g(ruta)
        self.assertIn("paso", self.corre("procesos"))

    def test_no_poder_mirar_no_es_estar_bien(self):
        def cae(*a):
            raise OSError
        self.bajar = cae
        self.assertEqual(self.corre("lvbp", "calendario"), ["sin_revisar", "sin_revisar"])

    def test_motor_caido_es_urgente(self):                    # 27-dic: el doble juego tumbó el motor LVBP a 40 minutos de empezar
        g = self.gh
        self.gh = lambda ruta, repo=None, cuerpo=None: {"workflow_runs": [{"id": 1, "status": "completed", "conclusion": "failure", "created_at": c(13, 50)}]} if "nba_bajas" in ruta else g(ruta, repo)
        self.assertIn("motor_caido", self.corre("procesos"))
        d = V.sumar({}, [{"k": "procesos", "n": "", "t": ""}], [{"id": "motor_caido|nba_bajas.yml", "k": "procesos", "txt": "", "wf": None}], A)
        self.assertFalse(d["ok"])      # firme a la primera

    def test_memoria(self):
        f = lambda: [{"id": "final|x", "k": "resultados", "txt": "t", "wf": "tb_rapido.yml"}]  # noqa: E731
        p = lambda: [{"k": "resultados", "n": "Resultados", "t": ""}]  # noqa: E731
        a = V.sumar({}, p(), f(), A)
        self.assertEqual((a["ok"], a["puntos"][0]["e"]), (True, "mira"))         # la primera vez se repara y se vuelve a mirar
        self.assertTrue(V.sumar(copy.deepcopy(a), p(), f(), A + timedelta(minutes=5))["ok"])      # dos vueltas seguidas en 5 min: todavía no
        b = V.sumar(copy.deepcopy(a), p(), f(), A + timedelta(minutes=25))
        self.assertEqual((b["ok"], b["puntos"][0]["e"], b["fallas"][0]["desde"]), (False, "mal", a["generado"]))
        z = V.sumar(copy.deepcopy(b), p(), [], A + timedelta(minutes=40))
        self.assertEqual((z["ok"], len(z["hechas"]), len(z["vueltas"])), (True, 1, 3))

    def test_historial_que_encoge(self):
        self.antes = {"tam": {"analisis_historial": 2764, "picks_historial": 5}}
        self.assertEqual(self.corre("historial"), ["historial"])

    def test_lo_que_se_vence(self):
        self.assertEqual(self.corre("creditos"), [])
        self.D["precios"]["creditos_restantes"], self.min, self.vence = "120", 1998, datetime(2027, 1, 4, tzinfo=timezone.utc)
        self.assertEqual(self.corre("creditos"), ["creditos", "minutos", "permiso"])

    def test_marcha_atras(self):
        roto = lambda: {"fallas": [{"id": "error|x", "txt": "La página dio un error: x"}]}  # noqa: E731
        bien, v = lambda: {"fallas": []}, []  # noqa: E731
        volver = lambda s: v.append(s) or "nuevo"  # noqa: E731
        d = O.decidir(roto(), {"bueno": "A"}, "B", roto, volver)
        self.assertEqual((v, d["bueno"], d["fallas"][-1]["id"]), (["A"], "nuevo", "marcha|B"))
        e = O.decidir(bien(), d, "nuevo", None, volver)                       # ya se ve bien, pero el cambio malo sigue sin corregir
        self.assertEqual([f["id"] for f in e["fallas"]], ["marcha|B"])
        self.assertEqual(O.decidir(bien(), e, "C", None, volver)["fallas"], [])   # corregido
        self.assertEqual(O.decidir(roto(), {"bueno": "B"}, "B", None, volver)["bueno"], "B")   # el código no cambió: no es culpa suya
        self.assertEqual((O.decidir(roto(), {"bueno": "A"}, "B", bien, volver)["bueno"], v), ("B", ["A"]))   # la segunda vez salió bien
        self.assertEqual(O.grave({"fallas": [{"id": "final|x", "txt": ""}, {"id": "error|r", "txt": "La página dio un error: reloj: x"}]}), [])

    def test_repara_una_vez_y_no_atropella(self):
        lanz, viejo = [], [c(13)]
        def gh(ruta, repo=None, cuerpo=None):
            if cuerpo:
                lanz.append(ruta.split("/")[2])
                return {}
            return {"workflow_runs": [{"status": "completed", "created_at": viejo[0]}]}
        d = V.sumar({}, [{"k": "x", "n": "X", "t": ""}], [{"id": str(i), "k": "x", "txt": "", "wf": w} for i, w in enumerate(("mercado.yml", "mercado.yml", None))], A)
        m = V.Mundo(A, self.d, self.bajar, gh)
        V.reparar(m, d)
        self.assertEqual((lanz, d["fallas"][0]["lanzado"], d["fallas"][2]["lanzado"]), (["mercado.yml"], d["generado"], None))
        viejo[0] = c(13, 55)      # corrió hace 5 minutos: se espera
        V.reparar(m, d)
        self.assertEqual(lanz, ["mercado.yml"])

    def test_repara_aunque_github_tenga_una_sin_arrancar(self):   # 28-dic: si es la guardia la que se queda en cola, nadie más la relanza
        lanz, otra = [], {"status": "in_progress", "conclusion": None, "created_at": c(13, 59)}
        def gh(ruta, repo=None, cuerpo=None):
            if cuerpo:
                lanz.append(ruta.split("/")[2])
                return {}
            return {"workflow_runs": [otra] if ruta.startswith("actions/runs?") else [{"status": "queued", "created_at": c(13, 40)}, {"status": "completed", "created_at": c(8)}]}
        d = V.sumar({}, [{"k": "x", "n": "X", "t": ""}], [{"id": "guardia", "k": "x", "txt": "", "wf": "guardia.yml"}], A)
        V.reparar(V.Mundo(A, self.d, self.bajar, gh), d)
        self.assertEqual(lanz, ["guardia.yml"])
        otra["created_at"] = c(13, 30)      # nada ha arrancado después: se espera
        V.reparar(V.Mundo(A, self.d, self.bajar, gh), d)
        self.assertEqual(lanz, ["guardia.yml"])

    def test_pantalla(self):
        self.corre("datos")
        m = V.Mundo(A, self.d, self.bajar, self.gh)
        of = {"basketball/nba/9": (106, 112, False)}
        k = lambda txt, marc, i=AY: [x[0].split("|")[0] for x in O.comparar(m, [(i, txt, marc)], of)]  # noqa: E731
        self.assertEqual(k("8:00 pm CHI 106 DET 112 Final", ["106", "112"]), [])
        self.assertEqual(k("8:00 pm CHI DET Ya empezó", []), ["final"])
        self.assertEqual(k("CHI DET Final", ["100", "112"]), ["marca"])
        self.assertEqual(k("DET POR Final", ["1", "2"], NBA), ["antes"])

    def test_universitario_que_no_es_destacado(self):         # 28-dic: Old Dominion–Charleston Southern; sin su grupo, ESPN da solo los destacados
        i, ruta, todo = "NCAAB|Old Dominion|Charleston Southern|2026-12-27", "basketball/mens-college-basketball", self.bajar
        self.E[(ruta, 27)] = [espn("30", "2026-12-27T17:00Z", "post", 84, 83, "STATUS_FINAL")]
        self.bajar = lambda u, *a: {"events": []} if ruta in u and "groups=50" not in u else todo(u, *a)
        self.D["juegos_analisis"]["juegos"].append({"id": i, "deporte": "NCAAB", "local": "Old Dominion", "visita": "Charleston Southern", "inicio": c(13), "fuentes": []})
        self.D["vivo_enlaces"]["juegos"][i] = ruta + "/30"
        self.assertEqual(self.corre("resultados"), ["final"])   # la página no lo sabe: antes ni se miraba
        self.D["analisis_historial"]["juegos"].append({"id": i, "res": [84, 83]})
        self.assertEqual(self.corre("resultados"), [])
        m = V.Mundo(A, self.d, self.bajar, self.gh)
        self.assertEqual(O.comparar(m, [(i, "1:00 pm Old Dominion 84 Charleston Southern 83 Final", ["84", "83"])], V._oficiales(m)), [])

    def test_juego_de_la_madrugada(self):                    # 2-ene: Wellington–Newcastle Jets a las 12:00 am; para ESPN es del día anterior
        i, ruta = "F|Wellington Phoenix|Newcastle Jets|2026-12-27", "soccer/aus.1"
        self.E[(ruta, 27)] = [espn("40", "2026-12-27T04:00Z", "post", 2, 3, "STATUS_FULL_TIME")]
        self.D["juegos_analisis"]["juegos"].append({"id": i, "deporte": "Fútbol", "local": "Wellington Phoenix", "visita": "Newcastle Jets", "inicio": c(0), "fuentes": []})
        self.D["vivo_enlaces"]["juegos"][i] = ruta + "/40"
        self.assertEqual(self.corre("resultados"), ["final"])   # la página no lo sabe: antes ni se miraba
        self.D["analisis_historial"]["juegos"].append({"id": i, "res": [2, 3]})
        self.assertEqual(self.corre("resultados"), [])
        m = V.Mundo(A, self.d, self.bajar, self.gh)
        self.assertEqual(O.comparar(m, [(i, "12:00 am Wellington 2 Newcastle Jets 3 Final", ["2", "3"])], V._oficiales(m)), [])

    def test_partido_sin_su_enlace(self):                    # 2-ene: Troyes–Rennes estaba en la página; el revisor decía «falta» y pedía precios con créditos
        self.D["precios"]["completa"] = c(11)
        self.E[("soccer/fra.1", 27)] = [espn("50", "2026-12-27T20:00Z", eq=("Troyes", "Stade Rennais"))]
        self.assertEqual((self.corre("calendario"), self.fallas[0]["wf"]), (["falta"], "precios.yml"))      # no está: hay que pedirlo
        self.D["juegos_analisis"]["juegos"].append({"id": "t", "deporte": "Fútbol", "local": "Troyes", "visita": "Rennes", "inicio": c(16), "fuentes": []})
        self.assertEqual((self.corre("calendario"), self.fallas[0]["wf"]), (["enlace"], "mercado.yml"))     # está y le falta el enlace: gratis
        self.D["vivo_enlaces"]["juegos"]["t"] = "soccer/fra.1/50"
        self.assertEqual(self.corre("calendario"), [])

    def test_termino_entre_las_dos_miradas(self):             # 28-dic: Ole Miss–Jackson St terminó a las 9:59 pm, en medio de la revisión
        a, b = ("final|a", "a no dice Final"), ("final|b", "b no dice Final")
        self.assertEqual(O.siguen([a], [a, b]), [a])
        self.assertEqual(O.siguen([a], [b]), [])


if __name__ == "__main__":
    unittest.main()
