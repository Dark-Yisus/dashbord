"""Sistema de gestión de pasaportes.

Ejecutar con:  python -m streamlit run app.py

Tres pasos:  1) Cargar información   2) Ver resultados (gráficas con su explicación)
             3) Asistente de ventanillas (¿hacen falta más ventanillas?).
Todos los cálculos (matrices, estadística, álgebra lineal y cálculo diferencial) se hacen por dentro.
"""
import io
from datetime import datetime

import pandas as pd
import streamlit as st

from datos import fuentes
from datos.columnas import buscar_columna, es_operativo
from datos.estadistica import margen_error, tamano_muestra
from datos.graficas import graficas_encuesta, graficas_operativas, indicadores
from pagina_asistente import pagina_asistente

# Enlace de Google Sheets publicado como Excel (el que ya veníamos usando)
URL_GOOGLE = ("https://docs.google.com/spreadsheets/d/e/2PACX-1vSyXB9ZEtP-QyugRFqkFpzi3Ca7hSxX_UxHXiUkivcv_O8SDNvuiUbYHAH42BY_3WbHw_lZrj0y_nPM/pub?output=xlsx")
INTERVALO = 30  # segundos entre lecturas automáticas del enlace

st.set_page_config(page_title="Sistema de gestión de pasaportes", page_icon="🛂", layout="wide")


# ----------------------------------------------------------------------------
# Estado compartido
#   "df"    -> encuesta           | "df_op" -> registros de atención
# ----------------------------------------------------------------------------
def guardar(df, origen):
    """Guarda la tabla donde corresponde según su formato."""
    if es_operativo(df):
        st.session_state["df_op"], st.session_state["origen_op"] = df, origen
    else:
        st.session_state["df"], st.session_state["origen"] = df, origen


def hay_datos():
    return st.session_state.get("df") is not None


@st.cache_data(show_spinner="Leyendo el PDF...")
def tablas_pdf_en_cache(contenido):
    return fuentes.tablas_pdf(io.BytesIO(contenido))


@st.cache_data(show_spinner=False)
def texto_pdf_en_cache(contenido):
    return fuentes.texto_pdf(io.BytesIO(contenido))


def hay_datos_simulados(df_op):
    columna = buscar_columna(df_op, "origen")
    if columna is None:
        return False
    return df_op[columna].astype(str).str.lower().str.contains("sint|simul").any()


# ----------------------------------------------------------------------------
# Barra lateral
# ----------------------------------------------------------------------------
PAGINAS = ["1️⃣  Cargar información", "2️⃣  Ver resultados", "3️⃣  Asistente de ventanillas"]

with st.sidebar:
    st.title("🛂 Pasaportes")
    st.caption("Sistema de apoyo para conocer la espera, la demanda y la satisfacción de los usuarios.")
    pagina = st.radio("¿Qué quieres hacer?", PAGINAS)
    st.divider()
    st.markdown("**Información cargada**")
    if hay_datos():
        st.success(f"Encuesta: {len(st.session_state['df'])} respuestas")
    else:
        st.info("Encuesta: sin cargar")
    if st.session_state.get("df_op") is not None:
        st.success(f"Registros de atención: {len(st.session_state['df_op'])} filas")
    else:
        st.info("Registros de atención: sin cargar (opcional)")
    if hay_datos() or st.session_state.get("df_op") is not None:
        if st.button("Quitar la información cargada"):
            for clave in ("df", "origen", "df_op", "origen_op"):
                st.session_state.pop(clave, None)
            st.rerun()


# ============================================================================
# PASO 1: CARGAR INFORMACIÓN
# ============================================================================
def pagina_cargar():
    st.title("1️⃣  Cargar información")

    with st.container(border=True):
        st.markdown(
            "### ¿Qué es esta sección?\n"
            "Es el **punto de partida** del sistema: aquí le indicas de dónde tomar la información de las "
            "encuestas a los usuarios y, si la tienes, de los registros de atención de la oficina.\n\n"
            "### ¿Para qué sirve?\n"
            "Con esa información el sistema **hace todos los cálculos por sí solo** (porcentajes de "
            "satisfacción, tiempos de espera, horas con más demanda, etc.) y los convierte en gráficas fáciles "
            "de leer en el paso **2️⃣ Ver resultados**.\n\n"
            "### ¿Qué tengo que hacer?\n"
            "1. Elige abajo **una forma de cargar** la información (la más común es *Excel*).\n"
            "2. Pulsa el botón de cargar.\n"
            "3. Cuando veas la marca ✅, ve a **2️⃣ Ver resultados** en el menú de la izquierda."
        )

    # --- Lo que ya está cargado
    col_a, col_b = st.columns(2)
    with col_a:
        if hay_datos():
            st.success(f"✅ **Encuesta cargada:** {len(st.session_state['df'])} respuestas\n\n"
                       f"Fuente: {st.session_state['origen']}")
        else:
            st.warning("⏳ **Encuesta:** todavía no se ha cargado")
    with col_b:
        if st.session_state.get("df_op") is not None:
            st.success(f"✅ **Registros de atención cargados:** {len(st.session_state['df_op'])} filas\n\n"
                       f"Fuente: {st.session_state['origen_op']}")
        else:
            st.info("➖ **Registros de atención:** sin cargar (es opcional)")

    with st.expander("ℹ️ ¿Qué información puedo cargar?"):
        st.markdown(
            "**📋 La encuesta de satisfacción** (obligatoria). Son las respuestas de los usuarios, por ejemplo "
            "las que se reúnen con Google Forms. Con ella el sistema muestra la satisfacción, los tiempos de "
            "espera y lo que los usuarios piden mejorar.\n\n"
            "**🕒 Los registros de atención** (opcional). Son los datos de la oficina, una fila por cada hora "
            "de atención, con cuántos usuarios llegaron y cuánto se esperó. Con ellos el sistema también "
            "muestra a qué hora hay más demanda y cuánto sube la espera cuando llega más gente. "
            "Deben tener estas columnas:"
        )
        st.dataframe(pd.DataFrame({
            "Fecha": ["2026-11-02", "2026-11-02"], "Hora": [9, 10], "Llegadas": [8, 15],
            "Atendidos": [7, 14], "Espera_min": [26.0, 31.8], "Origen": ["real", "real"],
        }), hide_index=True)
        st.caption("«Espera_min» va en minutos. «Origen» es opcional (real o simulado). "
                   "El sistema reconoce solo si el archivo es una encuesta o son registros de atención.")

    st.subheader("Elige cómo cargar la información")
    tab_excel, tab_csv, tab_pdf, tab_sql = st.tabs(
        ["📗 Excel", "📄 CSV", "📕 PDF", "🗄️ Base de datos"]
    )

    # ---------------------------- Excel ----------------------------
    with tab_excel:
        st.caption("Úsalo si la información está en un archivo de Excel o en un enlace de Google Sheets "
                   "(donde Google Forms guarda las respuestas). Es la forma más común.")
        origen_excel = st.radio("¿De dónde viene la información?",
                                ["Un archivo de mi computadora", "Un enlace de Google Sheets (se puede actualizar solo)"],
                                horizontal=True)

        if origen_excel.startswith("Un archivo"):
            archivo = st.file_uploader("Selecciona el archivo de Excel", type=["xlsx", "xlsm"], key="excel")
            if archivo is not None:
                try:
                    hoja = st.selectbox("Hoja del archivo", fuentes.hojas_excel(archivo))
                    if st.button("📥 Cargar este archivo", key="cargar_excel"):
                        guardar(fuentes.cargar_excel(archivo, hoja), f"Excel · {archivo.name}")
                        st.rerun()
                except Exception as error:
                    st.error(f"No se pudo leer el Excel: {error}")
        else:
            url_google = st.text_input("Enlace publicado de Google Sheets (.xlsx)", value=URL_GOOGLE)
            automatico = st.checkbox(f"Actualizar solo cada {INTERVALO} segundos (para ver respuestas nuevas)")

            def leer_enlace():
                try:
                    df = fuentes.cargar_excel_url(url_google)
                except Exception as error:
                    st.error(f"No se pudo leer el enlace: {error}")
                    return
                anterior = st.session_state.get("df")
                origen = st.session_state.get("origen")
                if anterior is None or origen != "Google Sheets" or not df.equals(anterior):
                    guardar(df, "Google Sheets")
                    st.rerun()   # vuelve a dibujar la página con los datos nuevos
                st.caption(f"Última lectura: {datetime.now():%H:%M:%S} · {len(df)} respuestas")

            if automatico:
                st.fragment(leer_enlace, run_every=INTERVALO)()
            elif st.button("📥 Leer el enlace ahora", key="leer_enlace"):
                leer_enlace()

    # ---------------------------- CSV ----------------------------
    with tab_csv:
        st.caption("Úsalo si la información está en un archivo CSV (un archivo de texto con los datos separados "
                   "por comas o punto y coma).")
        archivo_csv = st.file_uploader("Selecciona el archivo CSV", type=["csv", "txt"], key="csv")
        if archivo_csv is not None and st.button("📥 Cargar este archivo", key="cargar_csv"):
            try:
                guardar(fuentes.cargar_csv(archivo_csv), f"CSV · {archivo_csv.name}")
                st.rerun()
            except Exception as error:
                st.error(f"No se pudo leer el CSV: {error}")

    # ---------------------------- PDF ----------------------------
    with tab_pdf:
        st.caption("Úsalo si la información viene como una tabla dentro de un PDF. El sistema busca las tablas "
                   "y tú eliges cuál usar.")
        archivo_pdf = st.file_uploader("Selecciona el archivo PDF", type=["pdf"], key="pdf")
        if archivo_pdf is not None:
            try:
                encontradas = tablas_pdf_en_cache(archivo_pdf.getvalue())
                if not encontradas:
                    st.warning("No se encontraron tablas en este PDF.")
                    with st.expander("Ver el texto del PDF"):
                        st.text(texto_pdf_en_cache(archivo_pdf.getvalue()))
                else:
                    etiquetas = [f"Página {t['pagina']} · tabla {t['numero']} "
                                 f"({len(t['df'])} filas × {t['df'].shape[1]} columnas)" for t in encontradas]
                    elegida = st.selectbox("Tabla que quieres usar", range(len(etiquetas)),
                                           format_func=lambda i: etiquetas[i])
                    st.dataframe(encontradas[elegida]["df"])
                    if st.button("📥 Usar esta tabla", key="usar_pdf"):
                        guardar(encontradas[elegida]["df"], f"PDF · {archivo_pdf.name}")
                        st.rerun()
            except Exception as error:
                st.error(f"No se pudo leer el PDF: {error}")

    # ---------------------------- Base de datos SQL ----------------------------
    with tab_sql:
        st.caption("Úsalo si la información está guardada en una base de datos (SQL). Normalmente lo configura "
                   "el área de sistemas.")
        url_sql = st.text_input(
            "Dirección de la base de datos", value=fuentes.URL_SQL_EJEMPLO,
            help="SQLite no necesita servidor. Para PostgreSQL, MySQL o SQL Server usa el formato de ejemplo "
                 "de datos/fuentes.py.",
        )

        if st.button("🔌 Conectar y ver las tablas", key="conectar_sql"):
            try:
                st.session_state["tablas_sql"] = fuentes.listar_tablas(url_sql)
                if not st.session_state["tablas_sql"]:
                    st.warning("La base está vacía. Puedes guardar en ella la información cargada "
                               "(en «Opciones avanzadas»).")
            except Exception as error:
                st.session_state["tablas_sql"] = []
                st.error(f"No se pudo conectar: {error}")

        tablas = st.session_state.get("tablas_sql", [])
        modo_sql = st.radio("¿Qué quieres leer?", ["Una tabla completa", "El resultado de una consulta (SELECT)"],
                            horizontal=True)

        if modo_sql.startswith("Una tabla"):
            tabla = st.selectbox("Tabla", tablas, disabled=not tablas)
            if st.button("📥 Cargar esta tabla", disabled=not tablas, key="leer_tabla"):
                try:
                    guardar(fuentes.cargar_sql(url_sql, tabla=tabla), f"Base de datos · {tabla}")
                    st.rerun()
                except Exception as error:
                    st.error(f"No se pudo leer la tabla: {error}")
        else:
            consulta = st.text_area("Consulta", placeholder="SELECT * FROM encuesta")
            if st.button("📥 Ejecutar y cargar", key="ejecutar_consulta"):
                try:
                    guardar(fuentes.cargar_sql(url_sql, consulta=consulta), "Base de datos · consulta")
                    st.rerun()
                except Exception as error:
                    st.error(f"No se pudo ejecutar: {error}")

        disponibles = {}
        if hay_datos():
            disponibles["Encuesta"] = ("df", "encuesta")
        if st.session_state.get("df_op") is not None:
            disponibles["Registros de atención"] = ("df_op", "registros_operativos")
        if disponibles:
            with st.expander("⚙️ Opciones avanzadas: guardar la información cargada en esta base de datos"):
                col_a, col_b, col_c = st.columns(3)
                que_guardar = col_a.selectbox("Qué guardar", list(disponibles))
                nombre_tabla = col_b.text_input("Nombre de la tabla", value=disponibles[que_guardar][1],
                                                key=f"nombre_{que_guardar}")
                modo_guardar = col_c.radio("Si la tabla ya existe", ["Reemplazar", "Agregar filas"])
                if st.button("💾 Guardar en la base de datos"):
                    try:
                        fuentes.guardar_en_sql(
                            st.session_state[disponibles[que_guardar][0]], url_sql, nombre_tabla,
                            modo="replace" if modo_guardar == "Reemplazar" else "append",
                        )
                        st.success(f"Guardado en la tabla «{nombre_tabla}».")
                        st.session_state["tablas_sql"] = fuentes.listar_tablas(url_sql)
                    except Exception as error:
                        st.error(f"No se pudo guardar: {error}")


# ============================================================================
# PASO 2: VER RESULTADOS
# ============================================================================
def mostrar_grafica(grafica, clave):
    """Una gráfica con su explicación debajo."""
    st.plotly_chart(grafica["figura"], key=clave)
    st.markdown(f"💡 **Qué indica:** {grafica['explicacion']}")
    if grafica.get("resultado"):
        st.success(f"📝 **En palabras:** {grafica['resultado']}")


def mostrar_en_filas(graficas, prefijo):
    """Las gráficas de dos en dos; las marcadas como anchas, a todo lo ancho."""
    pendientes = []

    def vaciar():
        for i in range(0, len(pendientes), 2):
            columnas = st.columns(2)
            for columna, (clave, grafica) in zip(columnas, pendientes[i:i + 2]):
                with columna:
                    mostrar_grafica(grafica, clave)
        pendientes.clear()

    for i, grafica in enumerate(graficas):
        clave = f"{prefijo}_{i}"
        if grafica.get("ancho_completo"):
            vaciar()
            mostrar_grafica(grafica, clave)
        else:
            pendientes.append((clave, grafica))
    vaciar()


def pagina_resultados():
    st.title("2️⃣  Resultados")
    df = st.session_state.get("df")
    if df is None:
        st.warning("Todavía no hay información. Ve al paso **1️⃣ Cargar información** y carga la encuesta.")
        return

    try:
        todas = graficas_encuesta(df)
    except ValueError as error:
        st.warning(f"No se pueden mostrar los resultados: {error}")
        return

    st.write("Aquí puedes ver cómo va el servicio. **Debajo de cada gráfica hay una explicación** de lo que "
             "significa. Pasa el cursor sobre las barras para ver los números exactos.")

    # --- Resumen rápido
    ayudas = {
        "Satisfechos o muy satisfechos": "Porcentaje de usuarios que quedaron satisfechos o muy satisfechos con la atención.",
        "Consideran razonable la espera": "Porcentaje de usuarios que sintieron que la espera fue justa.",
        "Organización buena o mejor": "Porcentaje de usuarios que calificaron las filas y turnos como buenos, muy buenos o excelentes.",
    }
    for columna, (nombre, valor) in zip(st.columns(3), indicadores(df).items()):
        columna.metric(nombre, "sin datos" if valor is None else f"{valor:.0f} %", help=ayudas[nombre])

    n = len(df)
    if n >= tamano_muestra():
        st.caption(f"📌 Los resultados se basan en **{n} respuestas**, suficientes para que sean confiables.")
    else:
        st.caption(f"📌 Los resultados se basan en **{n} respuestas**. Con esa cantidad, los porcentajes pueden "
                   f"variar unos ±{margen_error(n) * 100:.0f} puntos. Entre más respuestas se reúnan "
                   f"(lo recomendable son {tamano_muestra()}), más confiables serán.")

    tab_sat, tab_tiempos, tab_mejorar, tab_demanda = st.tabs(
        ["😊 Satisfacción", "⏱️ Tiempos", "🛠️ Qué mejorar", "📈 Demanda y espera"])

    with tab_sat:
        st.write("¿Qué tan contentos están los usuarios con la atención?")
        mostrar_en_filas([g for g in todas if g["grupo"] == "satisfaccion"], "sat")

    with tab_tiempos:
        st.write("¿Cuánto tiempo toma conseguir una cita, esperar y ser atendido?")
        mostrar_en_filas([g for g in todas if g["grupo"] == "tiempos"], "tiempos")

    with tab_mejorar:
        st.write("¿Qué problemas encuentran los usuarios y qué piden que se mejore? "
                 "Lo más urgente de atender aparece en **naranja**.")
        mostrar_en_filas([g for g in todas if g["grupo"] == "mejoras"], "mejoras")

    with tab_demanda:
        st.write("Estas gráficas usan **cálculos matemáticos que el sistema hace por sí solo**: una *línea de "
                 "tendencia* (muestra cómo se relacionan dos cosas) y una *curva por hora* (muestra cuándo "
                 "sube o baja la demanda). Cada una trae su explicación en palabras.")

        st.subheader("Con la encuesta")
        mostrar_en_filas([g for g in todas if g["grupo"] == "tendencias"], "tend_encuesta")

        st.subheader("Con los registros de atención")
        df_op = st.session_state.get("df_op")
        if df_op is None:
            st.info(
                "Estas gráficas se activan cuando cargas los **registros de atención** (paso 1️⃣, es opcional). "
                "Cuando estén cargados verás:\n\n"
                "- **¿Cuánto sube la espera cuando llegan más usuarios?** (línea de tendencia)\n"
                "- **¿Qué tan confiable es esa línea?**\n"
                "- **¿A qué hora llega más gente?** (demanda por hora)\n"
                "- **¿A qué hora se espera más?** (espera por hora)\n\n"
                "Sin esos registros no se pueden calcular, porque la encuesta no dice cuántas personas llegaron "
                "en cada hora."
            )
        else:
            if hay_datos_simulados(df_op):
                st.warning("Estos registros incluyen datos **simulados**: sirven para probar el sistema, "
                           "no representan la oficina real.")
            operativas, avisos = graficas_operativas(df_op)
            for aviso in avisos:
                st.warning(aviso)
            mostrar_en_filas(operativas, "tend_oper")


# ----------------------------------------------------------------------------
# Navegación
# ----------------------------------------------------------------------------
if pagina == PAGINAS[0]:
    pagina_cargar()
elif pagina == PAGINAS[1]:
    pagina_resultados()
else:
    pagina_asistente()