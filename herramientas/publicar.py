"""Publica lo que cambió en datos/ sin borrar lo que otra corrida publicó mientras tanto (25-dic, auditoría).

Antes, si dos corridas terminaban a la vez, la última ponía sus archivos encima de los de la otra: el 24-dic el pick de Lakers
desapareció un minuto después de avisarse. Ahora los archivos de picks se juntan por id: de cada pick vale lo último de cada corrida.
Los demás archivos siguen igual (gana el de esta corrida).

Uso: python herramientas/publicar.py "Motores EE. UU."
"""
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone

CCS = timezone(timedelta(hours=-4))
RAMA = os.environ.get("GITHUB_REF_NAME") or "main"


def git(*a, ok=False):
    r = subprocess.run(["git", *a], capture_output=True, text=True)
    if r.returncode and not ok:
        raise RuntimeError(f"git {a[0]}: {r.stderr[-300:]}")
    return r


def _t(x):
    return max((str(z) for z in ((x.get("ultimo") or {}).get("t"), x.get("retirado_t"), x.get("volvio"), x.get("actualizado")) if z), default="")


def _orden(x):
    try:
        return datetime.fromisoformat(_t(x).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0


def pick(a, b):
    """El mismo pick cambiado por las dos corridas: manda la foto más nueva y no se pierde ningún aviso, resultado ni primer precio."""
    viejo, nuevo = sorted((a, b), key=_orden)
    out = {**viejo, **nuevo}
    if nuevo.get("estado") == "vivo":
        for q in ("motivo", "retirado_t"):
            if q not in nuevo:
                out.pop(q, None)
    for q in ("avisado", "aviso_caida", "en_tb"):
        out[q] = nuevo.get(q) or viejo.get(q)
        if out[q] is None:
            del out[q]
    ps = [x["primero"] for x in (a, b) if x.get("primero")]
    if ps:
        out["primero"] = min(ps, key=lambda p: str(p.get("t")))
    if nuevo.get("resultado") in (None, "PENDIENTE") and viejo.get("resultado") not in (None, "PENDIENTE"):
        out.update({q: viejo[q] for q in ("resultado", "marcador", "unidades", "unidades_tb", "clv") if q in viejo})
    cs = [x["cierre"] for x in (a, b) if x.get("cierre")]
    if cs:
        out["cierre"] = max(cs, key=lambda c: str(c.get("t")))
    return out


def juntar(base, mio, otro, dos=pick):
    """Tres versiones de {id: registro}. Lo que cambió una sola corrida, queda; lo que cambiaron las dos, se junta con «dos»."""
    out = {}
    for k in [*otro, *(k for k in mio if k not in otro)]:
        b, m, o = base.get(k), mio.get(k), otro.get(k)
        v = m if m == o or o == b else o if m == b else m if o is None else o if m is None else dos(m, o)
        if v is not None:
            out[k] = v
    return out


def pick_dale(b, m, o):
    out = dict(m if str(m.get("generado")) >= str(o.get("generado")) else o)
    out["hist"] = juntar(b.get("hist") or {}, m.get("hist") or {}, o.get("hist") or {})
    out["senales"] = juntar(b.get("senales") or {}, m.get("senales") or {}, o.get("senales") or {}, lambda x, y: {**y, **x, "t": min(x["t"], y["t"])})
    out["ahora"] = sorted((h for h in out["hist"].values() if h.get("estado") == "vivo"), key=lambda h: (h["cat"], -h["ev"]))
    return out


def picks_historial(b, m, o):
    f = lambda d: {x["id"]: x for x in d.get("picks") or []}  # noqa: E731
    return dict(m, picks=sorted(juntar(f(b), f(m), f(o)).values(), key=lambda x: x["inicio"], reverse=True))


def pin_fresco(b, m, o):
    def ev(x, y):
        out = {**y, **x, "pedido": {**(y.get("pedido") or {}), **(x.get("pedido") or {})}}
        for q in ("ml", "hcp", "tot"):
            zs = [z[q] for z in (x, y) if z.get(q)]
            if zs:
                out[q] = max(zs, key=lambda z: str(z["t"]))
        return out
    out = dict(o if str(o.get("dia")) > str(m.get("dia")) else m)
    if m.get("dia") == o.get("dia"):
        g0 = b.get("gastado", 0) if b.get("dia") == m.get("dia") else 0
        out["gastado"] = m.get("gastado", 0) + o.get("gastado", 0) - g0
    out["ev"] = juntar(b.get("ev") or {}, m.get("ev") or {}, o.get("ev") or {}, ev)
    out["senal"] = juntar(b.get("senal") or {}, m.get("senal") or {}, o.get("senal") or {}, lambda x, y: {**y, **x, "t1": min(x["t1"], y["t1"])})
    return out


ARCHIVOS = {"datos/pick_dale.json": pick_dale, "datos/picks_historial.json": picks_historial, "datos/pin_fresco.json": pin_fresco}


def leer(ref, ruta):
    r = git("show", f"{ref}:{ruta}", ok=True)
    try:
        return json.loads(r.stdout) if r.returncode == 0 else None
    except ValueError:
        return None


def publicar(mensaje, carpetas=("datos",), vueltas=5):
    git("add", *carpetas)
    if git("diff", "--cached", "--quiet", ok=True).returncode == 0:
        print("nada que publicar")
        return True
    git("commit", "-q", "-m", f"{mensaje} al {datetime.now(CCS):%d-%b %H:%M}")
    for i in range(vueltas):
        if git("push", "-q", "origin", f"HEAD:{RAMA}", ok=True).returncode == 0:
            return True
        git("fetch", "-q", "origin", f"+{RAMA}:refs/remotes/origin/{RAMA}")
        base = git("merge-base", "HEAD", f"origin/{RAMA}").stdout.strip()
        listos = {}
        for ruta, f in ARCHIVOS.items():
            b, m, o = (leer(r, ruta) for r in (base, "HEAD", f"origin/{RAMA}"))
            if m and o and m != o:
                listos[ruta] = f(b or {}, m, o)
        if git("rebase", "-q", "-X", "theirs", f"origin/{RAMA}", ok=True).returncode:
            git("rebase", "--abort", ok=True)
            time.sleep(3 * (i + 1))
            continue
        for ruta, d in listos.items():
            with open(ruta, "w", encoding="utf-8") as fh:
                json.dump(d, fh, ensure_ascii=False, separators=(",", ":"), **({"indent": 0} if "picks_historial" in ruta else {}))
        if listos:
            git("add", *listos)
            git("commit", "-q", "--amend", "--no-edit", "--allow-empty")
            print("otra corrida publicó a la vez: se juntaron", ", ".join(listos))
        time.sleep(i)
    return False


if __name__ == "__main__":
    sys.exit(0 if publicar(sys.argv[1] if len(sys.argv) > 1 else "Datos") else 1)
