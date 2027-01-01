"""Otros mercados de TriunfoBet como pick (1-ene-2027, Andrés: «vamos a meter otros mercados en nuestros picks») → datos/mercados_tb.json.

Líneas alternas (hándicap y total), total por equipo, 1.ª mitad y 1.er periodo, contra el precio justo de Pinnacle de esa MISMA línea.

Lo que se midió ese día: 15 juegos, 654 cuotas que existen en las dos casas, NINGUNA con 3 % (TriunfoBet les saca de 4 a 9 % de media).
El valor solo aparece cuando TriunfoBet va atrasado, así que no se pregunta por todos: se miran los juegos donde hay señal de eso
  - su ganador, hándicap o total ya paga lo justo o más; o 1.er periodo / 1.ª mitad con 3 % (tb_extra.py);
  - un jugador clave cambió de estado hace una hora o menos;
  - DraftKings se movió 3 puntos o más en las últimas 3 horas;
y, si sobra presupuesto, una vez cada juego de EE. UU. a 2 horas o menos.

Reglas (las del Pick CTF): valor de 3 a 15 %, cuota de 1.70 a 4.00, sin baja importante de ese lado, dos lecturas de Pinnacle separadas y la
mediana de al menos 2 casas más viendo 2 % o más. Solo líneas enteras o de medio punto. Uno por juego. La NCAAB sigue en prueba y no entra.
Las cuotas de TriunfoBet son gratis; Pinnacle cuesta 1 crédito por mercado (tope TOPE_DIA).
"""
import json
import os
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import precios as P  # noqa: E402
import triunfobet as TB  # noqa: E402

SALIDA = os.path.join(TB.DATOS, "mercados_tb.json")
TMP = "/tmp/mercados_tb.json"      # copia de esta corrida: si hay que rehacerla sobre datos nuevos, no se gasta dos veces
CCS = timezone(timedelta(hours=-4))
EV_MIN, EV_MAX, C_MIN, C_MAX, TESTIGO, CASAS = 0.03, 0.15, 1.70, 4.00, 0.02, 2
TOPE_DIA, TOPE_FIJAS, RESERVA = 110, 60, 1500   # créditos al día; los de la vuelta fija; con menos que esto en el mes no se pide
POR_DIA_NORMAL = 560                            # lo que puede gastar todo el sistema al día sin pasarse del mes
ESPERA, REVER, VIEJO = 8, 45, 45                # minutos: entre las dos lecturas; para volver a mirar un juego; para repetir el precio de un pick vivo
CASAS_API = "pinnacle,draftkings,fanduel,betmgm,onexbet,marathonbet,williamhill,unibet_se,betonlineag,coolbet"   # 10 casas = 1 región
_EEUU = {223: ("hcp", "alternate_spreads", None), 225: ("tot", "alternate_totals", None), 227: ("tt", "team_totals", "l"), 228: ("tt", "team_totals", "v"),
         66: ("h1hcp", "spreads_h1", None), 68: ("h1tot", "totals_h1", None), 64: ("h1ml", "h2h_h1", None)}
# tipo de mercado de TriunfoBet → (nuestro mercado, el de The Odds API, equipo)
TIPOS = {"NBA": _EEUU, "NFL": _EEUU, "NCAAF": {k: v for k, v in _EEUU.items() if v[0] != "tt"},
         "NHL": {410: ("hcp", "alternate_spreads", None), 412: ("tot", "alternate_totals", None), 414: ("tt", "team_totals", "l"), 415: ("tt", "team_totals", "v"),
                 446: ("p1tot", "totals_p1", None), 459: ("p1ml", "h2h_p1", None)},
         "Fútbol": {16: ("hcp", "alternate_spreads", None), 18: ("tot", "alternate_totals", None), 19: ("tt", "team_totals", "l"), 20: ("tt", "team_totals", "v")}}
PARTE = {"h1": "1.ª mitad", "p1": "1.er periodo"}
OTRO = {"l": "v", "v": "l"}


def _t(s):
    d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=CCS)


def _min(s, ahora):
    return (ahora - _t(s)).total_seconds() / 60 if s else 1e9


def cuotas_tb(d, dep, inv=False):
    """{(mercado, lado, línea, equipo): cuota}. La línea del hándicap es la del local nuestro."""
    od = {o["id"]: o for o in d.get("odds") or []}
    out = {}
    for m in (d.get("markets") or []) + (d.get("childMarkets") or []):
        k, _, eq = TIPOS[dep].get(m.get("typeId"), (None, None, None))
        if not k or m.get("childName"):
            continue
        sv = str(m.get("sv") or "").split("|")
        if k.startswith("p1") and (sv[0] if k == "p1tot" else sv[-1]) != "1":
            continue   # en el hockey el mismo tipo sirve para los tres periodos
        eq = OTRO[eq] if eq and inv else eq
        for i in (i for g in m.get("desktopOddIds") or m.get("mobileOddIds") or [] for i in (g if isinstance(g, list) else [g])):
            o = od.get(i)
            if not o or o.get("oddStatus", 0) != 0 or not o.get("price"):
                continue
            ty, nom = o.get("typeId"), str(o.get("name") or "")
            try:
                if k.endswith("tot") or k == "tt":
                    q = (k, {12: "o", 13: "u"}[ty], float(str(o.get("sv") or nom.split(" ")[-1]).split("|")[0]), eq)
                elif k.endswith("hcp"):
                    lado, li = {1714: "l", 1715: "v"}[ty], float(nom[nom.rindex("(") + 1:nom.rindex(")")])
                    lado = OTRO[lado] if inv else lado
                    q = (k, lado, li if lado == "l" else -li, None)
                else:
                    lado = {1: "l", 3: "v"}[ty]
                    q = (k, OTRO[lado] if inv else lado, None, None)
            except (KeyError, ValueError):
                continue
            out[q] = round(float(o["price"]), 3)
    return out


def justas(libro, dep, local, visita, ahora=None):
    """{(mercado, lado, línea, equipo): probabilidad sin margen} de una casa."""
    out, hechos = {}, set()
    por_key = {m["key"]: m for m in libro.get("markets") or []}
    for k, key, _ in TIPOS[dep].values():
        m = por_key.get(key)
        if not m or key in hechos:
            continue
        hechos.add(key)
        if ahora is not None and m.get("last_update") and _min(m["last_update"], ahora) > 5:
            continue   # Pinnacle lo tiene suspendido
        g = defaultdict(dict)
        for o in m["outcomes"]:
            n, pt = o["name"], o.get("point")
            if n in ("Over", "Under"):
                eq = None
                if k == "tt":
                    eq = "l" if o.get("description") == local else "v" if o.get("description") == visita else "?"
                g[("t", pt, eq)][n] = o["price"]
            elif n in (local, visita):
                g[("h", None if pt is None else round(pt if n == local else -pt, 2), None)][n] = o["price"]
            else:
                g["x"][n] = o["price"]   # empate: ese mercado es a tres vías y no se usa
        if "x" in g:
            continue
        for (c, li, eq), d in g.items():
            if len(d) != 2 or eq == "?" or min(d.values()) <= 1 or not 0 < sum(1 / v for v in d.values()) - 1 < 0.15:
                continue
            for n, p in P.sin_margen({n: 1 / v for n, v in d.items()}).items():
                out[(k, n[0].lower() if c == "t" else "l" if n == local else "v", li, eq)] = p
    return out


def nombre(q, g):
    """Cómo se lee la apuesta."""
    k, lado, li, eq = q
    cola = f" ({PARTE[k[:2]]})" if k[:2] in PARTE else ""
    if k == "tt":
        return f"{g['local'] if eq == 'l' else g['visita']}: {'más' if lado == 'o' else 'menos'} de {li:g}"
    if k.endswith("tot"):
        return f"{'Over' if lado == 'o' else 'Under'} {li:g}{cola}"
    e = g["local"] if lado == "l" else g["visita"]
    return f"{e} {li if lado == 'l' else -li:+g}{cola}" if k.endswith("hcp") else f"{e} gana{cola}"


def _clave(q):
    return "|".join("" if x is None else f"{x:g}" if isinstance(x, float) else str(x) for x in q)


def _ok(q, c, p, med, n, g):
    """¿Cumple las reglas del Pick CTF?"""
    k, lado, li, eq = q
    if li is not None and round(li * 2) != li * 2:
        return False   # los cuartos de línea se ganan o se pierden a medias
    de = eq if k == "tt" and lado == "o" else lado if lado in OTRO else None
    if de and (g.get("bajas_graves") or {}).get(de):
        return False
    if k in ("hcp", "tot") and g["deporte"] != "NHL" and any(o.get("m") == k and o.get("linea") == li for o in (g.get("tb") or {}).get("op") or []):
        return False   # la línea principal ya la mira la parte de precio
    return C_MIN <= c <= C_MAX and EV_MIN <= p * c - 1 <= EV_MAX and n >= CASAS and med is not None and med * c - 1 >= TESTIGO


def motivo(g, ahora, mk, xt):
    """Por qué vale la pena gastar en este juego, o None."""
    ev = [o["ev"] for o in (g.get("tb") or {}).get("op") or [] if o.get("ev") is not None and o.get("cmp") in ("=", "≥") and not o.get("viejo") and o["ev"] <= EV_MAX]
    if ev and max(ev) >= 0:
        return "su línea principal ya paga lo justo"
    if any(_min(n.get("t"), ahora) <= 60 for n in g.get("novedades") or []):
        return "novedad de un jugador clave"
    if mk and abs(mk.get("d3h") or 0) >= 0.03:
        return "el mercado se movió"
    if xt and _min(xt.get("t"), ahora) <= 20:
        import tb_extra
        for v in (g.get("mk_extra") or {}).values():
            for f in v if isinstance(v, list) else []:
                c = xt["m"].get(tb_extra.clave(f, g["local"]) or "")
                if c and f["p"] * c - 1 >= EV_MIN:
                    return "periodo o mitad con valor"
    return None


def _jl(f, d):
    try:
        with open(os.path.join(TB.DATOS, f), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return d


def correr(ahora=None, detalle=None, pedir=None, idx=None, eventos=None):
    """detalle(id de TriunfoBet) → su respuesta; pedir(liga, id, mercados) → (evento, créditos, restantes)."""
    ahora = ahora or datetime.now(timezone.utc)
    t = ahora.astimezone(CCS).isoformat(timespec="minutes")
    E = _jl("mercados_tb.json", {})
    if os.environ.get("GITHUB_ACTIONS") and os.path.exists(TMP):
        try:
            with open(TMP, encoding="utf-8") as fh:
                otra = json.load(fh)
            E = otra if str(otra.get("generado")) > str(E.get("generado")) else E
        except (OSError, ValueError):
            pass
    dia = ahora.astimezone(CCS).date().isoformat()
    if E.get("dia") != dia:
        E.update(dia=dia, gastado=0)
    vistos, senal, picks, pin = (E.setdefault(k, {}) for k in ("vistos", "senal", "picks", "pin"))
    caidos = E.setdefault("caidos", {})
    juegos = {g["id"]: g for g in _jl("juegos_analisis.json", {"juegos": []})["juegos"]}
    falta = lambda g: (_t(g["inicio"]) - ahora).total_seconds() / 60  # noqa: E731
    vivos = {i: g for i, g in juegos.items() if g.get("deporte") in TIPOS and g.get("tb") and not g.get("sin_hora") and not g.get("en_juego") and 5 < falta(g) < 12 * 60}
    for D in (vistos, pin, caidos):
        for i in [i for i, x in D.items() if _min(x.get("t"), ahora) > 36 * 60]:
            D.pop(i)
    for D in (senal, picks):   # lo que ya empezó o desapareció sale; el pick queda congelado en pick_dale.json
        for i in [i for i, x in D.items() if x["juego"] not in vivos and (x["juego"] in juegos or _min(x.get("t"), ahora) > 90)]:
            D.pop(i)
    if detalle is None:
        detalle = lambda e: TB._j(f"{TB.API}/GetEventDetails?{TB.Q}&eventId={e}")  # noqa: E731
    if idx is None:
        import pin_fresco as PF
        idx = PF.Indice(PF.cargar())
    eventos = eventos if eventos is not None else TB.cargar()["eventos"]
    MK = {(j.get("n_local") or j["local"], j.get("n_visita") or j["visita"]): j for j in _jl("mercado.json", {"juegos": []})["juegos"]}
    XT = _jl("tb_extra.json", {"juegos": {}})["juegos"]
    ocupado = {h["juego"] for h in _jl("pick_dale.json", {"hist": {}})["hist"].values() if h.get("estado") == "vivo" and h.get("cat") in ("oro", "dale") and h.get("tipo") != "mercado"}
    resta = E.get("restantes")
    dias = (datetime(ahora.year + ahora.month // 12, ahora.month % 12 + 1, 1, tzinfo=timezone.utc) - ahora).total_seconds() / 86400
    sobra = resta is None or float(resta) > dias * POR_DIA_NORMAL
    llave, cambios, notas = [], 0, []

    def api(liga, i, mers):
        if pedir:
            return pedir(liga, i, mers)
        if not llave:
            llave.append(P.clave_odds())
        x, info = P.api(f"/sports/{liga}/events/{i}/odds", llave[0], bookmakers=CASAS_API, markets=",".join(mers), oddsFormat="decimal")
        return x, int(float(info.get("x-requests-last") or len(mers))), info.get("x-requests-remaining")

    trabajo = []
    for i, g in vivos.items():
        mios = [x for x in picks.values() if x["juego"] == i]
        sen = [x for x in senal.values() if x["juego"] == i and _min(x["t1"], ahora) >= ESPERA]
        v = vistos.get(i) or {}
        por = None
        if not mios and not sen and i not in ocupado and _min(v.get("t"), ahora) > REVER and v.get("n", 0) < 4:
            por = motivo(g, ahora, MK.get((g["local"], g["visita"])), XT.get(i))
            if not por and not v and g["deporte"] != "Fútbol" and falta(g) <= 120:
                por = "vuelta fija"
        if mios or sen or por:
            trabajo.append((0 if mios else 1 if sen else 3 if por == "vuelta fija" else 2, falta(g), i, mios, sen, por))
    for orden, _, i, mios, sen, por in sorted(trabajo, key=lambda x: x[:3]):
        g = juegos[i]
        dep = g["deporte"]
        e, inv = TB.buscar(g, eventos)
        x = idx.crudo(g)
        if not x:
            continue
        try:
            tb = cuotas_tb(detalle(e["id"]), dep, inv) if e else {}
        except Exception as z:  # noqa: BLE001  una lectura fallida no tumba un pick
            print("mercados TriunfoBet:", i, type(z).__name__)
            continue
        guardado = {tuple(r[0]): r[1:] for r in (pin.get(i) or {}).get("x") or []}
        mers = {m for _, m, _ in TIPOS[dep].values()} if por else {r["api"] for r in sen}
        if mios and _min((pin.get(i) or {}).get("t"), ahora) > (VIEJO if falta(g) <= 180 else 240):
            mers |= {r["api"] for r in mios}
        if mers:
            tope = TOPE_FIJAS if orden == 3 else TOPE_DIA
            if E["gastado"] + len(mers) > tope or (resta is not None and float(resta) < RESERVA) or (orden == 3 and not sobra):
                notas.append(i)
                if not mios:
                    continue
            else:
                try:
                    ev, gasto, resta = api(x["_clave"], x["id"], sorted(mers))
                except Exception as z:  # noqa: BLE001  (nunca se imprime el mensaje: podría llevar la clave)
                    print("mercados Pinnacle:", i, type(z).__name__)
                    continue
                E["gastado"] += gasto
                E["restantes"] = resta
                L = ev.get("bookmakers") or []
                pn = next((b for b in L if b["key"] == P.SHARP), None)
                pj = justas(pn, dep, ev["home_team"], ev["away_team"], ahora) if pn else {}
                ot = [justas(b, dep, ev["home_team"], ev["away_team"]) for b in L if b["key"] != P.SHARP]
                de = {k: m for k, m, _ in TIPOS[dep].values()}
                guardado = {q: r for q, r in guardado.items() if de.get(q[0]) not in mers}
                for q, p in pj.items():
                    ps = [o[q] for o in ot if q in o]
                    guardado[q] = [round(p, 4), round(statistics.median(ps), 4) if ps else None, len(ps)]
                pin[i] = {"t": t, "x": [[list(q), *r] for q, r in guardado.items()]}
                vistos[i] = {"t": t, "n": (vistos.get(i) or {}).get("n", 0) + (1 if por else 0), "por": por or (vistos.get(i) or {}).get("por")}
        # los picks vivos, con la cuota de ahora
        for r in mios:
            q = tuple(r["q"])
            c, v = tb.get(q), guardado.get(q)
            ev_ = v[0] * c - 1 if c and v else None
            baja = (g.get("bajas_graves") or {}).get(q[3] if q[0] == "tt" and q[1] == "o" else q[1] if q[1] in OTRO else "")
            if c is None or ev_ is None or ev_ < EV_MIN or not C_MIN <= c <= C_MAX or baja:
                caidos[r["id"]] = {"t": t, "por": f"baja clave en ese lado: {baja[0].split(' (')[0]}" if baja else "TriunfoBet ya no ofrece esa línea" if c is None else "Pinnacle ya no tiene esa línea" if ev_ is None else
                                   f"TriunfoBet la paga a {c:.2f} y el valor quedó en {ev_:+.1%} (hace falta 3 %)"}
                picks.pop(r["id"])
            else:
                r.update(t=t, cuota=c, p=v[0], ev=round(ev_, 4), med=v[1])
        if mios or not (por or sen):
            continue
        buenas = sorted(((q, c, *guardado[q]) for q, c in tb.items() if q in guardado and _ok(q, c, *guardado[q], g)), key=lambda z: -z[1] * z[2])
        de = {k: m for k, m, _ in TIPOS[dep].values()}
        antes = {k: r for k, r in senal.items() if r["juego"] == i}
        for k in antes:
            if _min(antes[k]["t1"], ahora) >= ESPERA or por:
                senal.pop(k)
        seg = [b for b in buenas if f"{i}|{_clave(b[0])}" in antes and _min(antes[f"{i}|{_clave(b[0])}"]["t1"], ahora) >= ESPERA]
        for q, c, p, med, n in (seg[:1] or buenas[:3]):
            fid = f"{i}|{nombre(q, g)}"
            base = {"juego": i, "q": list(q), "api": de[q[0]], "t": t, "cuota": c, "p": p, "ev": round(p * c - 1, 4), "med": med, "casas": n}
            if seg:
                if fid not in caidos:
                    picks[fid] = dict(base, id=fid, desde=t, por=(vistos.get(i) or {}).get("por"))
                    cambios += 1
            else:
                senal[f"{i}|{_clave(q)}"] = dict(base, t1=t)
    E["generado"] = t
    with open(SALIDA, "w", encoding="utf-8") as f:
        json.dump(E, f, ensure_ascii=False, separators=(",", ":"))
    if os.environ.get("GITHUB_ACTIONS"):
        with open(TMP, "w", encoding="utf-8") as f:
            json.dump(E, f, ensure_ascii=False, separators=(",", ":"))
    print(f"otros mercados: {len(vivos)} juegos, {len(trabajo)} mirados, {len(senal)} por confirmar, {len(picks)} picks ({cambios} nuevos); créditos hoy {E['gastado']}" + (f"; sin presupuesto {len(notas)}" if notas else ""))
    return E


def candidatos(juegos):
    """Los picks vivos en el formato de pick_dale.py."""
    E = _jl("mercados_tb.json", {})
    gm = {g["id"]: g for g in juegos}
    out = []
    for r in (E.get("picks") or {}).values():
        g = gm.get(r["juego"])
        if not g:
            continue
        k, lado, li, eq = r["q"]
        c, p = r["cuota"], r["p"]
        out.append({"juego": g["id"], "deporte": g["deporte"], "liga": g["liga"], "inicio": g["inicio"], "sin_hora": False, "local": g["local"], "visita": g["visita"],
                    "id": r["id"], "cat": "dale", "tipo": "mercado", "apuesta": nombre(r["q"], g), "casa": "TriunfoBet", "cuota": c, "p": p, "ev": r["ev"],
                    "meta": {"m": k, "lado": lado, **({"linea": li} if li is not None else {}), **({"eq": eq} if eq else {})}, "v": 2,
                    "url_tb": (g.get("tb") or {}).get("url"), "testigo": {"quien": f"{r['casas']} casas más", "ev": round(r["med"] * c - 1, 4)},
                    "por_que": [f"TriunfoBet paga {c:.2f}; el precio justo de Pinnacle en esa misma línea es {1 / p:.2f}: {r['ev']:+.1%} de valor.",
                                f"Comprobado en dos lecturas: con el precio medio de {r['casas']} casas más el valor es {r['med'] * c - 1:+.1%}.",
                                "Mercado nuevo en los picks desde el 1-ene: lleva su propio récord."]})
    return out


def por_que_se_cayo(pid):
    return ((_jl("mercados_tb.json", {}).get("caidos") or {}).get(pid) or {}).get("por")


if __name__ == "__main__":
    correr()
