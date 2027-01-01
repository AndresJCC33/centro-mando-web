"""Ficha del jugador (27-dic-2026): lo que la página lee de ESPN y de la liga, probado con respuestas cortas y ejecutando el código real de app.js."""
import json
import os
import re
import subprocess
import sys
import unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "herramientas"))
import alineaciones as A  # noqa: E402
import reloj  # noqa: E402,F401
import reloj_juego as J  # noqa: E402
import reloj_jugador as U  # noqa: E402


def js(expr):
    s = open(os.path.join(AQUI, "..", "app.js"), encoding="utf-8").read()
    clav = re.search(r"  const clavJ = .*\n", s)[0]
    ape = re.search(r"  const apeAli = .*\n", s)[0]
    cod = s[s.index("  const FICHA_ESPN = "):s.index("  const plantelF = ")]
    pre = "const _nq=(t)=>String(t||'').normalize('NFD').replace(/[\\u0300-\\u036f]/g,'').toLowerCase().trim();\n"
    r = subprocess.run(["node", "-e", f"{pre}{clav}{ape}{cod}\nconsole.log(JSON.stringify({expr}))"], capture_output=True, text=True, timeout=30)
    if r.returncode:
        raise AssertionError(r.stderr[-900:])
    return json.loads(r.stdout)


def ev(i, casa, h, a, res, dia, riv="PHI"):
    return {"id": i, "gameDate": f"2026-12-{dia:02d}T00:30:00Z", "atVs": "vs" if casa else "@", "homeTeamId": "10" if casa else "20", "team": {"id": "10"},
            "homeTeamScore": h, "awayTeamScore": a, "gameResult": res, "opponent": {"abbreviation": riv, "displayName": riv}}


class Ficha(unittest.TestCase):
    def test_nba(self):
        o = {"statistics": {"displayName": "Stats", "names": ["gamesPlayed", "avgPoints"], "splits": [{"displayName": "Regular Season", "stats": ["27", "22.5"]}, {"displayName": "Career", "stats": ["385", "17.3"]}]}}
        ns = ["minutes", "threePointFieldGoalsMade-threePointFieldGoalsAttempted", "totalRebounds", "assists", "points"]
        gl = {"names": ns, "events": {"1": ev("1", False, "97", "124", "W", 24), "2": ev("2", True, "100", "110", "L", 20, "TOR"), "9": ev("9", True, "1", "0", "W", 1)},
              "seasonTypes": [{"displayName": "2026-27 Preseason", "categories": [{"type": "event", "events": [{"eventId": "9", "stats": ["9", "0-0", "0", "0", "0"]}]}]},
                              {"displayName": "2026-27 Regular Season", "categories": [{"type": "event", "events": [{"eventId": "2", "stats": ["36", "2-2", "10", "7", "26"]}]},
                                                                                       {"type": "event", "events": [{"eventId": "1", "stats": ["32", "1-3", "11", "7", "27"]}]}, {"type": "total", "events": []}]}]}
        d = js(f"fichaEspn('basketball/nba',{json.dumps(o)},{json.dumps(gl)})")
        self.assertEqual(d["anio"], "2026-27")
        self.assertEqual(dict(map(tuple, d["chicos"]))["Puntos"], "22.5")
        self.assertEqual([x["rival"] for x in d["filas"]], ["PHI", "TOR"])   # el más reciente primero y sin la pretemporada
        self.assertEqual((d["filas"][0]["res"], d["filas"][0]["casa"], d["filas"][0]["v"]), ("G 124-97", False, ["32", "27", "11", "7", "1"]))   # primero lo de su equipo
        self.assertEqual(d["filas"][1]["res"], "P 100-110")

    def test_futbol_sin_juegos_que_no_jugo(self):
        o = {"statistics": {"names": ["starts", "totalGoals", "goalAssists", "totalShots"], "splits": [
                {"displayName": "2026-27 Europa League", "leagueSlug": "uefa.europa", "stats": ["3", "2", "1", "7"]}, {"displayName": "2026-27 English Premier League", "leagueSlug": "eng.1", "stats": ["7", "5", "0", "17"]},
                {"displayName": "2026-27 FA Cup", "leagueSlug": "eng.fa", "stats": ["0", "0", "0", "0"]}]},
             "gameLog": {"statistics": [{"names": ["appearances", "totalGoals"], "events": [{"eventId": "1", "stats": ["Sub", "1"]}]}], "events": {"1": ev("1", True, "2", "2", "D", 20, "SUN")}}}
        gl = {"names": ["totalGoals"], "events": {"5": ev("5", True, "9", "9", "D", 26)}, "seasonTypes": [{"displayName": "x", "categories": [{"type": "event", "events": [{"eventId": "5", "stats": ["0"]}]}]}]}
        d = js(f"fichaEspn('soccer/eng.1',{json.dumps(o)},{json.dumps(gl)})")
        self.assertEqual(dict(map(tuple, d["chicos"]))["Goles"], "5")   # los de la liga de este juego
        self.assertEqual(d["otras"], [["Europa League", "3 de titular · 2 G · 1 A · 7 tiros"]])
        self.assertEqual([(x["rival"], x["res"], x["v"][:2]) for x in d["filas"]], [("SUN", "E 2-2", ["Suplente", "1"])])

    def test_lvbp_solo_la_lvbp(self):
        z = lambda liga, **k: {"league": {"id": liga}, "gameType": "R", **k}  # noqa: E731
        L = {"wins": 1, "losses": 2, "era": "3.10", "inningsPitched": "20.0", "strikeOuts": 18}
        p = {"people": [{"primaryPosition": {"abbreviation": "P"}, "primaryNumber": "40", "stats": [
            {"type": {"displayName": "season"}, "group": {"displayName": "pitching"}, "splits": [
                z(135, team={"name": "Aguilas"}, stat={**L, "era": "9.99"}), z(135, numTeams=2, stat=L), z(132, team={"name": "Charros"}, stat={**L, "era": "0.00"}), {**z(135, team={"name": "Aguilas"}, stat={**L, "era": "1.50"}), "gameType": "L"}]},
            {"type": {"displayName": "gameLog"}, "group": {"displayName": "pitching"}, "splits": [
                z(135, date="2026-12-01", isWin=True, isHome=True, opponent={"id": 695, "name": "Leones del Caracas"}, stat={**L, "gamesStarted": 1}),
                z(132, date="2026-12-20", opponent={"id": 1, "name": "Tomateros"}, stat=L), z(135, date="2026-12-10", isWin=False, opponent={"id": 692, "name": "Aguilas del Zulia"}, stat=L)]}]}]}
        d = js(f"fichaLVBP({json.dumps(p)},'','lvbp')")
        v = dict(map(tuple, d["chicos"]))
        self.assertEqual((v["Efectividad"], v["Gan.–perd."]), ("3.10", "1–2"))   # con dos equipos, la suma
        self.assertEqual([(x["rival"], x["res"]) for x in d["filas"]], [("Águilas", "Perdió"), ("Leones", "Ganó · abrió")])   # sin la liga mexicana
        self.assertEqual(d["otras"][0], ["Round Robin", "20.0 innings · 1.50 EFE · 18 K"])

    def test_nombres(self):
        xs = [["Ronald Acuña Jr.", 1], ["Matthew Tkachuk", 2], ["Brady Tkachuk", 3], ["Frank Nazar", 4]]
        self.assertEqual(js(f"['Ronald Acuna','M. Tkachuk','Tkachuk','Nazar'].map((n)=>(buscarNom({json.dumps(xs)},n)||[0,null])[1])"), [1, 2, None, 4])   # con dos Tkachuk no se adivina

    def test_ficha_en_la_fila(self):
        dor = A.plantel({"athletes": [{"id": "77", "displayName": "Ollie Watkins", "jersey": "11"}]})
        self.assertEqual(A.vestir([["F", "Ollie Watkins", ""]], dor, {}), [["F", "Ollie Watkins", "", "11", "", "", "77"]])
        self.assertEqual(A.vestir([["CF", "Otro", "", "", "", "3.º"]], dor, {}), [["CF", "Otro", "", "", "", "3.º"]])
        self.assertEqual(A.vestir([["F", "Ollie Watkins", ""]], {"olliewatkins": ["11", ""]}, {}), [["F", "Ollie Watkins", "", "11"]])   # planteles guardados antes

    def test_reloj_mismo_codigo(self):
        t = U.js()
        self.assertIn("const fichaEspn", t)   # sale de app.js: si alguien lo mueve, esto avisa antes de publicar
        self.assertIn("const fichaLVBP", t)
        r = subprocess.run(["node", "--check", "-"], input=t, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-500:])

    def test_reloj_enlace(self):
        self.assertEqual(U.enlace(ruta="basketball/nba", id="", nombre="X"), "")
        u = U.enlace(ruta="basketball/nba", id="77", nombre="Nikola Jokić", equipo="Nuggets", puesto="Pívot", dorsal="15", color="#0e2240", lineas="pts:27.5")
        self.assertEqual(u, "../u.html#basketball/nba|77|Nikola%20Joki%C4%87|Nuggets|P%C3%ADvot|15|%230e2240|pts:27.5")
        h = J.lista("NBA", [["C", "Nikola Jokić", "", "15"], ["PG", "Otro", ""]], lambda n, *a: u if "Jok" in n else "")
        self.assertEqual((h.count("<a href="), h.count("</a>"), h.count("<p class")), (1, 1, 1))


if __name__ == "__main__":
    unittest.main()
