"""El estadio del local y la cancha en vivo (27-dic-2026): lo que se lee del resumen de ESPN y los dibujos, ejecutando el código real de app.js."""
import json
import os
import re
import subprocess
import sys
import unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "herramientas"))
import reloj  # noqa: E402


def js(expr):
    s = open(os.path.join(AQUI, "..", "app.js"), encoding="utf-8").read()
    ape = re.search(r"  const apeAli = .*\n", s)[0]
    r = subprocess.run(["node", "-e", f"{ape}{s[s.index('  // <campos en vivo>'):s.index('  // </campos en vivo>')]}\nconsole.log(JSON.stringify({expr}))"], capture_output=True, text=True, timeout=30)
    if r.returncode:
        raise AssertionError(r.stderr[-900:])
    return json.loads(r.stdout)


def jug(tipo, eq="1", quien="a1", **k):
    return {"type": {"text": tipo}, "team": {"id": eq}, "participants": [{"athlete": {"id": q}} for q in ([quien] if isinstance(quien, str) else quien)], "period": {"number": 1}, "clock": {"displayValue": "5:00"}, "coordinate": {"x": -214748340, "y": -214748365}, **k}


def resumen(plays, fouls=None):
    at = lambda e, n: [{"athlete": {"id": f"{e}{i}", "displayName": f"Juan Pérez{e}{i}"}, "starter": i <= 5, "stats": [str(i), "2"]} for i in range(1, n + 1)]  # noqa: E731
    return {"header": {"competitions": [{"competitors": [{"id": "1", "homeAway": "home", "fouls": fouls or {"teamFoulsCurrent": 3, "foulsToGive": 1}, "timeoutsRemaining": 4, "possession": True}, {"id": "2", "homeAway": "away"}]}]},
            "gameInfo": {"venue": {"shortName": "Arena"}}, "plays": plays,
            "boxscore": {"players": [{"team": {"id": "1"}, "statistics": [{"labels": ["PTS", "PF"], "athletes": at("a", 7)}]}, {"team": {"id": "2"}, "statistics": [{"labels": ["PTS", "PF"], "athletes": at("b", 7)}]}]}}


R = '{inv:false,liga:"nba"}'


class Campos(unittest.TestCase):
    def test_cancha(self):
        pl = [jug("Jump Shot", shootingPlay=True, coordinate={"x": 40, "y": 12}, scoringPlay=True, scoreValue=2, pointsAttempted=2),
              jug("Substitution", quien=["a6", "a1"]), jug("Free Throw - 1 of 2", eq="2", quien="b2", shootingPlay=True, scoringPlay=True, scoreValue=1),
              jug("Jump Shot", quien="a2", shootingPlay=True, coordinate={"x": 5, "y": 23}, scoringPlay=True, scoreValue=3, pointsAttempted=3, text="x makes 25-foot three point jumper"),
              jug("Dunk Shot", quien="a2", shootingPlay=True, coordinate={"x": 25, "y": 1}, scoringPlay=True, scoreValue=2), jug("Layup Shot", quien="a3", shootingPlay=True, coordinate={"x": 25, "y": 1}, scoringPlay=True, scoreValue=2),
              jug("Substitution", quien=["a7", "a2"])]
        d = js(f"deCancha({R},{json.dumps(resumen(pl))})")
        self.assertEqual(sorted(x["id"] for x in d["cinco"]["l"]), ["a3", "a4", "a5", "a6", "a7"])   # titulares más los cambios
        self.assertEqual(len(d["cinco"]["v"]), 5)
        self.assertEqual((len(d["tiros"]), d["racha"], d["gym"], d["per"]), (4, ["l", 7], "Arena", 1))   # el tiro libre no tiene sitio en la cancha
        self.assertEqual(d["F"]["l"], {"f": 3, "bono": False, "t": 4, "b": True})
        self.assertEqual([x["t"] for x in d["jug"]], ["anota bandeja", "anota clavada", "anota triple", "anota tiro libre"])

    def test_no_se_inventa_el_quinteto(self):
        malos = [jug("Substitution", quien=["a6", "a7"]) for _ in range(3)]   # salen los que no estaban
        self.assertIsNone(js(f"deCancha({R},{json.dumps(resumen(malos))}).cinco"))
        self.assertIsNone(js(f"deCancha({R},{json.dumps(resumen([jug('Jump Shot')]))}).cinco"))   # el universitario no dice quién entra por quién
        self.assertIsNone(js(f"deCancha({R},{{}})"))

    def test_jugadas_en_espanol(self):
        casos = {"Defensive Rebound": "rebote", "Offensive Rebound": "rebote en ataque", "Bad Pass\nTurnover": "pierde el balón", "Offensive Foul": "falta en ataque", "Offensive Foul Turnover": "", "Technical Foul": "falta técnica",
                 "Shooting Foul": "falta", "Full Timeout": "pide tiempo", "OfficialTVTimeOut": "", "Coach's Challenge (Stands)": "", "Block Shot": "pone un tapón", "Steal": "roba el balón", "LayUpShot": "falla bandeja", "MadeFreeThrow": "falla tiro libre",
                 "Turnaround Hook Shot": "falla gancho", "Jump Shot": "falla tiro de dos", "End Period": "", "Traveling": "pierde el balón"}
        self.assertEqual(js(f"{json.dumps(list(casos))}.map((t)=>jugadaBas({{type:{{text:t}},shootingPlay:/Shot/.test(t)&&!/Block/.test(t)}}))"), list(casos.values()))

    def test_dibujos(self):
        # los ocho parques de la LVBP, los quince de LIDOM y LMP, y uno desconocido sin inventar nombre ni medidas
        ps = js("Object.keys(PARQUES).concat('Otro').map((pq)=>dibujoEstadio({bas:['Piña','','De Los Santos'],c:'#24549c',pq,logo:'x.png'}))")
        self.assertEqual(len(ps), 24)
        self.assertNotIn(">400<", ps[-1]); self.assertIn(">411<", ps[8])
        for p in ps:
            self.assertNotRegex(p, r"NaN|undefined|null")
            self.assertEqual((p.count('class="quien"'), p.count("<svg"), p.count("</svg>")), (2, 1, 1))
        self.assertIn(">385<", ps[0])
        chico = js("dibujoEstadio({bas:['Piña','',''],c:'#24549c',pq:'',logo:'',chico:true})")
        self.assertNotIn("<text", chico)
        t = '{k:"l",x:25,y:80,ok:true,q:1,n:"A <b>",id:"1",t:""}'
        c = js(f"dibujoCancha({{tiros:[{t}],per:1,gym:'A & B'}},{{cl:'#ce0e2d',cv:'#0a7bc2',nl:'X',logo:'',fin:false}})")
        self.assertNotRegex(c, r"NaN|undefined|<b>")

    def test_reloj_lleva_los_dibujos(self):
        t = reloj.js()
        self.assertNotIn("//CAMPOS//", t)
        self.assertIn("const dibujoEstadio", t)
        r = subprocess.run(["node", "--check", "-"], input=t, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-500:])


if __name__ == "__main__":
    unittest.main()
