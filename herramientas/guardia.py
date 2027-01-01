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
    "revisor.yml": (12, 40),   # 27-dic: ¿lo publicado es verdad?
    "ojo.yml": (120, 100000),   # 27-dic: la página abierta con un navegador
    "precios.yml": (175, 360),   # gasta créditos de The Odds API: ~6 corridas de día y a lo más 1-2 de noche
}
# 26-dic: de 11 pm a 1:59 am de Caracas todavía hay juegos (NBA y NHL del Pacífico): la foto de antes de empezar, las cuotas y el reloj siguen
TRASNOCHE, FLUJOS_TRASNOCHE = {3, 4, 5}, {"tb_rapido.yml": 12, "lvbp_abridores.yml": 15}   # 1-ene: en México se juega hasta la 1 o 2 am de aquí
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


def lvbp_cerca(reg, ahora):
    """27-dic: ¿hay un juego de la LVBP que arranca en las próximas 3 horas (o ya le tocaba) y todavía no tiene abridores o alineación?
    Salen de 30 min a 2 h 30 antes: en ese rato se mira cada 5 minutos, no cada 15."""
    for r in reg.values():
        d = datetime.fromisoformat(r["inicio"].replace("Z", "+00:00")) - ahora
        if timedelta(hours=-1.5) < d < timedelta(hours=3) and "final" not in r and "tb_cierre" not in r and not (r.get("sp_local") and r.get("alineacion")):
            return True
    return False


def revisar(ahora=None):
    ahora = ahora or datetime.now(timezone.utc)
    apuro = {}
    try:
        if lvbp_cerca(_raw("lvbp_abridores.json"), ahora):
            apuro["lvbp_abridores.yml"] = 4
    except Exception as e:  # noqa: BLE001
        print("lvbp cerca:", type(e).__name__, e, flush=True)
    for wf, (de_dia, de_noche) in FLUJOS.items():
        maximo = de_dia if ahora.hour in HORAS_MOTORES else FLUJOS_TRASNOCHE.get(wf, de_noche) if ahora.hour in TRASNOCHE else de_noche
        try:
            activo, ultimo = _ultimo(wf, REPO, TOKEN, ahora)
            if activo:
                continue
            minutos = (ahora - ultimo).total_seconds() / 60 if ultimo else 1e9
            if minutos > min(maximo, apuro.get(wf, maximo)):
                api(f"actions/workflows/{wf}/dispatches", {"ref": "main"})
                print(f"{ahora:%H:%M} UTC · {wf}: {minutos:.0f} min sin correr → lanzado", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"{wf}: {type(e).__name__} {e}", flush=True)


CIERRE_MIN, COMPLETA_MIN = 85, 175
# 28-dic: la completa de las 9:40 pm es la que trae los juegos de mañana (la NBA abre sus líneas de noche). GitHub se la saltó el
# 27-dic y la página pasó la madrugada sin los juegos de la NBA del 28.
NOCHE_PRECIOS = (2, 3, 4)   # UTC: de 10 pm a 12:59 am de Caracas


def modo_precios(ahora, ult, comp):
    """Qué corrida de precios toca: "" completa, "cierre" o None (ninguna)."""
    m = (ahora - comp).total_seconds() / 60 if comp else 1e9
    if ahora.hour in NOCHE_PRECIOS:
        corte = ahora.replace(hour=1, minute=0, second=0, microsecond=0)   # 9 pm de Caracas
        hace = (ahora - ult).total_seconds() / 60 if ult else 1e9
        if (comp is None or comp < corte) and hace >= 30:
            return ""
    if ahora.hour not in HORAS_MOTORES or (ult and (ahora - ult).total_seconds() / 60 < CIERRE_MIN):
        return None
    return "" if m >= COMPLETA_MIN - 20 else "cierre"


def revisar_precios(ahora=None):
    """21-dic (auditoría): el precio de Pinnacle se quedaba hasta 3 horas viejo porque GitHub se salta los horarios de cierre.
    De día, si pasan 85 minutos sin corrida de precios, se lanza una: completa si la última completa tiene 3 horas o más;
    si no, de cierre (solo las ligas con partidos en la próxima hora y media, pocos créditos)."""
    ahora = ahora or datetime.now(timezone.utc)
    if ahora.hour not in HORAS_MOTORES and ahora.hour not in NOCHE_PRECIOS:
        return
    try:
        activo, ult = _ultimo("precios.yml", REPO, TOKEN)
        if activo:
            return
        with urllib.request.urlopen(f"https://raw.githubusercontent.com/{REPO}/main/datos/precios.json", timeout=30) as r:
            comp = json.loads(r.read()).get("completa")
        modo = modo_precios(ahora, ult, datetime.fromisoformat(comp) if comp else None)
        if modo is None:
            return
        api("actions/workflows/precios.yml/dispatches", {"ref": "main", "inputs": {"modo": modo}})
        print(f"{ahora:%H:%M} UTC · precios.yml: {modo or 'completa'} lanzada", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"precios: {type(e).__name__} {e}", flush=True)


COLA_MIN = 10


def perdida(r, ahora, otras):
    """28-dic: GitHub tuvo una corrida del revisor 22 min «en cola» sin arrancarla, y en ese estado no deja cancelarla. Contaba como en marcha,
    nadie lanzaba otra y el revisor estuvo 38 min parado. Si alguna creada después ya arrancó, no es que haya cola: esa no cuenta y se lanza otra."""
    t = lambda x: datetime.fromisoformat(x["created_at"].replace("Z", "+00:00"))  # noqa: E731
    return r["status"] == "queued" and ahora - t(r) > timedelta(minutes=COLA_MIN) and any(
        t(q) > t(r) and (q["status"] == "in_progress" or q.get("conclusion") == "success") for q in otras())


def _ultimo(wf, repo, token, ahora=None):
    runs = api(f"actions/workflows/{wf}/runs?per_page=10", repo=repo, token=token).get("workflow_runs", [])
    if repo == REPO:      # en el privado no se repite: la perdida puede arrancar después y sus minutos están contados
        runs = [r for r in runs if not perdida(r, ahora or datetime.now(timezone.utc), lambda: api("actions/runs?per_page=50").get("workflow_runs", []))]
    activo = any(r["status"] in ("queued", "in_progress", "pending", "waiting", "requested") for r in runs)
    # 26-dic: una corrida cancelada no cuenta como hecha (los precios se quedaban hasta casi 3 h sin actualizar)
    return activo, max((datetime.fromisoformat(r["created_at"].replace("Z", "+00:00")) for r in runs if r.get("conclusion") != "cancelled"), default=None)


MINUTOS_TOPE_BAJAS = 1960
MINUTOS_TOPE = 1925      # de 2.000: lo que queda por encima es para la corrida de la mañana, que sin ella la NBA se queda sin motor (la LVBP ya no gasta: 1-ene)
# 28-dic: las bajas de la noche llevaron la cuenta a 1.948 y en la mañana no salió la cartelera: la NBA del día quedaba sin motor. La primera
# del día tiene su propio tope (unos 8 minutos; si no sale, el respaldo de GitHub la corre a media mañana y gasta más)
MINUTOS_TOPE_DIA = 1985


def seis_am(ahora):
    """Las 6 am de Caracas de hoy, en UTC: desde ahí cuenta la cartelera del día."""
    return (ahora - timedelta(hours=4)).replace(hour=6, minute=0, second=0, microsecond=0) + timedelta(hours=4)


def minutos_privado(ahora):
    """Minutos del repo privado en el mes (UTC). Cada corrida se redondea hacia arriba; GitHub cuenta ~3 % más (26-dic: 1.801 contra 1.751)."""
    t = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00"))  # noqa: E731
    n = 0
    for p in range(1, 11):
        rs = api(f"actions/runs?per_page=100&page={p}&created=%3E%3D{ahora:%Y-%m}-01", repo=PRIV, token=TOKEN_PRIV).get("workflow_runs", [])
        n += sum(-(-(t(r["updated_at"]) - t(r["run_started_at"])).total_seconds() // 60) for r in rs)
        if len(rs) < 100:
            break
    return n * 1.03


def revisar_privado(ahora=None):
    """Repo privado (hub): la cartelera tiene que haber corrido desde las 6:00 am (y desde las 5:00 pm en la tarde) y la
    corrida de motores, después de cada una. 26-dic: antes se relanzaba cada 90 min hubiera o no algo nuevo y se llevó el 90 % de los
    2.000 minutos gratis del mes; los marcadores y las cuotas ya no salen de ahí. El hub de la tarde (cierre NBA) también va aquí:
    el horario de GitHub lo corría pasadas las 11 pm."""
    if not TOKEN_PRIV:
        return
    ahora = ahora or datetime.now(timezone.utc)
    cc = ahora - timedelta(hours=4)
    hm = cc.hour * 60 + cc.minute
    usados = None

    def alcanza(tope=MINUTOS_TOPE):       # se cuenta solo cuando toca lanzar algo
        nonlocal usados
        if usados is None:
            usados = minutos_privado(ahora)
            print(f"{ahora:%H:%M} UTC · minutos del repo privado este mes: ~{usados:.0f}", "" if usados < MINUTOS_TOPE else "→ se guardan para la corrida de la mañana", flush=True)
        return usados < tope
    try:
        activo, ult = _ultimo("cartelera_auto.yml", PRIV, TOKEN_PRIV)
        corte = None
        if 17 * 60 + 30 <= hm and cc.year >= 2027:     # hasta el 1-ene los minutos que quedan son para abridores y bajas
            corte = cc.replace(hour=17, minute=0, second=0, microsecond=0)
        elif 6 * 60 + 25 <= hm:
            corte = cc.replace(hour=6, minute=0, second=0, microsecond=0)
        corte_utc = corte + timedelta(hours=4) if corte else None   # cc es la hora de Caracas guardada como UTC
        primera = ult is None or ult < seis_am(ahora)
        if corte and not activo and (ult is None or ult < corte_utc) and alcanza(MINUTOS_TOPE_DIA if primera else MINUTOS_TOPE):
            # con los minutos contados se arma solo la de hoy: la de mañana hacía correr los motores otra vez
            fecha = "" if alcanza() else f"{cc:%Y-%m-%d}"
            api("actions/workflows/cartelera_auto.yml/dispatches", {"ref": "main", "inputs": {"fecha": fecha, "seco": "false"}}, PRIV, TOKEN_PRIV)
            print(f"{ahora:%H:%M} UTC · privado cartelera_auto: no corrió desde {corte:%H:%M} → lanzada{', solo la de hoy' if fecha else ''}", flush=True)
    except Exception as e:  # noqa: BLE001
        print("privado cartelera_auto:", type(e).__name__, e, flush=True)
    for wf, corte in tocan_motores(cc):
        try:
            activo, ult = _ultimo(wf, PRIV, TOKEN_PRIV)
            if not activo and (ult is None or ult < corte + timedelta(hours=4)) and alcanza():
                api(f"actions/workflows/{wf}/dispatches", {"ref": "main", "inputs": {"fecha": "", "seco": "false"} if wf == "correr_todo.yml" else {"seco": "false"}}, PRIV, TOKEN_PRIV)
                print(f"{ahora:%H:%M} UTC · privado {wf}: no corrió desde {corte:%H:%M} → lanzado", flush=True)
        except Exception as e:  # noqa: BLE001
            print("privado", wf, type(e).__name__, e, flush=True)


def _raw(ruta):
    req = urllib.request.Request(f"https://raw.githubusercontent.com/{REPO}/main/datos/{ruta}?{int(time.time())}", headers={"User-Agent": "guardia"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def baja_que_pide_motor(cambios, ult, ahora):
    """26-dic (Andrés: «alguna lesión o baja en NBA, se corra el motor»). El último cambio del reporte oficial, de un jugador clave de un
    juego de hoy que no ha empezado, posterior a la última corrida; o None. Se juntan los de 20 min, salvo que falte menos de una hora.
    El reporte tarda unos minutos en publicarse: por eso los 6 de margen."""
    t = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00"))  # noqa: E731
    hoy, xs = (ahora - timedelta(hours=4)).date(), []
    for c in cambios:
        p = c["juego"].split("|")
        ini = t(p[3])
        if p[0] != "NBA" or (ini - timedelta(hours=4)).date() != hoy or ini - ahora < timedelta(minutes=10) or (c.get("de"), c.get("a")) == ("Probable", "Disponible"):
            continue
        if ult and t(c["t"]) + timedelta(minutes=6) <= ult or ult and ahora - ult < timedelta(minutes=20) and ini - ahora > timedelta(minutes=60):
            continue
        xs.append(c)
    return max(xs, key=lambda c: t(c["t"])) if xs else None


def con_cartelera(ahora, *corridas):
    """28-dic: antes de la cartelera de la mañana el motor NBA corre en vano («sin cartelera: no se corrió», dos veces esa madrugada, 6 minutos).
    La corrida de la mañana lee el reporte entero. corridas: cuándo salió la última cartelera y la última corrida completa."""
    return any(u and u >= seis_am(ahora) for u in corridas)


def revisar_bajas(ahora=None):
    """Lanza el motor NBA cuando cambia el reporte y, en cuanto termina cualquier corrida de motores, trae sus números a la página."""
    if not TOKEN_PRIV:
        return
    ahora = ahora or datetime.now(timezone.utc)
    try:
        a1, u1 = _ultimo("nba_bajas.yml", PRIV, TOKEN_PRIV)
        a2, u2 = _ultimo("correr_todo.yml", PRIV, TOKEN_PRIV)
        ult = max([u for u in (u1, u2) if u], default=None)
        a3, u3 = _ultimo("cartelera_auto.yml", PRIV, TOKEN_PRIV)
        if not (a1 or a2 or a3) and con_cartelera(ahora, u3, u2):
            rep = _raw("reportes.json")
            c = baja_que_pide_motor((rep.get("cambios") or []) + (rep.get("entregas") or []), ult, ahora)
            if c and minutos_privado(ahora) < MINUTOS_TOPE_BAJAS:
                api("actions/workflows/nba_bajas.yml/dispatches", {"ref": "main", "inputs": {"fecha": "", "seco": "false"}}, PRIV, TOKEN_PRIV)
                print(f"{ahora:%H:%M} UTC · NBA: {c['nombre']} {c['de']} → {c['a']}: motor lanzado", flush=True)
        fin = max((datetime.fromisoformat(r["updated_at"].replace("Z", "+00:00")) for wf in ("nba_bajas.yml", "correr_todo.yml")
                   for r in api(f"actions/workflows/{wf}/runs?per_page=3", repo=PRIV, token=TOKEN_PRIV).get("workflow_runs", [])
                   if r["status"] == "completed" and r.get("conclusion") == "success"), default=None)
        act, ua = _ultimo("actualizar.yml", REPO, TOKEN)
        if fin and not act and ua and ua < fin:
            api("actions/workflows/actualizar.yml/dispatches", {"ref": "main"})
            print(f"{ahora:%H:%M} UTC · motores terminaron {fin:%H:%M}: se traen a la página", flush=True)
    except Exception as e:  # noqa: BLE001
        print("bajas NBA:", type(e).__name__, e, flush=True)


def tocan_motores(cc):
    """Qué flujo privado tiene que haber corrido ya, y desde qué hora (cc: hora de Caracas)."""
    a = lambda h, m=0: cc.replace(hour=h, minute=m, second=0, microsecond=0)  # noqa: E731
    out = [("correr_todo.yml", a(6))] if cc >= a(6, 50) else []
    if cc.year >= 2027:      # con los minutos renovados (1-ene): cuatro corridas completas al día; lo demás, cuando pasa algo (abridores, bajas)
        out = next(([("correr_todo.yml", c)] for d, c in ((a(21), a(20, 30)), (a(18), a(17)), (a(12, 30), a(12)), (a(6, 50), a(6))) if cc >= d), [])
        if cc >= a(19, 40):
            out.append(("hub.yml", a(19)))
    return out


def main():
    if sys.argv[1:] == ["privado"]:   # prueba: solo mira el repo privado (no lanza nada si todo está al día)
        revisar_privado()
        revisar_bajas()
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
        revisar_bajas()
        time.sleep(CADA_MIN * 60)
    try:
        api("actions/workflows/guardia.yml/dispatches", {"ref": "main"})   # relevo: la guardia sigue sin depender del cron
        print("guardia relanzada", flush=True)
    except Exception as e:  # noqa: BLE001
        print("no pude relanzar la guardia:", e, flush=True)


if __name__ == "__main__":
    main()
