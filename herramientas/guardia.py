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
from datetime import datetime, timedelta, timezone

REPO = os.environ.get("GITHUB_REPOSITORY", "AndresJCC33/centro-mando-web")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
# 19-dic: con el token de Andrés (secreto MOTORES_TOKEN, solo «Actions» del repo privado) la guardia también relanza
# la cartelera y la corrida de los motores del hub cuando el cron de GitHub se atrasa.
PRIV = "AndresJCC33/centro-mando-motores"
TOKEN_PRIV = os.environ.get("MOTORES_TOKEN", "")
HORAS_MOTORES = set(range(10, 24)) | {0, 1, 2}   # UTC: de 6 am a 10:59 pm de Caracas
# flujo: (minutos máximos sin correr de día, de noche). Día = de 6 am a 10:59 pm de Caracas.
# 15-dic: de noche también, con más margen: tras el corte del cron de GitHub no quedaron precios ni análisis de «mañana».
FLUJOS = {
    "actualizar.yml": (40, 40),
    "mercado.yml": (40, 40),
    "motores_eeuu.yml": (70, 360),
    "jugadores.yml": (70, 70),
    "pickdale_prueba.yml": (70, 70),
    "tb_rapido.yml": (12, 100000),
    "lvbp_abridores.yml": (12, 100000),   # 20-dic: su horario de GitHub corrió solo 3 veces el domingo; perdió 3 de 4 abridores   # 19-dic: TriunfoBet cada 10 min de día (de noche lo cubre su propio horario)
    "centrobet.yml": (20, 45),   # 26-dic: se activa al terminar otros flujos, pero GitHub no avisa si los lanzó la guardia; estuvo 4 h sin revisar
    "precios.yml": (175, 360),   # gasta créditos de The Odds API: ~6 corridas de día y a lo más 1-2 de noche
}
# 26-dic: de 11 pm a 1:59 am de Caracas todavía hay juegos (NBA y NHL del Pacífico): la foto de antes de empezar, las cuotas y el reloj siguen
TRASNOCHE, FLUJOS_TRASNOCHE = {3, 4, 5}, {"tb_rapido.yml": 12}
DURACION_MIN = 340
CADA_MIN = 5


def api(ruta, datos=None, repo=None, token=None):
    req = urllib.request.Request(f"https://api.github.com/repos/{repo or REPO}/{ruta}",
                                 data=json.dumps(datos).encode() if datos is not None else None,
                                 method="POST" if datos is not None else "GET",
                                 headers={"Authorization": f"Bearer {token or TOKEN}", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        cuerpo = r.read()
        return json.loads(cuerpo) if cuerpo else {}


def revisar(ahora=None):
    ahora = ahora or datetime.now(timezone.utc)
    for wf, (de_dia, de_noche) in FLUJOS.items():
        maximo = de_dia if ahora.hour in HORAS_MOTORES else FLUJOS_TRASNOCHE.get(wf, de_noche) if ahora.hour in TRASNOCHE else de_noche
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


CIERRE_MIN, COMPLETA_MIN = 85, 175


def revisar_precios(ahora=None):
    """21-dic (auditoría): el precio de Pinnacle se quedaba hasta 3 horas viejo porque GitHub se salta los horarios de cierre.
    De día, si pasan 85 minutos sin corrida de precios, se lanza una: completa si la última completa tiene 3 horas o más;
    si no, de cierre (solo las ligas con partidos en la próxima hora y media, pocos créditos)."""
    ahora = ahora or datetime.now(timezone.utc)
    if ahora.hour not in HORAS_MOTORES:
        return
    try:
        activo, ult = _ultimo("precios.yml", REPO, TOKEN)
        if activo or (ult and (ahora - ult).total_seconds() / 60 < CIERRE_MIN):
            return
        with urllib.request.urlopen(f"https://raw.githubusercontent.com/{REPO}/main/datos/precios.json", timeout=30) as r:
            comp = json.loads(r.read()).get("completa")
        m = (ahora - datetime.fromisoformat(comp)).total_seconds() / 60 if comp else 1e9
        modo = "" if m >= COMPLETA_MIN - 20 else "cierre"
        api("actions/workflows/precios.yml/dispatches", {"ref": "main", "inputs": {"modo": modo}})
        print(f"{ahora:%H:%M} UTC · precios.yml: {modo or 'completa'} lanzada", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"precios: {type(e).__name__} {e}", flush=True)


def _ultimo(wf, repo, token):
    runs = api(f"actions/workflows/{wf}/runs?per_page=5", repo=repo, token=token).get("workflow_runs", [])
    activo = any(r["status"] in ("queued", "in_progress", "pending", "waiting", "requested") for r in runs)
    return activo, max((datetime.fromisoformat(r["created_at"].replace("Z", "+00:00")) for r in runs), default=None)


def revisar_privado(ahora=None):
    """Repo privado (hub): la cartelera tiene que haber corrido desde las 6:00 am (y desde las 5:00 pm en la tarde) y la
    corrida de motores no puede pasar más de 90 min sin correr de 6:50 am a 11:59 pm (hora de Caracas)."""
    if not TOKEN_PRIV:
        return
    ahora = ahora or datetime.now(timezone.utc)
    cc = ahora - timedelta(hours=4)
    hm = cc.hour * 60 + cc.minute
    try:
        activo, ult = _ultimo("cartelera_auto.yml", PRIV, TOKEN_PRIV)
        corte = None
        if 17 * 60 + 30 <= hm:
            corte = cc.replace(hour=17, minute=0, second=0, microsecond=0)
        elif 6 * 60 + 25 <= hm:
            corte = cc.replace(hour=6, minute=0, second=0, microsecond=0)
        corte_utc = corte + timedelta(hours=4) if corte else None   # cc es la hora de Caracas guardada como UTC
        if corte and not activo and (ult is None or ult < corte_utc):
            api("actions/workflows/cartelera_auto.yml/dispatches", {"ref": "main", "inputs": {"fecha": "", "seco": "false"}}, PRIV, TOKEN_PRIV)
            print(f"{ahora:%H:%M} UTC · privado cartelera_auto: no corrió desde {corte:%H:%M} → lanzada", flush=True)
    except Exception as e:  # noqa: BLE001
        print("privado cartelera_auto:", type(e).__name__, e, flush=True)
    if not 6 * 60 + 50 <= hm:
        return
    try:
        activo, ult = _ultimo("correr_todo.yml", PRIV, TOKEN_PRIV)
        minutos = (ahora - ult).total_seconds() / 60 if ult else 1e9
        if not activo and minutos > 90:
            api("actions/workflows/correr_todo.yml/dispatches", {"ref": "main", "inputs": {"fecha": "", "seco": "false"}}, PRIV, TOKEN_PRIV)
            print(f"{ahora:%H:%M} UTC · privado correr_todo: {minutos:.0f} min sin correr → lanzado", flush=True)
    except Exception as e:  # noqa: BLE001
        print("privado correr_todo:", type(e).__name__, e, flush=True)


def main():
    if sys.argv[1:] == ["privado"]:   # prueba: solo mira el repo privado (no lanza nada si todo está al día)
        revisar_privado()
        print("token del repo privado:", "sí" if TOKEN_PRIV else "NO ESTÁ", flush=True)
        return
    if sys.argv[1:] == ["una"]:
        revisar()
        return
    t0 = time.time()
    while time.time() - t0 < DURACION_MIN * 60:
        revisar()
        revisar_precios()
        revisar_privado()
        time.sleep(CADA_MIN * 60)
    try:
        api("actions/workflows/guardia.yml/dispatches", {"ref": "main"})   # relevo: la guardia sigue sin depender del cron
        print("guardia relanzada", flush=True)
    except Exception as e:  # noqa: BLE001
        print("no pude relanzar la guardia:", e, flush=True)


if __name__ == "__main__":
    main()
