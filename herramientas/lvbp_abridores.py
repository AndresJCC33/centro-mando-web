"""Béisbol de invierno (LVBP y, desde el 1-ene, LIDOM y LMP): anota a qué hora aparece cada abridor y qué cuota tenía TriunfoBet en ese momento y corre el motor con ellos (caribe.py).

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
sys.path.insert(0, AQUI)
import beisbol  # noqa: E402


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
    t0, mejor = datetime.fromisoformat(inicio_utc.replace("Z", "+00:00")), None
    for e in d.get("eventos", []):
        if e.get("dep") != "Béisbol":   # 25-dic: en postemporada el torneo cambia de nombre; mandan equipos y hora
            continue
        try:
            te = datetime.fromisoformat(e["inicio"])
        except (KeyError, ValueError):
            continue
        dif = abs((te - t0).total_seconds())
        if dif > 3 * 3600:
            continue
        if beisbol.mismo(e.get("local"), local) and beisbol.mismo(e.get("visita"), visita) and (mejor is None or dif < mejor[0]):   # doble juego: el de hora más cercana
            mejor = (dif, {"t": d.get("generado"), "ml": e.get("ml"), "tot": e.get("tot")})
    return mejor[1] if mejor else None


def empezo(st):
    """27-dic: la liga marca «Live» desde que calientan (Warmup, hasta hora y media antes): eso NO es haber empezado. Por creerlo se dejaron
    de leer los abridores de Tigres–Magallanes y Caribes–Bravos el 26-dic."""
    return st.get("abstractGameState") == "Live" and not (st.get("detailedState") or "").startswith(("Warmup", "Pre-Game", "Delayed Start"))


def hora_real(g, juegos, t0=None):
    """El segundo de un doble juego sin hora fijada viene 5 minutos después del primero: se pone 2 h 30 después (27-dic: primero a las 4:00,
    segundo a las 6:30 en la liga y en TriunfoBet). Si el primero se alarga, se corre: mientras no empiece, faltan al menos 20 minutos."""
    if (g.get("status") or {}).get("startTimeTBD") and (g.get("gameNumber") or 1) > 1:
        eq = lambda x: {t["team"]["name"] for t in x["teams"].values()}  # noqa: E731
        uno = next((x for x in juegos if x.get("gameNumber") == 1 and eq(x) == eq(g)), None)
        if uno:
            t = datetime.fromisoformat(uno["gameDate"].replace("Z", "+00:00")) + timedelta(hours=2, minutes=30)
            t0 = t0 or datetime.now(timezone.utc)
            if t - timedelta(minutes=20) < t0 < t + timedelta(hours=4) and g["status"].get("abstractGameState") != "Final" and not empezo(g["status"]):
                m = t0 + timedelta(minutes=20)
                t = m + timedelta(minutes=-m.minute % 10, seconds=-m.second, microseconds=-m.microsecond)
            return max(t.strftime("%Y-%m-%dT%H:%M:%SZ"), g["gameDate"])
    return g["gameDate"]


_HAB = {}


def habituales(team_id, temporada, liga="LVBP"):
    """Los 9 bateadores con más apariciones en la temporada (los «titulares habituales») y sus apariciones."""
    k = (team_id, temporada)
    if k not in _HAB:
        d = get(f"{API}/v1/stats?stats=season&group=hitting&sportId=17&leagueId={beisbol.LIGAS[liga]['id']}&season={temporada}"
                f"&teamId={team_id}&playerPool=ALL&limit=80")
        # solo los que siguen en el equipo (los cambiados a otro equipo no cuentan como «faltan»)
        try:
            ros = get(f"{API}/v1/teams/{team_id}/roster?season={temporada}&rosterType=active")
            en_equipo = {x["person"]["id"] for x in ros.get("roster", [])}
        except Exception as e:  # noqa: BLE001
            print("roster:", e)
            en_equipo = None
        filas = []
        for sp in (d.get("stats") or [{}])[0].get("splits", []):
            if en_equipo and sp["player"]["id"] not in en_equipo:
                continue
            filas.append((int(sp["stat"].get("plateAppearances") or 0), sp["player"]["id"], sp["player"]["fullName"]))
        filas.sort(reverse=True)
        _HAB[k] = {"top": [f[1] for f in filas[:9]], "pa": {f[1]: f[0] for f in filas}, "nombre": {f[1]: f[2] for f in filas},
                   "max_pa": filas[0][0] if filas else 0}
    return _HAB[k]


def resumen_lineup(g, lado, liga="LVBP"):
    """Alineación oficial de un lado: nombres, cuántos titulares habituales juegan y cuáles faltan."""
    jug = (g.get("lineups") or {}).get("homePlayers" if lado == "home" else "awayPlayers") or []
    if len(jug) < 9:
        return None
    team = g["teams"][lado]["team"]["id"]
    pos = [(p.get("primaryPosition") or {}).get("abbreviation") or "" for p in jug]   # aquí MLB pone el puesto de ESTE juego (el DH sale como DH)
    try:
        h = habituales(team, g.get("season"), liga)
    except Exception as e:  # noqa: BLE001
        print("habituales:", e)
        return {"bateadores": [p["fullName"] for p in jug], "pos": pos, "ids": [p["id"] for p in jug]}
    ids = [p["id"] for p in jug]
    return {"bateadores": [p["fullName"] for p in jug], "pos": pos, "ids": ids,
            "habituales": sum(i in h["top"] for i in ids),
            "faltan": [h["nombre"][i] for i in h["top"] if i not in ids]}


def abridores(pk):
    f = get(f"{API}/v1.1/game/{pk}/feed/live")
    bs = f["liveData"]["boxscore"]["teams"]
    jug = f["gameData"].get("players", {})
    out = {}
    for lado in ("home", "away"):
        ids = bs[lado].get("pitchers") or []
        out[lado + "_id"] = ids[0] if ids else None
        out[lado] = jug.get(f"ID{ids[0]}", {}).get("fullName") if ids else None
    return out, f["gameData"]["status"]["detailedState"]


DESCANSO = 3   # con 3 o menos de sus 9 titulares habituales se avisa (a fin de temporada rotan importados y refuerzos)


def avisar_descanso(r, al):
    if r.get("liga") == "LIDOM":   # allí rotan tanto que 1 de cada 5 alineaciones saldría como «de descanso» (en LVBP y LMP, 1 de 30)
        return
    flojos = [(r["local" if k == "local" else "visita"], v) for k, v in al.items()
              if v and v.get("habituales") is not None and v["habituales"] <= DESCANSO]
    if not flojos:
        return
    sys.path.insert(0, AQUI)
    try:
        import avisar
    except Exception as e:  # noqa: BLE001
        print("avisar:", e)
        return
    lineas = []
    for eq, v in flojos:
        lineas.append(f"{eq}: {v['habituales']} de 9 titulares habituales. No juegan: {', '.join(v['faltan'])}.")
    tb = r.get("tb_ultima") or {}
    if tb.get("ml"):
        ml = tb["ml"]
        lineas.append(f"TriunfoBet ahora: {r['local']} {ml[0]} · {r['visita']} {ml[-1]}")
    lineas.append("Puede ser descanso o refuerzos recién llegados. El motor corre otra vez con esta alineación: revisa si la cuota ya la tomó en cuenta.")
    ok = avisar.enviar(f"{r.get('liga') or 'LVBP'}: alineación de descanso · {r['local']} 🏠 vs {r['visita']}", "\n".join(lineas), prioridad=3,
                       tags=["warning"])
    r["alineacion"]["avisado"] = bool(ok)
    print("Aviso de descanso:", ok, lineas)


def main():
    try:
        reg = json.load(open(ARCHIVO, encoding="utf-8"))
    except (OSError, ValueError):
        reg = {}
    hoy = datetime.now(CCS).date()
    cambios = 0
    for liga, fecha in ((d, f) for d in beisbol.DEPS for f in (hoy - timedelta(days=1), hoy)):
        lid = beisbol.LIGAS[liga]["id"]
        try:
            cal = get(f"{API}/v1/schedule?sportId=17&leagueId={lid}&date={fecha}&hydrate=lineups")
        except Exception as e:  # noqa: BLE001
            print("calendario:", e)
            continue
        for dt in cal.get("dates", []):
            for g in dt["games"]:
                pk = str(g["gamePk"])
                estado = g["status"]["detailedState"]
                local, visita = (beisbol.nombre(g["teams"][q]["team"]["name"]) for q in ("home", "away"))
                ini = hora_real(g, dt["games"])
                r = reg.get(pk) or {"fecha": str(fecha), **({"liga": liga} if liga != "LVBP" else {}), "local": local, "visita": visita}
                if "Determined" in local + visita:
                    continue
                if r.get("inicio") != ini:
                    r["inicio"] = ini
                    cambios += 1
                if g["status"]["abstractGameState"] == "Final":
                    if "final" not in r:
                        t = g["teams"]
                        r["final"] = [t["away"].get("score"), t["home"].get("score")]
                        r["estado_final"] = estado
                        reg[pk] = r
                        cambios += 1
                    continue
                if empezo(g["status"]):
                    if "tb_cierre" not in r:   # la última cuota guardada antes de empezar
                        r.setdefault("tb_cierre", r.get("tb_ultima"))
                        reg[pk] = r
                        cambios += 1
                    continue
                # por jugar: la cuota de TriunfoBet de ahora (para tener la última antes del juego)
                tb = cuota_tb(local, visita, ini)
                if tb and tb != r.get("tb_ultima"):
                    r["tb_ultima"] = tb
                    cambios += 1
                hl = g.get("lineups") or {}
                oficial = [[p["fullName"] for p in hl.get(k_) or []] for k_ in ("homePlayers", "awayPlayers")]
                vieja = r.get("alineacion") or {}
                cambio_al = vieja and all(len(x) >= 9 for x in oficial) and oficial != [
                    (vieja.get(k_) or {}).get("bateadores") for k_ in ("local", "visita")]
                if cambio_al and r.get("sp_local") and r.get("sp_visita"):   # 21-dic: cambió la alineación: el motor corre otra vez
                    al = {"local": resumen_lineup(g, "home", liga), "visita": resumen_lineup(g, "away", liga)}
                    if al["local"] and al["visita"]:
                        r["alineacion"].update(al, cambio=ahora())
                        print(f"{visita} @ {local}: cambió la alineación")
                        cambios += 1
                if "alineacion" not in r:
                    al = {"local": resumen_lineup(g, "home", liga), "visita": resumen_lineup(g, "away", liga)}
                    if al["local"] and al["visita"]:
                        r["alineacion"] = dict(al, visto=ahora(), tb_al_ver=tb)
                        cambios += 1
                        avisar_descanso(r, al)
                if True:   # 21-dic: se revisa siempre hasta que empiece, por si cambian al abridor a última hora
                    try:
                        sp, est = abridores(pk)
                    except Exception as e:  # noqa: BLE001
                        print(pk, "feed:", e)
                        reg[pk] = r
                        continue
                    ya = r.get("sp_local") and r.get("sp_visita")
                    if ya and sp["home"] and sp["away"] and (sp["home"], sp["away"]) != (r["sp_local"], r["sp_visita"]):
                        print(f"{visita} @ {local}: cambió el abridor ({r['sp_visita']} vs {r['sp_local']} -> {sp['away']} vs {sp['home']})")
                        r.update(sp_local=sp["home"], sp_visita=sp["away"], sp_id=[sp["home_id"], sp["away_id"]], cambio_sp=ahora())
                        cambios += 1
                    elif ya and sp["home"] and sp["away"] and not r.get("sp_id"):   # registro de antes del 1-ene: nombres sin número
                        r["sp_id"] = [sp["home_id"], sp["away_id"]]
                        cambios += 1
                    elif not ya and sp["home"] and sp["away"]:
                        r.update(sp_local=sp["home"], sp_visita=sp["away"], sp_id=[sp["home_id"], sp["away_id"]], visto=ahora(), estado=est, tb_al_ver=tb)
                        print(f"{visita} @ {local}: {sp['away']} vs {sp['home']} (visto {r['visto']}, {est})")
                        cambios += 1
                reg[pk] = r
    try:   # 1-ene: el motor de las tres ligas (caribe.py) corre en cada vuelta: unos segundos, sin librerías ni repo privado
        import caribe
        caribe.correr(reg, hoy)
    except Exception as e:  # noqa: BLE001
        print("motor de béisbol:", type(e).__name__, e)
    # se guardan los últimos 120 días
    corte = str(hoy - timedelta(days=800))
    reg = {k: v for k, v in reg.items() if v.get("fecha", "") >= corte}
    if cambios:
        with open(ARCHIVO, "w", encoding="utf-8") as f:
            json.dump(dict(sorted(reg.items(), key=lambda kv: (kv[1].get("inicio", ""), kv[0]))), f,
                      ensure_ascii=False, indent=1)
    print(f"{len(reg)} juegos registrados, {cambios} cambios")


if __name__ == "__main__":
    sys.exit(main())
