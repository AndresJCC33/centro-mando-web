"""API de control (FastAPI). Arranca con:  uvicorn centrobet.api:app

Sin CENTROBET_TOKEN solo responde en esta computadora. Para usarla por red hay que poner CENTROBET_TOKEN (y enviarlo en la
cabecera X-Token) y CENTROBET_HOSTS con el nombre o la IP por donde se entra.
"""
import hmac
import os
import threading

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel

from . import MODO, __version__, estadisticas, publicar, simulador
from .bot import Bot
from .config import ESPEC, ValorInvalido
from .db import Base, Ocupado

LOCAL = {"127.0.0.1", "::1", "testclient"}


def permiso(request: Request, x_token: str = Header(default="")):
    clave = os.environ.get("CENTROBET_TOKEN", "")
    if clave:
        if not hmac.compare_digest(x_token.encode(), clave.encode()):
            raise HTTPException(401, "Falta el token o no es correcto")
    elif not request.client or request.client.host not in LOCAL:
        raise HTTPException(403, "Solo se puede usar desde esta computadora. Para usarla por red, configura CENTROBET_TOKEN")


def base():
    db = Base()
    try:
        yield db
    finally:
        db.cerrar()


app = FastAPI(title="CENTROBET AUTO", version=__version__, dependencies=[Depends(permiso)],
              description="Simulador con créditos virtuales. No envía apuestas reales.")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver",
                                                         *filter(None, os.environ.get("CENTROBET_HOSTS", "").split(","))])


class Cambios(BaseModel):
    cambios: dict


class Reinicio(BaseModel):
    creditos: float | None = None


class Resolucion(BaseModel):
    resultado: str


@app.get("/salud")
def salud(db: Base = Depends(base)):
    return {"ok": db.leer("fallos", 0) < 3, "modo": MODO, "fallos_seguidos": db.leer("fallos", 0),
            "ultimo_ciclo": db.una("SELECT * FROM ciclos ORDER BY id DESC LIMIT 1")}


@app.get("/resumen")
def resumen(db: Base = Depends(base)):
    return publicar.resumen(db)


@app.get("/recomendaciones")
def recomendaciones(estado: str | None = None, limite: int = 100, db: Base = Depends(base)):
    return db.filas("SELECT * FROM recomendaciones WHERE (? IS NULL OR estado = ?) ORDER BY id DESC LIMIT ?", estado, estado, max(1, min(limite, 1000)))


@app.get("/operaciones")
def operaciones(estado: str | None = None, limite: int = 100, db: Base = Depends(base)):
    ops = db.filas("SELECT * FROM operaciones WHERE (? IS NULL OR estado = ?) ORDER BY id DESC LIMIT ?", estado, estado, max(1, min(limite, 1000)))
    for o in ops:
        o["piernas"] = db.filas("SELECT * FROM piernas WHERE operacion_id = ? ORDER BY id", o["id"])
    return ops


@app.get("/movimientos")
def movimientos(limite: int = 200, db: Base = Depends(base)):
    return db.filas("SELECT * FROM movimientos ORDER BY id DESC LIMIT ?", max(1, min(limite, 5000)))


@app.get("/estadisticas")
def ver_estadisticas(ronda: int | None = None, db: Base = Depends(base)):
    return estadisticas.calcular(db, ronda)


@app.get("/registro")
def registro(limite: int = 200, db: Base = Depends(base)):
    return db.filas("SELECT * FROM registro ORDER BY id DESC LIMIT ?", max(1, min(limite, 5000)))


@app.get("/config")
def ver_config(db: Base = Depends(base)):
    c = db.config()
    return [{"clave": k, "valor": c[k], "fabrica": v[0], "que": v[4]} for k, v in ESPEC.items()]


@app.put("/config")
def cambiar_config(x: Cambios, db: Base = Depends(base)):
    try:
        return db.cambiar_config(x.cambios)
    except ValorInvalido as e:
        raise HTTPException(422, str(e)) from None


@app.post("/bot/pausar")
def pausar(db: Base = Depends(base)):
    return simulador.Simulador(db).pausar()


@app.post("/bot/reanudar")
def reanudar(db: Base = Depends(base)):
    return simulador.Simulador(db).reanudar()


@app.post("/bot/ciclo")
def ciclo(db: Base = Depends(base)):
    try:
        return Bot(db).ciclo()
    except Ocupado as e:
        raise HTTPException(409, str(e)) from None


@app.post("/simulador/reiniciar")
def reiniciar(x: Reinicio, db: Base = Depends(base)):
    try:
        s = simulador.Simulador(db)
        s.reiniciar(creditos=x.creditos)
        return {"ronda": s.ronda, "saldo": s.saldo()}
    except (simulador.NoOperar, ValorInvalido) as e:
        raise HTTPException(409, str(e)) from None


@app.post("/piernas/{pid}/resolver")
def resolver(pid: int, x: Resolucion, db: Base = Depends(base)):
    try:
        r = simulador.Simulador(db).calificar_pierna(pid, x.resultado.upper(), "", "a mano")
    except ValueError:
        raise HTTPException(422, "El resultado debe ser ganada, perdida, devuelta o anulada") from None
    return {"operacion": r, "saldo": simulador.Simulador(db).saldo()}


# Con CENTROBET_BUCLE=1 la API corre además el bot en segundo plano (un solo proceso para todo)
if os.environ.get("CENTROBET_BUCLE") == "1":
    threading.Thread(target=lambda: Bot(Base()).correr(), daemon=True, name="centrobet").start()
