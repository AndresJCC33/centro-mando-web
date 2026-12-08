"""Avisos al teléfono con ntfy (https://ntfy.sh) cuando sale un Pick dorado o un Pick CTF.

El canal es el secreto NTFY_TOPIC de GitHub (no va en el código: el repositorio es público). Sin el secreto no hace nada.
python herramientas/avisar.py  → manda un aviso de prueba.
"""
import json
import os
import urllib.request

PAGINA = "https://andresjcc33.github.io/#picks"


def enviar(titulo, texto, prioridad=3, tags=None):
    """Devuelve True si ntfy lo aceptó. Nunca rompe la corrida."""
    topic = (os.environ.get("NTFY_TOPIC") or "").strip()
    if not topic:
        return False
    cuerpo = json.dumps({"topic": topic, "title": titulo, "message": texto, "priority": prioridad,
                         "tags": tags or [], "click": PAGINA}).encode("utf-8")
    try:
        req = urllib.request.Request("https://ntfy.sh/", data=cuerpo, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as r:
            return 200 <= r.status < 300
    except Exception as e:  # noqa: BLE001
        print("aviso ntfy falló:", type(e).__name__, e)
        return False


def aviso_pick(h):
    """Texto del aviso de un pick nuevo (cat oro o dale)."""
    from datetime import datetime
    oro = h.get("cat") == "oro"
    try:
        hora = datetime.fromisoformat(h["inicio"]).strftime("%d/%m %I:%M %p").lower()
    except (KeyError, ValueError):
        hora = ""
    titulo = ("Pick dorado" if oro else "Pick CTF") + f" · {h.get('deporte', '')}"
    texto = (f"{h.get('local')} vs {h.get('visita')}" + (f" · {hora}" if hora else "") + "\n"
             f"{h.get('apuesta')} a {h.get('cuota', 0):.2f} en {h.get('casa')}\n"
             f"Valor {h.get('ev', 0):+.1%} contra Pinnacle · prob. {h.get('p', 0):.0%}"
             + ("\nEn prueba: sin dinero hasta 30 picks." if oro else ""))
    return enviar(titulo, texto, prioridad=5 if oro else 4, tags=["1st_place_medal"] if oro else ["green_circle"])


if __name__ == "__main__":
    ok = enviar("Prueba del Centro de Mando", "Si ves esto, los avisos de Pick dorado y Pick CTF van a llegar aquí.",
                prioridad=4, tags=["white_check_mark"])
    print("secreto NTFY_TOPIC:", "sí" if os.environ.get("NTFY_TOPIC") else "NO ESTÁ")
    print("aviso de prueba enviado:", ok)
