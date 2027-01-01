"""Motor de béisbol del Caribe: LVBP (Venezuela), LIDOM (República Dominicana) y LMP (México, Liga del Pacífico). 1-ene-2027, pedido de Andrés.
La LVBP pasó aquí el mismo día («si acierta más, pásalo»): en los mismos 1.291 juegos acertó 57,0 % contra 54,6 % de su motor anterior (repo
privado, estudios/lvbp/senal.py), con log-loss 0,6817 contra 0,6866; en altas y bajas quedaron parejos.

Cómo funciona (todo con datos oficiales de statsapi.mlb.com, gratis):
- Cada bateador y cada lanzador tiene su nivel en cinco cosas (ponches, boletos, jonrones, extrabases y sencillos) frente al promedio de su
  liga. Se arma con lo que hizo en invierno (pesa más lo reciente) y en verano (MLB, Triple A, Doble A, Liga Mexicana…), cada nivel con su
  traducción medida, y se acerca al promedio cuando hay pocos turnos.
- Un juego = los nueve que batean, los ponches y boletos del abridor (según lo que suele durar) y los del bullpen de los últimos 45 días.
- De ahí salen la probabilidad del local (regresión con 9.500 juegos desde 2014) y las carreras de cada equipo (liga, estadio y los mismos
  jugadores). El reparto de marcadores es binomial negativo.
Los números fijos están en datos/caribe_base.json.gz (lo arma estudios/caribe/armar.py del repositorio privado, una vez al año); aquí solo se suman los juegos nuevos.

Sin librerías: corre en cualquier flujo. Archivos: datos/cache/caribe.json (cajas de los juegos nuevos), datos/caribe.json (previa de cada
juego) y datos/caribe_senal.json (con los dos abridores: cada mercado con su cuota y su valor)."""
import gzip
import json
import math
import os
import sys
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import beisbol  # noqa: E402

DATOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "datos")
BASE, CAJAS = os.path.join(DATOS, "caribe_base.json.gz"), os.path.join(DATOS, "cache", "caribe.json")
PREVIA, SENAL = os.path.join(DATOS, "caribe.json"), os.path.join(DATOS, "caribe_senal.json")
CCS = timezone(timedelta(hours=-4))
LIGAS = {135: "LVBP", 131: "LIDOM", 132: "LMP"}
DIA0 = date(2013, 1, 1)
PAS = [.1215, .1185, .1155, .1135, .111, .108, .1055, .1025, .0995]
PAS = [x / sum(PAS) for x in PAS]
VACIO = (0.,) * 5


def dia(f):
    return (date.fromisoformat(f[:10]) - DIA0).days


def carreras_turno(r):
    """BaseRuns por turno con las tasas de ponche, boleto, jonrón, extrabase y sencillo."""
    k, bb, hr, x, s = r
    h = hr + x + s
    a, out, tb = h + bb - hr, 1 - h - bb, s + 2.1 * x + 4 * hr
    b = (1.4 * tb - .6 * h - 3 * hr + .1 * bb) * 1.02
    return a * b / (b + out) + hr


def componentes(st):
    """[turnos, ponches, boletos+golpes, jonrones, extrabases, sencillos] de una línea de statsapi."""
    n = lambda k: int(st.get(k) or 0)  # noqa: E731
    bb, ibb = n("baseOnBalls"), n("intentionalWalks")
    x = n("doubles") + n("triples")
    return [n("plateAppearances") or n("battersFaced"), n("strikeOuts"), bb - min(ibb, bb) + n("hitByPitch"), n("homeRuns"), x, max(0, n("hits") - x - n("homeRuns"))]


class Estado:
    """El nivel de cada jugador, bullpen, liga y estadio; aprende juego por juego, siempre después de pronosticarlo."""

    def __init__(self, b):
        self.b, self.par = b, b["par"]
        self.j = {c: {k: [v[0], v[0], [float(x) for x in v[1]], [float(x) for x in v[2]], [float(x) for x in v[3]], [float(x) for x in v[4]]] for k, v in b["jug"][c].items()} for c in ("b", "p")}
        self.liga = {int(k): {q: list(x) if isinstance(x, list) else x for q, x in v.items()} for k, v in b["ligas"].items()}
        self.parques = {int(k): list(v) for k, v in b["parques"].items()}
        self.bull = {int(k): [list(x) for x in v] for k, v in b["bull"].items()}
        self.lar = {k: list(v) for k, v in b["lar"].items()}
        self.ultima = {int(k): v for k, v in b["ultima"].items()}      # última alineación de cada equipo
        self.pend = {}        # carreras del día, que entran al ambiente de la liga al cambiar de día

    def _al_dia(self, c, pid, t):
        q = self.j[c].get(str(pid))
        if q is None:
            q = self.j[c][str(pid)] = [t, t, [0.] * 5, [0.] * 5, [0.] * 5, [0.] * 5]
        if t > q[0]:
            a, b = math.exp(-math.log(2) / self.par[c]["hw"] * (t - q[0])), math.exp(-math.log(2) / self.par[c]["hs"] * (t - q[1]))
            q[0] = q[1] = t
            for i in range(5):
                q[2][i] *= a
                q[3][i] *= a
                q[4][i] *= b
                q[5][i] *= b
        return q

    def nivel(self, c, pid, rol, t):
        """Cuánto hace de cada cosa frente al promedio de la liga (1 = promedio)."""
        q, p = self._al_dia(c, pid, t), self.par[c]
        mu = p["mu"].get(str(rol)) or [1.] * 5
        return [(q[2][i] + p["a"] * q[4][i] + p["K"][i] * mu[i]) / (q[3][i] + p["a"] * q[5][i] + p["K"][i]) for i in range(5)]

    def turnos(self, c, pid, t):
        """Turnos (de invierno y de verano) que respaldan a un jugador, ya descontados por el tiempo."""
        q = self.j[c].get(str(pid))
        return (0, 0) if not q else (round(q[3][0] / .2), round(q[5][0] / .2))

    def tasas(self, lg, cual):
        x = self.liga[lg][cual]
        return [x[i] / x[0] for i in range(1, 6)]

    def ambiente(self, lg):
        x = self.liga[lg]
        return (x["S"] + 25 * x["m0"]) / (x["E"] + 25)

    def parque(self, est):
        q = self.parques.get(est or -1) or (0, 0)
        return (q[0] + 60) / (q[1] + 60)

    def cierra_dia(self, lg, t):
        for d, r in [x for x in self.pend.get(lg, []) if x[0] < t]:
            x, w = self.liga[lg], .5 ** (1 / 120)
            x["S"], x["E"] = x["S"] * w + r, x["E"] * w + 1
        self.pend[lg] = [x for x in self.pend.get(lg, []) if x[0] >= t]

    def bateo(self, lg, nueve, t):
        R, tot = self.tasas(lg, "b"), 0.
        for i, pid in enumerate(nueve[:9]):
            oe = self.nivel("b", pid, i + 1, t)
            tot += PAS[i] * carreras_turno([min(max(R[c] * oe[c], 1e-4), .6) for c in range(5)])
        return tot / carreras_turno(R)

    def abridor(self, lg, pid, t):
        """(log de ponches, log de boletos, parte del juego que suele lanzar). Sin nombre: uno promedio."""
        m0 = self.liga[lg]["bf"]
        q = self.lar.get(str(pid)) if pid else None
        rel = (q[0] / q[1] * min(q[2], 12) + 5) / (min(q[2], 12) + 5) if q and q[1] else 1.
        largo = min(max(rel * m0 / 38.5, .15), .8)
        if not pid:
            return 0., 0., largo
        oe = self.nivel("p", pid, 1, t)
        return math.log(oe[0]), math.log(oe[1]), largo

    def relevo(self, eq, t):
        xs = [x for x in self.bull.get(eq, []) if t - 45 <= x[0] < t]
        if len(xs) < 5:
            return 0., 0.
        w = [x[1] * math.exp(-(t - x[0]) / 25) for x in xs]
        return sum(a * x[2] for a, x in zip(w, xs)) / sum(w), sum(a * x[3] for a, x in zip(w, xs)) / sum(w)

    def juego(self, lg, l, v, est, nl, nv, al, av, t, inn=9):
        """Pronóstico: {p del local, carreras de cada uno, piezas}. nl/nv: los nueve; al/av: los abridores (None = promedio)."""
        self.cierra_dia(lg, t)
        C = self.b["coef"]
        Bl, Bv = math.log(self.bateo(lg, nl, t)), math.log(self.bateo(lg, nv, t))
        kl, bl, ll = self.abridor(lg, al, t)
        kv, bv, lv = self.abridor(lg, av, t)
        rl, rv = self.relevo(l, t), self.relevo(v, t)
        kl, bl, kv, bv = kl * ll / .45, bl * ll / .45, kv * lv / .45, bv * lv / .45
        g = C["gana"]
        z = [Bl - Bv, kl - kv, bl - bv, rl[0] - rv[0], rl[1] - rv[1]]
        p = 1 / (1 + math.exp(-(g["liga"][str(lg)] + sum(a * b for a, b in zip(g["x"], z)))))
        r, off = C["carreras"], math.log(self.ambiente(lg) / 2 * inn / 9)
        pf = math.log(self.parque(est))
        f = lambda loc, bat, k, b, rk, rb: math.exp(off + sum(a * x for a, x in zip(r, [1, loc, bat, k, b, rk, rb, pf])))  # noqa: E731
        return {"p": p, "ml": f(1, Bl, kv, bv, *rv), "mv": f(0, Bv, kl, bl, *rl),
                "bat": [math.exp(Bl), math.exp(Bv)], "z": z, "env": self.ambiente(lg), "pf": math.exp(pf), "largo": [ll, lv]}

    def aprende(self, g):
        """Suma un juego terminado."""
        lg, t = g["lg"], g["dia"]
        self.cierra_dia(lg, t)
        env = self.ambiente(lg)
        L = self.liga[lg]
        if g["temp"] != L["temp"]:     # temporada nueva: el ambiente arranca en lo del año pasado
            L["m0"], L["S"], L["E"], L["temp"] = (L["S"] + 25 * L["m0"]) / (L["E"] + 25), 0., 0., g["temp"]
            env = L["m0"]
        for lado, eq in (("h", g["l"]), ("a", g["v"])):
            R = self.tasas(lg, "b")
            for x in (x for x in g["b"] if x[0] == lado and x[3] > 0):
                q = self._al_dia("b", x[1], t)
                for i in range(5):
                    q[2][i] += x[4 + i]
                    q[3][i] += x[3] * R[i]
            nueve = {x[2] // 100: x[1] for x in g["b"] if x[0] == lado and x[2] and x[2] % 100 == 0}
            if len(nueve) == 9:
                self.ultima[eq] = [nueve[i] for i in range(1, 10)]
            for x in (x for x in g["p"] if x[0] == lado and x[3] > 0):
                rol = int(x[2] == 1)
                if not rol:
                    oe = self.nivel("p", x[1], 0, t)
                    self.bull.setdefault(eq, []).append([t, x[3], math.log(oe[0]), math.log(oe[1])])
                R = self.tasas(lg, f"p{rol}")
                q = self._al_dia("p", x[1], t)
                for i in range(5):
                    q[2][i] += x[4 + i]
                    q[3][i] += x[3] * R[i]
                if rol:
                    z, w = self.lar.setdefault(str(x[1]), [0., 0., 0]), .5 ** (1 / 8)
                    z[0], z[1], z[2] = z[0] * w + x[3] / L["bf"], z[1] * w + 1, z[2] + 1
        inn = min(max(g.get("inn") or 9, 5), 9)
        r = (g["cl"] + g["cv"]) * 9 / inn
        self.pend.setdefault(lg, []).append((t, r))
        if g.get("est"):
            q = self.parques.setdefault(g["est"], [0., 0.])
            q[0], q[1] = q[0] + r / env, q[1] + 1


# ---------------------------------------------------------------- marcadores posibles
NM = 31


def _nb(m, k):
    q, p = m / (k + m), [(k / (k + m)) ** k]
    for i in range(1, NM):
        p.append(p[-1] * (k + i - 1) / i * q)
    return p


def marcadores(ml, mv, k):
    """{(local, visita): prob}: dos binomiales negativas; el empate se decide en extrainning (casi siempre por una)."""
    a, b = _nb(ml, k), _nb(mv, k)
    P = {(i, j): a[i] * b[j] for i in range(NM) for j in range(NM) if i != j}
    ps = .5 + (ml / (ml + mv) - .5) * .7 + .02
    for i in range(NM):
        t = a[i] * b[i]
        for d, w in ((1, .66), (2, .19), (3, .15)):
            for c, z in ((0, .72), (1, .28)):
                P[i + c + d, i + c] = P.get((i + c + d, i + c), 0) + t * w * z * ps
                P[i + c, i + c + d] = P.get((i + c, i + c + d), 0) + t * w * z * (1 - ps)
    s = sum(P.values())
    return {q: x / s for q, x in P.items()}


def cuadrar(p, tot, k):
    """Carreras de cada uno, con ese total, para que el local gane con la probabilidad del motor."""
    lo, hi = .2, .8
    for _ in range(14):
        sh = (lo + hi) / 2
        pw = sum(x for (i, j), x in marcadores(tot * sh, tot * (1 - sh), k).items() if i > j)
        lo, hi = (sh, hi) if pw < p else (lo, sh)
    return tot * sh, tot * (1 - sh)


def over(P, linea):
    a, b = sum(x for (i, j), x in P.items() if i + j > linea), sum(x for (i, j), x in P.items() if i + j < linea)
    return a / (a + b)


# ---------------------------------------------------------------- lo de cada día
API = "https://statsapi.mlb.com/api/v1"
CAMPOS = ("fields=teams,away,home,team,id,players,person,battingOrder,stats,batting,pitching,plateAppearances,hits,doubles,triples,homeRuns,"
          "baseOnBalls,intentionalWalks,strikeOuts,hitByPitch,outs,battersFaced,pitchers")
NIVELES = {1: "MLB", 11: "AAA", 12: "AA", 13: "A+", 14: "A", 15: "Rk", 16: "Rk", 23: "IND"}


def get(url):
    import urllib.request
    return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=25).read())


def _leer(ruta, d):
    try:
        return json.load(open(ruta, encoding="utf-8"))
    except (OSError, ValueError):
        return d


def _guardar(ruta, d, **k):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, **(k or {"separators": (",", ":")}))


def temporada(f):
    a, m = int(f[:4]), int(f[5:7])
    return a if m >= 7 else a - 1


def leer_caja(b):
    """Una caja de statsapi en corto: bateadores [lado, id, orden, turnos, k, bb, hr, x, s] y lanzadores [lado, id, n.º, …]."""
    B, P = [], []
    for s in ("home", "away"):
        t = b["teams"][s]
        orden = t.get("pitchers") or []
        for p in (t.get("players") or {}).values():
            i, st = p["person"]["id"], p.get("stats") or {}
            ba, pi = st.get("batting") or {}, st.get("pitching") or {}
            if p.get("battingOrder") or ba.get("plateAppearances"):
                B.append([s[0], i, int(p.get("battingOrder") or 0), *componentes(ba)])
            if pi.get("outs") is not None or pi.get("battersFaced"):
                c = componentes(pi)
                c[0] = int(pi.get("battersFaced") or 0)
                P.append([s[0], i, orden.index(i) + 1 if i in orden else 0, *c])
    return B, P


def nuevas_cajas(corte, hoy, bajar=get):
    """Los juegos terminados desde la base que todavía no están guardados."""
    d = _leer(CAJAS, {})
    if d.get("corte") != corte:
        d = {"corte": corte, "juegos": {}, "nuevos": {}}
    J, n = d["juegos"], 0
    ini = max(corte, (hoy - timedelta(days=12)).isoformat()) if J else corte
    for lg in LIGAS if ini <= hoy.isoformat() else ():
        try:
            dias = bajar(f"{API}/schedule?sportId=17&leagueId={lg}&gameType=R,F,D,L,W&startDate={ini}&endDate={hoy}").get("dates", [])
        except Exception as e:  # noqa: BLE001  una liga que no conteste no deja a las otras sin motor
            print("cajas", LIGAS[lg], type(e).__name__, e)
            continue
        for x, g in ((x, g) for x in dias for g in x["games"]):
            h, a = g["teams"]["home"], g["teams"]["away"]
            if str(g["gamePk"]) in J or not g["status"]["detailedState"].startswith(("Final", "Completed", "Game Over")) or h.get("score") is None:
                continue
            try:
                B, P = leer_caja(bajar(f"{API}/game/{g['gamePk']}/boxscore?{CAMPOS}"))
            except Exception as e:  # noqa: BLE001  entra en la próxima vuelta
                print("caja", g["gamePk"], type(e).__name__, e)
                continue
            if not B or not P:
                continue
            f = g.get("officialDate") or x["date"]
            J[str(g["gamePk"])] = {"lg": lg, "temp": temporada(f), "dia": dia(f), "hora": g["gameDate"], "l": h["team"]["id"], "v": a["team"]["id"],
                                   "est": g["venue"].get("id"), "cl": h["score"], "cv": a["score"], "inn": g.get("scheduledInnings") or 9, "b": B, "p": P}
            n += 1
    return d, n


def busca_nuevo(E, c, pid, t, guardados, bajar=get):
    """Un jugador que nunca había jugado en invierno: lo que hizo en verano esta temporada y la pasada."""
    k = f"{c}{pid}"
    if k not in guardados:
        hoy = DIA0 + timedelta(days=t)
        S, Es, u = [0.] * 5, [0.] * 5, temporada(hoy.isoformat())
        for temp in (u - 1, u):
            d = math.exp(-math.log(2) / E.par[c]["hs"] * max(0, t - dia(f"{temp}-10-01")))
            for sp in (1, 11, 12, 13, 14, 16, 23):
                try:
                    r = bajar(f"{API}/people/{pid}/stats?stats=season&group={'hitting' if c == 'b' else 'pitching'}&season={temp}&sportId={sp}")
                except Exception:  # noqa: BLE001
                    continue
                for x in ((r.get("stats") or [{}])[0].get("splits") or []):
                    lg = (x.get("league") or {}).get("id")
                    T = E.b["verano"][c].get(f"{sp}|{temp}|{lg}")
                    if not T or not lg:
                        continue
                    q, m = componentes(x["stat"]), E.b["mult"][c]["LMB" if lg == 125 else NIVELES[sp]]
                    if c == "p":
                        q[0] = int(x["stat"].get("battersFaced") or 0)
                    for i in range(5):
                        S[i] += q[1 + i] * d
                        Es[i] += q[0] * T[i] / m[i] * d
        guardados[k] = [t, [round(x, 2) for x in S], [round(x, 2) for x in Es]]
    t0, S, Es = guardados[k]
    if Es[0] > 0:
        E.j[c][str(pid)] = [t0, t0, [0.] * 5, [0.] * 5, list(S), list(Es)]


def estado(hoy, bajar=get):
    base = json.loads(gzip.open(BASE).read())
    d, n = nuevas_cajas(base["corte"], hoy, bajar)
    E = Estado(base)
    for c in ("b", "p"):
        for k, (t, S, Es) in d["nuevos"].items():
            if k[0] == c and Es[0] > 0 and k[1:] not in E.j[c]:
                E.j[c][k[1:]] = [t, t, [0.] * 5, [0.] * 5, list(S), list(Es)]
    for g in sorted(d["juegos"].values(), key=lambda g: (g["hora"], g["l"])):
        E.aprende(g)
    return E, d, n


def sin_margen(a, b):
    """Probabilidad del primer lado sin el margen de la casa (método de potencia, como en el resto de la página)."""
    x, y = 1 / a, 1 / b
    if x + y <= 1:
        return x / (x + y)
    lo, hi = 1., 10.
    for _ in range(60):
        k = (lo + hi) / 2
        lo, hi = (k, hi) if x ** k + y ** k > 1 else (lo, k)
    return x ** k


def mezcla(p, q, w):
    z = w * math.log(p / (1 - p)) + (1 - w) * math.log(q / (1 - q))
    return 1 / (1 + math.exp(-z))


# cuánto pesa el motor frente al precio de TriunfoBet sin margen. Medido el 31-dic-2026 en 464 juegos de la temporada contra el cierre de
# bet365, 1xBet y Kalshi, con el motor entrenado solo hasta 2025: ganador 0,92 ± 0,29; total de la LMP 0,93 ± 0,37; se usa menos por prudencia.
# LVBP (1-ene): ganador 1,35 ± 0,41 en 188 juegos; total 1,46 ± 0,56 en 159
PESO = {"ml": .6, "tot": .6}
CON_TOTAL = ("LVBP", "LMP")     # en LIDOM el total no le gana a la línea (0,27 ± 0,47): no da picks de total


def mercados(liga, o, tb, k):
    """Las filas de la señal y las carreras de cada uno ya cuadradas."""
    out, pf = [], o["p"]
    fila = lambda m, lado, linea, c, p, q, pm: {"mercado": m, "lado": lado, "linea": linea, "cuota": c, "p_final": round(p, 4), "p_mercado": None if q is None else round(q, 4),  # noqa: E731
                                                "p_mezcla": round(pm, 4), "ev": None if not c else round(p * c - 1, 4), "ev_mezcla": None if not c else round(pm * c - 1, 4)}
    a, _, b = (tb or {}).get("ml") or (None, None, None)
    if a and b:
        q = sin_margen(a, b)
        pf = mezcla(o["p"], q, PESO["ml"])
        out += [fila("moneyline", "local", None, a, o["p"], q, pf), fila("moneyline", "visitante", None, b, 1 - o["p"], 1 - q, 1 - pf)]
    else:
        out += [fila("moneyline", "local", None, None, o["p"], None, o["p"]), fila("moneyline", "visitante", None, None, 1 - o["p"], None, 1 - o["p"])]
    tot = o["ml"] + o["mv"]
    ts = [x for x in (tb or {}).get("tot") or [] if x.get("linea") and x.get("o") and x.get("u")]
    if ts:
        x = min(ts, key=lambda x: abs(1 / x["o"] - 1 / x["u"]))
        P = marcadores(*cuadrar(o["p"], tot, k), k)
        p, q = over(P, x["linea"]), sin_margen(x["o"], x["u"])
        pm = mezcla(p, q, PESO["tot"] if liga in CON_TOTAL else 0.)
        fs = [fila("total", "over", x["linea"], x["o"], p, q, pm), fila("total", "under", x["linea"], x["u"], 1 - p, 1 - q, 1 - pm)]
        if liga not in CON_TOTAL:
            for f in fs:
                f["ev_mezcla"] = None
        out += fs
    return out, pf


def correr(reg, hoy=None, bajar=get, ahora=None):
    """reg: los registros de lvbp_abridores.json. Deja la previa de cada juego por jugar y la señal de los que ya tienen abridores."""
    hoy = hoy or datetime.now(CCS).date()
    ahora = ahora or datetime.now(timezone.utc)
    gen = ahora.astimezone(CCS).strftime("%Y-%m-%dT%H:%M-04:00")
    E, d, n = estado(hoy, bajar)
    k = E.b["k"]
    prev, sen, antes = {}, _leer(SENAL, {"juegos": {}}), _leer(PREVIA, {}).get("juegos") or {}
    cambio = False

    def uno(lg, liga, f, g):
        """La previa de un juego y, con los dos abridores, su señal. Devuelve True si la señal cambió."""
        h, a = (dict(g["teams"][q]["team"], name=beisbol.nombre(g["teams"][q]["team"]["name"])) for q in ("home", "away"))
        pk = str(g["gamePk"])
        if g["status"].get("abstractGameState") == "Final" or "Determined" in h["name"] + a["name"]:
            return False
        r, t = reg.get(pk) or {}, dia(g.get("officialDate") or f)
        al = r.get("alineacion") or {}
        nl, nv = ((al.get(q) or {}).get("ids") or [] for q in ("local", "visita"))
        ofi = len(nl) == 9 and len(nv) == 9
        sp = r.get("sp_id") or [None, None]
        nl, nv = (nl if ofi else E.ultima.get(h["id"]) or []), (nv if ofi else E.ultima.get(a["id"]) or [])
        for c, ids in (("b", [*nl, *nv]), ("p", [i for i in sp if i])):
            for i in ids:
                if str(i) not in E.j[c]:
                    busca_nuevo(E, c, i, t, d["nuevos"], bajar)
        nl, nv = (q if len(q) == 9 else [0] * 9 for q in (nl, nv))
        o = E.juego(lg, h["id"], a["id"], (g.get("venue") or {}).get("id"), nl, nv, *sp, t, min(max(g.get("scheduledInnings") or 9, 5), 9))
        x = {"liga": liga, "local": h["name"], "visita": a["name"], "inicio": r.get("inicio") or g["gameDate"], "fecha": g.get("officialDate") or f, "n": g.get("gameNumber") or 1,
             "p": round(o["p"], 4), "ml": round(o["ml"], 2), "mv": round(o["mv"], 2), "ofi": ofi, "abr": all(sp),
             "bat": [round(z, 3) for z in o["bat"]], "env": round(o["env"], 2), "pf": round(o["pf"], 3), "largo": [round(z, 3) for z in o["largo"]]}
        prev[pk] = x
        if not all(sp):
            return False
        for c, i in enumerate(sp):
            oe = E.nivel("p", i, 1, t)
            x["sp" + "lv"[c]] = [round(oe[0], 2), round(oe[1], 2), *E.turnos("p", i, t)]
        ms, _ = mercados(liga, o, r.get("tb_ultima"), k)
        nuevo = {"game_pk": pk, "liga": liga, "local": h["name"], "visita": a["name"], "inicio": x["inicio"], "sp_local": r["sp_local"], "sp_visita": r["sp_visita"],
                 "tb_t": (r.get("tb_ultima") or {}).get("t"), "tot": round(o["ml"] + o["mv"], 2), "ofi": ofi, "mercados": ms}
        if nuevo == {q: v for q, v in (sen["juegos"].get(pk) or {}).items() if q != "generado"}:
            return False
        sen["juegos"][pk] = dict(nuevo, generado=gen)
        return True

    for lg, liga in LIGAS.items():
        try:
            dias = bajar(f"{API}/schedule?sportId=17&leagueId={lg}&startDate={hoy}&endDate={hoy + timedelta(days=2)}").get("dates", [])
        except Exception as e:  # noqa: BLE001  se queda la previa que había de esa liga
            print("calendario", liga, type(e).__name__, e)
            prev.update({q: v for q, v in antes.items() if v.get("liga") == liga and v.get("fecha", "") >= hoy.isoformat()})
            continue
        for x, g in ((x, g) for x in dias for g in x["games"]):
            try:
                cambio = uno(lg, liga, x["date"], g) or cambio
            except Exception as e:  # noqa: BLE001  un juego con datos raros no deja a los demás sin análisis (27-dic)
                print("JUEGO SIN ANÁLISIS:", liga, g.get("gamePk"), type(e).__name__, e)
    corte = (hoy - timedelta(days=60)).isoformat()
    sen["juegos"] = {q: v for q, v in sen["juegos"].items() if v["inicio"][:10] >= corte}
    if n or not os.path.exists(CAJAS):
        _guardar(CAJAS, d)
    previa = {"generado": gen, "k": k, "juegos": prev}
    if antes != prev or not os.path.exists(PREVIA):
        _guardar(PREVIA, previa)
        cambio = True
    if cambio:
        _guardar(SENAL, sen, indent=1)
    print(f"motor de béisbol: {n} juegos nuevos, {len(prev)} por jugar, {sum(x['abr'] for x in prev.values())} con abridores")
    return cambio or n > 0


if __name__ == "__main__":
    correr(_leer(os.path.join(DATOS, "lvbp_abridores.json"), {}))
