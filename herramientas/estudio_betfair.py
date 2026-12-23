"""Estudio 23-dic (Andrés quiere automatizar en Betfair): ¿Betfair Exchange paga más que el precio justo de Pinnacle?
Usa el historial de The Odds API (10 créditos por foto y liga). Para cada partido ya jugado: foto unas horas antes y foto justo
antes de empezar. Solo imprime valores calculados (no las cuotas). Uso: estudio_betfair.py CREDITOS HORAS"""
import collections, json, os, sys
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import precios as P

TOPE, HORAS = int(sys.argv[1]), float(sys.argv[2])
CLAVE_DE = {v[0]: k for k, v in P.LIGAS.items()}
BF = ("betfair_ex_eu", "betfair_ex_uk")
H = json.load(open(os.path.join(P.DATOS, "analisis_historial.json"), encoding="utf-8"))["juegos"]
dt = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00"))
juegos = [g for g in H if g.get("res") and not g.get("sin_hora") and (g["deporte"] == "Fútbol" or g["deporte"] in ("NBA", "NFL", "NHL")) and not g.get("prorroga")]
grupos = collections.defaultdict(list)
for g in juegos:
    k = CLAVE_DE.get(g["liga"])
    if k:
        t = dt(g["inicio"]).astimezone(timezone.utc)
        grupos[k, t.replace(minute=0)].append(g)
print("sin liga conocida:", collections.Counter(g["liga"] for g in juegos if g["liga"] not in CLAVE_DE).most_common(8))
orden = sorted(grupos.items(), key=lambda x: (-min(len(x[1]), 4), -x[0][1].timestamp()))
clave = P.clave_odds()
gasto, filas, sin = 0, [], collections.Counter()


def foto(liga, cuando):
    global gasto
    try:
        d, i = P.api(f"/historical/sports/{liga}/odds", clave, regions="eu", markets="h2h", oddsFormat="decimal", date=cuando.strftime("%Y-%m-%dT%H:%M:%SZ"))
    except Exception as e:  # nunca imprimir la dirección: lleva la clave
        sin["error " + (str(e)[:60] if str(e).startswith("HTTP") else type(e).__name__)] += 1
        return {}
    gasto += int(float(i.get("x-requests-last") or 10))
    return {e["id"]: e for e in d.get("data") or []}


def mercado(e, casas, clave_m="h2h"):
    for b in e["bookmakers"]:
        if b["key"] in casas:
            for m in b["markets"]:
                if m["key"] == clave_m:
                    return {o["name"]: o["price"] for o in m["outcomes"] if o.get("price", 0) > 1}, b.get("last_update")
    return None, None


for (liga, _), gs in orden:
    if gasto + 20 > TOPE:
        break
    ini = min(dt(g["inicio"]) for g in gs).astimezone(timezone.utc)
    A, B = foto(liga, ini - timedelta(hours=HORAS)), foto(liga, ini - timedelta(minutes=6))
    for g in gs:
        ea = next((e for e in A.values() if e["home_team"] == g["local"] and e["away_team"] == g["visita"]), None)
        eb = next((e for e in B.values() if e["home_team"] == g["local"] and e["away_team"] == g["visita"]), None)
        if not ea or not eb:
            sin["partido no hallado"] += 1
            continue
        pa, _ = mercado(ea, ("pinnacle",)); pb, _ = mercado(eb, ("pinnacle",)); ba, _ = mercado(ea, BF); bb, _ = mercado(eb, BF); la, _ = mercado(ea, BF, "h2h_lay")
        if not (pa and pb):
            sin["sin Pinnacle"] += 1
            continue
        if not ba:
            sin["sin Betfair"] += 1
            continue
        if set(ba) != set(pa) or len(pa) != len(pb):
            sin["mercado distinto"] += 1
            continue
        ja, jb = P.sin_margen({k: 1 / v for k, v in pa.items()}), P.sin_margen({k: 1 / v for k, v in pb.items()})
        gl, gv = g["res"][:2]
        gana = "Draw" if gl == gv else g["local"] if gl > gv else g["visita"]
        for n, o in ba.items():
            filas.append([g["deporte"], g["liga"], round(o, 2), round(ja[n], 4), round(jb[n], 4), int(n == gana), round(bb.get(n, 0), 2) if bb else 0,
                          round(la.get(n, 0), 2) if la else 0, len(filas) and None, f"{g['local']}|{g['inicio'][:10]}"])
print("créditos usados", gasto, "partidos", len({f[9] for f in filas}), "de", len(juegos), dict(sin))
import numpy as np
F = [f for f in filas]
rng = np.random.default_rng(1)


def linea(t, xs, com, lado="a"):
    """xs con cuota o y p justa; neta = 1 + (o-1)(1-com)"""
    if len(xs) < 5:
        return print(f"  {t:34s} n={len(xs)}")
    net = np.array([1 + (x[2] - 1) * (1 - com) for x in xs]); cl = net * np.array([x[4] for x in xs]) - 1
    u = np.where(np.array([x[5] for x in xs]) == 1, net - 1, -1.0)
    print(f"  {t:34s} n={len(xs):4d} valor al salir {np.mean(net * np.array([x[3] for x in xs]) - 1):+.2%} | cierre {cl.mean():+.2%} ±{1.96 * cl.std() / len(cl) ** .5:.2%} | resultado {u.sum():+.1f}u ({u.mean():+.1%})")


for com in (0.0, 0.02, 0.05):
    print(f"== comisión {com:.0%}")
    ev = lambda x: (1 + (x[2] - 1) * (1 - com)) * x[3] - 1
    linea("todas las selecciones", F, com)
    for m in (0.0, 0.01, 0.02, 0.03):
        linea(f"valor >= {m:.0%}, cuota <= 6", [x for x in F if ev(x) >= m and ev(x) <= .15 and x[2] <= 6], com)
    for d in ("Fútbol", "NBA", "NFL", "NHL"):
        linea(f"{d}, valor >= 1%", [x for x in F if x[0] == d and .01 <= ev(x) <= .15 and x[2] <= 6], com)
s = [x[7] / x[2] - 1 for x in F if x[7] > 1]
print("diferencia compra/venta (mediana):", f"{np.median(s):.1%}" if s else "sin dato", "| margen Betfair vs Pinnacle justa, mediana:", f"{np.median([x[2] * x[3] - 1 for x in F]):+.2%}")
print("ligas:", collections.Counter(x[1] for x in F).most_common(12))
