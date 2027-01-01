"""TriunfoBet rápido (19-dic, pedido de Andrés): cada 10 minutos vuelve a leer las cuotas de TriunfoBet y las compara con
el precio justo de Pinnacle de la última corrida del análisis. Si TriunfoBet paga por encima (3 a 15 % de valor, mismas
reglas de siempre), el pick sale y el aviso llega en minutos en vez de esperar la corrida de cada hora.

21-dic: los precios de Pinnacle se bajan aparte (precios.py), pero antes de dar un pick de TriunfoBet se confirma ese
partido con el precio de Pinnacle de este momento (pin_fresco.py, 1 crédito por mercado y liga, con tope diario). Si TriunfoBet baja la cuota, el pick se cae igual que siempre y llega el aviso de caída.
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
    tb_todos = list(tb["eventos"])   # «anotar» deja solo los juegos que ya seguimos
    if not tb.get("eventos"):
        print("TriunfoBet no respondió: no se cambia nada")
        return False
    import analisis_juego as A
    # 21-dic (auditoría): primero, los precios de Pinnacle más nuevos ya bajados; después, TriunfoBet; y donde TriunfoBet
    # muestra valor contra un Pinnacle de más de 20 minutos, se confirma con el precio de este momento (pin_fresco.py)
    import pin_fresco as PF
    F = PF.cargar()
    idx = PF.Indice(F)
    try:   # 21-dic: LVBP con los abridores publicados y la alineación oficial, apenas el motor corre con ellos
        n_ab = A.aplicar_abridores(juegos, ahora)
        if n_ab:
            print("LVBP con abridores publicados:", n_ab, "juegos actualizados")
    except Exception as e:  # noqa: BLE001
        print("LVBP abridores:", type(e).__name__, e)
    try:   # 23-dic: reporte de lesiones al momento (oficial de la NBA; ESPN para NFL y NHL): novedades y frenos por baja
        import reportes as RP
        RP.aplicar(juegos, ahora, RP.correr(ahora))
    except Exception as e:  # noqa: BLE001
        print("reportes de lesiones:", type(e).__name__, e)
    antes = {j["id"]: json.dumps(j.get("pin_t")) for j in juegos}
    n_dia = PF.poner_al_dia(juegos, ahora, idx)
    n = TB.anotar(juegos, tb, None, guardar=True)
    con_tb = [j for j in juegos if TB.a_valor(j)]
    PF.confirmar(juegos, tb, ahora, idx, F)
    PF.guardar(F, ahora)
    tocados = [j for j in juegos if json.dumps(j.get("pin_t")) != antes[j["id"]]]
    print(f"Pinnacle: {n_dia} juegos con precio más nuevo, {len(tocados)} recalculados; créditos de confirmación hoy: {F['gastado']}")
    for j in juegos:   # con los precios de ahora, ¿sigue (o aparece) el Pick verde?
        if PF._por_empezar(j, ahora):
            PF.repasar_pick(j)
    doc["tb_rapido"] = ahora.astimezone().isoformat(timespec="minutes")
    with open(JA, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    print("TriunfoBet:", n, "juegos con cuota;", len(con_tb), "donde paga más que las otras casas")
    try:   # Pick (verde) con su aviso
        A.picks_historial(juegos, ahora)
    except Exception as e:  # noqa: BLE001
        print("picks verdes:", type(e).__name__, e)
    try:   # 1-ene-2027: otros mercados de TriunfoBet, antes de los picks
        import mercados_tb
        mercados_tb.correr(ahora)
    except Exception as e:  # noqa: BLE001
        print("otros mercados:", type(e).__name__, e)
    try:   # ligas que no seguimos: solo se mide, tres veces al día
        import estudio_ligas
        estudio_ligas.correr(ahora, eventos=tb_todos)
    except Exception as e:  # noqa: BLE001
        print("estudio de ligas:", type(e).__name__, e)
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
