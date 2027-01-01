"""1-ene-2027: TriunfoBet en 1.er periodo y 1.ª mitad, y su calificación."""
import os, sys, unittest
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "herramientas"))
import tb_extra as X  # noqa: E402

T0 = datetime(2027, 1, 1, 19, 0, tzinfo=timezone.utc)
iso = lambda d: d.isoformat()


def det(ms):
    od, mk, n = [], [], 0
    for tid, sv, os_ in ms:
        ids = []
        for nom, c in os_:
            n += 1; od.append({"id": n, "name": nom, "price": c}); ids.append(n)
        mk.append({"typeId": tid, "sv": sv, "desktopOddIds": [ids]})
    return {"odds": od, "markets": mk, "competitors": [{"id": 1, "name": "CHI Blackhawks"}, {"id": 2, "name": "BOS Bruins"}]}


D = det([(446, "1|1.5", [("Más de 1.5", 1.6), ("Menos de 1.5", 2.45)]), (446, "2|1.5", [("Más de 1.5", 9), ("Menos de 1.5", 9)]), (459, "1", [("CHI Blackhawks", 2.1), ("BOS Bruins", 1.7)])])


class Extra(unittest.TestCase):
    def test_lee_solo_el_primer_periodo(self):
        self.assertEqual(X.leer(D, "NHL"), {"p1tot|o|1.5": 1.6, "p1tot|u|1.5": 2.45, "p1ml|l|": 2.1, "p1ml|v|": 1.7})
        self.assertEqual(X.leer(D, "NHL", True)["p1ml|l|"], 1.7)
        h = X.leer(det([(66, "-3.5", [("CHI Blackhawks (-3.5)", 1.83), ("BOS Bruins (+3.5)", 1.95)]), (68, "22.5", [("Más de 22.5", 2.0)])]), "NFL")
        self.assertEqual(h, {"h1hcp|l|-3.5": 1.83, "h1hcp|v|3.5": 1.95, "h1tot|o|22.5": 2.0})

    def test_anota_solo_con_valor_y_precio_reciente(self):
        f = {"sel": "Menos de 1.5 (1.er periodo)", "p": .43, "mejor": 2.4, "casa": "DraftKings", "ev": .03, "linea": 1.5, "k": "p1tot", "lado": "u"}
        g = {"id": "j", "deporte": "NHL", "local": "Chicago Blackhawks", "visita": "Boston Bruins", "inicio": iso(T0 + timedelta(hours=1)), "mk_extra": {"p1tot": [f], "t": iso(T0 - timedelta(minutes=30))}}
        F = {}; self.assertEqual(X.anotar(g, X.leer(D, "NHL"), T0, F), 1); self.assertEqual((F["j|p1tot|u|1.5|tb"]["casa"], F["j|p1tot|u|1.5|tb"]["mejor"]), ("TriunfoBet", 2.45))
        self.assertEqual(X.anotar(g, {"p1tot|u|1.5": 2.25}, T0, {}), 0)                       # TriunfoBet paga menos que lo justo
        g["mk_extra"]["t"] = iso(T0 - timedelta(hours=2)); self.assertEqual(X.anotar(g, X.leer(D, "NHL"), T0, {}), 0)

    def test_califica(self):
        eq = lambda n, h, l: {"homeAway": h, "team": {"displayName": n}, "linescores": [{"value": x} for x in l]}
        sb = {"events": [{"competitions": [{"status": {"type": {"completed": True}}, "competitors": [eq("Boston Bruins", "away", [1, 2, 0]), eq("Chicago Blackhawks", "home", [0, 0, 1])]}]}]}
        b = {"deporte": "NHL", "local": "Chicago Blackhawks", "visita": "Boston Bruins", "inicio": iso(T0), "mejor": 2.4}
        F = {"a": dict(b, id="a", mercado="p1tot", linea=1.5, lado="u", resultado="SIN_DATO"), "b": dict(b, id="b", mercado="p1ml", eq="Chicago Blackhawks", resultado="PENDIENTE"), "c": dict(b, id="c", mercado="btts", resultado="PENDIENTE")}
        self.assertEqual(X.calificar(F, T0 + timedelta(hours=4), lambda u: sb), 2)
        self.assertEqual([F[k]["resultado"] for k in "abc"], ["GANADO", "PERDIDO", "PENDIENTE"]); self.assertEqual(F["a"]["unidades"], 1.4)


if __name__ == "__main__":
    unittest.main()
