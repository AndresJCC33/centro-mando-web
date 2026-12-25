"""Betfair como testigo en fútbol: solo con precio de ahora y mercado vivo; si no viene, siguen DraftKings y las otras casas."""
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "herramientas"))
import pin_fresco as PF  # noqa: E402
import precios as P  # noqa: E402

T0 = datetime(2026, 12, 25, 15, 0, tzinfo=timezone.utc)
VIAS = ["Lazio", "Draw", "Inter"]


def evento(pr=(4.0, 3.8, 2.02), hace=60, clave="betfair_ex_eu"):
    t = (T0 - timedelta(seconds=hace)).isoformat().replace("+00:00", "Z")
    return {"bookmakers": [{"key": clave, "last_update": t, "markets": [{"key": "h2h", "last_update": t, "outcomes": [
        {"name": "Lazio", "price": pr[0]}, {"name": "Inter", "price": pr[2]}, {"name": "Draw", "price": pr[1]}]}]}]}


class Idx:
    def __init__(self, x):
        self.x = x

    def de(self, j):
        return self.x, {"ml": T0.isoformat()}


class Betfair(unittest.TestCase):
    def test_solo_precio_de_ahora_y_mercado_vivo(self):
        q = P.betfair(evento(), T0, VIAS)
        self.assertAlmostEqual(sum(q.values()), 1, 3)
        self.assertGreater(q["Inter"], 0.48)
        self.assertIsNone(P.betfair(evento(hace=900), T0, VIAS))            # precio viejo
        self.assertIsNone(P.betfair(evento((3.0, 3.0, 1.6)), T0, VIAS))     # mercado casi vacío: suma 129 %
        self.assertIsNone(P.betfair(evento(clave="bet365"), T0, VIAS))      # no viene Betfair
        self.assertIsNone(P.betfair(evento(), T0, ["Lazio", "Inter"]))      # otro mercado

    def test_manda_en_futbol_y_si_falta_sigue_igual(self):
        j = {"id": "x", "deporte": "Fútbol", "local": "Lazio", "visita": "Inter", "tres": True}
        y = {"local": "Lazio", "visita": "Inter", "bf": {"Lazio": .25, "Draw": .26, "Inter": .49}, "cons": {"ml": {"Lazio": .24, "Draw": .25, "Inter": .51}}}
        q = PF.testigo(j, {"m": "1x2", "lado": "v"}, {"idx": Idx(y)})
        self.assertEqual(q[:2], ("Betfair", .49))
        self.assertAlmostEqual(PF.testigo(j, {"m": "dnb", "lado": "v"}, {"idx": Idx(y)})[1], .49 / .74, 4)
        q = PF.testigo(j, {"m": "1x2", "lado": "v"}, {"idx": Idx(dict(y, bf=None))})
        self.assertEqual(q[:2], ("las otras casas", .51))


class Historial(unittest.TestCase):
    def test_partido_que_cambio_de_dia(self):
        import historial_motor as HM
        f = lambda d, res=None, l="Monterrey": {"deporte": "Fútbol", "local": l, "visita": "Guadalajara", "inicio": f"2026-12-{d:02d}T20:00-04:00", **({"res": res} if res else {})}
        H = {"viejo": f(1), "bueno": f(3, [0, 0]), "otro": f(1, l="América"), "hoy": f(25)}
        HM.quitar_aplazados(H, T0)
        self.assertEqual(set(H), {"bueno", "otro", "hoy"})


if __name__ == "__main__":
    unittest.main()
