"""Avisos al teléfono con ntfy (https://ntfy.sh) cuando sale un Pick dorado o un Pick CTF.

El canal es el secreto NTFY_TOPIC de GitHub (no va en el código: el repositorio es público). Sin el secreto no hace nada.
python herramientas/avisar.py  → manda un aviso de prueba.
"""
import json
import os
import urllib.request

PAGINA = "https://andresjcc33.github.io/centro-mando-web/#picks"
SILENCIO = (23, 7)   # de 11 pm a 7 am (Caracas) no suena nada: lo de esas horas llega a las 7:00 am


def _entrega_diferida(ahora=None):
    """Si es hora de silencio, devuelve el momento (unix) de las 7:00 am de Caracas para que ntfy lo entregue entonces."""
    from datetime import datetime, timedelta, timezone
    cc = timezone(timedelta(hours=-4))
    ahora = ahora or datetime.now(cc)
    h = ahora.hour
    if SILENCIO[1] <= h < SILENCIO[0]:
        return None
    dia = ahora.date() if h < SILENCIO[1] else ahora.date() + timedelta(days=1)
    return int(datetime(dia.year, dia.month, dia.day, SILENCIO[1], 0, tzinfo=cc).timestamp())


def enviar(titulo, texto, prioridad=3, tags=None):
    """Devuelve True si ntfy lo aceptó. Nunca rompe la corrida."""
    topic = (os.environ.get("NTFY_TOPIC") or "").strip()
    if not topic:
        return False
    msg = {"topic": topic, "title": titulo, "message": texto, "priority": prioridad, "tags": tags or [], "click": PAGINA}
    dif = _entrega_diferida()
    if dif:
        msg["delay"] = str(dif)   # ntfy lo guarda y lo entrega a las 7:00 am
    cuerpo = json.dumps(msg).encode("utf-8")
    try:
        req = urllib.request.Request("https://ntfy.sh/", data=cuerpo, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as r:
            return 200 <= r.status < 300
    except Exception as e:  # noqa: BLE001
        print("aviso ntfy falló:", type(e).__name__, e)
        return False


NOMBRE = {"oro": "Pick dorado", "dale": "Pick CTF", "verde": "Pick"}


def _hora(h):
    from datetime import datetime
    try:
        return datetime.fromisoformat(h["inicio"]).strftime("%d/%m %I:%M %p").lower()
    except (KeyError, ValueError):
        return ""


def americana(d):
    """Cuota decimal → americana: 3.45 → +245, 1.62 → -161."""
    try:
        d = float(d)
    except (TypeError, ValueError):
        return "—"
    if d <= 1:
        return "—"
    return f"+{round((d - 1) * 100)}" if d >= 2 else f"-{round(100 / (d - 1))}"


def apuesta_txt(h):
    """«Ganador (ML): Hofstra Pride», «Hándicap: Hofstra Pride +5.5», «Total: Alta (Over) 145.5»…"""
    m = (h.get("meta") or {})
    tipo, lado, ln = m.get("m"), m.get("lado"), m.get("linea")
    a = h.get("apuesta") or ""
    if tipo == "ml":
        return f"Ganador (ML): {a.replace(' gana', '')}"
    if tipo == "1x2":
        return "Resultado 1X2: Empate" if lado == "e" else f"Resultado 1X2: gana {a}"
    if tipo == "hcp":
        return f"Hándicap: {a}"
    if tipo == "tot":
        unidad = " goles" if h.get("deporte") == "Fútbol" else ""
        return (f"Total: Alta (Over) {ln:g}{unidad}" if lado == "o" else f"Total: Baja (Under) {ln:g}{unidad}") if ln is not None else f"Total: {a}"
    if h.get("tipo") == "jugador":
        return f"Jugador: {a}"
    return a


def razon_txt(h):
    """Por qué salió el pick, en una línea."""
    if h.get("tipo") == "viento":
        pq = (h.get("por_que") or [""])[0]
        return "Por qué: viento en estadio abierto (NFL) → baja del total" + (f". {pq}" if pq else "")
    p = h.get("p")
    justa = americana(1 / p) if p else "—"
    base = f"Por qué: precio. La cuota paga más de lo que vale según Pinnacle (cuota justa {justa})"
    if h.get("cat") == "oro":
        return base + "; además Pinnacle le da 46 % o más y es la última revisión antes del juego"
    return base


def aviso_pick(h, prueba=False):
    """Aviso de un pick nuevo: cat «oro» (dorado), «dale» (CTF) o «verde» (Pick de cuota corta)."""
    oro = h.get("cat") == "oro"
    hora = _hora(h)
    titulo = ("PRUEBA (no es pick) · " if prueba else "") + NOMBRE.get(h.get("cat"), "Pick") + f" · {h.get('deporte', '')}"
    texto = (f"{h.get('local')} vs {h.get('visita')}" + (f" · {hora}" if hora else "") + "\n"
             f"{apuesta_txt(h)}\n"
             f"Cuota {americana(h.get('cuota'))} ({h.get('cuota', 0):.2f}) · probabilidad {h.get('p', 0):.0%} · valor {h.get('ev', 0):+.1%}\n"
             f"{razon_txt(h)}"
             + ("\nEn prueba: sin dinero hasta 30 picks." if oro else ""))
    return enviar(titulo, texto, prioridad=5 if oro else 4,
                  tags=["1st_place_medal"] if oro else ["green_circle"] if h.get("cat") == "dale" else ["white_check_mark"])


def aviso_caida(h, razon):
    """Aviso de que un pick ya avisado se cayó antes del juego, con la razón."""
    hora = _hora(h)
    titulo = f"Se cayó el {NOMBRE.get(h.get('cat'), 'pick')} · {h.get('deporte', '')}"
    texto = (f"{h.get('local')} vs {h.get('visita')}" + (f" · {hora}" if hora else "") + "\n"
             f"Era: {apuesta_txt(h)} a {americana(h.get('cuota'))} ({h.get('cuota', 0):.2f})\n"
             f"Razón: {razon}\nSi no la tomaste, ya no la tomes. Si ya la tomaste, mantenla.")
    return enviar(titulo, texto, prioridad=4, tags=["x"])


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["simulacro"]:   # los tres tipos de aviso con un juego inventado, marcados como prueba
        h = {"deporte": "Fútbol", "local": "Equipo A", "visita": "Equipo B", "inicio": "2026-12-08T15:00-04:00",
             "apuesta": "Equipo A", "cuota": 1.62, "casa": "Casa de prueba", "ev": 0.05, "p": 0.65}
        print("pick:", aviso_pick(dict(h, cat="verde"), prueba=True))
        print("ctf:", aviso_pick(dict(h, cat="dale", apuesta="Equipo B", cuota=2.40, ev=0.045, p=0.44), prueba=True))
        print("caída:", aviso_caida(dict(h, cat="dale", apuesta="Equipo B", cuota=2.40, local="PRUEBA · Equipo A"),
                                     "la mejor cuota bajó de 2.40 a 2.25: el valor quedó en +0,9 % (hace falta 3 %)"))
        sys.exit(0)
    if sys.argv[1:] == ["ejemplo"]:   # así se ve un aviso de Pick CTF, con un juego de ahora (marcado como prueba)
        d = json.load(open(os.path.join(os.path.dirname(__file__), "..", "datos", "pick_dale.json"), encoding="utf-8"))
        h = next((x for x in d.get("ahora", []) if x.get("cat") in ("oro", "dale")), None) or (d.get("ahora") or [None])[0]
        print("ejemplo con:", h and (h.get("cat"), h.get("apuesta")))
        print("enviado:", bool(h) and aviso_pick(dict(h, cat="dale" if h.get("cat") != "oro" else "oro"), prueba=True))
        sys.exit(0)
    ok = enviar("Prueba del Centro de Mando", "Si ves esto, los avisos de Pick dorado y Pick CTF van a llegar aquí.",
                prioridad=4, tags=["white_check_mark"])
    print("secreto NTFY_TOPIC:", "sí" if os.environ.get("NTFY_TOPIC") else "NO ESTÁ")
    print("aviso de prueba enviado:", ok)
