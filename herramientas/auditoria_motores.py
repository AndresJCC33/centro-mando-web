"""Auditoría de los motores con el historial de la página (solo lee; no cambia nada).

Para cada deporte, con los juegos ya jugados y la foto tomada ANTES del inicio (datos/analisis_historial.json):
  - log-loss del motor y de Pinnacle (más bajo es mejor) y peso óptimo de mezcla motor + mercado
  - error del margen y del total esperados contra la línea del mercado
  - lado del motor contra la línea (hándicap) y contra el total, cuando difiere de la línea
Además: props de jugadores (lo que dice el modelo contra lo que pasó) y cobertura de motor por liga de fútbol.

Uso: python herramientas/auditoria_motores.py [desde AAAA-MM-DD]
"""
import json
import math
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime
from beisbol import DEPS as BEIS  # noqa: E402

DATOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "datos")
K3 = {"l": 0, "e": 1, "v": 2}


def _ll2(p, y):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return -(y * math.log(p) + (1 - y) * math.log(1 - p))


def _lg(p):
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def _mezcla_optima(pares):
    """Peso w (0 a 1) del motor en logit que minimiza el log-loss de w*motor + (1-w)*mercado (búsqueda en rejilla)."""
    mejor = (0.0, float("inf"))
    for i in range(21):
        w = i / 20
        ll = sum(_ll2(1 / (1 + math.exp(-(w * _lg(a) + (1 - w) * _lg(b)))), y) for a, b, y in pares) / len(pares)
        if ll < mejor[1]:
            mejor = (w, ll)
    return mejor


def juegos(desde=None):
    xs = json.load(open(os.path.join(DATOS, "analisis_historial.json"), encoding="utf-8"))["juegos"]
    out = []
    for x in xs:
        if not x.get("res") or x.get("gano") is None or (desde and x["inicio"][:10] < desde):
            continue
        try:
            if x.get("pm") and datetime.fromisoformat(x["t"]) > datetime.fromisoformat(x["inicio"]):
                continue   # foto después del inicio: el precio puede ser en vivo
        except (KeyError, ValueError):
            pass
        out.append(x)
    return out


def dos_lados(xs, dep):
    L = []
    for x in xs:
        if x["deporte"] != dep or x["tres"] or x["gano"] not in ("l", "v"):
            continue
        mots = [m[1][0] for m in x.get("mot") or [] if m[1] and m[1][0] is not None]
        if mots:
            L.append((sum(mots) / len(mots), x["pm"][0] if x.get("pm") else None, 1 if x["gano"] == "l" else 0, x))
    return L


def informe(desde=None):
    xs = juegos(desde)
    print(f"Juegos calificados{' desde ' + desde if desde else ''}: {len(xs)}  ({dict(Counter(x['deporte'] for x in xs))})\n")
    print("== Ganador: motor contra Pinnacle (log-loss; más bajo es mejor)")
    for dep in ("NBA", "NCAAB", "NHL", "NFL", "NCAAF", *BEIS):
        L = dos_lados(xs, dep)
        if not L:
            continue
        con = [(a, b, y) for a, b, y, _ in L if b is not None]
        poca = " (poca muestra)" if len(con) < 30 else ""
        if con:
            lm = sum(_ll2(a, y) for a, b, y in con) / len(con)
            lk = sum(_ll2(b, y) for a, b, y in con) / len(con)
            w, lw = _mezcla_optima(con)
            print(f"  {dep:6} n={len(con):4}{poca}: motor {lm:.4f} | Pinnacle {lk:.4f} | dif {lm - lk:+.4f} | mezcla óptima {w:.2f} → {lw:.4f}")
        else:
            lm = sum(_ll2(a, y) for a, b, y, _ in L) / len(L)
            base = sum(y for _, _, y, _ in L) / len(L)
            lb = sum(_ll2(base, y) for _, _, y, _ in L) / len(L)
            print(f"  {dep:6} n={len(L):4}: motor {lm:.4f} | sin mercado (tasa del local {base:.0%}: {lb:.4f})")
    print("\n== Margen y total esperados contra la línea (error medio; lado del motor cuando difiere de la línea)")
    for dep in ("NBA", "NCAAB", "NFL", "NCAAF"):
        m_e, l_e, t_e, tl_e, ats, ou = [], [], [], [], [], []
        for x in xs:
            if x["deporte"] != dep or not x.get("marc"):
                continue
            rl, rv = x["res"][:2]
            mm, tm = x["marc"][0] - x["marc"][1], x["marc"][0] + x["marc"][1]
            if x.get("hcp") is not None:
                m_e.append(abs(mm - (rl - rv)))
                l_e.append(abs(-x["hcp"] - (rl - rv)))
                d, cub = mm + x["hcp"], rl - rv + x["hcp"]
                if abs(d) >= 1 and cub != 0:
                    ats.append((d > 0) == (cub > 0))
            tl = x.get("tot_linea") or (x.get("tot") or {}).get("linea")
            if tl:
                t_e.append(abs(tm - (rl + rv)))
                tl_e.append(abs(tl - (rl + rv)))
                if abs(tm - tl) >= 1 and rl + rv != tl:
                    ou.append((tm > tl) == (rl + rv > tl))
        if m_e:
            print(f"  {dep:6} margen: motor {sum(m_e) / len(m_e):.2f} vs línea {sum(l_e) / len(l_e):.2f} (n={len(m_e)}) | "
                  f"lado del motor {sum(ats)}-{len(ats) - sum(ats)}" + (f" ({sum(ats) / len(ats):.0%})" if ats else ""))
        if t_e:
            print(f"  {'':6} total:  motor {sum(t_e) / len(t_e):.2f} vs línea {sum(tl_e) / len(tl_e):.2f} (n={len(t_e)}) | "
                  f"lado del motor {sum(ou)}-{len(ou) - sum(ou)}" + (f" ({sum(ou) / len(ou):.0%})" if ou else ""))
    print("\n== Fútbol (1X2): motor contra Pinnacle")
    F = [x for x in xs if x["deporte"] == "Fútbol" and x.get("pm") and x["gano"] in K3]
    con = [x for x in F if x.get("mot") and x["mot"][0][1] and len(x["mot"][0][1]) == 3]
    if con:
        lm = sum(-math.log(max(x["mot"][0][1][K3[x["gano"]]], 1e-6)) for x in con) / len(con)
        lk = sum(-math.log(max(x["pm"][K3[x["gano"]]], 1e-6)) for x in con) / len(con)
        print(f"  n={len(con)} motor {lm:.4f} | Pinnacle {lk:.4f} | dif {lm - lk:+.4f} | sin motor: {len(F) - len(con)} juegos")
        sin = Counter(x["liga"] for x in F if x not in con)
        print("  ligas sin motor:", ", ".join(f"{k} ({v})" for k, v in sin.most_common(10)))
    print("\n== Props de jugadores (picks informativos)")
    try:
        H = json.load(open(os.path.join(DATOS, "pick_dale.json"), encoding="utf-8"))["hist"].values()
        P = [h for h in H if (h.get("tipo") == "jugador" or h.get("cat") == "prop") and h.get("resultado") in ("GANADO", "PERDIDO")]
        if P:
            ok = sum(h["resultado"] == "GANADO" for h in P)
            pm = sum((h.get("primero") or h)["p"] for h in P) / len(P)
            ev = sum((h.get("primero") or h)["ev"] for h in P) / len(P)
            u = sum(h.get("unidades") or 0 for h in P)
            print(f"  n={len(P)}: acierto {ok / len(P):.1%} (el modelo esperaba {pm:.1%}) | {u:+.2f} u ({u / len(P):+.1%}) | valor estimado {ev:+.1%}")
    except (OSError, ValueError, KeyError):
        pass


if __name__ == "__main__":
    informe(sys.argv[1] if len(sys.argv) > 1 else None)
