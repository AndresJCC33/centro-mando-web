"""TriunfoBet en los mercados de periodo y mitad (1-ene-2027, Andrés: «¿por qué este menos de 1.5 no salió como pick?») → datos/tb_extra.json.

Total y ganador del 1.er periodo (NHL) y total y hándicap de la 1.ª mitad (NFL), de los juegos que ya tienen precio de Pinnacle
(mk_extra: se pide una vez, a 3 horas o menos). Misma fuente pública de triunfobet.py, sin iniciar sesión.
{generado, juegos: {id: {t, ini, m: {«p1tot|u|1.5»: 2.25, «p1ml|l|»: 2.05}}}}
EN PRUEBA: con 3 % o más contra un precio de Pinnacle de hace una hora o menos, queda anotado en mercados_extra_hist.json a la cuota de
TriunfoBet. No sale como pick ni avisa hasta tener registro. Aquí también se califican periodos y mitades con el marcador de ESPN.
"""
import json
import os
import sys
import unicodedata
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import triunfobet as TB  # noqa: E402

SALIDA, HIST = (os.path.join(TB.DATOS, f) for f in ("tb_extra.json", "mercados_extra_hist.json"))
CCS = timezone(timedelta(hours=-4))
# tipo de mercado de TriunfoBet → (nuestra clave, qué es)
TIPOS = {"NHL": {446: ("p1tot", "tot"), 459: ("p1ml", "ml")}, "NFL": {68: ("h1tot", "tot"), 66: ("h1hcp", "hcp")}}
EV_MIN, FRESCO = 0.03, 60
RUTA = {"NHL": "hockey/nhl", "NFL": "football/nfl", "NBA": "basketball/nba", "NCAAF": "football/college-football"}


def _n(t):
    return "".join(c for c in unicodedata.normalize("NFD", str(t).lower()) if c.isalnum())


def leer(d, dep, inv=False):
    """{«p1tot|u|1.5»: cuota} de la respuesta de un juego. En hándicap y ganador el lado es el nuestro (l = local)."""
    od = {o["id"]: o for o in d.get("odds") or []}
    eq = [c["id"] for c in d.get("competitors") or []]
    nom = [_n(c.get("name")) for c in d.get("competitors") or []]
    out = {}
    for m in (d.get("markets") or []) + (d.get("childMarkets") or []):
        k, que = TIPOS[dep].get(m.get("typeId"), (None, None))
        sv = str(m.get("sv") or "").split("|")
        if not k or (dep == "NHL" and (sv[0] if que == "tot" else sv[-1]) != "1"):
            continue   # en el hockey el mismo tipo sirve para los tres periodos
        for i in (i for g in m.get("desktopOddIds") or m.get("mobileOddIds") or [] for i in (g if isinstance(g, list) else [g])):
            o = od.get(i)
            if not o or o.get("oddStatus", 0) != 0 or not o.get("price"):
                continue
            t, c = str(o.get("name") or ""), round(float(o["price"]), 3)
            if que == "tot":
                lado, li = ("o" if t.startswith("Más") else "u" if t.startswith("Menos") else None), t.split(" ")[-1]
            else:
                e = o.get("competitorId")
                j = eq.index(e) if e in eq else next((q for q, x in enumerate(nom[:2]) if x and _n(t).startswith(x)), None)
                lado = None if j not in (0, 1) else "lv"[(j == 1) != inv]
                li = t[t.rfind("(") + 1:].rstrip(")") if que == "hcp" else ""
            try:
                li = f"{float(li):g}" if li else ""
            except ValueError:
                continue
            if lado and (li or que == "ml"):
                out[f"{k}|{lado}|{li}"] = c
    return out


def clave(f, local):
    """La misma clave para una fila de mk_extra."""
    k = f.get("k")
    if k in ("p1tot", "h1tot"):
        return f"{k}|{f.get('lado')}|{f['linea']:g}" if f.get("linea") is not None else None
    lado = "l" if f.get("eq") == local else "v"
    pt = f.get("punto")
    return f"{k}|{lado}|{pt:g}" if k == "h1hcp" and pt is not None else f"{k}|{lado}|" if k == "p1ml" else None


def _jl(r, d):
    try:
        with open(r, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return d


def anotar(g, m, ahora, filas):
    """Deja en la prueba lo que TriunfoBet paga de más, si el precio de Pinnacle es reciente."""
    mk, n = g["mk_extra"], 0
    if not mk.get("t") or ahora - datetime.fromisoformat(mk["t"]) > timedelta(minutes=FRESCO):
        return 0
    for k, xs in mk.items():
        for f in xs if isinstance(xs, list) else []:
            c = m.get(clave(f, g["local"]) or "")
            if not c or not EV_MIN <= f["p"] * c - 1 <= 0.15:
                continue
            fid = f"{g['id']}|{clave(f, g['local'])}|tb"
            if fid not in filas:
                filas[fid] = dict(f, id=fid, evento=g["id"], deporte=g["deporte"], local=g["local"], visita=g["visita"], inicio=g["inicio"], mejor=c, casa="TriunfoBet",
                                  ev=round(f["p"] * c - 1, 4), t=ahora.astimezone(CCS).isoformat(timespec="minutes"), mercado=k, resultado="PENDIENTE")
                n += 1
    return n


def nota(f, gl, gv):
    """Resultado de una fila con el marcador de ese periodo o mitad."""
    k = f["mercado"]
    if k in ("p1tot", "h1tot"):
        d = (gl + gv - f["linea"]) * (1 if f["lado"] == "o" else -1)
    else:
        d = (gl - gv if f["eq"] == f["local"] else gv - gl) + (f.get("punto") or 0 if k == "h1hcp" else 0)
    return "GANADO" if d > 0 else "PERDIDO" if d < 0 else "NULO"


def marcador(f, bajar):
    """(local, visita) del 1.er periodo (NHL) o de la 1.ª mitad (NFL), del marcador de ESPN; None si no está."""
    ini = datetime.fromisoformat(f["inicio"])
    dia = ini.astimezone(timezone(timedelta(hours=-5))).strftime("%Y%m%d")
    n = 2 if f["mercado"].startswith("h1") else 1
    for ev in bajar(f"https://site.api.espn.com/apis/site/v2/sports/{RUTA[f['deporte']]}/scoreboard?dates={dia}{'&groups=80&limit=300' if f['deporte'] == 'NCAAF' else ''}").get("events", []):
        c = ev["competitions"][0]
        eq = {x["homeAway"]: x for x in c["competitors"]}
        ap = lambda t: _n(str(t).split()[-1])  # noqa: E731
        if {ap(eq[h]["team"]["displayName"]) for h in eq} != {ap(f["local"]), ap(f["visita"])}:
            continue
        if not c["status"]["type"].get("completed"):
            return None
        if ap(eq["home"]["team"]["displayName"]) != ap(f["local"]):
            eq = {"home": eq["away"], "away": eq["home"]}
        s = [[int(float(p.get("value", p.get("displayValue")))) for p in (eq[h].get("linescores") or [])[:n]] for h in ("home", "away")]
        return (sum(s[0]), sum(s[1])) if all(len(x) == n for x in s) else None
    return None


def calificar(filas, ahora, bajar):
    memo, n = {}, 0

    def una(u):
        if u not in memo:
            memo[u] = bajar(u)
        return memo[u]
    for f in filas.values():
        if str(f.get("mercado"))[:2] not in ("p1", "h1") or f.get("deporte") not in RUTA or f.get("resultado") not in ("PENDIENTE", "SIN_DATO"):
            continue
        if f.get("intentos", 0) >= 5 or datetime.fromisoformat(f["inicio"]) > ahora - timedelta(hours=3):
            continue
        try:
            r = marcador(f, una)
        except Exception as e:  # noqa: BLE001
            print("periodos:", f["id"], type(e).__name__, e)
            continue
        if r is None:
            f["intentos"] = f.get("intentos", 0) + 1
            continue
        f["resultado"], f["marcador"] = nota(f, *r), "{}-{}".format(*r)
        f["unidades"] = round(f["mejor"] - 1, 3) if f["resultado"] == "GANADO" else -1.0 if f["resultado"] == "PERDIDO" else 0.0
        n += 1
    return n


def partes(ahora, bajar):
    """datos/partes.json: {juego: {h1: [local, visita]}} de los picks de 1.ª mitad o 1.er periodo ya jugados."""
    r = os.path.join(TB.DATOS, "partes.json")
    X, memo, n = _jl(r, {}), {}, 0

    def una(u):
        if u not in memo:
            memo[u] = bajar(u)
        return memo[u]
    for h in _jl(os.path.join(TB.DATOS, "pick_dale.json"), {"hist": {}})["hist"].values():
        k = (h.get("meta") or {}).get("m", "")[:2]
        ini = datetime.fromisoformat(h["inicio"])
        if k not in ("h1", "p1") or h.get("resultado") != "PENDIENTE" or not timedelta(hours=2) < ahora - ini < timedelta(days=5) or k in (X.get(h["juego"]) or {}):
            continue
        try:
            m = marcador(dict(h, mercado=k), una)
        except Exception as e:  # noqa: BLE001
            print("partes:", h["id"], type(e).__name__)
            continue
        if m:
            X.setdefault(h["juego"], {})[k] = list(m)
            n += 1
    if n:
        with open(r, "w", encoding="utf-8") as f:
            json.dump(X, f, ensure_ascii=False, separators=(",", ":"))
    return n


def correr(ahora=None, bajar=None, espn=None):
    ahora = ahora or datetime.now(timezone.utc)
    bajar = bajar or (lambda e: TB._j(f"{TB.API}/GetEventDetails?{TB.Q}&eventId={e}"))
    if espn is None:
        import clima
        espn = clima._j
    J = {i: x for i, x in _jl(SALIDA, {"juegos": {}})["juegos"].items() if datetime.fromisoformat(x["ini"]) > ahora - timedelta(days=2)}
    h = _jl(HIST, {"filas": {}})
    ev, leidos, nuevos = None, 0, 0
    for g in _jl(os.path.join(TB.DATOS, "juegos_analisis.json"), {"juegos": []})["juegos"]:
        if g.get("deporte") not in TIPOS or g.get("sin_hora") or not any(k in (g.get("mk_extra") or {}) for k in ("p1tot", "p1ml", "h1tot", "h1hcp")):
            continue
        if not timedelta(minutes=1) < datetime.fromisoformat(g["inicio"]) - ahora < timedelta(hours=4):
            continue
        ev = ev if ev is not None else TB.cargar()["eventos"]
        e, inv = TB.buscar(g, ev)
        if not e:
            continue
        try:
            m = leer(bajar(e["id"]), g["deporte"], inv)
        except Exception as z:  # noqa: BLE001  se queda la lectura anterior
            print("TriunfoBet periodos:", g["id"], type(z).__name__)
            continue
        if m:
            J[g["id"]] = {"t": ahora.astimezone(CCS).isoformat(timespec="minutes"), "ini": g["inicio"], "m": m}
            leidos += 1
            nuevos += anotar(g, m, ahora, h["filas"])
    cal = calificar(h["filas"], ahora, espn)
    partes(ahora, espn)
    if nuevos or cal:
        with open(HIST, "w", encoding="utf-8") as f:
            json.dump(h, f, ensure_ascii=False, separators=(",", ":"))
    with open(SALIDA, "w", encoding="utf-8") as f:
        json.dump({"generado": ahora.astimezone(CCS).isoformat(timespec="minutes"), "juegos": J}, f, ensure_ascii=False, separators=(",", ":"))
    print(f"TriunfoBet periodos y mitades: {leidos} juegos leídos, {nuevos} en prueba, {cal} calificados")


if __name__ == "__main__":
    correr()
