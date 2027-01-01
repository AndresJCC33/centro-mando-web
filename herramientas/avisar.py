"""Avisos al teléfono con ntfy (https://ntfy.sh) cuando sale un Pick dorado o un Pick CTF.

El canal es el secreto NTFY_TOPIC de GitHub (no va en el código: el repositorio es público). Sin el secreto no hace nada.
python herramientas/avisar.py  → manda un aviso de prueba.
"""
import json
import os
import urllib.request
from datetime import datetime, timedelta, timezone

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


# 23-dic (Andrés: «que llegue una sola notificación»): los picks de TriunfoBet los avisa el avisador externo (repo
# medidor-cloudbet), que los valida otra vez y trae cuota mínima y botones. Mientras dé señales de vida, desde aquí no se
# mandan esos avisos (quedan marcados igual en el historial). Si lleva más de 40 min sin señal o no se puede saber, se avisa
# desde aquí como siempre: mejor repetido que perdido. Los de LVBP siguen saliendo de aquí.
SENAL = "https://raw.githubusercontent.com/AndresJCC33/medidor-cloudbet/main/datos/vivo.json"
SENAL_MAX = 40
_externo = {}


def lo_avisa_el_externo(cat, ahora=None):
    if cat not in ("oro", "dale", "verde"):
        return False
    if "vivo" not in _externo:
        try:
            with urllib.request.urlopen(urllib.request.Request(SENAL, headers={"User-Agent": "centro-mando/1.0"}), timeout=10) as r:
                t = datetime.fromisoformat(json.loads(r.read().decode("utf-8"))["t"])
            _externo["vivo"] = -5 <= ((ahora or datetime.now(timezone.utc)) - t).total_seconds() / 60 <= SENAL_MAX
        except Exception as e:  # noqa: BLE001
            print("avisador externo sin señal:", type(e).__name__)
            _externo["vivo"] = False
    return _externo["vivo"]


def enviar(titulo, texto, prioridad=3, tags=None, url_tb=None):
    """Devuelve True si ntfy lo aceptó. Nunca rompe la corrida. Con url_tb, tocarlo abre el partido en TriunfoBet."""
    topic = (os.environ.get("NTFY_TOPIC") or "").strip()
    if not topic:
        return False
    # 19-dic (pedido de Andrés): tocar el aviso del pick abre el partido directo en TriunfoBet (sin botones)
    msg = {"topic": topic, "title": titulo, "message": texto, "priority": prioridad, "tags": tags or [], "click": url_tb or PAGINA}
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


NOMBRE = {"oro": "Pick dorado", "dale": "Pick CTF", "verde": "Pick", "lvbp": "Pick con abridores"}


def _hora(h):
    from datetime import datetime, timedelta, timezone
    try:
        d = datetime.fromisoformat(h["inicio"].replace("Z", "+00:00")).astimezone(timezone(timedelta(hours=-4)))
        dia = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"][d.weekday()]
        return f"{dia} {d.day}, {d.hour % 12 or 12}:{d.minute:02d} {'am' if d.hour < 12 else 'pm'}"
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
    if tipo == "dnb":
        return f"Empate no válido: {a.replace(' (sin empate)', '')}"
    if tipo == "dc":
        return f"Doble oportunidad: {a}"
    if tipo == "ambos":
        return f"Ambos marcan: {'Sí' if lado == 'si' else 'No'}"
    if tipo == "tot":
        unidad = " goles" if h.get("deporte") == "Fútbol" else ""
        return (f"Total: Alta (Over) {ln:g}{unidad}" if lado == "o" else f"Total: Baja (Under) {ln:g}{unidad}") if ln is not None else f"Total: {a}"
    if h.get("tipo") == "jugador":
        return f"Jugador: {a}"
    return a.replace("Over ", "Más de ").replace("Under ", "Menos de ")


def liga_txt(h):
    """«Inglaterra · Premier League» → «Premier League»; NFL, NBA… quedan igual."""
    return str(h.get("liga") or h.get("deporte") or "").split(" · ")[-1]


def razon_txt(h):
    """Por qué salió el pick, en una línea corta."""
    if h.get("tipo") == "viento":
        import re
        pq = (h.get("por_que") or [""])[0]
        m = re.search(r"(\d+) mph", pq)
        return f"Viento de {m.group(1)} mph en estadio abierto" if m else "Viento en estadio abierto"
    p = h.get("p")
    if h.get("tipo") == "abridor" or h.get("cat") == "lvbp":   # LVBP: contra el motor con los abridores
        ab = (h.get("por_que") or [""])[0].replace("Abridores: ", "").rstrip(".")
        return f"El motor con los abridores le da {p:.0%} (justa {americana(1 / p)}) · {ab}" if p else "Motor con los abridores"
    base = f"Paga más que Pinnacle (justa {americana(1 / p)})" if p else "Paga más que Pinnacle"
    return base + (" · última revisión" if h.get("cat") == "oro" else "")


def equipos_txt(h):
    """26-dic (Andrés): primero el local, con su casita, igual que en la página y el reloj."""
    return f"{h.get('local')} 🏠 vs {h.get('visita')}" if h.get("local") and h.get("visita") else str(h.get("partido") or "")


# emoji de color al inicio del título (ntfy no deja cambiar colores; el emoji hace de color)
MARCA = {"oro": "🟡", "dale": "🟢", "verde": "✅", "lvbp": "⚾"}


def tb_txt(h):
    """Línea de TriunfoBet del aviso: la cuota de la misma apuesta allá y su valor contra el precio justo."""
    if h.get("casa") == "TriunfoBet":
        return "🇻🇪 Esta cuota es la de TriunfoBet ✔"
    tb = h.get("tb")
    if not tb or not tb.get("cuota"):
        return "🇻🇪 TriunfoBet: no la ofrece ahora"
    c = tb["cuota"]
    t = f"🇻🇪 TriunfoBet: {americana(c)} ({c:.2f})"
    if not tb.get("misma_linea"):
        t = f"🇻🇪 TriunfoBet: {tb.get('apuesta')} a {americana(c)} ({c:.2f})"
    ev, cmp = tb.get("ev"), tb.get("cmp")
    if ev is not None:
        signo = {"≥": "al menos ", "≤": "a lo sumo ", "≈": "≈ "}.get(cmp, "")
        t += f" · {signo}{ev:+.0%}" + (" ✔" if ev >= 0.03 and cmp != "≤" else "")
    return t


def texto_pick(h, prueba=False):
    hora = _hora(h)
    titulo = ("PRUEBA · " if prueba else "") + f"{MARCA.get(h.get('cat'), '🟢')} {NOMBRE.get(h.get('cat'), 'Pick')} · {liga_txt(h)}"
    texto = "\n".join([
        equipos_txt(h) + (f" · {hora}" if hora else ""),
        f"🎯 {apuesta_txt(h)}",
        f"💵 {americana(h.get('cuota'))} ({h.get('cuota', 0):.2f})",
        tb_txt(h),
        f"💡 {razon_txt(h)}",
    ] + ([dk_txt(h)] if dk_txt(h) else []))
    return titulo, texto


def dk_txt(h):
    """21-dic: hacia dónde va el dinero fuerte en DraftKings respecto a este pick."""
    sh = (h.get("dk") or {}).get("sharp")
    if not sh:
        return ""
    mer = {"ml": "ganador", "spread": "hándicap", "total": "total"}.get(sh["mer"], sh["mer"])
    sel = str(sh["sel"]).replace("Over", "Más de").replace("Under", "Menos de")
    if sh.get("con"):
        return f"🔎 Dinero fuerte en DraftKings con este lado ✔ ({mer} {sel}: {sh['dinero']} % del dinero, {sh['boletos']} % de boletos)"
    return f"⚠️ Dinero fuerte en DraftKings con el otro lado ({mer} {sel}: {sh['dinero']} % del dinero, {sh['boletos']} % de boletos)"


def jugable_tb(h):
    """19-dic (Andrés): TriunfoBet es la casa principal; las demás son referencia. Un pick solo se avisa si se puede
    jugar allá: la mejor cuota es la de TriunfoBet, o TriunfoBet da al menos 3 % de valor en la misma línea."""
    if h.get("casa") == "TriunfoBet":
        return True
    tb = h.get("tb") or {}
    if tb.get("conf") is False:   # 21-dic: contra un precio de Pinnacle viejo no se sabe si hay valor
        return False
    return tb.get("cmp") == "=" and tb.get("misma_linea", True) and tb.get("ev") is not None and tb["ev"] >= 0.03


def aviso_pick(h, prueba=False):
    """Aviso de un pick nuevo: cat «oro» (dorado), «dale» (CTF) o «verde» (Pick de cuota corta)."""
    if not prueba and h.get("tipo") != "mercado" and lo_avisa_el_externo(h.get("cat")):   # el externo solo conoce las líneas principales
        return True
    titulo, texto = texto_pick(h, prueba)
    return enviar(titulo, texto, prioridad=5 if h.get("cat") == "oro" else 4, url_tb=h.get("url_tb"))


def viento_confirmado(h):
    """Un pick de viento avisado con días de anticipación que llega a las 6 horas con el viento todavía en el rango."""
    hora = _hora(h)
    return enviar(f"🟢 Viento confirmado · {liga_txt(h)}", "\n".join([equipos_txt(h) + (f" · {hora}" if hora else ""), f"🎯 {apuesta_txt(h)}", tb_txt(h), f"💡 {razon_txt(h)}"]), prioridad=4, url_tb=h.get("url_tb"))


def texto_caida(h, razon):
    titulo = f"🔴 Se cayó · {NOMBRE.get(h.get('cat'), 'pick')} · {liga_txt(h)}"
    texto = "\n".join([
        equipos_txt(h),
        f"🎯 {apuesta_txt(h)} · {americana(h.get('cuota'))} ({h.get('cuota', 0):.2f})",
        f"💡 {razon[:1].upper() + razon[1:]}",
        "Si ya la tomaste, mantenla.",
    ])
    return titulo, texto


CAIDA_MIN = 120   # 19-dic (pedido de Andrés: llegaban muchas caídas): solo se avisa si se cae en las 2 h después del aviso


def aviso_caida(h, razon):
    """Aviso de que un pick ya avisado se cayó antes del juego, con la razón. Solo si se cayó en las 2 horas siguientes
    al aviso (todavía puede que no la hayas tomado) y sin sonido (prioridad baja). Después de eso solo queda en la página.
    Devuelve True también cuando no hace falta mandarlo, para que no se vuelva a intentar."""
    try:
        cc = timezone(timedelta(hours=-4))
        t = datetime.fromisoformat(str(h.get("avisado")))
        if (datetime.now(cc) - t).total_seconds() / 60 > CAIDA_MIN:
            if h.get("tipo") == "viento":   # 1-ene-2027: el viento puede irse días después; eso sí hay que decirlo
                titulo, texto = texto_caida(h, razon)
                return enviar(titulo, texto.replace("Si ya la tomaste, mantenla.", "Sin el viento no hay ventaja: si no la has tomado, no la tomes."), prioridad=3)
            return True
    except (TypeError, ValueError):
        pass
    if h.get("tipo") != "mercado" and lo_avisa_el_externo(h.get("cat")):
        return True
    titulo, texto = texto_caida(h, razon)
    return enviar(titulo, texto, prioridad=2)


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["vista"]:   # cómo se ven los avisos con los picks de ahora (no manda nada)
        d = json.load(open(os.path.join(os.path.dirname(__file__), "..", "datos", "pick_dale.json"), encoding="utf-8"))
        for h in [x for x in d.get("ahora", []) if x.get("cat") in ("oro", "dale")][:4]:
            print("\n".join(texto_pick(h)), "\n")
        h = next((x for x in d["hist"].values() if x.get("estado") == "retirado" and x.get("cat") == "dale" and x.get("avisado") and x.get("motivo")), None)
        if h:
            print("\n".join(texto_caida(h, h["motivo"])))
        sys.exit(0)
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
