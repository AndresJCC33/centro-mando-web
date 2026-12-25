"""Alineaciones de cada juego (24-dic, pedido de Andrés: «las alineaciones cuando las publiquen o posibles alineaciones»). Todo gratis.

  oficial    la publicada: NBA (alineaciones del día de stats.nba.com), fútbol (ESPN, ~1 h antes), LVBP (statsapi, lvbp_abridores.json)
             y portero confirmado de la NHL.
  esperada   la que espera la fuente: NBA antes de confirmar y formaciones de ESPN (NFL, NHL y NBA del día siguiente), sin los que
             están fuera en el reporte de lesiones.
  probable   si nadie la publica: los que más arrancaron en los últimos 5 partidos (jugadores.json, «tit»).

datos/alineaciones.json {generado, juegos: {id: {ojo: [..], l: lado, v: lado}}}
  lado = {est, fuente, t (cuándo salió la oficial), form, f: [[puesto, nombre, marca]], f2: [título, [[puesto, nombre, marca]]], falta: [nombres]}
  marca: «duda» si está en duda en el reporte; «esperado» portero sin confirmar; «3/5» arrancó 3 de los últimos 5. En fútbol, 4.º = dorsal. falta: habituales que no arrancan.
Lo corre tb_rapido.yml (~15 min). Uso: python herramientas/alineaciones.py
"""
import json
import os
import re
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
DATOS = os.path.join(AQUI, "..", "datos")
SALIDA = os.path.join(DATOS, "alineaciones.json")
CACHE = os.path.join(DATOS, "cache", "formaciones.json")
ESPN = "https://site.api.espn.com/apis/site/v2/sports"
CCS = timezone(timedelta(hours=-4))
ET = timezone(timedelta(hours=-5))      # la NBA nombra el archivo por el día del Este; basta con la hora de invierno (de noche no cruza)
FUERA = re.compile(r"^(Fuera|Out|Suspen|Lista|Lesionado|Injured|Physically|Non-Football|Doubtful|Duda \(dif)", re.I)
DUDA = re.compile(r"^(Duda|Questionable|Day-To-Day|En duda)", re.I)
HORAS = {"NFL": 8 * 24, "NCAAF": 8 * 24}


def leer(n, vacio=None):
    try:
        with open(n if os.path.isabs(n) else os.path.join(DATOS, n + ".json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {} if vacio is None else vacio


def bajar(u, **k):
    from curl_cffi import requests as rq
    for i in range(2):
        try:
            r = rq.get(u, impersonate="chrome", timeout=20, **k)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (403, 404):
                return None
        except Exception:  # noqa: BLE001
            if i:
                return None
    return None


def n_(t):
    t = unicodedata.normalize("NFD", str(t or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]", "", re.sub(r"\b(jr|sr|ii|iii|iv)\b\.?", "", t))


def ap(nombre):
    """Apellido: «Kevin De Bruyne» → «De Bruyne»."""
    w = re.sub(r"\s(Jr\.?|Sr\.?|II|III|IV)$", "", nombre).split()
    return " ".join(w[1:]) or nombre


def ini(t):
    d = datetime.fromisoformat(str(t).replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=CCS)


# ---------------------------------------------------------------- lo que dice el reporte de lesiones de cada equipo
class Reporte:
    def __init__(self):
        self.D = leer("reportes")

    def de(self, dep, equipo, inicio):
        """{nombre normalizado: estado} del último reporte (NBA oficial; NFL y NHL de ESPN)."""
        out = {}
        k1 = equipo.split()[-1].lower()
        for k, v in (self.D.get("estados") or {}).items():
            d, _, e = k.split("|")
            if d == dep and (e == k1 or e.endswith(k1)):
                out.update({n_(x[0]): x[1] for x in v.values()})
        for k, v in (self.D.get("nba") or {}).items():
            if dep == "NBA" and k.split("|")[1].endswith(k1) and k.split("|")[0] == ini(inicio).astimezone(ET).date().isoformat():
                out.update({n_(x[0]): x[1] for x in v.values()})
        return out


def marca(nombre, rep):
    e = rep.get(n_(nombre)) or ""
    return "duda" if DUDA.match(e) and not FUERA.match(e) else ""


# ---------------------------------------------------------------- formaciones de ESPN (NFL, NBA, NHL)
def formacion(j):
    """{nombre de la formación: {puesto: [[nombre, fuera, duda]]}}"""
    out = {}
    for c in (j or {}).get("depthchart") or []:
        out[c["name"]] = {k: [[a["displayName"], bool(FUERA.match(e := str(((a.get("injuries") or [{}])[0]).get("status") or ""))), bool(DUDA.match(e))]
                              for a in (v.get("athletes") or [])[:5]] for k, v in (c.get("positions") or {}).items()}
    return out


def sanos(xs, rep):
    return [x for x in xs or [] if not (x[1] and n_(x[0]) not in rep or FUERA.match(rep.get(n_(x[0])) or ""))]


def elegir(P, puestos, rep):
    """El primero sano de cada puesto sin repetir; y los primeros de la lista que están fuera."""
    f, ya, falta = [], set(), []
    for k, et in puestos:
        xs = P.get(k) or []
        if xs and xs[0] not in sanos(xs, rep):
            falta.append(xs[0][0])
        x = next((x for x in sanos(xs, rep) if x[0] not in ya), None)
        if x:
            ya.add(x[0])
            f.append([et, x[0], "duda" if x[2] or marca(x[0], rep) else ""])
    return f, list(dict.fromkeys(falta))


DEF_NFL = {"lde": "DE", "rde": "DE", "nt": "DT", "ldt": "DT", "rdt": "DT", "dt": "DT", "wlb": "LB", "slb": "LB", "mlb": "LB", "lilb": "LB", "rilb": "LB",
           "ilb": "LB", "olb": "LB", "lcb": "CB", "rcb": "CB", "nb": "CB", "cb": "CB", "ss": "S", "fs": "S"}


def lado_nfl(D, rep):
    of = next((p for p in D.values() if "qb" in p), None)
    if not of:
        return None
    f, falta = elegir(of, [("qb", "QB"), ("rb", "RB"), ("wr1", "WR"), ("wr2", "WR"), ("wr3", "WR"), ("te", "TE")], rep)
    li, fl = elegir(of, [("lt", "LT"), ("lg", "LG"), ("c", "C"), ("rg", "RG"), ("rt", "RT")], rep)
    if li:
        f.append(["Línea", ", ".join(ap(x[1]) for x in li), ""])
    de = next((p for k, p in D.items() if "qb" not in p and "pk" not in p and set(p) & set(DEF_NFL)), {})
    d, fd = elegir(de, [(k, DEF_NFL[k]) for k in de if k in DEF_NFL], rep)
    s = {"est": "esperada", "fuente": "ESPN", "f": f, "falta": falta + fl + fd}
    if d:
        s["f2"] = ["Defensa", d]
    return s


def lado_nba_formacion(D, rep):
    P = next(iter(D.values()), {})
    f, falta = elegir(P, [("pg", "PG"), ("sg", "SG"), ("sf", "SF"), ("pf", "PF"), ("c", "C")], rep)
    return {"est": "esperada", "fuente": "ESPN", "f": f, "falta": falta} if len(f) == 5 else None


def lado_nhl(D, rep, portero):
    P = D.get("Default") or next(iter(D.values()), {})
    s, c = {k: [ap(x[0]) for x in sanos(P.get(k), rep)] for k in ("lw", "c", "rw", "ld", "rd", "g")}, []
    g = portero or (([P["g"][0][0], "Expected"]) if P.get("g") else None)
    if g:
        c.append(["Portero", g[0], "" if g[1] == "Confirmed" else "esperado"])
    for i, et in enumerate(("1.ª línea", "2.ª línea", "3.ª línea", "4.ª línea")):
        x = [s[k][i] for k in ("lw", "c", "rw") if len(s[k]) > i]
        if len(x) >= 2:
            c.append([et, ", ".join(x), ""])
    for i, et in enumerate(("1.er par", "2.º par", "3.er par")):
        x = [s[k][i] for k in ("ld", "rd") if len(s[k]) > i]
        if len(x) == 2:
            c.append([et, ", ".join(x), ""])
    falta = [x[0] for k in ("c", "lw", "rw", "ld", "rd") for x in (P.get(k) or [])[:2] if x not in sanos(P.get(k), rep)]
    return {"est": "oficial" if g and g[1] == "Confirmed" else "esperada", "fuente": "ESPN", "f": c, "falta": falta} if c else None


# ---------------------------------------------------------------- NBA: alineaciones oficiales del día
def nba_dia(d):
    j = bajar(f"https://stats.nba.com/js/data/leaders/00_daily_lineups_{d:%Y%m%d}.json", headers={"Referer": "https://www.nba.com/"})
    out = {}
    for x in (j or {}).get("games") or []:
        for t in ("homeTeam", "awayTeam"):
            q = x.get(t) or {}
            ps = [p for p in q.get("players") or [] if p.get("position")]
            if len(ps) == 5:
                ps.sort(key=lambda p: ["PG", "SG", "SF", "PF", "C"].index(p["position"]) if p["position"] in ("PG", "SG", "SF", "PF", "C") else 9)
                out[q["teamAbbreviation"]] = {"est": "oficial" if all(p.get("lineupStatus") == "Confirmed" for p in ps) else "esperada",
                                              "f": [[p["position"], p["playerName"], ""] for p in ps]}
    return out


# ---------------------------------------------------------------- fútbol: once publicado en ESPN
def futbol_once(j):
    out = {}
    for r in (j or {}).get("rosters") or []:
        t = [p for p in r.get("roster") or [] if p.get("starter")]
        if len(t) >= 11:
            pos = lambda p: (p.get("position") or {}).get("abbreviation") if isinstance(p.get("position"), dict) else p.get("position") or ""
            out[str((r.get("team") or {}).get("id"))] = {"est": "oficial", "fuente": "ESPN", "form": r.get("formation") or "",
                                                         "f": [[pos(p) or "", (p.get("athlete") or {}).get("displayName") or "", "", str(p.get("jersey") or "")] for p in t[:11]]}
    return out


def correr(ahora=None):
    ahora = ahora or datetime.now(timezone.utc)
    from reloj import eventos, dia
    J = [g for g in leer("juegos_analisis").get("juegos") or [] if not g.get("sin_hora") and ahora - timedelta(minutes=20) < ini(g["inicio"]) < ahora + timedelta(hours=HORAS.get(g["deporte"], 48))]
    EN, JG, LA = leer("espn_enlaces"), {}, leer("lvbp_abridores")
    EV = eventos(EN)
    for x in leer("jugadores").get("juegos") or []:
        JG[(x["local"], x["visita"], ini(x["inicio"]).astimezone(CCS).date().isoformat())] = x
    antes = leer(SALIDA).get("juegos") or {}
    rep = Reporte()
    tid, ref = {}, {}
    for g in J:
        e = EV.get((g["local"], g["visita"], dia(g)))
        if e:
            v = EN[e[0].split("/")[-1]]
            t = (str(v["tl"]), str(v["tv"]))
            tid[g["id"]], ref[g["id"]] = (t[::-1] if e[1] else t), (e[0], v["ruta"], v["inicio"])
    # formaciones: se guardan 3 h (30 min si el juego está cerca)
    FC = leer(CACHE)
    pedir = {}
    for g in J:
        if g["deporte"] in ("NFL", "NBA", "NHL") and g["id"] in tid:
            vida = timedelta(minutes=25) if ini(g["inicio"]) - ahora < timedelta(hours=3) else timedelta(hours=3)
            for t in tid[g["id"]]:
                k = f'{ref[g["id"]][1]}|{t}'
                if k not in FC or ahora - ini(FC[k]["t"]) > vida:
                    pedir[k] = f'{ESPN}/{ref[g["id"]][1]}/teams/{t}/depthcharts'
    # onces de fútbol que ya deberían estar publicados
    once = {g["id"]: f'{ESPN}/{ref[g["id"]][1]}/summary?event={ref[g["id"]][0].split("/")[-1]}' for g in J
            if g["deporte"] == "Fútbol" and g["id"] in ref and ini(g["inicio"]) - ahora < timedelta(minutes=100)}
    dias_nba = sorted({ini(g["inicio"]).astimezone(ET).date() for g in J if g["deporte"] == "NBA"})
    dias_nhl = sorted({ini(g["inicio"]).astimezone(ET).date() for g in J if g["deporte"] == "NHL"})
    with ThreadPoolExecutor(12) as ex:
        fo = dict(zip(pedir, ex.map(bajar, pedir.values())))
        on = dict(zip(once, ex.map(lambda u: futbol_once(bajar(u)), once.values())))
        nb = {}
        for d, x in zip(dias_nba, ex.map(nba_dia, dias_nba)):
            nb[d] = x
        po = {}
        for x in ex.map(lambda d: bajar(f"{ESPN}/hockey/nhl/scoreboard?dates={d:%Y%m%d}"), dias_nhl):
            for e in (x or {}).get("events") or []:
                for t in e["competitions"][0]["competitors"]:
                    for q in t.get("probables") or []:
                        if q.get("athlete"):
                            po[(e["id"], str(t["id"]))] = [q["athlete"]["displayName"], (q.get("status") or {}).get("name") or "Expected"]
    for k, j in fo.items():
        f = formacion(j)
        if f:
            FC[k] = {"t": ahora.isoformat(timespec="minutes"), "f": f}
    FC = {k: v for k, v in FC.items() if ahora - ini(v["t"]) < timedelta(days=9)}
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    with open(CACHE, "w", encoding="utf-8") as h:
        json.dump(FC, h, ensure_ascii=False, separators=(",", ":"))

    out, cuenta, qbs = {}, {}, {}
    for g in J:
        x = JG.get((g["local"], g["visita"], dia(g))) or {}
        o = {}
        for i, (lado, eq) in enumerate((("l", g["local"]), ("v", g["visita"]))):
            dep, s = g["deporte"], None
            t = (x.get(lado) or {}).get("tit") or {}
            r = rep.de(dep, eq, g["inicio"]) if dep in ("NBA", "NFL", "NHL") else {}
            D = (FC.get(f'{ref[g["id"]][1]}|{tid[g["id"]][i]}') or {}).get("f") if g["id"] in tid else None
            if dep == "NBA":
                q = nb.get(ini(g["inicio"]).astimezone(ET).date(), {}).get(g["cod"][i])
                s = {**q, "fuente": "NBA", "f": [[p, n, marca(n, r)] for p, n, _ in q["f"]]} if q else D and lado_nba_formacion(D, r)
            elif dep == "NFL":
                s = D and lado_nfl(D, r)
            elif dep == "NHL":
                s = D and lado_nhl(D, r, po.get((ref[g["id"]][0].split("/")[-1], tid[g["id"]][i])))
            elif dep == "Fútbol" and g["id"] in on:
                s = on[g["id"]].get(tid[g["id"]][i])
            elif dep == "LVBP":
                b = next((b for b in LA.values() if isinstance(b, dict) and b.get("inicio") and n_(b["local"]) == n_(g["local"]) and n_(b["visita"]) == n_(g["visita"])
                          and abs((ini(b["inicio"]) - ini(g["inicio"])).total_seconds()) < 8 * 3600), {})
                k = "local" if lado == "l" else "visita"
                al, sp = (b.get("alineacion") or {}).get(k) or {}, b.get("sp_" + k)
                if al.get("bateadores"):
                    s = {"est": "oficial", "fuente": "MLB", "f": ([["Abridor", sp, ""]] if sp else []) + [[str(q + 1), y, ""] for q, y in enumerate(al["bateadores"])], "falta": al.get("faltan") or []}
            if not s and t.get("xs"):
                s = {"est": "probable", "n": t["n"], "fuente": "", "f": [[p, n, "" if z >= t["n"] else f'{z}/{t["n"]}'] for n, p, z in t["xs"]]}
            if not s:
                continue
            if "falta" not in s:
                van = {n_(p[1]) for p in s["f"]}
                s["falta"] = [n for n in t.get("fijos") or [] if n_(n) not in van]
            s["falta"] = s["falta"][:6]
            a = (antes.get(g["id"]) or {}).get(lado) or {}
            if s["est"] == "oficial":
                s["t"] = a["t"] if a.get("est") == "oficial" and a.get("t") else ahora.astimezone(CCS).isoformat(timespec="minutes")
            o[lado] = {k: v for k, v in s.items() if v or k in ("est", "f")}
            cuenta[(dep, s["est"])] = cuenta.get((dep, s["est"]), 0) + 1
        if not o:
            continue
        if g["deporte"] == "NFL":
            qbs[f'{g["local"]}|{g["visita"]}|{dia(g)}'] = [next((y[1] for y in (o.get(k) or {}).get("f") or [] if y[0] == "QB"), None) for k in ("l", "v")]
        # NFL: el mariscal que usó el motor contra el que sale en la formación
        ojo = []
        m = next((re.match(r"Mariscales: (.+?) y (.+?)(?: \(ajuste.*)?$", l) for l in g.get("pocas") or [] if l.startswith("Mariscales:")), None)
        if m:
            for lado, nm in (("l", m[1]), ("v", m[2])):
                q = next((y[1] for y in (o.get(lado) or {}).get("f") or [] if y[0] == "QB"), None)
                if q and n_(q) != n_(nm) and n_(ap(q)) != n_(ap(nm)):
                    ojo.append(f"El motor usó a {nm} de mariscal y el que sale es {q}: sus números no valen para este juego.")
        if ojo:
            o["ojo"] = ojo
        out[g["id"]] = o
    # los que ya empezaron se quedan con lo último que se supo (hasta 10 h), para «En vivo» y «Ayer»
    for g in leer("juegos_analisis").get("juegos") or []:
        if g["id"] not in out and g["id"] in antes and not g.get("sin_hora") and ahora - timedelta(hours=10) < ini(g["inicio"]) <= ahora:
            out[g["id"]] = antes[g["id"]]
    with open(SALIDA, "w", encoding="utf-8") as h:
        json.dump({"generado": ahora.astimezone(CCS).isoformat(timespec="minutes"), "mariscales": qbs, "juegos": out}, h, ensure_ascii=False, separators=(",", ":"))
    print(f"alineaciones: {len(out)} de {len(J)} juegos | formaciones pedidas {len(pedir)} | " + ", ".join(f"{d} {e} {n}" for (d, e), n in sorted(cuenta.items())))
    for k, o in out.items():
        for x in o.get("ojo") or []:
            print("  OJO", k, x)


if __name__ == "__main__":
    correr()
