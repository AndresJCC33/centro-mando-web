"""Línea de comandos:  python -m centrobet <orden>

  ciclo                      una revisión completa y termina (así corre en la nube)
  correr                     revisa sin parar, cada bot.intervalo_seg segundos
  estado                     saldo, estado y rendimiento
  pausar | reanudar          deja de operar / vuelve a operar
  config                     muestra las opciones;  config clave=valor [clave=valor…] las cambia
  reiniciar [créditos]       empieza una ronda nueva (el historial se conserva)
  resolver <operación> <selección> <ganada|perdida|devuelta|anulada>   resuelve a mano una selección dudosa
  publicar <archivo.json>    escribe el resumen para el panel web
"""
import json
import sys

from . import estadisticas, publicar, simulador
from .bot import Bot
from .config import ESPEC, ValorInvalido
from .db import Base, Ocupado


def main(a):
    if not a or a[0] in ("-h", "--help", "ayuda"):
        print(__doc__)
        return 0
    db, orden = Base(), a[0]
    try:
        if orden == "ciclo":
            R = Bot(db).ciclo()
            print(json.dumps(R, ensure_ascii=False))
            return 0   # un fallo de conexión queda anotado y se reintenta en la próxima vuelta
        sim = simulador.Simulador(db)
        if orden == "correr":
            Bot(db).correr()
        elif orden == "estado":
            b, r = sim.estado(), estadisticas.calcular(db)["resumen"]
            print(f"{b['estado']} {('· ' + b['motivo']) if b['motivo'] else ''}\nRonda {sim.ronda} · {sim.total():g} créditos virtuales ({sim.en_juego():g} en juego)")
            print(f"{r['ganadas']}-{r['perdidas']}-{r['devueltas']} · {r['neto']:+g} créditos" + (f" · {r['rendimiento']:+.1%}" if r["rendimiento"] is not None else ""))
        elif orden == "pausar":
            sim.pausar()
        elif orden == "reanudar":
            sim.reanudar()
        elif orden == "config":
            if len(a) > 1:
                if any("=" not in x for x in a[1:]):
                    raise ValorInvalido("Escribe clave=valor")
                print(db.cambiar_config(dict(x.split("=", 1) for x in a[1:])))
            else:
                c = db.config()
                for k, v in ESPEC.items():
                    print(f"{k} = {c[k]}   # {v[4]}")
        elif orden == "reiniciar":
            sim.reiniciar(creditos=a[1] if len(a) > 1 else None)
        elif orden == "resolver":
            pid = db.valor("SELECT id FROM piernas WHERE operacion_id = ? AND estado = 'ABIERTA' ORDER BY id LIMIT 1 OFFSET ?", int(a[1]), int(a[2]) - 1)
            if not pid:
                raise ValueError("Esa selección no existe o ya está resuelta")
            print(sim.calificar_pierna(pid, a[3].upper(), "", "a mano") or "Anotada; la combinada sigue abierta")
        elif orden == "publicar":
            publicar.escribir(db, a[1])
        else:
            print(__doc__)
            return 2
    except (ValorInvalido, simulador.NoOperar, Ocupado, ValueError, IndexError) as e:
        print(f"No se pudo: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Detenido")
    finally:
        db.cerrar()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
