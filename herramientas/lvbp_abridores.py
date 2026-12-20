"""LVBP: anota a qué hora aparece cada abridor y qué cuota tenía TriunfoBet en ese momento (solo registro, sin picks).

19-dic (Andrés): «las casas tal vez muevan las cuotas cuando saben el lanzador y nos podemos adelantar». Para medirlo:
- statsapi (la misma fuente de lvbp.com) no publica el abridor probable de la LVBP; aparece en el box cuando sale la
  alineación. Este script lo revisa y guarda la PRIMERA vez que lo ve, con la cuota de TriunfoBet de ese momento.
- La cuota de TriunfoBet cada 10 minutos ya queda en el historial de datos/triunfobet.json (tb_rapido).
Con eso, al cabo de unas semanas se ve si TriunfoBet mueve la línea después de conocerse el abridor.

Archivo: datos/lvbp_abridores.json  {game_pk: {fecha, inicio, local, visita, sp_local, sp_visita, visto, estado,
           tb_al_ver, tb_cierre, final}}
"""
import json
import os
import sys
import unicodedata
import urllib.request
from datetime import datetime, timedelta, timezone

AQUI = os.path.dirname(os.path.abspath(__file__))
DATOS = os.path.join(AQUI, "..", "datos")
ARCHIVO = os.path.join(DATOS, "lvbp_abridores.json")
TB = os.path.join(DATOS, "triunfobet.json")
API = "https://statsapi.mlb.com/api"
CCS = timezone(timedelta(hours=-4))
LIGA_LVBP = 135


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return json.loads(urllib.request.urlopen(req, timeout=25).read())


def ahora():
    return datetime.now(CCS).strftime("%Y-%m-%dT%H:%M")


def _n(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(s.split())


def cuota_tb(local, visita, inicio_utc):
    """ml y total de TriunfoBet para el juego (por nombres y hora), o None."""
    try:
        d = json.load(open(TB, encoding="utf-8"))
    except (OSError, ValueError):
        return None
    t0 = datetime.fromisoformat(inicio_utc.replace("Z", "+00:00"))
    for e in d.get("eventos", []):
        if e.get("torneo") != "LVBP":
            continue
        try:
            te = datetime.fromisoformat(e["inicio"])
        except (KeyError, ValueError):
            continue
        if abs((te - t0).total_seconds()) > 3 * 3600:
            continue
        if _n(e.get("local")) == _n(local) and _n(e.get("visita")) == _n(visita):
            return {"t": d.get("generado"), "ml": e.get("ml"), "tot": e.get("tot")}
    return None


def abridores(pk):
    f = get(f"{API}/v1.1/game/{pk}/feed/live")
    bs = f["liveData"]["boxscore"]["teams"]
    jug = f["gameData"].get("players", {})
    out = {}
    for lado in ("home", "away"):
        ids = bs[lado].get("pitchers") or []
        out[lado] = jug.get(f"ID{ids[0]}", {}).get("fullName") if ids else None
    return out, f["gameData"]["status"]["detailedState"]


def main():
    try:
        reg = json.load(open(ARCHIVO, encoding="utf-8"))
    except (OSError, ValueError):
        reg = {}
    hoy = datetime.now(CCS).date()
    cambios = 0
    for fecha in (hoy - timedelta(days=1), hoy):
        try:
            cal = get(f"{API}/v1/schedule?sportId=17&leagueId={LIGA_LVBP}&date={fecha}")
        except Exception as e:  # noqa: BLE001
            print("calendario:", e)
            continue
        for dt in cal.get("dates", []):
            for g in dt["games"]:
                pk = str(g["gamePk"])
                estado = g["status"]["detailedState"]
                local, visita = g["teams"]["home"]["team"]["name"], g["teams"]["away"]["team"]["name"]
                r = reg.get(pk) or {"fecha": str(fecha), "inicio": g["gameDate"], "local": local, "visita": visita}
                r["inicio"] = g["gameDate"]
                if g["status"]["abstractGameState"] == "Final":
                    if "final" not in r:
                        t = g["teams"]
                        r["final"] = [t["away"].get("score"), t["home"].get("score")]
                        r["estado_final"] = estado
                        reg[pk] = r
                        cambios += 1
                    continue
                if g["status"]["abstractGameState"] == "Live":
                    if "tb_cierre" not in r:   # la última cuota guardada antes de empezar
                        r.setdefault("tb_cierre", r.get("tb_ultima"))
                        reg[pk] = r
                        cambios += 1
                    continue
                # por jugar: la cuota de TriunfoBet de ahora (para tener la última antes del juego)
                tb = cuota_tb(local, visita, g["gameDate"])
                if tb and tb != r.get("tb_ultima"):
                    r["tb_ultima"] = tb
                    cambios += 1
                if not r.get("sp_local") or not r.get("sp_visita"):
                    try:
                        sp, est = abridores(pk)
                    except Exception as e:  # noqa: BLE001
                        print(pk, "feed:", e)
                        reg[pk] = r
                        continue
                    if sp["home"] and sp["away"]:
                        r.update(sp_local=sp["home"], sp_visita=sp["away"], visto=ahora(), estado=est, tb_al_ver=tb)
                        print(f"{visita} @ {local}: {sp['away']} vs {sp['home']} (visto {r['visto']}, {est})")
                        cambios += 1
                reg[pk] = r
    # se guardan los últimos 120 días
    corte = str(hoy - timedelta(days=120))
    reg = {k: v for k, v in reg.items() if v.get("fecha", "") >= corte}
    if cambios:
        with open(ARCHIVO, "w", encoding="utf-8") as f:
            json.dump(dict(sorted(reg.items(), key=lambda kv: (kv[1].get("inicio", ""), kv[0]))), f,
                      ensure_ascii=False, indent=1)
    print(f"{len(reg)} juegos registrados, {cambios} cambios")


if __name__ == "__main__":
    sys.exit(main())
