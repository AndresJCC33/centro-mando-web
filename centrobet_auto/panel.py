"""Panel de control en Streamlit:  streamlit run panel.py

Trabaja sobre la misma base que el bot. Todo lo que se hace aquí es con créditos virtuales.
"""
import json
import os

import altair as alt
import pandas as pd
import streamlit as st

from centrobet import estadisticas, simulador, tiempo
from centrobet.bot import Bot
from centrobet.config import ESPEC, ValorInvalido
from centrobet.db import Base, Ocupado
from centrobet.origen import NOMBRE_CAT

st.set_page_config(page_title="CENTROBET AUTO", layout="wide")
clave = os.environ.get("CENTROBET_TOKEN")
if clave and not st.session_state.get("dentro"):
    import hmac
    x = st.text_input("Clave del panel", type="password")
    if x and hmac.compare_digest(x.encode(), clave.encode()):
        st.session_state["dentro"] = True
        st.rerun()
    st.stop()

db = Base()
sim = simulador.Simulador(db)
BOT = {"ACTIVO": "Activo", "PAUSADO": "En pausa", "PAUSA_DIA": "En pausa hasta mañana", "DETENIDO": "Detenido"}
TODOS = "Todos"


def hacer(f, bien):
    """Ejecuta una orden y deja el aviso para después de repintar."""
    try:
        r = f()
        st.session_state["aviso"] = ("ok", bien(r) if callable(bien) else bien)
    except (simulador.NoOperar, ValorInvalido, Ocupado, ValueError) as e:
        st.session_state["aviso"] = ("no", str(e))
    st.rerun()


def tabla(xs, columnas, vacio, **formato):
    if not xs:
        st.info(vacio)
        return
    d = pd.DataFrame(xs)[list(columnas)].rename(columns=columnas)
    st.dataframe(d, hide_index=True, width="stretch", column_config=formato)


# ───────── cabecera ─────────
b = sim.estado()
izq, der = st.columns([3, 2], vertical_alignment="bottom")
izq.title("CENTROBET AUTO")
izq.caption("Simulador con créditos virtuales. No es dinero: el bot no entra a tu cuenta ni apuesta en TriunfoBet.")
with der:
    c1, c2, c3 = st.columns(3)
    if c1.button("Revisar ahora", type="primary", width="stretch"):
        with st.spinner("Revisando…"):
            hacer(lambda: Bot(db).ciclo(), lambda r: f"Listo: {r['vistas']} picks vistos, {r['simuladas']} simulados, {r['liquidadas']} terminados."
                  + (f" Con problemas: {r['error']}" if r["error"] else ""))
    if b["estado"] == simulador.ACTIVO:
        if c2.button("Pausar", width="stretch"):
            hacer(sim.pausar, "El bot dejó de operar. Sigue leyendo y anotando resultados.")
    elif c2.button("Reanudar", width="stretch"):
        hacer(sim.reanudar, "El bot volvió a operar.")
    if c3.button("Actualizar", width="stretch"):
        st.rerun()
if "aviso" in st.session_state:
    t, m = st.session_state.pop("aviso")
    (st.success if t == "ok" else st.error)(m)

ultimo = db.una("SELECT * FROM ciclos ORDER BY id DESC LIMIT 1")
E = estadisticas.calcular(db)
R = E["resumen"]
k = st.columns(6)
k[0].metric("Estado", BOT[b["estado"]], help=b["motivo"] or None)
k[1].metric("Créditos", f"{sim.total():,.2f}", f"{sim.total() - E['curva'][0]['total']:+,.2f}")
k[2].metric("En juego", f"{sim.en_juego():,.2f}")
k[3].metric("Hoy", f"{sim.neto_dia():+,.2f}")
k[4].metric("Récord", f"{R['ganadas']}-{R['perdidas']}" + (f"-{R['devueltas']}" if R["devueltas"] else ""))
k[5].metric("Rendimiento", "sin datos" if R["rendimiento"] is None else f"{R['rendimiento']:+.1%}")
if b["motivo"] and b["estado"] != simulador.ACTIVO:
    st.warning(b["motivo"])
if ultimo:
    st.caption(f"Última revisión: {ultimo['inicio'][:16].replace('T', ' ')} · {ultimo['vistas']} picks vistos" + (f" · {ultimo['error']}" if ultimo["error"] else ""))
else:
    st.caption("Todavía no se ha hecho la primera revisión: toca «Revisar ahora» o deja corriendo `python -m centrobet correr`.")

T = st.tabs(["Operaciones", "Picks detectados", "Rendimiento", "Ajustes", "Registro"])

# ───────── operaciones ─────────
OPS = ("SELECT o.id, o.creada, o.tipo, o.apuesta, o.cuota, o.monto, o.estado, o.neto, o.liquidada, p.cat, p.deporte, p.visita || ' @ ' || p.local AS partido, "
       "p.inicio, p.marcador, p.evento_tb, p.cuota_cierre, p.url FROM operaciones o JOIN piernas p ON p.id = (SELECT MIN(id) FROM piernas WHERE operacion_id = o.id) ")
with T[0]:
    ab = db.filas(OPS + "WHERE o.estado = 'ABIERTA' ORDER BY p.inicio")
    st.subheader(f"En juego: {len(ab)}")
    COL = {"id": "N.º", "apuesta": "Apuesta", "partido": "Partido", "deporte": "Deporte", "inicio": "Empieza", "cuota": "Cuota", "monto": "Créditos", "url": "TriunfoBet"}
    fecha = st.column_config.DatetimeColumn(format="ddd D MMM, h:mm a", timezone="America/Caracas")
    enlace = st.column_config.LinkColumn(display_text="ver el partido")
    tabla(ab, COL, "Nada abierto.", Empieza=fecha, TriunfoBet=enlace)
    ce = db.filas(OPS + "WHERE o.estado <> 'ABIERTA' ORDER BY o.liquidada DESC, o.id DESC LIMIT 500")
    st.subheader("Terminadas")
    tabla(ce, {"id": "N.º", "liquidada": "Terminó", "apuesta": "Apuesta", "partido": "Partido", "marcador": "Marcador", "estado": "Resultado", "cuota": "Cuota",
               "cuota_cierre": "Última cuota", "monto": "Créditos", "neto": "Neto"}, "Todavía no termina ninguna.", **{"Terminó": fecha})
    dudas = db.leer("dudas", [])
    ps = db.filas("SELECT id, operacion_id, apuesta, visita || ' @ ' || local AS partido FROM piernas WHERE estado = 'ABIERTA' ORDER BY inicio")
    if ps:
        with st.expander(f"Resolver a mano{f' · {len(dudas)} por revisar' if dudas else ''}"):
            st.caption("Solo si el marcador no llega o los resultados no coinciden.")
            x = st.selectbox("Selección", ps, format_func=lambda p: f"N.º {p['operacion_id']} · {p['apuesta']} · {p['partido']}")
            r = st.radio("Resultado", ["GANADA", "PERDIDA", "DEVUELTA", "ANULADA"], horizontal=True, format_func=str.capitalize)
            if st.button("Guardar resultado"):
                hacer(lambda: sim.calificar_pierna(x["id"], r, "", "a mano"), "Resultado guardado.")

# ───────── picks ─────────
with T[1]:
    NOM = {"NUEVA": "Nueva", "EN_ESPERA": "En espera", "SIMULADA": "Simulada", "DESCARTADA": "Descartada", "RETIRADA": "Retirada"}
    e = st.segmented_control("Mostrar", [TODOS, *NOM], default=TODOS, format_func=lambda x: NOM.get(x, x)) or TODOS
    rs = db.filas("SELECT * FROM recomendaciones WHERE (? = 'Todos' OR estado = ?) ORDER BY id DESC LIMIT 500", e, e)
    for r in rs:
        r["partido"], r["cat"], r["estado"] = f"{r['visita']} @ {r['local']}", NOMBRE_CAT.get(r["cat"], r["cat"]), NOM[r["estado"]]
    tabla(rs, {"primero": "Detectado", "cat": "Pick", "deporte": "Deporte", "partido": "Partido", "apuesta": "Apuesta", "cuota_origen": "Cuota del pick",
               "cuota_tb": "Cuota TriunfoBet", "p": "Probabilidad", "estado": "Estado", "motivo": "Por qué", "evento_tb": "Evento encontrado"},
          "Todavía no se detecta ningún pick.", Detectado=fecha, Probabilidad=st.column_config.NumberColumn(format="percent"))
    con = [r for r in rs if r["controles"]]
    if con:
        with st.expander("Ver los controles de un pick"):
            r = st.selectbox("Pick", con, format_func=lambda r: f"{r['apuesta']} · {r['partido']}")
            for c in json.loads(r["controles"]):
                st.write(("✅" if c["ok"] else "❌"), f"**{c['control']}**: {c['detalle']}")

# ───────── rendimiento ─────────
with T[2]:
    if R["operaciones"]:
        n = R["ganadas"] + R["perdidas"]
        if n < 100:
            st.info(f"Van {n} operaciones. Con menos de 100, el resultado todavía puede ser suerte.")
        curva = pd.DataFrame({"Operaciones": range(len(E["curva"])), "Créditos": [p["total"] for p in E["curva"]]})
        st.altair_chart(alt.Chart(curva).mark_line(color="#ff6a2b", strokeWidth=2.5).encode(
            x=alt.X("Operaciones:Q", title="Operaciones terminadas", axis=alt.Axis(tickMinStep=1)),
            y=alt.Y("Créditos:Q", scale=alt.Scale(zero=False)), tooltip=["Operaciones", "Créditos"]).properties(height=260), width="stretch")
        c = st.columns(4)
        pc = lambda x, s="": "sin datos" if x is None else f"{x:{s}.1%}"  # noqa: E731
        c[0].metric("Acierto", pc(R["acierto"]), help="Ganadas entre ganadas y perdidas")
        c[1].metric("Acierto esperado", pc(R["esperado"]), help="La probabilidad media que daba el Centro de Mando")
        c[2].metric("Contra el cierre", pc(R["contra_cierre"], "+"), help="Cuota tomada contra la última antes del partido. Positivo: se entró a buen precio")
        c[3].metric("Mayor caída", pc(R["caida_maxima"]))
        G = {"operaciones": "Operaciones", "ganadas": "G", "perdidas": "P", "apostado": "Apostado", "neto": "Neto", "rendimiento": "Rendimiento"}
        pct = st.column_config.NumberColumn(format="percent")
        for t, q in (("Por pick", "por_categoria"), ("Por deporte", "por_deporte"), ("Por mercado", "por_mercado"), ("Simples y combinadas", "por_tipo")):
            st.subheader(t)
            tabla(E[q], {"grupo": t.replace("Por ", "").capitalize(), **G}, "", Rendimiento=pct)
        st.subheader("Por día")
        tabla(E["por_dia"], {"dia": "Día", **G}, "", Rendimiento=pct)
    else:
        st.info("Aparece cuando termine la primera operación.")

# ───────── ajustes ─────────
with T[3]:
    cfg, SEC = db.config(), {"origen": "De dónde salen los picks", "validacion": "Controles antes de operar", "simulador": "Créditos y montos", "limites": "Topes",
                             "paradas": "Paradas automáticas", "combinadas": "Combinadas", "bot": "Ritmo"}
    with st.form("ajustes"):
        nuevos = {}
        for pre, titulo in SEC.items():
            st.subheader(titulo)
            cs = st.columns(2)
            for i, (q, (_, tipo, lo, hi, que)) in enumerate((q, v) for q, v in ESPEC.items() if q.startswith(pre + ".")):
                c = cs[i % 2]
                if tipo is bool:
                    nuevos[q] = c.checkbox(que, cfg[q])
                elif tipo is list:
                    nuevos[q] = c.multiselect(que, hi, cfg[q])
                elif isinstance(hi, tuple):
                    nuevos[q] = c.selectbox(que, hi, hi.index(cfg[q]))
                elif tipo in (int, float):
                    nuevos[q] = c.number_input(que, tipo(lo), tipo(hi), tipo(cfg[q]), step=1 if tipo is int else 0.01 if hi <= 2 else 1.0)
                else:
                    nuevos[q] = c.text_input(que, cfg[q])
        if st.form_submit_button("Guardar ajustes", type="primary"):
            cambios = {q: v for q, v in nuevos.items() if v != cfg[q]}
            hacer(lambda: db.cambiar_config(cambios), lambda r: f"Guardado: {', '.join(r)}." if r else "No había nada que cambiar.")
    st.subheader("Empezar otra ronda")
    st.caption("Vuelve al saldo inicial. El historial anterior se conserva.")
    ini = st.number_input("Créditos virtuales", 10.0, 1_000_000.0, float(cfg["simulador.creditos_iniciales"]), step=100.0)
    if st.button("Empezar ronda nueva"):
        hacer(lambda: sim.reiniciar(creditos=ini), f"Ronda nueva con {ini:g} créditos.")

# ───────── registro ─────────
with T[4]:
    tabla(db.filas("SELECT cuando, nivel, tipo, texto FROM registro ORDER BY id DESC LIMIT 1000"),
          {"cuando": "Cuándo", "nivel": "Nivel", "tipo": "Tipo", "texto": "Qué pasó"}, "Vacío.", **{"Cuándo": fecha})
    st.subheader("Libro de créditos")
    tabla(db.filas("SELECT cuando, tipo, operacion_id, monto, saldo FROM movimientos ORDER BY id DESC LIMIT 1000"),
          {"cuando": "Cuándo", "tipo": "Movimiento", "operacion_id": "Operación", "monto": "Créditos", "saldo": "Saldo"}, "Vacío.", **{"Cuándo": fecha})
db.cerrar()
