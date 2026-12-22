"""Base de datos SQLite: una sola conexión por proceso, transacciones y un libro de créditos que solo crece."""
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import timedelta

from . import tiempo
from .config import RAIZ, cargar, validar

ESQUEMA = """
CREATE TABLE IF NOT EXISTS config (clave TEXT PRIMARY KEY, valor TEXT NOT NULL, cuando TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS estado (clave TEXT PRIMARY KEY, valor TEXT);
CREATE TABLE IF NOT EXISTS recomendaciones (
  id INTEGER PRIMARY KEY, huella TEXT NOT NULL UNIQUE, ref TEXT, juego TEXT, cat TEXT NOT NULL, deporte TEXT NOT NULL,
  liga TEXT, local TEXT NOT NULL, visita TEXT NOT NULL, inicio TEXT NOT NULL, sin_hora INTEGER NOT NULL DEFAULT 0,
  mercado TEXT NOT NULL, lado TEXT NOT NULL, linea REAL, apuesta TEXT NOT NULL, cuota_origen REAL, casa_origen TEXT, p REAL,
  url_tb TEXT, fuente TEXT, primero TEXT NOT NULL, ultimo TEXT NOT NULL,
  estado TEXT NOT NULL CHECK (estado IN ('NUEVA','EN_ESPERA','SIMULADA','DESCARTADA','RETIRADA')),
  motivo TEXT, revisiones INTEGER NOT NULL DEFAULT 0, cuota_tb REAL, evento_tb TEXT, controles TEXT, operacion_id INTEGER);
CREATE TABLE IF NOT EXISTS operaciones (
  id INTEGER PRIMARY KEY, clave TEXT NOT NULL UNIQUE, ronda INTEGER NOT NULL, tipo TEXT NOT NULL CHECK (tipo IN ('simple','combinada')),
  modo TEXT NOT NULL DEFAULT 'SIMULACION' CHECK (modo = 'SIMULACION'), creada TEXT NOT NULL, dia TEXT NOT NULL,
  monto REAL NOT NULL CHECK (monto > 0), cuota REAL NOT NULL CHECK (cuota > 1), apuesta TEXT NOT NULL,
  estado TEXT NOT NULL DEFAULT 'ABIERTA' CHECK (estado IN ('ABIERTA','GANADA','PERDIDA','DEVUELTA','ANULADA')),
  pago REAL, neto REAL, liquidada TEXT, nota TEXT);
CREATE TABLE IF NOT EXISTS piernas (
  id INTEGER PRIMARY KEY, operacion_id INTEGER NOT NULL REFERENCES operaciones(id), recomendacion_id INTEGER, cat TEXT, juego TEXT,
  deporte TEXT, liga TEXT, local TEXT, visita TEXT, inicio TEXT NOT NULL, sin_hora INTEGER DEFAULT 0, mercado TEXT NOT NULL,
  lado TEXT NOT NULL, linea REAL, apuesta TEXT NOT NULL, cuota REAL NOT NULL, cuota_cierre REAL, p REAL, evento_id TEXT, evento_tb TEXT,
  url TEXT, estado TEXT NOT NULL DEFAULT 'ABIERTA', marcador TEXT, origen_resultado TEXT);
CREATE TABLE IF NOT EXISTS movimientos (
  id INTEGER PRIMARY KEY, ronda INTEGER NOT NULL, cuando TEXT NOT NULL,
  tipo TEXT NOT NULL CHECK (tipo IN ('INICIO','APUESTA','PAGO','DEVOLUCION')), operacion_id INTEGER, monto REAL NOT NULL, saldo REAL NOT NULL);
CREATE TABLE IF NOT EXISTS registro (id INTEGER PRIMARY KEY, cuando TEXT NOT NULL, nivel TEXT NOT NULL, tipo TEXT NOT NULL, texto TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS ciclos (
  id INTEGER PRIMARY KEY, inicio TEXT NOT NULL, segundos REAL, ok INTEGER, vistas INTEGER, nuevas INTEGER, simuladas INTEGER,
  en_espera INTEGER, liquidadas INTEGER, error TEXT);
CREATE UNIQUE INDEX IF NOT EXISTS mov_uno ON movimientos (operacion_id, tipo) WHERE operacion_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS op_estado ON operaciones (estado);
CREATE INDEX IF NOT EXISTS pi_op ON piernas (operacion_id);
CREATE TRIGGER IF NOT EXISTS mov_no_cambia BEFORE UPDATE ON movimientos BEGIN SELECT RAISE(ABORT, 'el libro de creditos no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS mov_no_borra BEFORE DELETE ON movimientos BEGIN SELECT RAISE(ABORT, 'el libro de creditos no se borra'); END;
"""


class Ocupado(RuntimeError):
    """Otra corrida está trabajando con la misma base."""


class Base:
    def __init__(self, ruta=None, reloj=None):
        self.ruta = ruta or os.environ.get("CENTROBET_DB") or os.path.join(RAIZ, "datos", "centrobet.db")
        if self.ruta != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(self.ruta)), exist_ok=True)
        self.reloj = reloj or tiempo.ahora
        self.c = sqlite3.connect(self.ruta, timeout=30, isolation_level=None, check_same_thread=False)
        self.c.row_factory = sqlite3.Row
        self.c.execute("PRAGMA foreign_keys = ON")
        self.c.executescript(ESQUEMA)

    def cerrar(self):
        self.c.close()

    @contextmanager
    def tx(self):
        """Todo o nada: si algo falla a mitad, no queda una operación sin su movimiento de créditos."""
        if self.c.in_transaction:
            yield self.c
            return
        self.c.execute("BEGIN IMMEDIATE")
        try:
            yield self.c
        except BaseException:
            self.c.execute("ROLLBACK")
            raise
        self.c.execute("COMMIT")

    # ── consultas cortas ──
    def filas(self, q, *a):
        return [dict(r) for r in self.c.execute(q, a)]

    def una(self, q, *a):
        r = self.c.execute(q, a).fetchone()
        return dict(r) if r else None

    def valor(self, q, *a):
        r = self.c.execute(q, a).fetchone()
        return r[0] if r else None

    # ── estado suelto ──
    def leer(self, clave, defecto=None):
        v = self.valor("SELECT valor FROM estado WHERE clave = ?", clave)
        return defecto if v is None else json.loads(v)

    def guardar(self, clave, valor):
        self.c.execute("INSERT INTO estado VALUES (?, ?) ON CONFLICT (clave) DO UPDATE SET valor = excluded.valor",
                       (clave, json.dumps(valor, ensure_ascii=False)))

    # ── configuración ──
    def config(self):
        return cargar(cambios={r["clave"]: json.loads(r["valor"]) for r in self.filas("SELECT * FROM config")})

    def cambiar_config(self, cambios):
        """Valida TODO antes de guardar nada."""
        listos = {k: validar(k, v) for k, v in cambios.items()}
        with self.tx():
            for k, v in listos.items():
                self.c.execute("INSERT INTO config VALUES (?, ?, ?) ON CONFLICT (clave) DO UPDATE SET valor = excluded.valor, cuando = excluded.cuando",
                               (k, json.dumps(v, ensure_ascii=False), tiempo.iso(self.reloj())))
                self.anotar("info", "config", f"{k} = {v}")
        return listos

    # ── registro ──
    def anotar(self, nivel, tipo, texto):
        self.c.execute("INSERT INTO registro (cuando, nivel, tipo, texto) VALUES (?, ?, ?, ?)", (tiempo.iso(self.reloj()), nivel, tipo, texto))

    # ── un solo ciclo a la vez ──
    @contextmanager
    def turno(self, minutos=10):
        with self.tx():
            hasta = tiempo.leer(self.leer("turno")) if self.leer("turno") else None
            if hasta and hasta > self.reloj():
                raise Ocupado("Ya hay una revisión en marcha")
            self.guardar("turno", tiempo.iso(self.reloj() + timedelta(minutes=minutos)))
        try:
            yield
        finally:
            self.guardar("turno", None)
