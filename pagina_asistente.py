"""Pantalla 3: Asistente de ventanillas.

El trabajador escribe cuántos trabajadores hay, cuántas ventanillas están abiertas, cuántos usuarios hay que
atender, la fecha y el horario. El sistema indica si hacen falta más ventanillas y qué otros puntos mejorar.
"""
from datetime import date, time

import streamlit as st

from datos.columnas import hora_texto
from datos.planificacion import (consejos_encuesta, demanda_historica, evaluar, fecha_texto, figura_capacidad,
                                 figura_espera, resumen_texto, tiempo_atencion_encuesta)

ICONOS = {"urgente": "🚨", "aviso": "⚠️", "consejo": "💡", "info": "ℹ️"}


def _horas(t):
    return t.hour + t.minute / 60


def mostrar_plan(plan, df):
    """Semáforo, qué hacer, números y gráficas del último resultado."""
    r = plan["resultado"]
    caja = {"verde": st.success, "amarillo": st.warning, "rojo": st.error}[r["estado"]]
    icono = {"verde": "🟢", "amarillo": "🟡", "rojo": "🔴"}[r["estado"]]
    caja(f"### {icono} {r['titulo']}")
    st.caption(f"📅 {fecha_texto(plan['fecha'])}  ·  🕒 {hora_texto(plan['h_ini'])} a {hora_texto(plan['h_fin'])}  ·  "
               f"👷 {r['trabajadores']} trabajadores  ·  🪟 {r['ventanillas']} ventanillas abiertas  ·  "
               f"👥 {r['usuarios']} usuarios por atender")

    # --- Números clave
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Ventanillas atendiendo", r["efectivas"],
              help="Ventanillas abiertas que tienen trabajador. Una ventanilla sin trabajador no atiende.")
    m2.metric("Se pueden atender", f"{r['capacidad']:.0f} usuarios",
              help="Cuántos usuarios alcanzan a atender las ventanillas que hay, durante todo el horario.")
    m3.metric("Uso de las ventanillas", "—" if not r["efectivas"] else f"{r['ocupacion'] * 100:.0f} %",
              help="Qué porcentaje del tiempo estarían ocupadas. Arriba de 100 % significa que no alcanzan.")
    if r["usuarios"] == 0 or not r["efectivas"]:
        espera_texto = "—"
    elif r["espera"] is None:
        espera_texto = "la fila crece"
    else:
        espera_texto = f"{r['espera']:.0f} min"
    m4.metric("Espera estimada", espera_texto, help="Cuánto esperaría en promedio cada usuario antes de ser atendido.")
    m5.metric("Ventanillas ideales", "—" if r["necesarias"] is None else r["necesarias"],
              help="Las que se necesitan para que la espera sea aceptable y las ventanillas no se saturen.")

    # --- Qué hacer
    st.subheader("✅ Qué hacer")
    acciones = [x for x in r["recomendaciones"] if x["nivel"] != "info"]
    orden = {"urgente": 0, "aviso": 1, "consejo": 2}
    if acciones:
        for x in sorted(acciones, key=lambda x: orden[x["nivel"]]):
            st.markdown(f"{ICONOS[x['nivel']]} {x['texto']}")
    else:
        st.write("No hace falta tomar ninguna acción: todo está en orden para este horario.")
    datos_calculo = [x for x in r["recomendaciones"] if x["nivel"] == "info"]
    if datos_calculo:
        with st.expander("📊 Lo que dice el cálculo"):
            for x in datos_calculo:
                st.markdown(f"{ICONOS['info']} {x['texto']}")

    # --- Gráficas
    st.subheader("📊 ¿Cuántas ventanillas hacen falta?")
    col_a, col_b = st.columns(2)
    with col_a:
        st.plotly_chart(figura_capacidad(r), key="asistente_capacidad")
        st.markdown("💡 **Qué indica:** Cada barra muestra cuántos usuarios se podrían atender con ese número de "
                    "ventanillas. La línea naranja son los usuarios que hay que atender: las barras **verdes** son "
                    "las que alcanzan con holgura (lo recomendable) y las **rosas** se quedan cortas. El borde "
                    "negro marca cuántas ventanillas tienes hoy.")
    with col_b:
        st.plotly_chart(figura_espera(r), key="asistente_espera")
        st.markdown("💡 **Qué indica:** Muestra cuánto esperaría la gente con cada número de ventanillas. Si el "
                    "punto queda por debajo de la línea naranja, la espera es aceptable. Una **X roja** significa "
                    "que con ese número de ventanillas la fila crece sin control.")

    # --- Otros puntos a mejorar (según la encuesta)
    st.subheader("🔧 Otros puntos que se pueden mejorar")
    if df is None:
        st.info("Carga la encuesta en el paso 1️⃣ para ver también qué otros puntos mejorar según lo que dicen "
                "los usuarios.")
    else:
        consejos = consejos_encuesta(df)
        if consejos:
            st.caption("Esto es lo que más mencionan los usuarios en la encuesta. Atenderlo también facilita el "
                       "trabajo en ventanilla.")
            for c in consejos:
                st.markdown(f"**{c['tema']}:** {c['texto']} ({c['personas']} personas, {c['porcentaje']:.0f} %)  \n"
                            f"👉 {c['accion']}")
        else:
            st.write("En la encuesta no se mencionan problemas ni mejoras pendientes.")

    with st.expander("📋 Resumen para copiar"):
        st.code(resumen_texto(plan["fecha"], plan["h_ini"], plan["h_fin"], r), language=None)

    st.caption("Es una estimación para apoyar la decisión del personal responsable, no una orden. Supone que los "
               "usuarios llegan al azar: si llegan con cita a horas fijas, la espera real suele ser menor.")


def pagina_asistente():
    st.title("3️⃣  Asistente de ventanillas")

    with st.container(border=True):
        st.markdown(
            "### ¿Qué es esta sección?\n"
            "Es una ayuda para decidir **cuántas ventanillas conviene tener abiertas**. Tú escribes cuántos "
            "trabajadores hay, cuántas ventanillas están abiertas, cuántos usuarios hay que atender, la fecha y "
            "el horario.\n\n"
            "### ¿Para qué sirve?\n"
            "El sistema calcula si las ventanillas alcanzan o si se va a formar una fila larga. Te avisa si "
            "necesitas **abrir más ventanillas** y te sugiere **qué otros puntos mejorar** para que el trabajo sea "
            "más fácil.\n\n"
            "### ¿Qué tengo que hacer?\n"
            "1. Llena los datos de abajo.\n"
            "2. Pulsa **🔍 Evaluar**.\n"
            "3. Mira el semáforo (🟢 todo bien · 🟡 carga alta · 🔴 hacen falta más ventanillas) y las acciones "
            "sugeridas."
        )

    df = st.session_state.get("df")
    df_op = st.session_state.get("df_op")
    t_encuesta = tiempo_atencion_encuesta(df) if df is not None else None
    t_inicial = round(t_encuesta * 2) / 2 if t_encuesta else 15.0

    with st.form("formulario_asistente"):
        st.subheader("Datos de la jornada")
        c1, c2, c3 = st.columns(3)
        fecha = c1.date_input("Fecha", value=date.today(), format="DD/MM/YYYY")
        h_ini = c2.time_input("Hora de inicio", value=time(9, 0), step=900)
        h_fin = c3.time_input("Hora de fin", value=time(11, 0), step=900)

        c4, c5, c6 = st.columns(3)
        trabajadores = c4.number_input("Trabajadores disponibles", min_value=0, max_value=200, value=4, step=1,
                                       help="Personas que pueden atender hoy en ese horario.")
        ventanillas = c5.number_input("Ventanillas abiertas", min_value=0, max_value=200, value=3, step=1,
                                      help="Ventanillas que están abiertas (o que abrirán) en ese horario.")
        usuarios = c6.number_input("Usuarios por atender", min_value=0, max_value=5000, value=30, step=1,
                                   help="Citas programadas más los usuarios que esperas sin cita, en ese horario.")

        with st.expander("⚙️ Ajustes (opcional)"):
            a1, a2 = st.columns(2)
            minutos = a1.number_input("Minutos que tarda atender a una persona", min_value=1.0, max_value=180.0,
                                      value=float(t_inicial), step=0.5, key=f"minutos_{t_inicial}",
                                      help="Si cargaste la encuesta, se calcula con lo que respondieron los usuarios.")
            espera_max = a2.number_input("Espera máxima aceptable (minutos)", min_value=5, max_value=240, value=30,
                                         step=5, help="Es un valor de partida. Conviene acordarlo con los "
                                                      "responsables de la oficina.")
            a3, a4 = st.columns(2)
            ocupacion = a3.slider("Uso máximo recomendado de las ventanillas (%)", 50, 100, 85, 5,
                                  help="Arriba de este porcentaje se considera que las ventanillas están casi "
                                       "saturadas.")
            totales = a4.number_input("Ventanillas que existen en la oficina (0 = no sé)", min_value=0,
                                      max_value=200, value=0, step=1,
                                      help="Si lo indicas, el sistema no recomendará más ventanillas de las que hay.")
            if t_encuesta:
                st.caption(f"El tiempo por atención se calculó con la encuesta: {t_encuesta:.1f} minutos en promedio.")
            else:
                st.caption("Todavía no hay encuesta cargada: se usan 15 minutos por atención como valor inicial.")

        enviado = st.form_submit_button("🔍 Evaluar", type="primary")

    if enviado:
        horas = _horas(h_fin) - _horas(h_ini)
        if horas <= 0:
            st.error("La hora de fin debe ser posterior a la hora de inicio.")
        else:
            historico = demanda_historica(df_op, fecha, _horas(h_ini), _horas(h_fin)) if df_op is not None else None
            resultado = evaluar(trabajadores=int(trabajadores), ventanillas=int(ventanillas), usuarios=int(usuarios),
                                horas=horas, minutos_atencion=float(minutos), espera_max=float(espera_max),
                                ocupacion_max=ocupacion / 100, ventanillas_totales=int(totales) or None,
                                historico=historico)
            st.session_state["plan"] = {"fecha": fecha, "h_ini": _horas(h_ini), "h_fin": _horas(h_fin),
                                        "resultado": resultado}

    plan = st.session_state.get("plan")
    if plan:
        mostrar_plan(plan, df)
    else:
        st.info("Llena los datos y pulsa **🔍 Evaluar** para ver la recomendación.")