"""LVBP en vivo (27-dic-2026): bases, cuenta, quién batea y quién lanza, ejecutando el código real de app.js y del reloj con respuestas cortas de la liga."""
import json
import os
import re
import subprocess
import sys
import unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "herramientas"))
import reloj  # noqa: E402

P = lambda i, n: {"id": i, "fullName": n}  # noqa: E731


def node(cod):
    r = subprocess.run(["node", "-e", cod], capture_output=True, text=True, timeout=30)
    if r.returncode:
        raise AssertionError(r.stderr[-900:])
    return json.loads(r.stdout)


def jugada(q, L=None, inv=False):
    s = open(os.path.join(AQUI, "..", "app.js"), encoding="utf-8").read()
    ev = s[s.index("  const EV_LVBP = "):s.index("  const deDetalleLVBP = ")]
    cod = s[s.index("  const LANZ_LVBP = "):s.index("  const ROMBO = ")]
    return node(f"{ev}{cod}\nconst d=deJugada({{inv:{json.dumps(inv)}}},{json.dumps(q)},{json.dumps(L)});console.log(JSON.stringify(d&&{{...d,texto:textoBases(d.bas)}}))")


def linea(estado="Top", **k):
    return {"currentInning": 2, "inningState": estado, "isTopInning": estado in ("Top", "Middle"), "balls": 2, "strikes": 1, "outs": 1,
            "offense": {"batter": P(1, "Leobaldo Cabrera"), "onDeck": P(2, "Ricardo Genovés"), "inHole": P(3, "Jermaine Palacios"), "first": P(4, "Leobaldo Piña"), "third": P(5, "Alberth Martínez")},
            "defense": {"pitcher": P(9, "Enderson Franco")}, **k}


class Diamante(unittest.TestCase):
    def test_turno_en_curso(self):
        L = {"plays": {"currentPlay": {"about": {"isComplete": False}, "playEvents": [{"isPitch": True, "details": {"description": "Ball"}}, {"isPitch": True, "details": {"description": "Foul"}}, {"details": {"description": "Mound Visit"}}]},
                       "allPlays": [{"about": {"isComplete": True, "halfInning": "top", "inning": 2}, "result": {"event": "Strikeout"}, "matchup": {"batter": P(7, "José Rondón")}}, {"about": {"isComplete": False}, "result": {}}]},
             "boxscore": {"teams": {"away": {"players": {"ID1": {"stats": {"batting": {"hits": 1, "atBats": 2}}, "seasonStats": {"batting": {"avg": ".289"}}}}},
                                    "home": {"players": {"ID9": {"stats": {"pitching": {"numberOfPitches": 23, "strikeOuts": 1}}, "seasonStats": {"pitching": {"era": "3.90"}}}}}}}}
        d = jugada(linea(), L)
        self.assertEqual((d["texto"], d["b"], d["s"], d["o"], d["lado"], d["ult"]), ("Corredores en 1.ª y 3.ª", 2, 1, 1, "v", "foul"))
        self.assertEqual((d["bat"]["n"], d["bat"]["d"], d["lan"]["d"]), ("Leobaldo Cabrera", "1 de 2 hoy · .289", "23 lanz. · 1 K · 3.90 EFE"))
        self.assertEqual([x["n"] for x in d["sig"]], ["Ricardo Genovés", "Jermaine Palacios"])
        self.assertEqual([(x["n"], x["e"], x["cu"]) for x in d["jug"]], [("José Rondón", "ponche", "↑2")])
        self.assertEqual(jugada(linea(), L, True)["lado"], "l")

    def test_turno_terminado_pasa_al_siguiente(self):
        d = jugada(linea(), {"plays": {"currentPlay": {"about": {"isComplete": True}, "playEvents": [{"isPitch": True, "details": {"description": "In play, out(s)"}}]}}})
        self.assertEqual((d["bat"]["n"], d["b"], d["s"], d["o"], d["viene"], d["ult"]), ("Ricardo Genovés", 0, 0, 1, True, ""))

    def test_entre_innings_vienen_los_del_otro_equipo(self):
        a, b = jugada(linea("Middle", outs=3)), jugada(linea("End", outs=3))
        self.assertEqual((a["me"], a["inn"], a["lado"], a["o"], a["texto"]), (True, 2, "l", 0, "Bases vacías"))
        self.assertEqual((b["inn"], b["lado"]), (3, "v"))

    def test_sin_datos(self):
        self.assertIsNone(jugada({"currentInning": 1, "inningState": "Top"}))

    def test_todas_las_jugadas_en_espanol(self):
        s = open(os.path.join(AQUI, "..", "app.js"), encoding="utf-8").read()
        ev = s[s.index("  const EV_LVBP = "):s.index("  const deDetalleLVBP = ")]
        # todas las que salieron en 70 juegos de la temporada 2026-27
        xs = ["Single", "Walk", "Sac Fly", "Strikeout", "Pop Out", "Forceout", "Flyout", "Lineout", "Groundout", "Double", "Hit By Pitch", "Grounded Into DP", "Home Run", "Field Error", "Double Play", "Pickoff 3B", "Triple", "Intent Walk",
              "Catcher Interference", "Fielders Choice Out", "Fielders Choice", "Bunt Groundout", "Sac Bunt", "Caught Stealing 2B", "Strikeout Double Play", "Pickoff Caught Stealing Home", "Pickoff 1B", "Runner Out", "Bunt Pop Out",
              "Pickoff Caught Stealing 2B", "Caught Stealing 3B", "Pickoff 2B", "Passed Ball", "Sac Fly Double Play"]
        self.assertEqual(node(f"{ev}\nconsole.log(JSON.stringify({json.dumps(xs)}.filter((x)=>!EV_LVBP[x])))"), [])

    def test_juego_pospuesto_que_se_juega_otro_dia(self):
        # 27-dic: Caribes–Bravos se pospuso por lluvia el 7-nov; la liga devuelve las dos fechas y la vieja primero
        import marcadores as M
        g = lambda e, d, h: {"status": {"abstractGameState": e, "detailedState": d}, "teams": {"home": {"score": h}, "away": {"score": 1}}}  # noqa: E731
        vivo = {"dates": [{"games": [g("Final", "Postponed", None)]}, {"games": [g("Live", "In Progress", 3)]}]}
        self.assertEqual(M.fase("mlb/1", vivo), "in")
        self.assertTrue(M.termino("mlb/1", {"dates": [vivo["dates"][0], {"games": [g("Final", "Final", 5)]}]}))
        self.assertFalse(M.termino("mlb/1", {"dates": vivo["dates"][:1]}))   # si solo está pospuesto, no terminó
        s = open(os.path.join(AQUI, "..", "app.js"), encoding="utf-8").read()
        f = re.search(r"  const juegoMLB = .*\n", s)[0]
        r = re.search(r"^function juegoMLB\(j\).*\n", reloj.JS, re.M)[0].replace("juegoMLB", "otro", 1)
        self.assertEqual(node(f"{f}{r}const j={json.dumps(vivo)};console.log(JSON.stringify([juegoMLB(j).status.detailedState,otro(j).status.detailedState]))"), ["In Progress"] * 2)

    def test_reloj(self):
        f = re.search(r"^function juegoMLB\(j\).*?^(?=// LVBP: el diamante)", reloj.JS, re.S | re.M)[0]
        j = {"dates": [{"games": [{"status": {"detailedState": "In Progress", "abstractGameState": "Live"}, "teams": {"home": {"score": 1}, "away": {"score": 0}}, "linescore": {**linea(), "teams": {"home": {"hits": 1, "errors": 0}, "away": {"hits": 0, "errors": 0}}}}]}]}
        o = node(f"{f}\nconsole.log(JSON.stringify(mlb({json.dumps(j)}).dj))")
        self.assertEqual((o["o"], o["c"], o["t"]["fullName"], o["p"]["fullName"], [bool(x) for x in o["b"]]), (1, "2-1", "Leobaldo Cabrera", "Enderson Franco", [True, False, True]))

    def test_reloj_dice_que_equipo_batea(self):
        # 29-dic (Andrés: «no se logra ver qué equipo está lanzando o bateando»)
        f = re.search(r"^function batea\(g,q\).*\n", reloj.JS, re.M)[0]
        g = {"teams": {"home": {"team": {"id": 1}}, "away": {"team": {"id": 2}}}}
        q = lambda e, t=None: {"inningState": e, "isTopInning": e in ("Top", "Middle"), "offense": {"team": {"id": t}} if t else {}}  # noqa: E731
        xs = [q("Top"), q("Middle"), q("Bottom"), q("End"), q("Top", 2), q("Bottom", 1), q("Middle", 1), q("End", 2)]
        self.assertEqual(node(f"{f}\nconsole.log(JSON.stringify({json.dumps(xs)}.map((q)=>batea({json.dumps(g)},q))))"), ["a", "h", "h", "a", "a", "h", "h", "a"])


if __name__ == "__main__":
    unittest.main()
