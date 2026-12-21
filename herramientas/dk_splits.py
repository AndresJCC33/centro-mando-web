"""¿Dónde está el dinero? (21-dic, pedido de Andrés): % de las apuestas y % del dinero en DraftKings por juego.

Fuente: la página pública «betting splits» de DraftKings Network (sin cuenta). Por cada juego y mercado (ganador,
hándicap y total) trae la cuota de DraftKings, el % del dinero apostado («handle») y el % de los boletos («bets»), y los
textos de cómo se movieron la línea y el reparto desde que se registra. Ligas: NFL, NBA, NHL, NCAAF, NCAAB, Premier,
Champions, Europa League y MLS.

Lectura: cuando el % del dinero en un lado es bastante mayor que su % de boletos, ahí van las apuestas grandes (suele
asociarse a apostadores más fuertes); cuando es al revés, es el lado «del público». Es contexto: no cambia los picks.

Escribe datos/dk_splits.json  {generado, juegos: {id_del_analisis: {...}}}
"""
import html as H
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mercado import _parecido  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
DATOS = os.path.join(AQUI, "..", "datos")
SALIDA = os.path.join(DATOS, "dk_splits.json")
URL = "https://dknetwork.draftkings.com/draftkings-sportsbook-betting-splits/"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
CCS = timezone(timedelta(hours=-4))
# id de DraftKings Network → nuestro deporte (y liga de fútbol)
LIGAS = {"88808": ("NFL", None), "42648": ("NBA", None), "42133": ("NHL", None), "87637": ("NCAAF", None),
         "92483": ("NCAAB", None), "40253": ("F", "Premier"), "40685": ("F", "Champions"), "41410": ("F", "Europa League"),
         "89345": ("F", "MLS")}
NICK = {"NFL", "NBA", "NHL"}   # en estas ligas DraftKings abrevia la ciudad («KC Chiefs»): se compara por el apodo
MAX_PAGINAS = 6


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read().decode("utf-8", "ignore")


def _pct(t):
    m = re.fullmatch(r"(\d{1,3})%", t)
    return int(m.group(1)) if m else None


def _cuota(t):
    t = t.replace("−", "-").replace("+", "")
    return int(t) if re.fullmatch(r"-?\d{3,5}", t) else None


FECHA = re.compile(r"^(Mon|Tue|Wed|Thu|Fri|Sat|Sun) (\d{1,2})/(\d{1,2}) · (\d{1,2}):(\d{2}) (AM|PM) ET$")


def _inicio(m):
    ahora = datetime.now(timezone.utc)
    mes, dia, hh, mi = int(m.group(2)), int(m.group(3)), int(m.group(4)) % 12, int(m.group(5))
    if m.group(6) == "PM":
        hh += 12
    et = timezone(timedelta(hours=-4 if 3 < mes < 11 else -5))   # aproximado: horario de verano de marzo a octubre
    for anio in (ahora.year, ahora.year + 1, ahora.year - 1):
        try:
            d = datetime(anio, mes, dia, hh, mi, tzinfo=et)
        except ValueError:
            continue
        if abs((d - ahora).days) < 200:
            return d
    return None


def leer_pagina(h):
    """Juegos de una página: [{visita, local, inicio, mercados: {ml|spread|total: [[sel, cuota, %dinero, %boletos]]}, mov_linea, mov_reparto}]."""
    toks = [t.strip() for t in H.unescape(re.sub(r"<[^>]+>", "|", h)).split("|")]
    toks = [re.sub(r"\s+", " ", t) for t in toks if t.strip()]
    juegos = []
    for i, t in enumerate(toks):
        m = FECHA.match(t)
        if not m or i < 1:
            continue
        # encabezado: «A @» «B» (EE. UU.) o «A vs B» (fútbol)
        if toks[i - 2].endswith(" @"):
            visita, local = toks[i - 2][:-2].strip(), toks[i - 1]
        elif " @ " in toks[i - 1]:   # universitario: «A @ B» en un solo texto
            visita, local = [x.strip() for x in toks[i - 1].split(" @ ", 1)]
        elif " vs " in toks[i - 1]:
            local, visita = [x.strip() for x in toks[i - 1].split(" vs ", 1)]
        else:
            continue
        j = {"visita": visita, "local": local, "inicio": (_inicio(m) or datetime.now(timezone.utc)).isoformat(), "mercados": {}}
        k, mer = i + 1, None
        while k < len(toks) and not FECHA.match(toks[k]):
            x = toks[k]
            if x in ("Moneyline", "Spread", "Total"):
                mer = {"Moneyline": "ml", "Spread": "spread", "Total": "total"}[x]
                j["mercados"][mer] = []
                k += 1
                continue
            if x == "Line movement" and k + 1 < len(toks):
                j["mov_linea"] = toks[k + 1]
                mer = None
            elif x == "Splits movement" and k + 1 < len(toks):
                j["mov_reparto"] = toks[k + 1]
                mer = None
            elif mer and k + 3 < len(toks) and _cuota(toks[k + 1]) is not None and _pct(toks[k + 2]) is not None and _pct(toks[k + 3]) is not None:
                j["mercados"][mer].append([x, _cuota(toks[k + 1]), _pct(toks[k + 2]), _pct(toks[k + 3])])
                k += 4
                continue
            if toks[k].endswith(" @") and k + 2 < len(toks) and FECHA.match(toks[k + 2]):
                break
            if (" vs " in toks[k] or " @ " in toks[k]) and k + 1 < len(toks) and FECHA.match(toks[k + 1]):
                break
            k += 1
        if j["mercados"]:
            juegos.append(j)
    return juegos


def _es(t):
    """Los textos de movimiento de DraftKings, en español («ML X handle 39% → 47%» → «Ganador X: dinero 39 % → 47 %»)."""
    partes = []
    for p in (t or "").split(" · "):
        p = re.sub(r"^ML\b", "Ganador", p)
        p = re.sub(r"^Spread\b", "Hándicap", p)
        p = re.sub(r"\bOver\b", "Más", p)
        p = re.sub(r"\bUnder\b", "Menos", p)
        p = re.sub(r"\s+handle\s+", ": dinero ", p)
        p = re.sub(r"^(\d+) flags?$", lambda m: f"{m.group(1)} alerta" + ("s" if m.group(1) != "1" else ""), p)
        partes.append(p.replace("%", " %"))
    return " · ".join(partes)


def _apodo(n):
    return re.sub(r"[^a-z0-9 ]", "", str(n).lower()).split()[-1] if str(n).strip() else ""


def emparejar(dk, nuestros, dep):
    ini = datetime.fromisoformat(dk["inicio"])
    mejor, puntos = None, 0.0
    for g in nuestros:
        if g["id"].split("|")[0] != dep:   # «F» para fútbol, como en el id
            continue
        try:
            if abs((datetime.fromisoformat(g["inicio"]) - ini).total_seconds()) > 4 * 3600:
                continue
        except ValueError:
            continue
        if dep in NICK:
            s = 1.0 if _apodo(g["local"]) == _apodo(dk["local"]) and _apodo(g["visita"]) == _apodo(dk["visita"]) else 0.0
        else:
            s = min(_parecido(dk["local"], g["local"]), _parecido(dk["visita"], g["visita"]))
        if s > puntos:
            mejor, puntos = g, s
    return mejor if puntos >= 0.72 else None


def main():
    try:
        nuestros = json.load(open(os.path.join(DATOS, "juegos_analisis.json"), encoding="utf-8"))["juegos"]
    except (OSError, ValueError, KeyError):
        nuestros = []
    out, n_dk, avisos = {}, 0, []
    for eg, (dep, liga) in LIGAS.items():
        for pag in range(1, MAX_PAGINAS + 1):
            try:
                h = get(f"{URL}?tb_eg={eg}&tb_edate=n7days&tb_emt=0" + (f"&tb_page={pag}" if pag > 1 else ""))
            except Exception as e:  # noqa: BLE001
                avisos.append(f"{dep} {liga or ''} p{pag}: {type(e).__name__}")
                break
            js = leer_pagina(h)
            n_dk += len(js)
            sin = []
            for j in js:
                g = emparejar(j, nuestros, dep)
                if not g:
                    sin.append(f"{j['visita']} @ {j['local']}")
                if g:
                    for k in ("mov_linea", "mov_reparto"):
                        if j.get(k):
                            j[k] = _es(j[k])
                    out[g["id"]] = dict(j, liga_dk=liga or dep)
            print(f"{liga or dep} p{pag}: {len(js)} leídos, {len(js) - len(sin)} unidos" + (f" · sin unir: {', '.join(sin[:6])}" if sin else ""))
            if f"tb_page={pag + 1}" not in h:
                break
    doc = {"generado": datetime.now(CCS).isoformat(timespec="minutes"), "fuente": "DraftKings Network (betting splits)",
           "juegos": out, "avisos": avisos}
    with open(SALIDA, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    print(f"DraftKings splits: {n_dk} juegos leídos, {len(out)} unidos a nuestro análisis", avisos or "")


if __name__ == "__main__":
    main()
