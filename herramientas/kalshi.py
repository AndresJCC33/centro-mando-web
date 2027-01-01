"""Kalshi: precio y dinero de verdad por juego (19-dic).

Kalshi es un mercado de predicción regulado en EE. UU. con API pública (sin cuenta). En cada juego hay un contrato por
equipo («X gana») y, en fútbol, otro por el empate. Un contrato paga US$1 si pasa: su precio (0 a 1) es la probabilidad
que le da la gente que opera ahí. El volumen y el interés abierto vienen en contratos.

Solo se lee y se muestra como contexto (no cambia ningún pick). Se guarda en la foto previa de cada juego para medir
más adelante si anticipa hacia dónde cierra Pinnacle.
Uso suelto: python herramientas/kalshi.py   (imprime qué juegos del análisis encontró)
"""
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import beisbol  # noqa: E402
from emparejar import parecido  # noqa: E402

BASE = "https://api.elections.kalshi.com/trade-api/v2"
DATOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "datos")
EEUU = {"NBA": ["KXNBAGAME"], "NFL": ["KXNFLGAME"], "NHL": ["KXNHLGAME"], "NCAAB": ["KXNCAAMBGAME"], "NCAAF": ["KXNCAAFGAME"],
        **{d: [x["kalshi"]] for d, x in beisbol.LIGAS.items()}}   # 25-dic: la LVBP no tiene Pinnacle; Kalshi es su único precio con dinero real
# liga del análisis → series de Kalshi (lista de series de juegos sondeada el 19-dic)
FUTBOL = {
    "Inglaterra · Premier League": ["KXEPLGAME"], "Inglaterra · Championship": ["KXEFLCHAMPIONSHIPGAME"],
    "Inglaterra · League One": ["KXEFLL1GAME"], "Inglaterra · League Two": ["KXEFLL2GAME"], "Inglaterra · FA Cup": ["KXFACUPGAME"],
    "Inglaterra · EFL Cup": ["KXEFLCUPGAME"], "España · LaLiga": ["KXLALIGAGAME"], "España · LaLiga 2": ["KXLALIGA2GAME"],
    "España · Copa del Rey": ["KXCOPADELREYGAME"], "Italia · Serie A": ["KXSERIEAGAME"], "Italia · Serie B": ["KXSERIEBGAME"],
    "Italia · Coppa Italia": ["KXCOPPAITALIAGAME"], "Alemania · Bundesliga": ["KXBUNDESLIGAGAME"],
    "Alemania · 2. Bundesliga": ["KXBUNDESLIGA2GAME"], "Alemania · DFB-Pokal": ["KXDFBPOKALGAME"],
    "Francia · Ligue 1": ["KXLIGUE1GAME"], "Francia · Ligue 2": ["KXLIGUE2GAME"], "Francia · Coupe de France": ["KXCOUPEDEFRANCEGAME"],
    "Países Bajos · Eredivisie": ["KXEREDIVISIEGAME"], "Portugal · Primeira Liga": ["KXLIGAPORTUGALGAME"],
    "Bélgica · Pro League": ["KXBELGIANPLGAME"], "Turquía · Süper Lig": ["KXSUPERLIGGAME"], "Grecia · Super League": ["KXSLGREECEGAME"],
    "Escocia · Premiership": ["KXSCOTTISHPREMGAME"], "Suiza · Super League": ["KXSWISSLEAGUEGAME"],
    "Austria · Bundesliga": ["KXAUTBUNDESGAME"], "Dinamarca · Superliga": ["KXDANISHSUPERLIGAGAME", "KXDENSUPERLIGAGAME"],
    "Polonia · Ekstraklasa": ["KXEKSTRAKLASAGAME"], "Arabia Saudita · Pro League": ["KXSAUDIPLGAME"],
    "Japón · J1 League": ["KXJLEAGUEGAME"], "Brasil · Serie A": ["KXBRASILEIROGAME"], "México · Liga MX": ["KXLIGAMXGAME"],
    "Argentina · Liga Profesional": ["KXARGPREMDIVGAME"], "Champions League": ["KXUCLGAME"], "Europa League": ["KXUELGAME"],
    "Conference League": ["KXUECLGAME"],
    "Italia · Supercoppa": ["KXITASUPERCUPGAME"], "España · Supercopa": ["KXESPSUPERCUPGAME"], "Francia · Supercopa": ["KXFRASUPERCUPGAME"],
    "Alemania · Supercopa": ["KXGERSCGAME"], "UEFA · Supercopa": ["KXUEFASCGAME"],
}


def _get(url, intentos=3):
    for i in range(intentos):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "centro-mando/1.0", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:  # noqa: BLE001
            if i == intentos - 1:
                raise
            time.sleep(1.5 * (i + 1))
    return {}


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def series_de(juegos):
    s = set()
    for j in juegos:
        s.update(EEUU.get(j.get("deporte"), []))
        if j.get("deporte") == "Fútbol":
            s.update(FUTBOL.get(j.get("liga"), []))
    return sorted(s)


def bajar(series):
    """Mercados abiertos de cada serie, agrupados por juego (evento)."""
    ev = {}
    for s in series:
        cursor = ""
        for _ in range(8):
            d = _get(f"{BASE}/markets?series_ticker={s}&status=open&limit=1000" + (f"&cursor={cursor}" if cursor else ""))
            for m in d.get("markets") or []:
                e = ev.setdefault(m["event_ticker"], {"ev": m["event_ticker"], "serie": s,
                                                      "occ": m.get("occurrence_datetime") or m.get("expected_expiration_time"), "lados": []})
                bid, ask, last = _num(m.get("yes_bid_dollars")), _num(m.get("yes_ask_dollars")), _num(m.get("last_price_dollars"))
                # precio: punto medio si hay oferta y demanda razonables; si no, el último que se negoció
                mid = (bid + ask) / 2 if bid is not None and ask and ask - bid <= 0.12 else (last or None)
                nombre = (m.get("yes_sub_title") or m.get("title") or "").removeprefix("Reg Time: ")   # en copas aclara «90 minutos»
                e["lados"].append({"n": nombre, "empate": m["ticker"].endswith("-TIE") or nombre.lower() in ("tie", "draw"),
                                   "p": mid, "bid": bid, "ask": ask, "prev": _num(m.get("previous_price_dollars")),
                                   "vol": _num(m.get("volume_fp")) or 0.0, "vol24": _num(m.get("volume_24h_fp")) or 0.0,
                                   "oi": _num(m.get("open_interest_fp")) or 0.0})
            cursor = d.get("cursor")
            if not cursor or not d.get("markets"):
                break
    return list(ev.values())


def _nombre(n):
    t = n.replace("St.", "St").split()
    if len(t) >= 2 and t[-1] == "St":   # «Iowa St.» → «Iowa State»; «St. John's» queda como «Saint John's»
        t[-1] = "State"
    return " ".join(t)


def emparejar(j, eventos):
    """El evento de Kalshi de un juego: misma hora (Kalshi pone el fin esperado: 2 a 4 h después del inicio) y los dos
    equipos parecidos. Devuelve (evento, lado_local, lado_visita) o None."""
    if j.get("sin_hora") or j.get("doble"):     # el segundo de un doble juego: no se sabe si el precio es de este
        return None
    try:
        ini = datetime.fromisoformat(j["inicio"])
    except (KeyError, ValueError):
        return None
    mejor, puntos = None, 0.0
    bei = EEUU[j["deporte"]] if beisbol.es(j.get("deporte")) else None   # Tigres, Leones y Águilas hay en varias ligas: solo su serie
    for e in eventos:
        if bei and e.get("serie") not in bei:
            continue
        try:
            occ = datetime.fromisoformat(str(e["occ"]).replace("Z", "+00:00"))
        except (TypeError, ValueError):
            continue
        if not -2 <= (occ - ini).total_seconds() / 3600 <= 7:
            continue
        eq = [x for x in e["lados"] if not x["empate"]]
        if len(eq) != 2:
            continue
        for a, b in ((eq[0], eq[1]), (eq[1], eq[0])):
            sl, sv = (float(beisbol.mismo(a["n"], j["local"], True)), float(beisbol.mismo(b["n"], j["visita"], True))) if bei else (parecido(_nombre(a["n"]), j["local"]), parecido(_nombre(b["n"]), j["visita"]))
            s = min(sl, sv)
            if s < 0.75 and max(sl, sv) >= 0.9 and s >= 0.6:
                s = 0.75
            if s > puntos:
                mejor, puntos = (e, a, b), s
    return mejor if puntos >= 0.75 else None


def _norm(ps):
    if any(p is None or p <= 0 for p in ps):
        return None
    t = sum(ps)
    return [round(p / t, 4) for p in ps]


def resumen(e, a, b):
    emp = next((x for x in e["lados"] if x["empate"]), None)
    orden = [a, emp, b] if emp else [a, b]
    lado = lambda x: {k: (round(x[k], 4) if isinstance(x[k], float) else x[k]) for k in ("n", "p", "bid", "ask", "prev", "vol", "vol24", "oi")}  # noqa: E731
    out = {"ev": e["ev"], "l": lado(a), "v": lado(b), "p": _norm([x["p"] for x in orden]), "p_dia": _norm([x["prev"] for x in orden]),
           "vol": round(sum(x["vol"] for x in e["lados"])), "vol24": round(sum(x["vol24"] for x in e["lados"])),
           "oi": round(sum(x["oi"] for x in e["lados"]))}
    if emp:
        out["e"] = lado(emp)
    return out


def anotar(juegos):
    """Pone j['kalshi'] en cada juego que está en Kalshi. Devuelve cuántos."""
    ss = series_de(juegos)
    if not ss:
        return 0
    evs = bajar(ss)
    ahora = datetime.now(timezone.utc)
    t = ahora.astimezone().isoformat(timespec="minutes")
    n = 0
    for j in juegos:
        j.pop("kalshi", None)
        try:
            empezo = datetime.fromisoformat(j["inicio"]) <= ahora
        except (KeyError, ValueError):
            empezo = True
        if j.get("en_juego") or empezo:   # en juego, Kalshi ya cotiza en vivo: solo vale el precio previo
            continue
        r = emparejar(j, evs)
        if r:
            j["kalshi"] = dict(resumen(*r), t=t)
            n += 1
    return n


if __name__ == "__main__":
    J = json.load(open(os.path.join(DATOS, "juegos_analisis.json"), encoding="utf-8"))["juegos"]
    n = anotar(J)
    import collections
    tot, con = collections.Counter(j["deporte"] for j in J), collections.Counter(j["deporte"] for j in J if j.get("kalshi"))
    print("Kalshi:", n, "de", len(J), "juegos |", {d: f"{con[d]}/{tot[d]}" for d in tot})
    for j in [j for j in J if j.get("kalshi")][:12]:
        k = j["kalshi"]
        print(f"  {j['deporte']:7} {j['local'][:22]:22} vs {j['visita'][:22]:22} | {k['l']['n']} / {k['v']['n']} | p {k['p']} | vol {k['vol']} 24h {k['vol24']} oi {k['oi']}")
    sin = [f"{j['liga']}: {j['local']} vs {j['visita']}" for j in J if not j.get("kalshi") and (j["deporte"] in EEUU or FUTBOL.get(j.get("liga")))]
    print("sin Kalshi (con serie):", len(sin))
    for s in sin[:25]:
        print("   ", s)
