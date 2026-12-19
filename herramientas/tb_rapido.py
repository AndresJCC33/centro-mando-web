"""TriunfoBet rápido (19-dic, pedido de Andrés): cada 10 minutos vuelve a leer las cuotas de TriunfoBet y las compara con
el precio justo de Pinnacle de la última corrida del análisis. Si TriunfoBet paga por encima (3 a 15 % de valor, mismas
reglas de siempre), el pick sale y el aviso llega en minutos en vez de esperar la corrida de cada hora.

No baja precios nuevos de Pinnacle (eso gasta créditos de The Odds API: sigue siendo la corrida de cada hora); solo
TriunfoBet, que es gratis. Si TriunfoBet baja la cuota, el pick se cae igual que siempre y llega el aviso de caída.
Uso: python herramientas/tb_rapido.py
"""
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import triunfobet as TB  # noqa: E402

DATOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "datos")
JA = os.path.join(DATOS, "juegos_analisis.json")


def correr():
    ahora = datetime.now(timezone.utc)
    doc = json.load(open(JA, encoding="utf-8"))
    juegos = doc.get("juegos") or []
    tb = TB.bajar(guardar=False)
    if not tb.get("eventos"):
        print("TriunfoBet no respondió: no se cambia nada")
        return False
    n = TB.anotar(juegos, tb, None, guardar=True)
    import analisis_juego as A
    n_mejor = 0
    for j in juegos:
        if not TB.a_valor(j):
            continue
        n_mejor += 1
        V, dep = j["valor"], j.get("deporte")
        pick = next((o for o in V if A.es_pick(o, dep)), None)
        if pick:
            j["mejor"], j["apostar"], j["razon"] = pick, True, ""
        elif not j.get("apostar"):
            j["mejor"] = V[0]
            j["razon"] = A._razon(V[0], False, futbol=bool(j.get("tres")), dep=dep) or j.get("razon", "")
    doc["tb_rapido"] = ahora.astimezone().isoformat(timespec="minutes")
    with open(JA, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    print("TriunfoBet:", n, "juegos con cuota;", n_mejor, "donde paga más que las otras casas")
    try:   # Pick (verde) con su aviso
        A.picks_historial(juegos, ahora)
    except Exception as e:  # noqa: BLE001
        print("picks verdes:", type(e).__name__, e)
    import pick_dale   # Pick CTF y Dorado: nuevos, avisos y caídas
    pick_dale.correr(ahora)
    d = json.load(open(os.path.join(DATOS, "pick_dale.json"), encoding="utf-8"))
    print("picks vivos:", {c: sum(1 for x in d.get("ahora") or [] if x.get("cat") == c) for c in ("oro", "dale", "prueba", "bata")},
          "| con cuota de TriunfoBet como la mejor:", sum(1 for x in d.get("ahora") or [] if x.get("casa") == "TriunfoBet"))
    return True


ARCH_MARCAS = (("pick_dale.json", "hist"), ("picks_historial.json", "picks"))


def guardar_marcas(ruta):
    """Qué avisos ya salieron en esta corrida (para no repetirlos si hay que rehacerla sobre datos más nuevos)."""
    m = {}
    for f, k in ARCH_MARCAS:
        try:
            xs = json.load(open(os.path.join(DATOS, f), encoding="utf-8"))[k]
        except (OSError, ValueError, KeyError):
            continue
        for x in (xs.values() if isinstance(xs, dict) else xs):
            if x.get("avisado") or x.get("aviso_caida"):
                m[f"{f}|{x['id']}"] = {c: x.get(c) for c in ("avisado", "aviso_caida") if x.get(c)}
    json.dump(m, open(ruta, "w"))


def poner_marcas(ruta):
    try:
        m = json.load(open(ruta))
    except (OSError, ValueError):
        return
    for f, k in ARCH_MARCAS:
        r = os.path.join(DATOS, f)
        try:
            doc = json.load(open(r, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        xs = doc.get(k) or []
        for x in (xs.values() if isinstance(xs, dict) else xs):
            x.update(m.get(f"{f}|{x.get('id')}") or {})
        with open(r, "w", encoding="utf-8") as fh:
            json.dump(doc, fh, ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--sin-avisos" in a:   # prueba: no manda nada al teléfono
        os.environ.pop("NTFY_TOPIC", None)
    if "--guardar-marcas" in a:
        guardar_marcas(a[a.index("--guardar-marcas") + 1])
        sys.exit(0)
    if "--marcas" in a:
        poner_marcas(a[a.index("--marcas") + 1])
    correr()
