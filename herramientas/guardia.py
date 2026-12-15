"""Guardia: dispara a mano (workflow_dispatch) los flujos que el cron de GitHub dejó de correr.

El 14-dic el cron de GitHub dejó de disparar desde las 15:02 de Caracas hasta pasada la medianoche (GitHub no
garantiza los horarios programados). Este proceso corre unas 5 h 40 min revisando cada 5 minutos cuándo corrió por
última vez cada flujo; si pasó más del tiempo máximo y no hay uno en marcha, lo lanza. Al terminar se relanza solo.
python herramientas/guardia.py una  → una sola revisión (prueba)
"""
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timezone

REPO = os.environ.get("GITHUB_REPOSITORY", "AndresJCC33/centro-mando-web")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
TODO_EL_DIA = set(range(24))
HORAS_MOTORES = set(range(10, 24)) | {0, 1, 2}   # UTC: de 6 am a 10:59 pm de Caracas
# flujo: (minutos máximos sin correr, horas UTC en que debe correr)
FLUJOS = {
    "actualizar.yml": (40, TODO_EL_DIA),
    "mercado.yml": (40, TODO_EL_DIA),
    "motores_eeuu.yml": (70, HORAS_MOTORES),
    "jugadores.yml": (70, TODO_EL_DIA),
    "pickdale_prueba.yml": (70, TODO_EL_DIA),
    "precios.yml": (175, HORAS_MOTORES),   # gasta créditos de The Odds API: ~6 al día, como su cron
}
DURACION_MIN = 340
CADA_MIN = 5


def api(ruta, datos=None):
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/{ruta}",
                                 data=json.dumps(datos).encode() if datos is not None else None,
                                 method="POST" if datos is not None else "GET",
                                 headers={"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        cuerpo = r.read()
        return json.loads(cuerpo) if cuerpo else {}


def revisar(ahora=None):
    ahora = ahora or datetime.now(timezone.utc)
    for wf, (maximo, horas) in FLUJOS.items():
        if ahora.hour not in horas:
            continue
        try:
            runs = api(f"actions/workflows/{wf}/runs?per_page=5").get("workflow_runs", [])
            if any(r["status"] in ("queued", "in_progress", "pending", "waiting", "requested") for r in runs):
                continue
            ultimo = max((datetime.fromisoformat(r["created_at"].replace("Z", "+00:00")) for r in runs), default=None)
            minutos = (ahora - ultimo).total_seconds() / 60 if ultimo else 1e9
            if minutos > maximo:
                api(f"actions/workflows/{wf}/dispatches", {"ref": "main"})
                print(f"{ahora:%H:%M} UTC · {wf}: {minutos:.0f} min sin correr → lanzado", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"{wf}: {type(e).__name__} {e}", flush=True)


def main():
    if sys.argv[1:] == ["una"]:
        revisar()
        return
    t0 = time.time()
    while time.time() - t0 < DURACION_MIN * 60:
        revisar()
        time.sleep(CADA_MIN * 60)
    try:
        api("actions/workflows/guardia.yml/dispatches", {"ref": "main"})   # relevo: la guardia sigue sin depender del cron
        print("guardia relanzada", flush=True)
    except Exception as e:  # noqa: BLE001
        print("no pude relanzar la guardia:", e, flush=True)


if __name__ == "__main__":
    main()
