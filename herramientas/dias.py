"""Foto de cada juego antes de empezar (24-dic, pedido de Andrés: botón «Ayer» en Análisis).

Las fuentes quitan los juegos cuando empiezan. Aquí se guarda, por día, la tarjeta completa como estaba en la última corrida
antes del inicio: análisis, mercado, reparto de DraftKings, recomendado por el dinero, bajas y jugadores, posiciones, clima,
descanso, árbitros y movimiento de Pinnacle. El marcador NO se guarda aquí: la página lo toma de analisis_historial.json.

  datos/dias/AAAA-MM-DD.json   {dia, juegos: {id: foto}}, un juego por renglón (día de Caracas); se borran a los 60 días.

Uso: python herramientas/dias.py                      lo corre tb_rapido.yml (~15 min)
     python herramientas/dias.py --desde-git AAAA-MM-DD   reconstruye un día con el historial del repositorio
"""
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from beisbol import DEPS as BEIS  # noqa: E402

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DATOS = os.path.join(RAIZ, "datos")
CARPETA = os.path.join(DATOS, "dias")
CCS = timezone(timedelta(hours=-4))
ANTES = timedelta(minutes=50)     # desde cuándo se guarda; cada corrida la refresca hasta que empieza
GUARDAR_DIAS = 60
FUENTES = ("juegos_analisis", "mercado", "dk_splits", "dinero", "jugadores", "tabla", "clima", "descanso", "espn_extra", "precios", "lvbp_abridores", "alineaciones")


def ini(t):
    d = datetime.fromisoformat(str(t).replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=CCS)


def inicio(g):
    """Sin hora anunciada cuenta como fin del día (igual que en la página)."""
    return ini(str(g["inicio"])[:10] + "T23:59:00-04:00") if g.get("sin_hora") else ini(g["inicio"])


def leer(n):
    try:
        with open(os.path.join(DATOS, n + ".json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _hallar(xs, g):
    """El juego en una lista, por nuestros nombres o por los de la fuente, a menos de 12 h."""
    for x in xs or []:
        if ((x.get("n_local"), x.get("n_visita")) == (g["local"], g["visita"]) or (x.get("local"), x.get("visita")) == (g["local"], g["visita"])) \
                and abs((ini(x["inicio"]) - ini(g["inicio"])).total_seconds()) < 12 * 3600:
            return x
    return None


def foto(g, D):
    """Todo lo que la tarjeta de ese juego necesita, sacado de los archivos D = {nombre: contenido}."""
    a = D["juegos_analisis"]
    t = max((ini(x) for x in (a.get("generado"), a.get("tb_rapido")) if x), default=None)
    f = {"t": t.astimezone(CCS).isoformat(timespec="minutes") if t else "", "g": g}
    f["mk"] = _hallar(D["mercado"].get("juegos"), g)
    f["dk"] = (D["dk_splits"].get("juegos") or {}).get(g["id"])
    f["din"] = (D["dinero"].get("rec") or {}).get(g["id"])
    f["jg"] = _hallar(D["jugadores"].get("juegos"), g)
    T = D["tabla"]
    ks = (T.get("juegos") or {}).get(g["id"])
    if ks:
        eq = {k: T["equipos"][k] for k in ks.values() if k and k in T.get("equipos", {})}
        tb = {e["tabla"]: T["tablas"][e["tabla"]] for e in eq.values() if e.get("tabla") in T.get("tablas", {})}
        eq = {k: e for k, e in eq.items() if e.get("tabla") in tb}
        f["tab"] = {"generado": T.get("generado"), "juegos": {g["id"]: {l: k for l, k in ks.items() if k in eq}}, "equipos": eq, "tablas": tb}
    k = f"{g['deporte']}|{g['local']}|{g['visita']}|{str(g['inicio'])[:10]}"
    f["cl"] = {k: c} if (c := (D["clima"].get("juegos") or {}).get(k)) else None
    f["ali"] = ((D.get("alineaciones") or {}).get("juegos") or {}).get(g["id"])
    f["dsc"] = {q: v for q, v in (D["descanso"].get("equipos") or {}).items() if q in (f"{g['deporte']}|{g['local']}", f"{g['deporte']}|{g['visita']}")} or None
    k = f"NBA|{g['local']}|{g['visita']}"
    f["arb"] = {k: r} if (r := (D["espn_extra"].get("arbitros") or {}).get(k)) else None
    for l in D["precios"].get("ligas") or []:
        if (p := next((x for x in l.get("partidos") or [] if (x.get("local"), x.get("visita")) == (g["local"], g["visita"])), None)):
            f["pr"] = p
            break
    if g["deporte"] in BEIS:
        f["la"] = _hallar([x for x in D["lvbp_abridores"].values() if isinstance(x, dict) and x.get("inicio")], g)
    return {k: v for k, v in f.items() if v}


def abrir(dia):
    try:
        with open(os.path.join(CARPETA, dia + ".json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"dia": dia, "juegos": {}}


def guardar(doc):
    os.makedirs(CARPETA, exist_ok=True)
    js = sorted(doc["juegos"].items(), key=lambda x: (x[1]["g"]["inicio"], x[0]))
    filas = ",\n".join(json.dumps(k, ensure_ascii=False) + ":" + json.dumps(v, ensure_ascii=False, separators=(",", ":")) for k, v in js)
    with open(os.path.join(CARPETA, doc["dia"] + ".json"), "w", encoding="utf-8") as f:
        f.write(f'{{"dia":"{doc["dia"]}","juegos":{{\n{filas}\n}}}}\n')


def correr(ahora=None):
    ahora = ahora or datetime.now(timezone.utc)
    D = {n: leer(n) for n in FUENTES}
    docs, n, tarde = {}, 0, 0
    for g in D["juegos_analisis"].get("juegos") or []:
        i = inicio(g)
        if i - ahora > ANTES or ahora - i > timedelta(hours=12):
            continue
        dia = str(g["inicio"])[:10] if g.get("sin_hora") else i.astimezone(CCS).date().isoformat()
        doc = docs.setdefault(dia, abrir(dia))
        ya = doc["juegos"].get(g["id"])
        empezo = g.get("en_juego") or i <= ahora
        if empezo and ya:
            continue   # la foto de antes del juego no se toca más
        if ya and g.get("sin_pinnacle") and not ya["g"].get("sin_pinnacle"):
            continue   # 28-dic: la que tiene el precio de Pinnacle vale más
        f = foto(g, D)
        if empezo:
            f["tarde"] = 1   # no hubo corrida en los 50 minutos de antes: se guarda lo que quedó en la tarjeta
            tarde += 1
        doc["juegos"][g["id"]] = f
        doc["_"] = 1
        n += 1
    for doc in docs.values():
        if doc.pop("_", None):
            guardar(doc)
    lim = (ahora.astimezone(CCS) - timedelta(days=GUARDAR_DIAS)).date().isoformat()
    for a in os.listdir(CARPETA) if os.path.isdir(CARPETA) else []:
        if a.endswith(".json") and a[:10] < lim:
            os.remove(os.path.join(CARPETA, a))
    print(f"dias: {n} fotos guardadas ({tarde} con el juego ya empezado); " + ", ".join(f"{d} lleva {len(x['juegos'])}" for d, x in docs.items()))


# ---------------------------------------------------------------- reconstruir un día pasado
def desde_git(dia):
    """Para cada juego del día, la última versión de cada archivo publicada antes de su inicio."""
    git = lambda *a: subprocess.run(["git", "-C", RAIZ, *a], capture_output=True, text=True).stdout
    d0 = datetime.fromisoformat(dia + "T00:00:00-04:00")
    H = {n: sorted((int(x.split()[1]), x.split()[0]) for x in git("log", "--format=%h %ct", f"--since={(d0 - timedelta(days=1)).isoformat()}",
                                                                   f"--until={(d0 + timedelta(days=1)).isoformat()}", "--", f"datos/{n}.json").splitlines()) for n in FUENTES}
    memo = {}

    def en(n, t):
        c = next((h for ct, h in reversed(H[n]) if ct < t.timestamp()), None)
        if not c:
            return {}
        if (n, c) not in memo:
            try:
                memo[n, c] = json.loads(git("show", f"{c}:datos/{n}.json"))
            except ValueError:
                memo[n, c] = {}
        return memo[n, c]
    juegos = {}
    for _, c in H["juegos_analisis"]:
        for g in json.loads(git("show", f"{c}:datos/juegos_analisis.json") or "{}").get("juegos") or []:
            if (str(g["inicio"])[:10] if g.get("sin_hora") else inicio(g).astimezone(CCS).date().isoformat()) == dia:
                juegos[g["id"]] = g
    doc = {"dia": dia, "juegos": {}}
    for k, g in juegos.items():
        D = {n: en(n, inicio(g)) for n in FUENTES}
        v = next((x for x in D["juegos_analisis"].get("juegos") or [] if x["id"] == k), None)
        if v:
            f = foto(v, D)
            if "din" not in f and f.get("dk"):   # antes del 24-dic no existía: se calcula con lo que se veía en ese momento
                import dinero
                if (r := dinero.recomendar(f["dk"], f.get("mk"), v["local"], v["visita"])):
                    f["din"] = r
            doc["juegos"][k] = f
        else:
            print("sin tarjeta antes del inicio:", k)
    guardar(doc)
    print(dia, len(doc["juegos"]), "de", len(juegos), "juegos")


if __name__ == "__main__":
    if "--desde-git" in sys.argv:
        desde_git(sys.argv[sys.argv.index("--desde-git") + 1])
    else:
        correr()
