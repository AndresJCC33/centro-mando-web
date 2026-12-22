"""Rendimiento de las operaciones simuladas."""
from . import mercados, origen


def _resumen(ops):
    g, p = sum(o["estado"] == "GANADA" for o in ops), sum(o["estado"] == "PERDIDA" for o in ops)
    d = len(ops) - g - p
    monto = sum(o["monto"] for o in ops if o["estado"] in ("GANADA", "PERDIDA"))
    neto = round(sum(o["neto"] or 0 for o in ops), 2)
    return {"operaciones": len(ops), "ganadas": g, "perdidas": p, "devueltas": d, "acierto": round(g / (g + p), 4) if g + p else None,
            "apostado": round(monto, 2), "neto": neto, "rendimiento": round(neto / monto, 4) if monto else None}


def _grupos(ops, clave):
    gs = {}
    for o in ops:
        gs.setdefault(clave(o), []).append(o)
    return sorted(({"grupo": k, **_resumen(v)} for k, v in gs.items()), key=lambda x: -x["operaciones"])


def calcular(db, ronda=None):
    """ronda None = la actual; 0 = todas."""
    ronda = db.leer("ronda", 1) if ronda is None else ronda
    ops = db.filas("SELECT o.*, p.deporte, p.liga, p.mercado, p.cat, p.cuota AS c0, p.cuota_cierre, p.p FROM operaciones o "
                   "JOIN piernas p ON p.id = (SELECT MIN(id) FROM piernas WHERE operacion_id = o.id) "
                   "WHERE o.estado <> 'ABIERTA' AND (? = 0 OR o.ronda = ?) ORDER BY o.liquidada, o.id", ronda, ronda)
    ab = db.una("SELECT COUNT(*) n, COALESCE(SUM(monto), 0) monto FROM operaciones WHERE estado = 'ABIERTA' AND (? = 0 OR ronda = ?)", ronda, ronda)
    r = _resumen(ops)
    si = [o for o in ops if o["tipo"] == "simple"]
    jug = [o for o in si if o["estado"] in ("GANADA", "PERDIDA")]
    r["esperado"] = round(sum(o["p"] or 0 for o in jug) / len(jug), 4) if jug else None       # acierto que daba el Centro de Mando
    cl = [o["c0"] / o["cuota_cierre"] - 1 for o in si if o["cuota_cierre"]]
    r["contra_cierre"] = round(sum(cl) / len(cl), 4) if cl else None                          # + = se entró a mejor cuota que la última vista
    # curva del total de créditos, y su mayor caída
    ini = db.valor("SELECT monto FROM movimientos WHERE tipo = 'INICIO' AND ronda = ?", ronda or db.leer("ronda", 1)) or 0
    tot, maxi, caida, curva = ini, ini, 0.0, [{"cuando": None, "total": ini}]
    for o in ops:
        tot = round(tot + (o["neto"] or 0), 2)
        maxi = max(maxi, tot)
        caida = max(caida, (maxi - tot) / maxi if maxi > 0 else 0)
        curva.append({"cuando": o["liquidada"], "total": tot})
    r["caida_maxima"] = round(caida, 4)
    signo, racha = None, 0
    for o in reversed([o for o in ops if o["estado"] in ("GANADA", "PERDIDA")]):
        if signo not in (None, o["estado"]):
            break
        signo, racha = o["estado"], racha + 1
    r["racha"] = {"tipo": signo, "n": racha}
    dias = {}
    for o in ops:
        dias.setdefault(o["liquidada"][:10], []).append(o)
    return {"resumen": r, "abiertas": ab, "curva": curva,
            "por_categoria": _grupos(si, lambda o: origen.NOMBRE_CAT.get(o["cat"], o["cat"])),
            "por_deporte": _grupos(si, lambda o: o["deporte"]),
            "por_mercado": _grupos(si, lambda o: mercados.NOMBRE[o["mercado"]]),
            "por_tipo": _grupos(ops, lambda o: "Combinada" if o["tipo"] == "combinada" else "Simple"),
            "por_dia": [{"dia": k, **_resumen(v)} for k, v in sorted(dias.items(), reverse=True)]}
