"""Resumen en un solo JSON para el panel web del teléfono (centrobet.html). No lleva nada privado."""
import json
import os

from . import MODO, __version__, estadisticas, simulador, tiempo
from .config import ESPEC

COL_OP = ("id tipo creada monto cuota apuesta estado pago neto liquidada nota").split()
COL_PI = ("cat juego deporte liga local visita inicio sin_hora mercado lado linea apuesta cuota cuota_cierre p evento_tb url estado marcador").split()
COL_RE = ("cat juego deporte liga local visita inicio sin_hora apuesta cuota_origen casa_origen p cuota_tb evento_tb estado motivo primero ultimo operacion_id").split()


def resumen(db, cuantas=300):
    sim = simulador.Simulador(db)
    ronda = sim.ronda
    ops = db.filas(f"SELECT {', '.join(COL_OP)} FROM operaciones WHERE ronda = ? ORDER BY estado <> 'ABIERTA', COALESCE(liquidada, creada) DESC, id DESC LIMIT ?",
                   ronda, cuantas)
    for o in ops:
        o["piernas"] = db.filas(f"SELECT {', '.join(COL_PI)} FROM piernas WHERE operacion_id = ? ORDER BY id", o["id"])
    recs = db.filas(f"SELECT {', '.join(COL_RE)}, controles FROM recomendaciones ORDER BY estado NOT IN ('NUEVA','EN_ESPERA'), inicio DESC LIMIT 120")
    for r in recs:
        r["controles"] = json.loads(r["controles"]) if r["controles"] else []
    cfg = db.config()
    ciclo = db.una("SELECT * FROM ciclos ORDER BY id DESC LIMIT 1")
    return {"version": __version__, "modo": MODO, "generado": tiempo.iso(db.reloj()), "bot": sim.estado(), "ronda": ronda,
            "saldo": sim.saldo(), "en_juego": sim.en_juego(), "total": sim.total(), "neto_dia": sim.neto_dia(),
            "inicial": db.valor("SELECT monto FROM movimientos WHERE tipo = 'INICIO' AND ronda = ?", ronda),
            "hoy": {"operaciones": db.valor("SELECT COUNT(*) FROM operaciones WHERE ronda = ? AND dia = ?", ronda, tiempo.dia(db.reloj())),
                    "creditos": db.valor("SELECT COALESCE(SUM(monto), 0) FROM operaciones WHERE ronda = ? AND dia = ?", ronda, tiempo.dia(db.reloj()))},
            "ciclo": ciclo, "ciclos": db.valor("SELECT COUNT(*) FROM ciclos"), "ultimo_bueno": db.valor("SELECT MAX(inicio) FROM ciclos WHERE ok = 1"),
            "conteo": {r["estado"]: r["n"] for r in db.filas("SELECT estado, COUNT(*) n FROM recomendaciones GROUP BY estado")},
            "estadisticas": estadisticas.calcular(db), "operaciones": ops, "recomendaciones": recs,
            "registro": db.filas("SELECT cuando, nivel, tipo, texto FROM registro ORDER BY id DESC LIMIT 80"),
            "config": [{"clave": k, "valor": cfg[k], "que": v[4]} for k, v in ESPEC.items() if k != "origen.base"]}


def escribir(db, ruta):
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(resumen(db), f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, ruta)
