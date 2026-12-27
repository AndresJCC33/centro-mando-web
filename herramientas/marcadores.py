"""Respaldo del marcador (26-dic, Andrés: «tiene rato buscando marcador»).

El teléfono pide el marcador a ESPN (statsapi.mlb.com para la LVBP). Si esa consulta se cuelga o no pasa, la página y el reloj usan
este archivo, que está en el mismo sitio que ellos: datos/marcadores.json {juegos: {"ruta/evento": {t: segundos, j: lo mínimo de la
respuesta}}}. Lleva los juegos en curso y los terminados de los últimos dos días. Gratis; en cada corrida de tb_rapido.yml.
"""
import json
import os
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import reloj as R

ARCHIVO = os.path.join(R.DATOS, "marcadores.json")
ESPN = "https://site.api.espn.com/apis/site/v2/sports/"
MLB = "https://statsapi.mlb.com/api/v1/schedule?hydrate=linescore&gamePk="


def juego_mlb(j):
    """Un juego pospuesto vuelve con dos fechas y la vieja («Postponed») viene primero: vale la última que no se pospuso (27-dic, Caribes–Bravos)."""
    xs = [g for d in j["dates"] for g in d.get("games") or []]
    return ([g for g in xs if "postpon" not in ((g.get("status") or {}).get("detailedState") or "").lower()] or xs)[-1]


def bajar(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=10) as r:
        return json.loads(r.read())


def _de(x, *ks):
    return {k: x[k] for k in ks if x.get(k) is not None}


def minimo(k, j):
    """Solo lo que leen app.js y el reloj, con la misma forma de la fuente. Lanza KeyError o IndexError si no viene completo."""
    if k.startswith("mlb/"):
        g = juego_mlb(j)
        q = g.get("linescore") or {}
        ls = _de(q, "currentInning", "inningState", "isTopInning", "outs")
        ls["innings"] = [{s: _de(i.get(s) or {}, "runs") for s in ("home", "away")} for i in q.get("innings") or []]
        ls["teams"] = {s: _de((q.get("teams") or {}).get(s) or {}, "hits", "errors", "leftOnBase") for s in ("home", "away")}
        return {"dates": [{"games": [{"status": _de(g["status"], "abstractGameState", "detailedState"), "teams": {s: _de(g["teams"][s], "score") for s in ("home", "away")}, "linescore": ls}]}]}
    c = j["competitions"][0]
    s = c.get("status") or j["status"]
    est = {**_de(s, "period", "clock", "displayClock"), "type": {"state": s["type"]["state"], **_de(s["type"], "name", "completed")}}
    cs = [{"id": x["id"], "homeAway": x["homeAway"], "score": x.get("score"), "linescores": [_de(i, "value") for i in x.get("linescores") or []]} for x in c["competitors"]]
    if {x["homeAway"] for x in cs} != {"home", "away"}:
        raise KeyError("competitors")
    return {"competitions": [{"status": est, "competitors": cs}]}


def fase(k, j):
    if k.startswith("mlb/"):
        s = juego_mlb(j)["status"]
        if (s.get("detailedState") or "").startswith(("Warmup", "Pre-Game", "Delayed Start")):   # 27-dic: calentando, la liga ya dice «Live»
            return "pre"
        return {"Final": "post", "Live": "in"}.get(s.get("abstractGameState"), "pre")
    return j["competitions"][0]["status"]["type"]["state"]


def termino(k, j):
    """Final de verdad. Uno suspendido o aplazado también llega como «post», pero puede seguir: se vuelve a pedir."""
    if fase(k, j) != "post":
        return False
    if k.startswith("mlb/"):
        return not re.search("postpon|suspend|cancel", juego_mlb(j)["status"].get("detailedState") or "", re.I)
    return j["competitions"][0]["status"]["type"].get("completed", True)


def avance(j):
    """Por dónde va un juego de ESPN: periodo × 1000 + minutos jugados del periodo. Para saber si una respuesta es vieja."""
    s = j["competitions"][0]["status"]
    t, c = s["type"], str(s.get("displayClock") or "")
    if t.get("state") != "in":
        return 1e6 if t.get("state") == "post" else -1
    nom = t.get("name") or ""
    n = (s.get("period") or (2 if nom == "STATUS_SECOND_HALF" else 1)) * 1000
    if re.search("HALFTIME|END", nom):
        return n + 200
    if "'" in c or not c:
        return n + sum(int(x) for x in re.findall(r"\d+", c)[:2])
    m = re.match(r"(\d+):(\d+)", c)
    return n + 60 - (int(m[1]) + int(m[2]) / 60 if m else float(re.sub(r"[^\d.]", "", c) or 0) / 60)


def atras(k, a, j):
    """27-dic: ESPN contesta a ratos con lo de hace 45 min (Arezzo–Vicenza: del 50' y 1-1 al 38' y 0-0; 15 de 657 lecturas)."""
    return not k.startswith("mlb/") and fase(k, a) == "in" and avance(j) < avance(a) - 3


def resultado(k, j):
    """(local, visita, prórroga de fútbol) de un juego terminado de verdad, o None."""
    if not termino(k, j):
        return None
    if k.startswith("mlb/"):
        t = juego_mlb(j)["teams"]
        r = (t["home"].get("score"), t["away"].get("score"), False)
    else:
        c = j["competitions"][0]
        q = {x["homeAway"]: int(float(x["score"])) for x in c["competitors"]}
        r = (q["home"], q["away"], k.startswith("soccer/") and bool(re.search("AET|PEN", c["status"]["type"].get("name") or "")))
    return None if None in r else r


def sigue(i, desde, ahora):
    """¿Este juego sigue en curso según el marcador guardado? (hasta 8 h: la LVBP y las prórrogas pasan de la hora prevista)"""
    if ahora - desde > 8 * 3600:
        return False
    try:
        k = json.load(open(os.path.join(R.DATOS, "vivo_enlaces.json"), encoding="utf-8"))["juegos"].get(i, "").lstrip("!")
        m = json.load(open(ARCHIVO, encoding="utf-8"))["juegos"].get(k)
        return bool(m) and not termino(k, m["j"])
    except (OSError, ValueError, KeyError):
        return False


def actualizar(antes, inicios, ahora, abrir=bajar):
    """antes: lo publicado; inicios: {enlace: hora de inicio en segundos}. Un final no se vuelve a pedir; si falla, queda lo que había."""
    out = {k: v for k, v in antes.items() if k in inicios and ahora - inicios[k] < 50 * 3600}
    pedir = [k for k, t in inicios.items() if 0 < ahora - t < 50 * 3600 and not (k in out and termino(k, out[k]["j"]))
             and (ahora - t < 8 * 3600 or k not in out)]

    def uno(k):
        try:
            j = minimo(k, abrir(MLB + k[4:] if k.startswith("mlb/") else "{}{}/scoreboard/{}".format(ESPN, *k.rsplit("/", 1))))
        except Exception as e:  # noqa: BLE001  la fuente falla de mil maneras; se cuenta y se sigue
            return k, e
        if fase(k, j) == "post" and not termino(k, j) and not k.startswith("mlb/"):
            try:         # a ratos ESPN sigue diciendo «suspendido» de un juego que ya se reanudó (26-dic): manda el resumen del juego
                j = minimo(k, abrir("{}{}/summary?event={}".format(ESPN, *k.rsplit("/", 1)))["header"])
            except Exception as e:  # noqa: BLE001
                print("sin confirmar", k, type(e).__name__)
        a = antes.get(k)
        if a and atras(k, a["j"], j):      # un marcador no retrocede: decide el resumen; si tampoco avanza, queda lo que había (hasta 20 min)
            try:
                j = minimo(k, abrir("{}{}/summary?event={}".format(ESPN, *k.rsplit("/", 1)))["header"])
            except Exception as e:  # noqa: BLE001
                print("viejo sin confirmar", k, type(e).__name__)
            if atras(k, a["j"], j) and ahora - a["t"] < 20 * 60:
                print("respuesta vieja de ESPN, se deja la anterior:", k)
                return k, None
        return k, j
    mal = 0
    with ThreadPoolExecutor(8) as ex:
        for k, j in ex.map(uno, pedir):
            if isinstance(j, Exception):
                mal += 1
            elif j and fase(k, j) != "pre":
                out[k] = {"t": int(ahora), "j": j}
    return out, len(pedir), mal


def main():
    lee = lambda n: json.load(open(os.path.join(R.DATOS, n), encoding="utf-8"))
    ini = {g["id"]: g["inicio"] for g in lee("juegos_analisis.json").get("juegos") or [] if not g.get("sin_hora")}
    dias = os.path.join(R.DATOS, "dias")
    for n in sorted(os.listdir(dias))[-3:]:
        for i, f in (lee(os.path.join("dias", n)).get("juegos") or {}).items():
            ini.setdefault(i, f["g"]["inicio"])
    inicios = {e.lstrip("!"): R.datetime.fromisoformat(ini[i]).timestamp() for i, e in lee("vivo_enlaces.json")["juegos"].items() if i in ini}
    try:
        antes = lee("marcadores.json")["juegos"]
    except (OSError, ValueError, KeyError):
        antes = {}
    out, n, mal = actualizar(antes, inicios, time.time())
    with open(ARCHIVO, "w", encoding="utf-8") as f:
        json.dump({"juegos": out}, f, ensure_ascii=False, separators=(",", ":"))
    print(f"marcadores de respaldo: {len(out)} juegos ({n} pedidos, {mal} fallaron), {os.path.getsize(ARCHIVO) / 1024:.1f} KB")


if __name__ == "__main__":
    main()
