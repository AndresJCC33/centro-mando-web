import os
import sys
import unittest
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "herramientas"))
import guardia as G  # noqa: E402


class Motores(unittest.TestCase):
    def test_dos_corridas_al_dia(self):
        q = lambda *h: [(w, c.hour) for w, c in G.tocan_motores(datetime(*h))]  # noqa: E731
        self.assertEqual(q(2026, 12, 27, 5), [])
        self.assertEqual(q(2026, 12, 27, 9), [("correr_todo.yml", 6)])
        self.assertEqual(q(2026, 12, 27, 17, 30), [("correr_todo.yml", 6)])
        self.assertEqual(q(2026, 12, 27, 21), [("correr_todo.yml", 17)])
        self.assertEqual(q(2027, 1, 2, 21), [("correr_todo.yml", 17), ("hub.yml", 19)])


if __name__ == "__main__":
    unittest.main()
