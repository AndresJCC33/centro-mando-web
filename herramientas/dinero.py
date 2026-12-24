"""Recomendado según el dinero (24-dic, pedido de Andrés): el lado que señalan los boletos, el dinero y la línea.

Regla (en hándicap y en total, con DraftKings):
  1. la mayoría del dinero (50 % o más) con la minoría de los boletos (menos de 50 %) y 15 puntos o más de diferencia;
  2. la línea se movió hacia ese mismo lado desde la apertura (mercado.json);
  3. sin repartos extremos (0-3 % o 97-100 %: todavía hay poco volumen).
Si se cumple solo la 1, no hay recomendación y se dice por qué. No toca los picks ni manda avisos: está en prueba.

De dónde sale: 156 juegos del 21 al 23-dic con el reparto de justo antes de empezar. Seguir el dinero sin mirar la línea queda
parejo (32-29, −0,2 u a la cuota de DraftKings); con la línea a favor, 21-11 (+7,7 u). Son pocos y la regla se escogió viendo esos
mismos juegos: lo que vale es lo que haga desde el 24-dic, por eso el registro separa «medida» (bf = 1) de lo de después.

Escribe datos/dinero.json {generado, rec: {id: {si: [...], no: {...}}}, hist: {«id|hcp»: {...}}, resumen: {medida, vivo}}
Uso: python herramientas/dinero.py   (lo corre tb_rapido.yml, cada ~15 min, después de dk_splits.py)
"""
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

DATOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "datos")
SALIDA = os.path.join(DATOS, "dinero.json")
CCS = timezone(timedelta(hours=-4))
DIF_MIN = 15
MERS = (("spread", "hcp"), ("total", "tot"))


def leer(n, si_no):
    try:
        with open(os.path.join(DATOS, n), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return si_no


def ini(t):
    return datetime.fromisoformat(str(t).replace("Z", "+00:00"))


def _apodo(t):
    x = re.findall(r"[a-z0-9]+", str(t or "").lower())
    return x[-1] if x else ""


def dec(a):
    return round(1 + (a / 100 if a > 0 else 100 / -a), 3)


def _signo(x):
    return "0" if x == 0 else f"{x:+g}"


def senales(d):
    """Lados con la mayoría del dinero y la minoría de los boletos. La línea del hándicap siempre es la del local."""
    out = []
    for mer, m in MERS:
        fs = (d.get("mercados") or {}).get(mer) or []
        if len(fs) != 2 or any(v <= 3 or v >= 97 for f in fs for v in f[2:4]):
            continue
        for sel, am, din, bol in fs:
            q = re.search(r"\s([+−-]?\d+(?:\.\d+)?)$", str(sel))
            if not q or not am or din < 50 or bol >= 50 or din - bol < DIF_MIN:
                continue
            ln, nom = float(q.group(1).replace("−", "-")), sel[:q.start()]
            if m == "tot":
                lado = "o" if nom == "Over" else "u"
            else:
                # primero el nombre completo: dos equipos pueden compartir la última palabra
                lado = "l" if nom == d["local"] else "v" if nom == d["visita"] else "l" if _apodo(nom) == _apodo(d["local"]) else "v"
                ln = ln if lado == "l" else -ln
            out.append({"m": m, "lado": lado, "linea": ln, "am": am, "cuota": dec(am), "din": din, "bol": bol})
    return out


def movimiento(s, mk):
    """(1 a favor, 0 quieta, -1 en contra; línea de apertura del local o del total; la de ahora)"""
    a, b = (mk.get("hcp0"), mk.get("hcp")) if s["m"] == "hcp" else (mk.get("tot0"), mk.get("tot"))
    if a is None or b is None or a == b:
        return 0, a, b
    hacia = ("l" if b < a else "v") if s["m"] == "hcp" else ("o" if b > a else "u")
    return (1 if hacia == s["lado"] else -1), a, b


def texto(s, local, visita):
    if s["m"] == "tot":
        return f"{'Más' if s['lado'] == 'o' else 'Menos'} de {s['linea']:g}"
    return f"{local} {_signo(s['linea'])}" if s["lado"] == "l" else f"{visita} {_signo(-s['linea'])}"


def _ln(s, x):
    """La línea vista desde el lado recomendado («+4.5»); en el total, el número."""
    return f"{x:g}" if s["m"] == "tot" else _signo(x if s["lado"] == "l" else -x)


def recomendar(d, mk, local, visita):
    """{si: recomendadas (hándicap primero), no: la señal que se quedó sin confirmar por la línea} o {}."""
    si, no = [], []
    for s in senales(d):
        mv, a, b = movimiento(s, mk or {})
        s["apuesta"] = texto(s, local, visita)
        if mv == 1:
            si.append(dict(s, de=_ln(s, a), a=_ln(s, b)))
        else:
            no.append(dict(s, por="contra" if mv else "quieta", **({"de": _ln(s, a), "a": _ln(s, b)} if mv else {})))
    r = {}
    if si:
        r["si"] = si
    elif no:
        r["no"] = max(no, key=lambda s: s["din"] - s["bol"])
    return r


def calificar(s, gl, gv):
    d = (gl - gv + s["linea"]) * (1 if s["lado"] == "l" else -1) if s["m"] == "hcp" else (gl + gv - s["linea"]) * (1 if s["lado"] == "o" else -1)
    return "G" if d > 0 else "P" if d < 0 else "N"


def poner_resultados(hist, ahora, juegos=None):
    """Con el marcador del historial del análisis (mismo id de juego). Si allá se corrige, aquí también."""
    H = {x["id"]: x for x in (juegos if juegos is not None else leer("analisis_historial.json", {}).get("juegos") or [])}
    for h in hist.values():
        x = H.get(h["juego"]) or {}
        if x.get("res") and ini(h["inicio"]) < ahora:
            if x.get("prorroga"):   # fútbol con tiempo extra: a los 90' no se sabe
                h.update(res=x["res"], r="N", u=0.0)
                continue
            r = calificar(h, *x["res"])
            h.update(res=x["res"], r=r, u=round(h["cuota"] - 1, 3) if r == "G" else -1.0 if r == "P" else 0.0)
        else:
            for q in ("res", "r", "u"):
                h.pop(q, None)


def resumen(hist):
    out = {}
    for nom, f in (("medida", lambda h: h.get("bf")), ("vivo", lambda h: not h.get("bf"))):
        o = {}
        for m in ("hcp", "tot", "todo"):
            xs = [h for h in hist.values() if f(h) and h.get("r") and (m == "todo" or h["m"] == m)]
            o[m] = {"g": sum(h["r"] == "G" for h in xs), "p": sum(h["r"] == "P" for h in xs), "n": sum(h["r"] == "N" for h in xs),
                    "u": round(sum(h["u"] for h in xs), 2)}
        out[nom] = o
    return out


def correr(ahora=None):
    ahora = ahora or datetime.now(timezone.utc)
    DK, MK, JA = leer("dk_splits.json", {}), leer("mercado.json", {}), leer("juegos_analisis.json", {})
    doc = leer("dinero.json", {})
    hist, rec = doc.get("hist") or {}, {}
    t = ahora.astimezone(CCS).isoformat(timespec="minutes")
    fresco = bool(DK.get("generado")) and ahora - ini(DK["generado"]) < timedelta(hours=2)
    G = {g["id"]: g for g in JA.get("juegos") or []}
    for k, d in (DK.get("juegos") or {}).items():
        g = G.get(k)
        if not g or not fresco or ini(g["inicio"]) <= ahora:
            continue
        mk = next((j for j in MK.get("juegos") or [] if (j.get("n_local") or j["local"]) == g["local"] and (j.get("n_visita") or j["visita"]) == g["visita"]
                   and abs((ini(j["inicio"]) - ini(g["inicio"])).total_seconds()) < 6 * 3600), None)
        r = recomendar(d, mk, g["local"], g["visita"])
        if r:
            rec[k] = r
        # registro: vale la última foto de antes de empezar
        vig = {s["m"]: s for s in r.get("si") or []}
        for _, m in MERS:
            c = f"{k}|{m}"
            if m in vig:
                hist[c] = dict(vig[m], juego=k, d=g["deporte"], lg=g.get("liga"), inicio=g["inicio"], local=g["local"], visita=g["visita"],
                               t=t, t0=(hist.get(c) or {}).get("t0") or t)
            else:
                hist.pop(c, None)
    # los que ya empezaron se quedan en la tarjeta con lo último que decían
    for k, r in (doc.get("rec") or {}).items():
        g = G.get(k)
        if k not in rec and g and ini(g["inicio"]) <= ahora:
            rec[k] = r
    poner_resultados(hist, ahora)
    lim = ahora - timedelta(days=5)
    hist = {k: h for k, h in hist.items() if h.get("r") or ini(h["inicio"]) > lim}
    doc = {"generado": t, "desde": "2026-12-24", "rec": rec, "hist": dict(sorted(hist.items(), key=lambda x: x[1]["inicio"], reverse=True)), "resumen": resumen(hist)}
    with open(SALIDA, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    v = doc["resumen"]["vivo"]["todo"]
    print(f"dinero: {sum('si' in r for r in rec.values())} juegos con recomendado, {sum('no' in r for r in rec.values())} sin confirmar por la línea; "
          f"registro desde el 24-dic {v['g']}-{v['p']} ({v['u']:+.2f} u)")
    return doc


if __name__ == "__main__":
    sys.exit(0 if correr() else 1)
