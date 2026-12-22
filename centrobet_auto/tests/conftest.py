import json
import os
import sys
from datetime import datetime, timedelta

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from centrobet import tiempo  # noqa: E402
from centrobet.bot import Bot  # noqa: E402
from centrobet.db import Base  # noqa: E402
from centrobet.red import Lector  # noqa: E402

HOY = datetime(2026, 12, 20, 12, 0, tzinfo=tiempo.CARACAS)


class Reloj:
    def __init__(self):
        self.t = HOY

    def __call__(self):
        return self.t

    def pasa(self, **k):
        self.t += timedelta(**k)


class Mundo:
    """Un Centro de Mando de mentira en una carpeta: se le ponen picks, cuotas y marcadores."""

    def __init__(self, carpeta):
        self.dir, self.reloj = str(carpeta), Reloj()
        os.makedirs(os.path.join(self.dir, "datos"), exist_ok=True)
        self.picks, self.eventos, self.res, self.hist = [], [], [], {}
        self.db = Base(":memory:", reloj=self.reloj)
        self.db.cambiar_config({"origen.base": self.dir})

    def pick(self, local="Los Angeles Lakers", visita="Brooklyn Nets", m="ml", lado="l", linea=None, cuota=2.0, p=0.55, horas=3, cat="dale", dep="NBA",
             texto=None, ev=1, **k):
        ini = self.reloj.t + timedelta(hours=horas)
        juego = f"{dep}|{local}|{visita}|{tiempo.dia(ini)}"
        x = {"id": f"{juego}|{m}{lado}{linea}", "juego": juego, "deporte": dep, "liga": dep, "inicio": tiempo.iso(ini), "sin_hora": False, "local": local,
             "visita": visita, "cat": cat, "tipo": "precio", "apuesta": texto or f"{local if lado == 'l' else visita} gana", "casa": "TriunfoBet", "cuota": cuota,
             "p": p, "ev": p * cuota - 1, "meta": {"m": m, "lado": lado, **({"linea": linea} if linea is not None else {})},
             "url_tb": f"https://triunfobet.com/altenar#/event/{ev}" if ev else ""} | k
        self.picks.append(x)
        return x

    def evento(self, i=1, local="LA Lakers", visita="BKN Nets", horas=3, dep="Baloncesto", torneo="NBA", **m):
        e = {"id": i, "dep": dep, "torneo": torneo, "pais": "", "inicio": tiempo.iso(self.reloj.t + timedelta(hours=horas)), "local": local, "visita": visita,
             **(m or {"ml": [2.0, None, 1.85]})}
        self.eventos.append(e)
        return e

    def final(self, x, gl, gv, **k):
        self.res.append({"id": x["juego"], "res": [gl, gv], "inicio": x["inicio"], "local": x["local"], "visita": x["visita"], **k})

    def escribir(self, generado=None, tb=None):
        g = tiempo.iso(generado or self.reloj.t)
        for f, d in {"pick_dale": {"generado": g, "ahora": self.picks, "hist": self.hist},
                     "triunfobet": {"generado": tiempo.iso(tb or generado or self.reloj.t), "eventos": self.eventos},
                     "analisis_historial": {"juegos": self.res}, "juegos_analisis": {"juegos": []}}.items():
            with open(os.path.join(self.dir, "datos", f + ".json"), "w", encoding="utf-8") as fh:
                json.dump(d, fh)

    def ciclo(self, escribir=True):
        if escribir:
            self.escribir()
        self.bot = Bot(self.db, lector=Lector(self.dir))
        return self.bot.ciclo()

    @property
    def sim(self):
        return self.bot.sim

    def rec(self, i=0):
        return self.db.filas("SELECT * FROM recomendaciones ORDER BY id")[i]

    def op(self, i=0):
        return self.db.filas("SELECT * FROM operaciones ORDER BY id")[i]


@pytest.fixture
def mundo(tmp_path):
    return Mundo(tmp_path)
