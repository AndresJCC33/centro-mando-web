"""Configuración: valores de fábrica → config.yaml → lo que se cambie desde el panel, la API o la línea de comandos.

Cada opción tiene tipo y rango; un valor fuera de rango se rechaza (así un error de dedo no abre los límites).
"""
import os

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIGEN_WEB = "https://andresjcc33.github.io/centro-mando-web/"

# clave: (valor de fábrica, tipo, mínimo, máximo | opciones, explicación)
ESPEC = {
    "origen.base": (ORIGEN_WEB, str, None, None, "Dirección del Centro de Mando (o una carpeta local con datos/)"),
    "origen.modo": ("datos", str, None, ("datos", "pagina", "ambos"),
                    "datos = archivo que publica la página; pagina = leer la pantalla con Playwright; ambos = exige que coincidan"),
    "origen.respaldo_pagina": (True, bool, None, None, "Si fallan los datos, intentar leer la pantalla"),
    "origen.categorias": (["dale", "oro", "pick"], list, None, ("dale", "oro", "pick", "bata", "prueba"),
                          "Qué picks se reproducen: dale = CTF, oro = dorado, pick = verde, bata = batacazo, prueba"),
    "origen.max_antiguedad_min": (60, int, 5, 720, "Picks más viejos que esto no se usan (minutos)"),
    "validacion.max_antiguedad_min": (30, int, 2, 240, "Cuotas de TriunfoBet más viejas que esto no se usan (minutos)"),
    "validacion.parecido_minimo": (0.74, float, 0.6, 1.0, "Parecido mínimo entre los nombres de los equipos"),
    "validacion.ventaja_minima": (0.08, float, 0.0, 0.5, "Cuánto debe superar el mejor evento al segundo para no ser dudoso"),
    "validacion.tolerancia_hora_min": (60, int, 0, 240, "Diferencia máxima entre las horas de inicio (minutos)"),
    "validacion.minutos_antes": (3, int, 0, 240, "No operar si falta menos de esto para empezar (minutos)"),
    "validacion.caida_cuota_max": (0.10, float, 0.0, 0.5, "Cuánto puede pagar de menos TriunfoBet frente al pick (0.10 = 10 %)"),
    "validacion.subida_cuota_max": (0.30, float, 0.05, 2.0, "Si paga tanto más que el pick, se sospecha de un error"),
    "validacion.valor_minimo": (0.03, float, -0.2, 0.5, "Valor mínimo con la cuota de TriunfoBet (0.03 = 3 %)"),
    "simulador.creditos_iniciales": (1000.0, float, 10, 1_000_000, "Créditos virtuales con los que empieza cada ronda"),
    "simulador.modo_monto": ("fijo", str, None, ("fijo", "porcentaje", "kelly"), "Cómo se calcula el monto de cada operación"),
    "simulador.monto_fijo": (10.0, float, 1, 100_000, "Créditos por operación (modo fijo)"),
    "simulador.monto_porcentaje": (1.0, float, 0.1, 10, "Porcentaje del saldo por operación (modo porcentaje)"),
    "simulador.kelly_fraccion": (0.25, float, 0.05, 1, "Fracción de Kelly (modo kelly)"),
    "simulador.monto_maximo": (50.0, float, 1, 100_000, "Tope de créditos por operación en cualquier modo"),
    "simulador.anular_sin_resultado_h": (72, int, 12, 240, "Si pasan estas horas sin marcador, se devuelven los créditos"),
    "limites.operaciones_dia": (15, int, 1, 200, "Máximo de operaciones por día"),
    "limites.creditos_dia": (150.0, float, 1, 1_000_000, "Máximo de créditos apostados por día"),
    "limites.por_evento": (1, int, 1, 10, "Máximo de operaciones en el mismo partido"),
    "limites.exposicion_pct": (30.0, float, 1, 100, "Máximo del saldo en operaciones abiertas (%)"),
    "paradas.perdida_dia": (60.0, float, 0, 1_000_000, "Si el día pierde esto, no opera más hasta mañana (0 = sin parada)"),
    "paradas.caida_maxima_pct": (25.0, float, 0, 100, "Si el saldo cae esto desde su máximo, se detiene (%) (0 = sin parada)"),
    "paradas.racha_perdidas": (10, int, 0, 100, "Con tantas pérdidas seguidas no opera más hasta mañana (0 = sin parada)"),
    "paradas.saldo_minimo": (100.0, float, 0, 1_000_000, "Se detiene si el saldo baja de aquí"),
    "combinadas.activas": (False, bool, None, None, "Armar además una combinada virtual por día con los picks simulados"),
    "combinadas.patas": (2, int, 2, 6, "Selecciones por combinada"),
    "combinadas.monto": (5.0, float, 1, 100_000, "Créditos por combinada"),
    "bot.intervalo_seg": (300, int, 60, 7200, "Cada cuánto revisa (segundos)"),
    "bot.reintentos": (3, int, 1, 10, "Intentos por descarga antes de darla por caída"),
}
FABRICA = {k: v[0] for k, v in ESPEC.items()}


class ValorInvalido(ValueError):
    pass


def validar(clave, valor):
    """Convierte y comprueba un valor; ValorInvalido si no existe la clave, no es del tipo o se sale del rango."""
    if clave not in ESPEC:
        raise ValorInvalido(f"No existe la opción «{clave}»")
    _, tipo, lo, hi, _ = ESPEC[clave]
    try:
        if tipo is bool:
            if isinstance(valor, str):
                v = valor.strip().lower()
                if v not in ("si", "sí", "true", "1", "no", "false", "0"):
                    raise ValueError
                valor = v in ("si", "sí", "true", "1")
            valor = bool(valor)
        elif tipo is list:
            valor = [x.strip() for x in valor.split(",") if x.strip()] if isinstance(valor, str) else list(valor)
        elif tipo is int:
            if isinstance(valor, bool) or float(valor) != int(float(valor)):
                raise ValueError
            valor = int(float(valor))
        elif tipo is float:
            if isinstance(valor, bool):
                raise ValueError
            valor = float(str(valor).replace(",", "."))
            if valor != valor or valor in (float("inf"), float("-inf")):
                raise ValueError
        else:
            valor = str(valor).strip()
    except (TypeError, ValueError):
        raise ValorInvalido(f"«{clave}» debe ser {tipo.__name__}: {valor!r}") from None
    if isinstance(hi, tuple):
        malos = [x for x in (valor if tipo is list else [valor]) if x not in hi]
        if malos or (tipo is list and not valor):
            raise ValorInvalido(f"«{clave}» solo acepta: {', '.join(hi)}")
    elif lo is not None and not lo <= valor <= hi:
        raise ValorInvalido(f"«{clave}» debe estar entre {lo} y {hi}")
    return valor


def _aplanar(d, pre=""):
    for k, v in (d or {}).items():
        if isinstance(v, dict):
            yield from _aplanar(v, pre + k + ".")
        else:
            yield pre + k, v


def cargar(archivo=None, cambios=None):
    """Diccionario plano con todas las opciones. `cambios`: lo guardado en la base (manda sobre el archivo)."""
    cfg = dict(FABRICA)
    archivo = archivo or os.environ.get("CENTROBET_CONFIG") or os.path.join(RAIZ, "config.yaml")
    if os.path.exists(archivo):
        import yaml
        with open(archivo, encoding="utf-8") as f:
            for k, v in _aplanar(yaml.safe_load(f)):
                cfg[k] = validar(k, v)
    for k, v in (cambios or {}).items():
        if k in ESPEC:
            cfg[k] = validar(k, v)
    if os.environ.get("CENTROBET_ORIGEN"):
        cfg["origen.base"] = os.environ["CENTROBET_ORIGEN"]
    return cfg
