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
  4. 23-dic (Jazz–Knicks): también se pide el precio cuando un jugador clave cambió de estado después del último precio
     (reportes.py), cuando DraftKings (gratis, cada ~15 min) se alejó de él, o cuando TriunfoBet «da» más de 15 % o el lado
     tiene una baja. Antes esos casos se saltaban y la página enseñaba un valor falso. Sin confirmar, el valor no se enseña.

25-dic (auditoría externa): el precio «confirmado» era el de la hora de la descarga, no el de cuando Pinnacle lo puso, y ante una
noticia TriunfoBet se mueve antes. De 44 señales medidas con un precio posterior, prometían +5,7 % y valían −5,2 %. Ahora una
opción de TriunfoBet solo es pick si pasa las tres (revisar):
  a. el precio de Pinnacle es reciente según su propia hora (last_update), no la de la descarga;
  b. otro precio de ahora le da la razón: DraftKings (gratis, cada ~15 min) o, donde no lo hay, la mediana de 5 casas o más;
  c. sigue valiendo en una segunda lectura, 8 minutos o más después, con precios nuevos de los dos.
Las que esperan se enseñan en Picks como «Por confirmar», con lo que les falta.
"""
import json
import os
import re
from datetime import datetime, timedelta, timezone

import precios as P
import reportes as RP
from beisbol import DEPS as BEIS  # noqa: E402

DATOS = P.DATOS
RUTA = os.path.join(DATOS, "pin_fresco.json")
TMP = "/tmp/pin_fresco.json"      # copia de esta corrida: si hay que rehacerla sobre datos nuevos, no se gasta dos veces
CCS = timezone(timedelta(hours=-4))
TOPE_DIA = 90                     # créditos al día para confirmar (el plan da ~650 al día y lo demás gasta ~500)
RESERVA = 800                     # con menos créditos que esto en el mes no se confirma (y entonces no hay pick de TriunfoBet)
VIEJO_NUEVO = 20                  # minutos: con un precio más viejo que esto, una opción nueva se confirma
VIEJO_VIVO = 45                   # minutos: un pick vivo se vuelve a confirmar en las 3 horas antes del juego
TOPE_VISTA = 60                   # créditos al día desde los que ya no se piden precios solo para corregir la página (el resto, para picks)
VIEJO_VISTA = 60                  # minutos entre pedidos del mismo partido cuando no hay pick de por medio
HORAS_VISTA = 12                  # solo partidos que empiezan pronto
MOV = {"NBA": (0.04, 2.0, 3.0), "NFL": (0.04, 1.5, 2.0), "NHL": (0.04, 9, 9)}   # cuánto se alejó DraftKings: ganador, hándicap, total
CONF_MAX = 30                     # minutos: hasta aquí el precio cuenta como confirmado
SUSPENDIDO = 180                  # segundos: si al bajarlo la hora de Pinnacle es más vieja que esto, tiene el mercado suspendido
TESTIGO_MIN = 0.02                # lo que el otro precio (DraftKings o las casas) tiene que ver de valor, como poco
ESPERA = 8                        # minutos entre la primera y la segunda lectura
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
    out = {"dia": a.get("dia"), "gastado": a.get("gastado") or 0, "restantes": a.get("restantes"), "ev": dict(a.get("ev") or {}),
           "senal": dict(a.get("senal") or {})}
    if b:
        if b.get("dia") == out["dia"]:
            out["gastado"] = max(out["gastado"], b.get("gastado") or 0)
        elif (b.get("dia") or "") > (out["dia"] or ""):
            out.update(dia=b["dia"], gastado=b.get("gastado") or 0)
        out["restantes"] = b.get("restantes") or out["restantes"]
        out["senal"].update(b.get("senal") or {})
        for k, e in (b.get("ev") or {}).items():
            m = out["ev"].setdefault(k, {"ini": e.get("ini")})
            m.setdefault("pedido", {}).update(e.get("pedido") or {})
            for q in ("ml", "hcp", "tot"):
                if e.get(q) and (not m.get(q) or _t(e[q]["t"]) > _t(m[q]["t"])):
                    m[q] = e[q]
    return out


def guardar(F, ahora):
    F["ev"] = {k: e for k, e in F["ev"].items() if _t(e.get("ini")) and _t(e["ini"]) > ahora}
    F["senal"] = {k: e for k, e in (F.get("senal") or {}).items() if _t(e["ini"]) > ahora}
    for r in (RUTA, TMP):
        with open(r, "w", encoding="utf-8") as f:
            json.dump(F, f, ensure_ascii=False, separators=(",", ":"))


def horas(x):
    """{mercado: a qué hora vio The Odds API el precio de Pinnacle}. Los bajados antes del 25-dic solo traen la hora de la descarga."""
    lu, act = x.get("lu") or {}, x.get("act")
    return {q: t for q in ("ml", "hcp", "tot") for t in [lu.get(q) or (act if not lu else None)] if t}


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
        x, ts, cons = dict(x), horas(x), dict(x.get("cons") or {})
        e = self.F["ev"].get(x["id"]) or {}
        for q, campo in (("ml", "lados"), ("hcp", "hcp"), ("tot", "tot")):
            if e.get(q) and (not ts.get(q) or _t(e[q]["t"]) > _t(ts[q])):
                x[campo], ts[q] = e[q]["x"], e[q]["t"]
                cons.pop(q, None)
                if e[q].get("cons") is not None:
                    cons[q] = e[q]["cons"]
                if q == "ml":
                    x["bf"] = e[q].get("bf")
        x["cons"] = cons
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
    ini = _t(j.get("inicio"))      # sin_pinnacle: la tarjeta se rehace entera cuando Pinnacle abre el juego
    return bool(ini and ini > ahora and not j.get("en_juego") and j.get("deporte") not in BEIS and not j.get("sin_pinnacle"))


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


def _cuota_tb(j, o):
    """La cuota de TriunfoBet para esa opción (la opción puede traer la de otra casa que paga más)."""
    import triunfobet as TB
    return o["cuota"] if o.get("tb") else (TB.para_pick(j, o.get("meta")) or {}).get("cuota")


def clave(me):
    m, ln = {"1x2": "ml"}.get(me.get("m"), me.get("m")), me.get("linea")
    return f"{m}|{me.get('lado')}" + (f"|{ln:g}" if m in ("hcp", "tot") and ln is not None else "")


def _am(c):
    return 100 / (c + 100) if c > 0 else -c / (100 - c)


def _apodo(n):
    return " ".join(_norm(n).split()[-1:])


def _derivada(P, m, lado):
    """Empate no válido y doble oportunidad salen del 1X2."""
    if m == "ml":
        return P.get(lado)
    if not {"l", "e", "v"} <= set(P):
        return None
    return {("dnb", "l"): P["l"] / (P["l"] + P["v"]), ("dnb", "v"): P["v"] / (P["l"] + P["v"]), ("dc", "le"): P["l"] + P["e"],
            ("dc", "ev"): P["e"] + P["v"], ("dc", "lv"): P["l"] + P["v"]}.get((m, lado))


def testigo(j, me, D):
    """Otro precio de ahora para la misma apuesta: (quién, probabilidad sin margen, hora) o None. Primero DraftKings; donde no
    lo hay, la mediana de las otras casas. D: datos ya leídos (ver leer_testigos)."""
    from pick_dale import SD_CIERRE
    from statistics import NormalDist
    m, lado, ln = {"1x2": "ml"}.get(me.get("m"), me.get("m")), me.get("lado"), me.get("linea")
    d = (D.get("dk") or {}).get(j["id"])
    M = (d or {}).get("mercados") or {}
    if d and m == "ml" and not j.get("tres"):
        q = {("l" if _apodo(n) == _apodo(d["local"]) else "v"): _am(c) for n, c, *_ in M.get("ml") or [] if c}
        if len(q) == 2:
            return "DraftKings", P.sin_margen(q)[lado], D["dk_t"]
    if d and m in ("hcp", "tot") and ln is not None:
        pares = {}
        for n, c, *_ in M.get("spread" if m == "hcp" else "total") or []:
            a, _, v = n.rpartition(" ")
            try:
                v = 0.0 if v.upper() in ("PK", "0") else float(v.replace("−", "-"))
            except ValueError:
                continue
            if m == "tot":
                pares.setdefault(v, {})["o" if a == "Over" else "u"] = _am(c)
            else:
                es_l = _apodo(a) == _apodo(d["local"])
                pares.setdefault(v if es_l else -v, {})["l" if es_l else "v"] = _am(c)
        pares = {k: q for k, q in pares.items() if len(q) == 2}
        if pares:
            k = min(pares, key=lambda k: abs(k - ln))
            p = P.sin_margen(pares[k])[lado]
            sd = SD_CIERRE.get((j.get("deporte"), m))
            if abs(k - ln) < 1e-9:
                return "DraftKings", p, D["dk_t"]
            if sd and abs(k - ln) <= 3 and 0.01 < p < 0.99:   # otra línea: se pasa por los puntos de diferencia
                N = NormalDist()
                return "DraftKings", N.cdf(N.inv_cdf(p) + {"l": -1, "v": 1, "o": 1, "u": -1}[lado] * (k - ln) / sd), D["dk_t"]
    if j.get("tres") and D.get("idx") and m in ("ml", "dnb", "dc"):   # 25-dic: en fútbol, Betfair primero (se adelanta a Pinnacle)
        y, ts = D["idx"].de(j)
        b = (y or {}).get("bf") or {}
        p = _derivada({"l": b.get(y["local"]), "v": b.get(y["visita"]), "e": b.get("Draw")}, m, lado) if b else None
        if p:
            return "Betfair", p, ts.get("ml")
    x = (D.get("mk") or {}).get((j.get("deporte"), j["local"], j["visita"]))   # DraftKings según ESPN (fútbol y lo que falte)
    if x and m in ("ml", "dnb", "dc") and x.get("p"):
        p = _derivada(x["p"], m, lado)
        if p:
            return "DraftKings", p, D["mk_t"]
    if D.get("idx"):
        y, ts = D["idx"].de(j)
        c = (y or {}).get("cons") or {}
        if m in ("ml", "dnb", "dc") and c.get("ml"):
            p = _derivada({"l": c["ml"].get(y["local"]), "v": c["ml"].get(y["visita"]), "e": c["ml"].get("Draw")} if j.get("tres") else
                          {"l": c["ml"].get(y["local"]), "v": c["ml"].get(y["visita"])}, m, lado)
            if p:
                return "las otras casas", p, ts.get("ml")
        linea = ((y or {}).get(m) or {}).get("linea") if m in ("hcp", "tot") else None
        if m in ("hcp", "tot") and c.get(m) is not None and linea is not None and ln is not None and abs(linea - ln) < 1e-9:
            return "las otras casas", c[m] if lado in ("l", "o") else 1 - c[m], ts.get(m)
    return None


def leer_testigos(ahora, idx=None):
    """DraftKings directo (dk_splits.json) y por ESPN (mercado.json), solo si se leyeron hace poco."""
    dk = P.leer(os.path.join(DATOS, "dk_splits.json"), {})
    mk = P.leer(os.path.join(DATOS, "mercado.json"), {})
    D = {"idx": idx, "dk_t": dk.get("generado"), "mk_t": mk.get("generado")}
    if _edad(dk.get("generado"), ahora) <= 40:
        D["dk"] = dk.get("juegos") or {}
    if _edad(mk.get("generado"), ahora) <= 75:
        D["mk"] = {(x["deporte"], x["n_local"], x["n_visita"]): x for x in mk.get("juegos") or [] if x.get("n_local") and x.get("estado") == "pre"}
    return D


def _ev_con(p, c, me, j):
    """Valor de la cuota c con la probabilidad p. En el empate no válido cuenta la devolución."""
    pe = next((o["p"] for o in j.get("valor") or [] if (o.get("meta") or {}).get("lado") == "e" and o.get("p")), 0) if me.get("m") == "dnb" else 0
    return round((p * c - 1) * (1 - pe), 4)


def revisar(juegos, ahora, F, D):
    """Las tres pruebas a cada opción de TriunfoBet que muestra valor. Deja j["tb_conf"] = {clave: {ok, falta, …}}."""
    S = F.setdefault("senal", {})
    for j in juegos:
        j.pop("tb_conf", None)
        if not _por_empezar(j, ahora):
            continue
        vistas, out = set(), {}
        for o, m in _opciones_tb(j):
            me, c = o["meta"], _cuota_tb(j, o)
            if not c:
                continue
            k = clave(me)
            ks = f"{j['id']}|{k}"
            t_pin = (j.get("pin_t") or {}).get(m)
            ev = o["ev"] if o.get("tb") else round(o["p"] * c - 1, 4)
            r = {"apuesta": o["apuesta"], "meta": me, "cuota": c, "p": o["p"], "ev": ev, "ok": False}
            w = testigo(j, me, D)
            if w:
                r["quien"], r["ev_testigo"] = w[0], _ev_con(w[1], c, me, j)
            if w and r["ev_testigo"] < TESTIGO_MIN:
                r["falta"] = f"{w[0]} no lo {'ven' if w[0] == 'las otras casas' else 've'}: con su precio vale {r['ev_testigo']:+.1%}".replace(".", ",").replace("%", " %").replace("-", "−")
            elif not confirmado(j, m, ahora):
                r["falta"] = "espera un precio nuevo de Pinnacle"
            elif not w:
                r["falta"] = "no hay otro precio con qué comprobarlo"
            else:
                e = S.get(ks)
                vistas.add(ks)
                ult = max(ahora, _t(t_pin), _t(w[2]))
                if not e:
                    S[ks] = e = {"ini": j["inicio"], "t1": ult.astimezone(CCS).isoformat(timespec="seconds")}
                t1 = _t(e["t1"])
                if e.get("ok") or (ahora - t1 >= timedelta(minutes=ESPERA) and _t(t_pin) > t1 and _t(w[2]) > t1):
                    e["ok"] = e.get("ok") or ahora.astimezone(CCS).isoformat(timespec="minutes")
                    r["ok"] = True
                else:
                    r["falta"] = f"falta la segunda lectura (la primera, a las {_hora(e['t1'])})"
                r["t1"] = e["t1"]
            out[k] = r
        for ks in [q for q in S if q.startswith(j["id"] + "|") and q not in vistas]:
            del S[ks]            # dejó de valer entre lecturas: si vuelve, empieza de cero
        if out:
            j["tb_conf"] = out


def _hora(t):
    d = _t(t).astimezone(CCS)
    return f"{d.hour % 12 or 12}:{d:%M} {'am' if d.hour < 12 else 'pm'}"


def _dudosas(j):
    """Mercados donde TriunfoBet «da» valor pero no puede ser pick (más de 15 %, o baja en ese lado): casi siempre es una noticia
    que Pinnacle, con el precio viejo, todavía no refleja."""
    return {MER.get((o.get("meta") or {}).get("m")) for o in j.get("valor") or []
            if o.get("tb") and o.get("mercado_ok") and (o.get("ev") or 0) >= EV_MIN and (o.get("cuota") or 99) <= C_MAX
            and (o["ev"] > EV_MAX or o.get("freno_baja"))} - {None}


def _movido(j, x, dk):
    """¿DraftKings ya está lejos del precio de Pinnacle que tenemos? (ganador sin margen, línea del hándicap o del total)"""
    lim, d = MOV.get(j.get("deporte")), (dk or {}).get(j["id"])
    if not lim or not d or not x:
        return False
    M = d.get("mercados") or {}
    try:
        q = {n: (100 / (c + 100) if c > 0 else -c / (100 - c)) for n, c, *_ in M.get("ml") or [] if c}
        p = next((z["p"] for z in x.get("lados") or [] if z.get("clave") == x["local"]), None)
        if p is not None and len(q) == 2 and abs(q[d["local"]] / sum(q.values()) - p) >= lim[0]:
            return True
        h = next((n for n, *_ in M.get("spread") or [] if n.startswith(d["local"] + " ")), None)
        if h and (x.get("hcp") or {}).get("linea") is not None:
            v = h.rsplit(" ", 1)[1]
            if abs((0 if v.upper() in ("PK", "0") else float(v)) - x["hcp"]["linea"]) >= lim[1]:
                return True
        t = next((n for n, *_ in M.get("total") or [] if n.startswith("Over ")), None)
        return bool(t and (x.get("tot") or {}).get("linea") is not None and abs(float(t.split()[1]) - x["tot"]["linea"]) >= lim[2])
    except (KeyError, ValueError, TypeError, IndexError):
        return False


def _vivos():
    """(juego, apuesta) de los picks vivos de TriunfoBet."""
    pd = P.leer(os.path.join(DATOS, "pick_dale.json"), {})
    v = {(x.get("juego"), x.get("apuesta")) for x in pd.get("ahora") or [] if (x.get("casa") == "TriunfoBet" or x.get("en_tb")) and x.get("estado") == "vivo"}
    return v | {(x.get("juego"), x.get("apuesta")) for x in P.leer(os.path.join(DATOS, "picks_historial.json"), {}).get("picks") or []
                if (x.get("ultimo") or x).get("casa") == "TriunfoBet" and x.get("resultado") == "PENDIENTE" and x.get("estado") != "retirado"}


def confirmar(juegos, tb, ahora, idx, F, pedir=None, dk=None, D=None):
    """Pide a The Odds API los partidos donde TriunfoBet muestra valor contra un Pinnacle viejo y recalcula esas tarjetas.
    pedir(clave_liga, mercados, ids) → (eventos, créditos gastados, restantes); por defecto, la API real."""
    import triunfobet as TB
    dia = ahora.astimezone(CCS).date().isoformat()
    if F.get("dia") != dia:
        F.update(dia=dia, gastado=0)
    vivos, faltan, motivo = _vivos(), {}, {}
    if dk is None:
        dk = P.leer(os.path.join(DATOS, "dk_splits.json"), {})
        dk = dk.get("juegos") or {} if _edad(dk.get("generado"), ahora) <= 40 else {}
    D = D or leer_testigos(ahora, idx)
    S = F.setdefault("senal", {})
    for j in juegos:
        if not _por_empezar(j, ahora):
            continue
        horas = (_t(j["inicio"]) - ahora).total_seconds() / 3600
        nov, pt = RP.ultima(j), j.get("pin_t") or {}
        x = idx.crudo(j)
        ped = (F["ev"].get(x["id"]) or {}).get("pedido") or {} if x else {}
        for o, m in _opciones_tb(j):
            edad, vivo = _edad(pt.get(m), ahora), (j["id"], o["apuesta"]) in vivos
            if not vivo:   # si DraftKings (gratis) ya dice que no vale, no se gasta un crédito en preguntarle a Pinnacle
                w, c = testigo(j, o["meta"], D), _cuota_tb(j, o)
                if w and w[0] == "DraftKings" and c and _ev_con(w[1], c, o["meta"], j) < TESTIGO_MIN:
                    continue
            t1 = (S.get(f"{j['id']}|{clave(o['meta'])}") or {}).get("t1")
            segunda = bool(t1 and ahora - _t(t1) >= timedelta(minutes=ESPERA) and pt.get(m) and _t(pt[m]) <= _t(t1))
            if segunda or edad > (VIEJO_NUEVO if not vivo else VIEJO_VIVO if horas <= 3 else 240) or _antes(pt.get(m), nov):
                if x and (segunda or _edad(ped.get(m), ahora) > VIEJO_NUEVO or _antes(ped.get(m), nov)):   # si Pinnacle no lo tiene, no se pide de nuevo en cada corrida
                    faltan.setdefault(x["_clave"], {}).setdefault(x["id"], [set(), j])[0].add(m)
        # solo para que la página no enseñe un precio viejo: noticia, mercado movido o un valor que no puede ser
        if x and j["deporte"] in EEUU and horas <= HORAS_VISTA and F["gastado"] < TOPE_VISTA:
            por = "noticia" if any(_antes(pt.get(m), nov) for m in API_MER) else \
                "DraftKings se movió" if _movido(j, idx.de(j)[0], dk) else "valor dudoso" if any(_edad(pt.get(m), ahora) > VIEJO_NUEVO for m in _dudosas(j)) else None
            if por:
                ms = {m for m in API_MER if (_antes(ped.get(m), nov) if por == "noticia" else _edad(ped.get(m), ahora) > VIEJO_VISTA and _edad(pt.get(m), ahora) > VIEJO_NUEVO)}
                if ms:
                    faltan.setdefault(x["_clave"], {}).setdefault(x["id"], [set(), j])[0].update(ms)
                    motivo[j["id"]] = por
    cambio, llave = [], None
    for k, evs in sorted(faltan.items(), key=lambda x: ("ncaab" in x[0], x[0])):   # la NCAAB (en prueba) de última
        mers = sorted({m for ms, _ in evs.values() for m in ms})
        if F["gastado"] + len(mers) > TOPE_DIA or (F.get("restantes") is not None and float(F["restantes"]) < RESERVA):
            print("Pinnacle fresco: tope de créditos, quedan sin confirmar", len(evs), "juegos de", k)
            continue
        try:
            if pedir is None:
                llave = llave or P.clave_odds()
                datos, info = P.api(f"/sports/{k}/odds", llave, regions=P.REGIONES, markets=",".join(API_MER[m] for m in mers),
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
                    lu = (a.get("lu") or {}).get(m)
                    if lu and P._hace(lu, ahora) > SUSPENDIDO:
                        print(f"  Pinnacle tiene suspendido ese mercado: {e['home_team']} ({m})")
                        continue
                    r[m] = {"t": lu or t, "x": a[campo], "cons": (a.get("cons") or {}).get(m),
                            **({"bf": a["bf"]} if m == "ml" and a.get("bf") else {})}
            cambio.append(evs[e["id"]][1])
    if cambio:
        antes = {j["id"]: [(o["apuesta"], o["ev"]) for o, _ in _opciones_tb(j)] for j in cambio}
        for j in cambio:
            if j["id"] in motivo:
                print(f"  precio nuevo de Pinnacle por {motivo[j['id']]}: {j['local']} vs {j['visita']}")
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
    revisar(juegos, ahora, F, D)
    marcar(juegos, ahora)
    return cambio


def _antes(t, nov):
    """¿Este precio es de antes de la última noticia del juego?"""
    return bool(nov and (not t or _t(t) < nov))


def confirmado(j, m, ahora):
    t = (j.get("pin_t") or {}).get(m)
    return _edad(t, ahora) <= CONF_MAX and not _antes(t, RP.ultima(j))


def marcar(juegos, ahora):
    """conf en cada opción de TriunfoBet: ¿pasó las tres pruebas (revisar)? Los juegos con pick vivo lo conservan.
    Las que «dan» valor sin confirmar no se enseñan como valor: en la lista vuelve la otra casa y en «En TriunfoBet» llevan viejo."""
    vivos = _vivos()
    for j in juegos:
        rev = j.get("tb_conf") or {}
        for o in j.get("valor") or []:
            if o.get("tb") and j.get("deporte") not in BEIS:
                r = rev.get(clave(o.get("meta") or {}))
                o["conf"] = (j["id"], o["apuesta"]) in vivos or (r["ok"] if r else confirmado(j, MER.get((o.get("meta") or {}).get("m")), ahora))
                if not o["conf"] and o.get("otra") and ((o["otra"].get("ev") or 0) >= EV_MIN or (o.get("ev") or 0) >= EV_MIN):
                    o.update(o.pop("otra"))   # sin confirmar no ocupa el lugar de la otra casa
                    o.pop("tb", None)
                    o.pop("conf", None)
        if j.get("valor"):
            j["valor"].sort(key=lambda o: -(o.get("ev") if o.get("ev") is not None else -9))
        for o in (j.get("tb") or {}).get("op") or []:
            o.pop("viejo", None)
            q = MER.get(o.get("m"))
            if q and (j["tb"].get("ref") == "Pinnacle") and (o.get("ev") or 0) >= EV_MIN and o.get("cmp") != "≤" \
                    and (j["id"], o.get("apuesta")) not in vivos and not (rev[clave(o)]["ok"] if clave(o) in rev else confirmado(j, q, ahora)):
                o["viejo"] = True


def repasar_pick(j):
    """Vuelve a decidir si la tarjeta tiene Pick (verde) con la lista de valor de ahora."""
    import analisis_juego as A
    V, dep = j.get("valor") or [], j.get("deporte")
    if not V:
        if j.get("mejor"):   # con el precio nuevo no quedó ninguna opción: la de antes ya no vale
            j["mejor"], j["apostar"], j["razon"] = None, False, ""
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
