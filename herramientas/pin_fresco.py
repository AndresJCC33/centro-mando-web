"""Pinnacle fresco antes de dar un pick de TriunfoBet (21-dic, auditoría del historial).

Por qué: las cuotas de TriunfoBet se leen cada ~10 minutos, pero el precio justo de Pinnacle se bajaba cada ~3 horas. Si
el mercado se movía en ese rato, TriunfoBet ya había movido y nosotros comparábamos su cuota nueva con un Pinnacle viejo:
parecía valor y no lo era. Medido del 18 al 21-dic: 66 apuestas de TriunfoBet con 3 % o más de valor «en el papel»
(promedio +5,1 %) valían −0,1 % contra el cierre real; y de las 38 que alcanzaron una foto nueva de Pinnacle antes del
juego, 31 ya no tenían valor. En las otras casas (cuota y Pinnacle bajados a la vez) el valor sí se sostiene (+2,9 %).

Qué hace:
  1. poner_al_dia: pasa al análisis, sin gastar créditos, los precios de Pinnacle más nuevos que ya se bajaron.
  2. confirmar: si TriunfoBet muestra 3 % o más y el precio de Pinnacle tiene más de 20 minutos, pide a The Odds API solo
     esos partidos y solo ese mercado (1 crédito por mercado y liga) y recalcula. Tope diario de créditos: TOPE_DIA.
  3. cada opción de TriunfoBet queda con conf = True/False; sin confirmar no hay pick ni aviso.
"""
import json
import os
import re
from datetime import datetime, timedelta, timezone

import precios as P

DATOS = P.DATOS
RUTA = os.path.join(DATOS, "pin_fresco.json")
TMP = "/tmp/pin_fresco.json"      # copia de esta corrida: si hay que rehacerla sobre datos nuevos, no se gasta dos veces
CCS = timezone(timedelta(hours=-4))
TOPE_DIA = 90                     # créditos al día para confirmar (el plan da ~650 al día y lo demás gasta ~500)
RESERVA = 800                     # con menos créditos que esto en el mes no se confirma (y entonces no hay pick de TriunfoBet)
VIEJO_NUEVO = 20                  # minutos: con un precio más viejo que esto, una opción nueva se confirma
VIEJO_VIVO = 45                   # minutos: un pick vivo se vuelve a confirmar en las 3 horas antes del juego
CONF_MAX = 30                     # minutos: hasta aquí el precio cuenta como confirmado
EV_MIN, EV_MAX, C_MAX = 0.03, 0.15, 4.0
EEUU = ("NBA", "NCAAB", "NHL", "NFL", "NCAAF")
MER = {"ml": "ml", "1x2": "ml", "dnb": "ml", "dc": "ml", "hcp": "hcp", "tot": "tot"}   # de qué mercado sale el precio justo
API_MER = {"ml": "h2h", "hcp": "spreads", "tot": "totals"}


def _t(s):
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=CCS)
    except ValueError:
        return None


def _edad(s, ahora):
    d = _t(s) if s else None
    return (ahora - d).total_seconds() / 60 if d else 1e9


def cargar():
    a = P.leer(RUTA, {})
    b = P.leer(TMP, {})
    out = {"dia": a.get("dia"), "gastado": a.get("gastado") or 0, "restantes": a.get("restantes"), "ev": dict(a.get("ev") or {})}
    if b:
        if b.get("dia") == out["dia"]:
            out["gastado"] = max(out["gastado"], b.get("gastado") or 0)
        elif (b.get("dia") or "") > (out["dia"] or ""):
            out.update(dia=b["dia"], gastado=b.get("gastado") or 0)
        out["restantes"] = b.get("restantes") or out["restantes"]
        for k, e in (b.get("ev") or {}).items():
            m = out["ev"].setdefault(k, {"ini": e.get("ini")})
            m.setdefault("pedido", {}).update(e.get("pedido") or {})
            for q in ("ml", "hcp", "tot"):
                if e.get(q) and (not m.get(q) or _t(e[q]["t"]) > _t(m[q]["t"])):
                    m[q] = e[q]
    return out


def guardar(F, ahora):
    F["ev"] = {k: e for k, e in F["ev"].items() if _t(e.get("ini")) and _t(e["ini"]) > ahora}
    for r in (RUTA, TMP):
        with open(r, "w", encoding="utf-8") as f:
            json.dump(F, f, ensure_ascii=False, separators=(",", ":"))


def _norm(n):
    return " ".join("".join(c for c in (n or "").lower() if c.isalnum() or c == " ").split())


class Indice:
    """Partidos de precios.json por juego del análisis, con lo más nuevo de pin_fresco.json encima."""

    def __init__(self, F, pr=None):
        self.F = F
        self.eeuu, self.fut = {}, {}
        for l in (pr or P.leer(P.SALIDA, {})).get("ligas", []):
            for p in l.get("partidos", []):
                q = dict(p, _clave=l["clave"], _dep=l.get("deporte"))
                if l.get("deporte") in EEUU:
                    self.eeuu.setdefault((l["deporte"], p["inicio"][:10]), []).append(q)
                else:
                    self.fut.setdefault((_norm(p["local"]), _norm(p["visita"]), p["inicio"][:10]), q)

    def crudo(self, j):
        l, v, dia = _norm(j["local"]), _norm(j["visita"]), j["inicio"][:10]
        if j["deporte"] not in EEUU:
            return self.fut.get((l, v, dia))
        xs = self.eeuu.get((j["deporte"], dia), [])
        x = next((x for x in xs if _norm(x["local"]) == l and _norm(x["visita"]) == v), None)
        if x:
            return x
        c = [x for x in xs if _norm(x["local"]).split()[-1:] == l.split()[-1:] and _norm(x["visita"]).split()[-1:] == v.split()[-1:]]
        return c[0] if len(c) == 1 else None

    def de(self, j):
        """(partido con los precios más nuevos, {mercado: hora de esos precios}) o (None, {})."""
        x = self.crudo(j)
        if not x:
            return None, {}
        x, act = dict(x), x.get("act")
        ts = {q: act for q in ("ml", "hcp", "tot")} if act else {}
        e = self.F["ev"].get(x["id"]) or {}
        for q, campo in (("ml", "lados"), ("hcp", "hcp"), ("tot", "tot")):
            if e.get(q) and (not act or _t(e[q]["t"]) > _t(act)):
                x[campo], ts[q] = e[q]["x"], e[q]["t"]
        return x, ts


def aplicar(j, x, ts):
    """Recalcula la lista de valor de la tarjeta j con los precios del partido x, solo en los mercados con precio más nuevo
    que el que ya tenía la tarjeta. Devuelve los mercados que cambió."""
    import analisis_juego as A
    pt = dict(j.get("pin_t") or {})
    nuevos = {q for q, t in ts.items() if t and (not pt.get(q) or _t(t) > _t(pt[q]))}
    if not nuevos:
        return set()
    V, fut = j.get("valor") or [], bool(j.get("tres"))
    prev = {}
    for o in V:
        me = o.get("meta") or {}
        prev.setdefault((MER.get(me.get("m")), me.get("lado")), o)
    freno = {(o.get("meta") or {}).get("lado"): o["freno_baja"] for o in V if o.get("freno_baja")}
    ap, hechos = [], set()
    lados = x.get("lados") or []
    if "ml" in nuevos and lados:
        pj = {}
        gana = " gana" if j["deporte"] in ("NBA", "NFL") else ""   # así se nombran en cada deporte (el id del pick lleva el texto)
        for lado, nom, txt in (("l", x["local"], j["local"] + gana), ("e", "Draw", "Empate"), ("v", x["visita"], j["visita"] + gana)):
            ld = next((z for z in lados if z.get("clave") == nom), None)
            if not ld or ld.get("p") is None:
                continue
            pj[lado] = float(ld["p"])
            d = A.dec_de(ld)
            viejo = prev.get(("ml", lado))
            if d:
                ap.append(((viejo or {}).get("apuesta") or txt, ld["casa"], float(d), pj[lado], {"m": "1x2" if fut else "ml", "lado": lado}))
        if set(pj) >= {"l", "v"}:
            hechos.add("ml")
            p_ = [round(pj[k], 4) for k in ("l", "e", "v")] if fut and "e" in pj else [round(pj["l"], 4)]
            for f in j.get("fuentes") or []:
                if len(f.get("p") or []) == len(p_) and (f["n"] == "FINAL" or f["n"] in ("Mercado", "Mercado (Pinnacle)")):
                    f["p"] = p_
            nom = [j["local"], "Empate", j["visita"]] if len(p_) == 3 else [j["local"], j["visita"]]
            pp = p_ if len(p_) == 3 else [p_[0], 1 - p_[0]]
            i = max(range(len(pp)), key=lambda k: pp[k])
            mismo = j.get("favorito") == nom[i]
            j["favorito"], j["p_fav"] = nom[i], round(pp[i], 4)
            po_ = j.get("pocas") or []
            if po_ and len(p_) == 1 and " con " in po_[0]:   # la frase del resumen, con el número de ahora
                po_[0] = re.sub(r"^Gana .+? con \d+%", f"Gana {nom[i]} con {pp[i]:.0%}", po_[0]) if mismo else f"Gana {nom[i]} con {pp[i]:.0%} según Pinnacle."
            elif po_ and len(p_) == 3 and "; empate " in po_[0]:
                po_[0] = f"{'Gana ' + nom[i] if i != 1 else 'Lo más probable es el empate'} ({pp[i]:.0%}); empate {pp[1]:.0%}."
    h = x.get("hcp") or {}
    if "hcp" in nuevos and h.get("linea") is not None and h.get("p_local") is not None and not fut:
        pt_, pl = float(h["linea"]), float(h["p_local"])
        hechos.add("hcp")
        for lado, nom, p in (("local", f"{j['local']} {pt_:+g}", pl), ("visita", f"{j['visita']} {-pt_:+g}", 1 - pl)):
            if h.get(lado):
                ap.append((nom, h[lado]["casa"], float(h[lado]["cuota"]), p, {"m": "hcp", "lado": lado[0], "linea": pt_}))
    t = x.get("tot") or {}
    if "tot" in nuevos and t.get("linea") is not None and t.get("p_over") is not None:
        ln, po = float(t["linea"]), float(t["p_over"])
        hechos.add("tot")
        for lado, nom, p in (("over", f"Más de {ln:g} goles" if fut else f"Over {ln:g}", po), ("under", f"Menos de {ln:g} goles" if fut else f"Under {ln:g}", 1 - po)):
            if t.get(lado):
                ap.append((nom, t[lado]["casa"], float(t[lado]["cuota"]), p, {"m": "tot", "lado": lado[0], "linea": ln}))
    if not hechos:
        return set()
    sal = [o for o in V if MER.get((o.get("meta") or {}).get("m")) not in hechos]
    for nom, casa, c, p, meta in ap:
        v = prev.get((MER[meta["m"]], meta["lado"])) or {}
        o = {"apuesta": nom, "casa": casa, "cuota": round(c, 2), "p": round(p, 4), "ev": round(p * c - 1, 4), "motor_ok": bool(v.get("motor_ok")),
             "lejos": bool(v.get("lejos")), "mercado_ok": True, "meta": meta}
        if freno.get(meta["lado"]):
            o["freno_baja"] = freno[meta["lado"]]
        sal.append(o)
    j["valor"] = sorted(sal, key=lambda o: -(o.get("ev") if o.get("ev") is not None else -9))
    for q in hechos:
        pt[q] = ts[q]
    j["pin_t"] = pt
    return hechos


def _por_empezar(j, ahora):
    ini = _t(j.get("inicio"))
    return bool(ini and ini > ahora and not j.get("en_juego") and j.get("deporte") != "LVBP")


def poner_al_dia(juegos, ahora, idx):
    """Precios de Pinnacle ya bajados (precios.json o confirmaciones) más nuevos que los de la tarjeta. No gasta."""
    n = 0
    for j in juegos:
        if _por_empezar(j, ahora):
            x, ts = idx.de(j)
            if x and aplicar(j, x, ts):
                n += 1
    return n


def _opciones_tb(j):
    """Opciones de TriunfoBet con valor en zona de pick (cuota hasta 4,00), con el mercado del que sale su precio justo."""
    import triunfobet as TB
    out = []
    for o in (j.get("valor") or []) + (TB.extras_pinnacle(j) if j.get("tres") else []):
        m = MER.get((o.get("meta") or {}).get("m"))
        if o.get("tb") and m and o.get("mercado_ok") and o.get("ev") is not None and EV_MIN <= o["ev"] <= EV_MAX and (o.get("cuota") or 99) <= C_MAX \
                and not o.get("freno_baja"):
            out.append((o, m))
        elif m and not o.get("tb") and o.get("mercado_ok") and EV_MIN <= (o.get("ev") or 0) <= EV_MAX and (o.get("cuota") or 99) <= C_MAX and not o.get("freno_baja"):
            # paga más otra casa, pero en TriunfoBet también da 3 % o más: se podría jugar allá, así que también se confirma
            x = TB.para_pick(j, o.get("meta"))
            if x and x.get("cmp") == "=" and x.get("misma_linea") and (x.get("ev") or 0) >= EV_MIN:
                out.append((o, m))
    return out


def _vivos():
    """(juego, apuesta) de los picks vivos de TriunfoBet."""
    pd = P.leer(os.path.join(DATOS, "pick_dale.json"), {})
    v = {(x.get("juego"), x.get("apuesta")) for x in pd.get("ahora") or [] if (x.get("casa") == "TriunfoBet" or x.get("en_tb")) and x.get("estado") == "vivo"}
    return v | {(x.get("juego"), x.get("apuesta")) for x in P.leer(os.path.join(DATOS, "picks_historial.json"), {}).get("picks") or []
                if x.get("casa") == "TriunfoBet" and x.get("resultado") == "PENDIENTE"}


def confirmar(juegos, tb, ahora, idx, F, pedir=None):
    """Pide a The Odds API los partidos donde TriunfoBet muestra valor contra un Pinnacle viejo y recalcula esas tarjetas.
    pedir(clave_liga, mercados, ids) → (eventos, créditos gastados, restantes); por defecto, la API real."""
    import triunfobet as TB
    dia = ahora.astimezone(CCS).date().isoformat()
    if F.get("dia") != dia:
        F.update(dia=dia, gastado=0)
    vivos, faltan = _vivos(), {}
    for j in juegos:
        if not _por_empezar(j, ahora):
            continue
        horas = (_t(j["inicio"]) - ahora).total_seconds() / 3600
        for o, m in _opciones_tb(j):
            edad = _edad((j.get("pin_t") or {}).get(m), ahora)
            if edad > (VIEJO_NUEVO if (j["id"], o["apuesta"]) not in vivos else VIEJO_VIVO if horas <= 3 else 240):
                x = idx.crudo(j)
                ya = ((F["ev"].get(x["id"]) or {}).get("pedido") or {}).get(m) if x else None
                if x and _edad(ya, ahora) > VIEJO_NUEVO:   # si Pinnacle no lo tiene, no se pide de nuevo en cada corrida
                    faltan.setdefault(x["_clave"], {}).setdefault(x["id"], [set(), j])[0].add(m)
    cambio, clave = [], None
    for k, evs in sorted(faltan.items(), key=lambda x: ("ncaab" in x[0], x[0])):   # la NCAAB (en prueba) de última
        mers = sorted({m for ms, _ in evs.values() for m in ms})
        if F["gastado"] + len(mers) > TOPE_DIA or (F.get("restantes") is not None and float(F["restantes"]) < RESERVA):
            print("Pinnacle fresco: tope de créditos, quedan sin confirmar", len(evs), "juegos de", k)
            continue
        try:
            if pedir is None:
                clave = clave or P.clave_odds()
                datos, info = P.api(f"/sports/{k}/odds", clave, regions=P.REGIONES, markets=",".join(API_MER[m] for m in mers),
                                    oddsFormat="decimal", eventIds=",".join(evs))
                gasto, resta = int(float(info.get("x-requests-last") or len(mers))), info.get("x-requests-remaining")
            else:
                datos, gasto, resta = pedir(k, mers, list(evs))
        except Exception as e:  # noqa: BLE001  (nunca se imprime el mensaje: podría llevar la dirección con la clave)
            print("Pinnacle fresco:", k, type(e).__name__)
            continue
        F["gastado"] += gasto
        F["restantes"] = resta if resta is not None else F.get("restantes")
        t = ahora.astimezone(CCS).isoformat(timespec="minutes")
        for i, (_, j) in evs.items():
            r = F["ev"].setdefault(i, {"ini": j["inicio"]})
            r.setdefault("pedido", {}).update({m: t for m in mers})
        for e in datos:
            if e["id"] not in evs:
                continue
            a = P.analizar_evento(e, ahora)
            r = F["ev"].setdefault(e["id"], {"ini": e["commence_time"]})
            r["ini"] = e["commence_time"]
            for m, campo in (("ml", "lados"), ("hcp", "hcp"), ("tot", "tot")):
                if m in mers and a and a.get(campo):
                    r[m] = {"t": t, "x": a[campo]}
            cambio.append(evs[e["id"]][1])
    if cambio:
        antes = {j["id"]: [(o["apuesta"], o["ev"]) for o, _ in _opciones_tb(j)] for j in cambio}
        for j in cambio:
            x, ts = idx.de(j)
            if x:
                aplicar(j, x, ts)
        TB.anotar(cambio, tb, None, guardar=False)
        for j in cambio:
            TB.a_valor(j)
        for j in cambio:
            quedan = {o["apuesta"]: o["ev"] for o, _ in _opciones_tb(j)}
            for a_, e_ in antes[j["id"]]:
                print(f"  confirmado con Pinnacle fresco: {j['local']} vs {j['visita']} · {a_}: {e_:+.1%} →", f"{quedan[a_]:+.1%}" if a_ in quedan else "sin valor")
    marcar(juegos, ahora)
    return cambio


def confirmado(j, m, ahora):
    return _edad((j.get("pin_t") or {}).get(m), ahora) <= CONF_MAX


def marcar(juegos, ahora):
    """conf en cada opción de TriunfoBet: ¿el precio justo tiene 30 minutos o menos? Los juegos con pick vivo lo conservan."""
    vivos = _vivos()
    for j in juegos:
        for o in j.get("valor") or []:
            if o.get("tb") and j.get("deporte") != "LVBP":
                o["conf"] = (j["id"], o["apuesta"]) in vivos or confirmado(j, MER.get((o.get("meta") or {}).get("m")), ahora)
                if not o["conf"] and o.get("otra") and (o["otra"].get("ev") or 0) >= EV_MIN:
                    o.update(o.pop("otra"))   # sin confirmar no se le quita el lugar a la otra casa que sí tiene valor
                    o.pop("tb", None)
                    o.pop("conf", None)


def repasar_pick(j):
    """Vuelve a decidir si la tarjeta tiene Pick (verde) con la lista de valor de ahora."""
    import analisis_juego as A
    V, dep = j.get("valor") or [], j.get("deporte")
    if not V:
        return
    pick = next((o for o in V if A.es_pick(o, dep)), None)
    if pick:
        j["mejor"], j["apostar"], j["razon"] = pick, True, ""
    else:
        j["mejor"], j["apostar"] = V[0], False
        j["razon"] = A._razon(V[0], False, futbol=bool(j.get("tres")), dep=dep) or ""
    m = j["mejor"]
    for i, t in enumerate(j.get("pocas") or []):
        if t.startswith(("Apuesta con valor: ", "Mejor valor esperado: ")):
            j["pocas"][i] = ("Apuesta con valor: " if j["apostar"] else "Mejor valor esperado: ") + f"{m['apuesta']} en {m['casa']} a {m['cuota']:.2f} ({m['ev']:+.1%})."
