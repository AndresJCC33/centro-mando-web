"""¿Se da lo que dice el mercado? (21-dic, pedido de Andrés). Historial de los movimientos de la línea y su resultado.

Por cada juego se guarda la ÚLTIMA foto del mercado de antes de empezar (datos/mercado.json, cada media hora): la línea de
apertura, la última y hacia dónde se movió el ganador, el hándicap y el total; y, desde el 21-dic, el lado del «dinero
fuerte» de DraftKings (dk_splits.json). Al terminar se le pone el marcador (datos/resultados.json) y la página cuenta si se
dio, contra la línea de apertura y contra la última. Es seguimiento: no cambia los picks.

Escribe datos/mercado_historial.json {generado, desde, juegos: {id de ESPN: ficha}}. Ficha:
  d deporte · lg liga · i inicio · l local · v visita · f hora de la foto
  g  [lado, prob. de apertura, última prob., 1 si es fuerte]        ganador (lado l, v o e)
  h  [lado, línea del local de apertura, última, 1 si es fuerte]     hándicap
  t  [lado (o/u), línea de apertura, última, 1 si es fuerte]         total
  dk [[«h» o «t», lado, línea, % dinero, % boletos], …]              dinero fuerte
  r  [goles o puntos del local, de la visita]  · x 1 = se decidió después de los 90' (fútbol): no se califica
Uso: python herramientas/mercado_historial.py   (lo corre mercado.yml)
"""
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mercado import FUERTE_HCP, FUERTE_P  # noqa: E402
from beisbol import DEPS as BEIS  # noqa: E402

DATOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "datos")
SALIDA = os.path.join(DATOS, "mercado_historial.json")
CCS = timezone(timedelta(hours=-4))
FUERTE_TOT = {"NBA": 3, "NCAAB": 3, "NFL": 2, "NCAAF": 2.5, "NHL": 0.5, "Fútbol": 0.5, **{d: 1 for d in BEIS}}   # igual que en la página
MINIMO_P = 0.015   # menos que eso es «mercado quieto»


def leer(nombre, defecto):
    try:
        return json.load(open(os.path.join(DATOS, nombre), encoding="utf-8"))
    except (OSError, ValueError):
        return defecto


def ini(t):
    return datetime.fromisoformat(t.replace("Z", "+00:00"))


def _apodo(t):
    return re.sub(r"[^a-z0-9]", "", str(t or "").split()[-1].lower()) if t else ""


def dinero_fuerte(d):
    """Misma regla de la página: mayoría del dinero (50 %+) con minoría de los boletos y 20 puntos o más de diferencia."""
    out = []
    for mer, cl in (("spread", "h"), ("total", "t")):
        fs = (d.get("mercados") or {}).get(mer) or []
        if len(fs) != 2 or any(v <= 3 or v >= 97 for f in fs for v in (f[2], f[3])):
            continue
        for sel, _, din, bol in fs:
            m = re.search(r"\s([+−-]?\d+(?:\.\d+)?)$", str(sel))
            if din - bol < 20 or din < 50 or bol >= 50 or not m:
                continue
            ln, nom = float(m.group(1).replace("−", "-")), sel[:m.start()]
            if cl == "t":
                out.append(["t", "o" if nom == "Over" else "u", ln, din, bol])
            else:
                lado = "l" if nom == d.get("local") or _apodo(nom) == _apodo(d.get("local")) else "v"
                out.append(["h", lado, ln if lado == "l" else -ln, din, bol])   # la línea siempre es la del local
    return out


def ficha(j, foto, dk=None):
    """Lo que decía el mercado en su última foto; None si no se movió nada ni hay dinero fuerte."""
    r = {"d": j["deporte"], "lg": j.get("liga"), "i": j["inicio"], "l": j.get("n_local") or j["local"],
         "v": j.get("n_visita") or j["visita"], "f": foto}
    if j.get("p0") and j.get("p") and j.get("hacia") and (j.get("dp") or 0) >= MINIMO_P:
        h = j["hacia"]
        r["g"] = [h, round(j["p0"][h], 4), round(j["p"][h], 4), int(j["dp"] >= FUERTE_P or bool(j.get("volteo")))]
    if j["deporte"] in FUERTE_HCP and j.get("hcp0") is not None and j.get("hcp") is not None and j["hcp"] != j["hcp0"]:
        dh = j["hcp"] - j["hcp0"]
        r["h"] = ["l" if dh < 0 else "v", j["hcp0"], j["hcp"], int(abs(dh) >= FUERTE_HCP[j["deporte"]])]
    if j.get("tot0") is not None and j.get("tot") is not None and j["tot"] != j["tot0"]:
        dt = j["tot"] - j["tot0"]
        r["t"] = ["o" if dt > 0 else "u", j["tot0"], j["tot"], int(abs(dt) >= FUERTE_TOT.get(j["deporte"], 99))]
    if dk:
        r["dk"] = dk
    r["_tl"] = str(j.get("tl") or "")
    return r if any(k in r for k in ("g", "h", "t", "dk")) else None


def poner_resultado(r, res):
    gl, gv = res["gl"], res["gv"]
    if r.get("_tl") and res.get("tl") and r["_tl"] != str(res["tl"]):   # la foto tenía local y visita al revés que ESPN
        gl, gv = gv, gl
    r["r"] = [gl, gv]
    if r["d"] == "Fútbol" and re.search(r"AET|PEN", str(res.get("detalle", "")).upper()):
        r["x"] = 1
    r.pop("_tl", None)


def dk_por_juego(DK, JA):
    """{(local, visita, día): dinero fuerte} con los nombres de la página."""
    ids = {g["id"]: g for g in JA.get("juegos") or []}
    out = {}
    for k, d in (DK.get("juegos") or {}).items():
        g, x = ids.get(k), dinero_fuerte(d)
        if g and x:
            out[(g["local"], g["visita"], g["inicio"][:10])] = x
    return out


def registrar(H, M, DK, JA, ahora):
    n, dks = 0, dk_por_juego(DK, JA)
    for j in M.get("juegos") or []:
        if j.get("estado") != "pre" or j.get("congelado") or ini(j["inicio"]) <= ahora:
            continue
        dia = ini(j["inicio"]).astimezone(CCS).date().isoformat()
        r = ficha(j, M["generado"], dks.get((j.get("n_local"), j.get("n_visita"), dia)))
        if r:
            H[j["id"]] = r
            n += 1
        else:
            H.pop(j["id"], None)
    return n


def calificar(H, R, LV, ahora):
    n = 0
    lv = {(x["local"], x["visita"], ini(x["inicio"]).astimezone(CCS).date().isoformat()): x["final"]
          for x in sorted(LV.values(), key=lambda q: str(q.get("inicio")), reverse=True) if x.get("final")}   # doble juego: el primero
    for k, r in H.items():
        if "r" in r or ini(r["i"]) > ahora:
            continue
        if r["d"] in BEIS:
            f = lv.get((r["l"], r["v"], ini(r["i"]).astimezone(CCS).date().isoformat()))
            res = {"gl": f[1], "gv": f[0]} if f and None not in f else None   # el registro guarda visita, local
        else:
            res = R.get(k)
        if res:
            poner_resultado(r, res)
            n += 1
    return n


def escribir(H, ahora):
    # sin resultado después de 5 días (aplazados, cancelados): fuera
    H = {k: r for k, r in H.items() if "r" in r or ini(r["i"]) > ahora - timedelta(days=5)}
    H = dict(sorted(H.items(), key=lambda kv: kv[1]["i"], reverse=True))
    doc = {"generado": ahora.astimezone(CCS).isoformat(timespec="minutes"), "desde": min((r["i"][:10] for r in H.values()), default=None),
           "juegos": H}
    with open(SALIDA, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))


def correr():
    ahora = datetime.now(timezone.utc)
    H = leer("mercado_historial.json", {}).get("juegos") or {}
    a = registrar(H, leer("mercado.json", {"juegos": []}), leer("dk_splits.json", {}), leer("juegos_analisis.json", {}), ahora)
    R = leer("resultados.json", {})
    b = calificar(H, R.get("juegos") if isinstance(R.get("juegos"), dict) else R, leer("lvbp_abridores.json", {}), ahora)
    escribir(H, ahora)
    print(f"historial del mercado: {a} fotos al día, {b} calificados, {len(H)} juegos")


if __name__ == "__main__":
    correr()
