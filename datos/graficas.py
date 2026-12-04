"""Gráficas INTERACTIVAS (Plotly), cada una con su explicación en lenguaje sencillo.

Pasa el cursor para ver los valores, acerca con el mouse y haz clic en la leyenda para
ocultar o mostrar series.

  graficas_encuesta(df)       -> gráficas que salen de la encuesta
  graficas_operativas(df_op)  -> gráficas de tendencia (álgebra) y de demanda (cálculo),
                                 que salen de los registros de atención por hora

Cada gráfica es un diccionario: grupo, titulo, explicacion, resultado (opcional), figura.
"""
import textwrap

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.colors import sample_colorscale
from plotly.subplots import make_subplots

from .algebra import minimos_cuadrados, preparar_modelo
from .calculo import analizar_funcion, serie_por_hora
from .codificacion import normalizar_texto
from .columnas import hora_texto
from .tiempos import CONVERSION, convertir_a_minutos

# ----------------------------------------------------------------------------
# Opciones de respuesta, de menor a mayor
# ----------------------------------------------------------------------------
SATISFACCION = ["Muy insatisfecho", "Insatisfecho", "Ni satisfecho ni insatisfecho",
                "Satisfecho", "Muy satisfecho"]
ORGANIZACION = ["Mala", "Regular", "Buena", "Muy buena", "Excelente"]
RAZONABLE = ["No", "Parcialmente", "Sí"]
VISITAS = ["No, lo resolví en una sola visita", "Sí, acudí dos veces", "Todavía no termino el trámite"]
MEJORAS = ["Proporcionar información más clara sobre los requisitos",
           "Mejorar la distribución del personal de atención",
           "Reducir los tiempos de espera",
           "Mejorar el funcionamiento del sistema de citas",
           "Mejorar la organización de filas y turnos",
           "Aumentar la disponibilidad de citas"]
PROBLEMAS = ["No experimenté problemas", "Filas largas", "Fallas en los sistemas",
             "Falta de información clara", "Tuve que regresar otro día",
             "Retrasos en la atención", "Documentación incompleta o incorrecta"]
DIFICULTADES = ["No tuve dificultades", "No había fechas disponibles",
                "No sabía qué pasos debía seguir", "Encontré información confusa",
                "La página de citas presentó fallas"]

# Posición de cada pregunta en el formulario
P_DIFICULTADES, P_CITA, P_ESPERA, P_ATENCION, P_TOTAL, P_HORARIO = 4, 5, 7, 8, 9, 10
P_VISITAS, P_PROBLEMAS, P_ORGANIZACION, P_SATISFACCION, P_RAZONABLE, P_MEJORA = 11, 12, 13, 14, 15, 16

# Variantes de escritura conocidas en el formulario
ALIAS = {"exelente": "excelente", "opcion no experimente problemas": "no experimente problemas"}

AZUL, ROJO, VERDE, NARANJA, GRIS = "#2b7bba", "#d62728", "#2ca02c", "#e07b00", "#9db4c8"


def clave_categoria(texto):
    clave = normalizar_texto(texto)
    return ALIAS.get(clave, clave)


def _categorias_tiempo(pos):
    """Opciones de una pregunta de tiempo, en orden (salen de datos/tiempos.py)."""
    return list(CONVERSION[pos][2])


def _colores(n, escala):
    """Rojo -> verde si es una escala de valoración; azul si es solo conteo."""
    if escala:
        return sample_colorscale("RdYlGn", list(np.linspace(0.12, 0.88, n)))
    return [AZUL] * n


def _etiqueta(texto, ancho=14):
    """Parte un texto largo en varias líneas (HTML) para el eje."""
    return textwrap.fill(texto, ancho).replace("\n", "<br>")


def contar(df, pos, categorias):
    """Cuántas respuestas hay en cada categoría (en el orden dado)."""
    conteo = df.iloc[:, pos].map(clave_categoria).value_counts()
    return [int(conteo.get(clave_categoria(c), 0)) for c in categorias]


def _formato(fig, titulo, n=None, altura=400):
    texto = titulo if n is None else f"{titulo} (n={n})"
    fig.update_layout(
        title=dict(text=f"<b>{texto}</b>", x=0.02, font=dict(size=15)),
        height=altura, template="plotly_white", hoverlabel=dict(font_size=13),
        margin=dict(l=50, r=20, t=70, b=50),
    )
    return fig


# ----------------------------------------------------------------------------
# Figuras de la encuesta
# ----------------------------------------------------------------------------
def figura_frecuencias(df, pos, titulo, categorias, escala=False):
    """Barras: cuántas personas eligieron cada opción."""
    valores = contar(df, pos, categorias)
    n = sum(valores)
    porcentajes = [v / n if n else 0 for v in valores]
    etiquetas = [_etiqueta(c) for c in categorias]

    fig = go.Figure(go.Bar(
        x=etiquetas, y=valores, marker_color=_colores(len(categorias), escala),
        text=[f"{v} ({p:.0%})" for v, p in zip(valores, porcentajes)],
        textposition="outside", cliponaxis=False,
        customdata=list(zip(categorias, porcentajes)),
        hovertemplate="<b>%{customdata[0]}</b><br>%{y} personas (%{customdata[1]:.0%})<extra></extra>",
    ))
    fig.update_xaxes(categoryorder="array", categoryarray=etiquetas)
    fig.update_yaxes(title_text="Personas", range=[0, max(valores + [1]) * 1.2])
    return _formato(fig, titulo, n)


def figura_ranking(df, pos, titulo, categorias, neutras=()):
    """Barras horizontales ordenadas. La opción más elegida va arriba, en naranja (si hay empate se
    resaltan todas). Las opciones 'neutras', como «no tuve problemas», no se resaltan."""
    valores = contar(df, pos, categorias)
    n = sum(valores)
    orden = sorted(range(len(categorias)), key=lambda i: valores[i])   # la mayor queda arriba
    datos = [valores[i] for i in orden]
    nombres = [categorias[i] for i in orden]
    porcentajes = [v / n if n else 0 for v in datos]
    etiquetas = [_etiqueta(c, 30) for c in nombres]

    neutras = {clave_categoria(c) for c in neutras}
    candidatos = [i for i, nombre in enumerate(nombres)
                  if clave_categoria(nombre) not in neutras and datos[i] > 0]
    maximo = max((datos[i] for i in candidatos), default=None)
    colores = [GRIS if clave_categoria(nombre) in neutras else NARANJA if datos[i] == maximo else AZUL
               for i, nombre in enumerate(nombres)]

    fig = go.Figure(go.Bar(
        y=etiquetas, x=datos, orientation="h", marker_color=colores,
        text=[f"{v} ({p:.0%})" for v, p in zip(datos, porcentajes)],
        textposition="outside", cliponaxis=False,
        customdata=list(zip(nombres, porcentajes)),
        hovertemplate="<b>%{customdata[0]}</b><br>%{x} personas (%{customdata[1]:.0%})<extra></extra>",
    ))
    fig.update_yaxes(categoryorder="array", categoryarray=etiquetas)
    fig.update_xaxes(title_text="Personas", range=[0, max(datos + [1]) * 1.25])
    return _formato(fig, titulo, n, altura=430)


def figura_cruce(df, pos_x, cats_x, pos_y, cats_y, titulo):
    """Barras apiladas: cómo se reparte la satisfacción dentro de cada categoría de espera."""
    kx, ky = [clave_categoria(c) for c in cats_x], [clave_categoria(c) for c in cats_y]
    tabla = pd.crosstab(df.iloc[:, pos_x].map(clave_categoria), df.iloc[:, pos_y].map(clave_categoria))
    tabla = tabla.reindex(index=kx, columns=ky, fill_value=0)

    etiquetas = [_etiqueta(c) for c in cats_x]
    colores = _colores(len(cats_y), True)
    fig = go.Figure()
    for j, categoria in enumerate(cats_y):
        valores = tabla.iloc[:, j].to_numpy()
        if valores.sum() == 0:
            continue
        fig.add_trace(go.Bar(
            x=etiquetas, y=valores, name=categoria, marker_color=colores[j],
            customdata=cats_x,
            hovertemplate=f"<b>%{{customdata}}</b><br>{categoria}: %{{y}} personas<extra></extra>",
        ))
    fig.update_layout(barmode="stack", legend=dict(orientation="h", yanchor="top", y=-0.22, x=0,
                                                   title_text="Clic para ocultar: "))
    fig.update_xaxes(categoryorder="array", categoryarray=etiquetas, tickangle=0)
    fig.update_yaxes(title_text="Personas")
    _formato(fig, titulo, int(tabla.to_numpy().sum()))
    fig.update_layout(margin=dict(l=50, r=20, t=70, b=110))   # espacio para la leyenda de abajo
    return fig


# ----------------------------------------------------------------------------
# Figuras de tendencia (álgebra) y de demanda (cálculo)
# ----------------------------------------------------------------------------
def figura_ajuste(y, estimado, x=None, nombre_x="Usuarios que llegaron", nombre_y="Espera (min)",
                  conteos=None, titulo="Cada punto y su línea de tendencia"):
    """Con una variable: puntos + línea de tendencia (mínimos cuadrados).
    `conteos` hace más grande el punto cuando hay más personas en él."""
    y = np.asarray(y, dtype=float).ravel()
    estimado = np.asarray(estimado, dtype=float).ravel()
    x = np.asarray(x, dtype=float).ravel()
    orden = np.argsort(x)
    if conteos is None:
        tamano, extra = 9, ""
    else:
        conteos = np.asarray(conteos, dtype=float).ravel()
        tamano, extra = 8 + 7 * np.sqrt(conteos), "<br>%{customdata} personas"

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=x, y=y, mode="markers", name="Datos reales", customdata=conteos,
        marker=dict(color=AZUL, size=tamano, opacity=0.6, line=dict(color="white", width=1)),
        hovertemplate=f"{nombre_x}: %{{x}}<br>{nombre_y}: %{{y:.1f}}{extra}<extra></extra>"))
    fig.add_trace(go.Scatter(
        x=x[orden], y=estimado[orden], mode="lines", name="Línea de tendencia",
        line=dict(color=ROJO, width=3),
        hovertemplate=f"{nombre_x}: %{{x}}<br>Según la línea: %{{y:.1f}}<extra></extra>"))
    fig.update_xaxes(title_text=nombre_x)
    fig.update_yaxes(title_text=nombre_y)
    return _formato(fig, titulo)


def figura_residuos(estimado, residuos, titulo="Qué tan lejos queda cada dato de la línea"):
    """Diferencia entre cada dato real y la línea de tendencia."""
    fig = go.Figure(go.Scatter(
        x=np.asarray(estimado).ravel(), y=np.asarray(residuos).ravel(), mode="markers",
        marker=dict(color=AZUL, size=8, opacity=0.6),
        hovertemplate="Según la línea: %{x:.1f} min<br>Diferencia: %{y:.2f} min<extra></extra>"))
    fig.add_hline(y=0, line_dash="dash", line_color=ROJO)
    fig.update_xaxes(title_text="Espera según la línea (min)")
    fig.update_yaxes(title_text="Diferencia con el dato real (min)")
    return _formato(fig, titulo)


_TIPO_EXTREMO = {"Máximo local": "Punto más alto", "Mínimo local": "Punto más bajo"}


def figura_funcion(horas, valores, analisis, nombre_largo, unidad, titulo):
    """Arriba: promedio por hora y curva calculada, con su punto más alto/bajo.
    Abajo: si el valor está subiendo (verde) o bajando (rojo)."""
    P, dP = analisis["P"], analisis["dP"]
    t = np.linspace(horas.min(), horas.max(), 200)
    derivada = dP(t)

    fig = make_subplots(
        rows=2, cols=1, shared_xaxes=True, row_heights=[0.62, 0.38], vertical_spacing=0.12,
        subplot_titles=(f"{nombre_largo} promedio por hora y curva calculada",
                        f"¿La {nombre_largo.lower()} sube o baja? (verde: sube · rojo: baja)"))

    fig.add_trace(go.Scatter(
        x=horas, y=valores, mode="markers", name="Promedio real",
        marker=dict(color=AZUL, size=10), customdata=[hora_texto(h) for h in horas],
        hovertemplate="Hora %{customdata}<br>Promedio real: %{y:.1f}<extra></extra>"), row=1, col=1)
    fig.add_trace(go.Scatter(
        x=t, y=P(t), mode="lines", name="Curva calculada", line=dict(color=ROJO, width=3),
        hovertemplate="Hora %{x:.2f}<br>Según la curva: %{y:.1f}<extra></extra>"), row=1, col=1)
    for c in analisis["criticos"]:
        tipo = _TIPO_EXTREMO.get(c["Tipo"], c["Tipo"])
        fig.add_trace(go.Scatter(
            x=[c["t (horas)"]], y=[c["f(t)"]], mode="markers+text", name=tipo,
            marker=dict(symbol="star", size=18, color="gold", line=dict(color="black", width=1)),
            text=[f'{tipo}<br>{c["Hora (t)"]}'], textposition="top center",
            hovertemplate=f'<b>{tipo}</b><br>Hora: {c["Hora (t)"]}<br>Valor: {c["f(t)"]:.1f}<extra></extra>'),
            row=1, col=1)

    fig.add_trace(go.Scatter(x=t, y=np.where(derivada >= 0, derivada, 0), mode="none", fill="tozeroy",
                             fillcolor="rgba(44,160,44,0.18)", hoverinfo="skip", showlegend=False), row=2, col=1)
    fig.add_trace(go.Scatter(x=t, y=np.where(derivada < 0, derivada, 0), mode="none", fill="tozeroy",
                             fillcolor="rgba(214,39,40,0.18)", hoverinfo="skip", showlegend=False), row=2, col=1)
    fig.add_trace(go.Scatter(
        x=t, y=derivada, mode="lines", name="Cambio por hora", line=dict(color=VERDE, width=3),
        hovertemplate="Hora %{x:.2f}<br>Cambio: %{y:.2f} por hora<extra></extra>"), row=2, col=1)
    fig.add_hline(y=0, line_color="black", line_width=1, row=2, col=1)

    fig.update_xaxes(tickmode="array", tickvals=list(horas), ticktext=[hora_texto(h) for h in horas],
                     title_text="Hora del día", row=2, col=1)
    curva = P(t)
    bajo, alto = min(valores.min(), curva.min()), max(valores.max(), curva.max())
    margen = (alto - bajo) or 1
    fig.update_yaxes(title_text=unidad, range=[bajo - 0.1 * margen, alto + 0.35 * margen], row=1, col=1)
    fig.update_yaxes(title_text="Cambio por hora", row=2, col=1)
    return _formato(fig, titulo, altura=640)


# ----------------------------------------------------------------------------
# Lectura en palabras
# ----------------------------------------------------------------------------
def _confiabilidad(r2):
    """Qué tan bien sigue la línea a los datos, en palabras."""
    return "alta" if r2 >= 0.7 else "media" if r2 >= 0.4 else "baja"


def _minutos(valor):
    """3.4 -> '3 minutos'; 1 -> '1 minuto'; 0.2 -> 'menos de 1 minuto'."""
    valor = round(valor)
    return "menos de 1 minuto" if valor < 1 else "1 minuto" if valor == 1 else f"{valor} minutos"


def _grafica(grupo, titulo, explicacion, figura, resultado=None):
    return {"grupo": grupo, "titulo": titulo, "explicacion": explicacion,
            "resultado": resultado, "figura": figura}


# ----------------------------------------------------------------------------
# Gráficas de la encuesta
# ----------------------------------------------------------------------------
def graficas_encuesta(df):
    """Lista de gráficas que salen de la encuesta. Grupos: satisfaccion, tiempos, mejoras, tendencias."""
    if df.shape[1] <= P_MEJORA:
        raise ValueError(
            f"La tabla tiene {df.shape[1]} columnas y las gráficas necesitan al menos "
            f"{P_MEJORA + 1} (formato del formulario de la encuesta)."
        )
    espera = _categorias_tiempo(P_ESPERA)

    def frec(grupo, pos, titulo, cats, explicacion, escala=False):
        return _grafica(grupo, titulo, explicacion, figura_frecuencias(df, pos, titulo, cats, escala))

    def ranking(grupo, pos, titulo, cats, explicacion, neutras=()):
        return _grafica(grupo, titulo, explicacion, figura_ranking(df, pos, titulo, cats, neutras))

    t_cruce = "Satisfacción según el tiempo de espera"
    graficas = [
        # ----- Satisfacción
        frec("satisfaccion", P_SATISFACCION, "Satisfacción con la atención recibida", SATISFACCION,
             "Muestra cuántas personas quedaron satisfechas con la atención. Entre más altas estén las "
             "barras verdes, mejor está funcionando el servicio.", True),
        _grafica("satisfaccion", t_cruce,
                 "Cada columna es un tiempo de espera y sus colores muestran cómo opinaron las personas que "
                 "esperaron eso. Sirve para ver si esperar más hace que la gente quede menos satisfecha.",
                 figura_cruce(df, P_ESPERA, espera, P_SATISFACCION, SATISFACCION, t_cruce)),
        frec("satisfaccion", P_ORGANIZACION, "Organización de filas y turnos", ORGANIZACION,
             "Muestra cómo califican los usuarios el orden de las filas y los turnos. Si aparecen barras rojas "
             "o amarillas altas, hay que revisar cómo se organiza la atención.", True),
        frec("satisfaccion", P_RAZONABLE, "¿La espera les pareció razonable?", RAZONABLE,
             "Indica si la gente sintió que el tiempo que esperó fue justo. «No» y «Parcialmente» señalan "
             "que la espera les pareció larga.", True),
        # ----- Tiempos
        frec("tiempos", P_ESPERA, "Tiempo de espera antes de la atención", espera,
             "Cuánto esperaron las personas desde que llegaron hasta que las atendieron. Si hay muchas "
             "barras hacia la derecha, hay demasiada espera."),
        frec("tiempos", P_ATENCION, "Duración de la atención en ventanilla",
             _categorias_tiempo(P_ATENCION),
             "Cuánto tardó la atención una vez frente a la ventanilla. Ayuda a saber si los trámites son "
             "rápidos o si algo los está alargando."),
        frec("tiempos", P_TOTAL, "Tiempo total en la oficina", _categorias_tiempo(P_TOTAL),
             "Cuánto tiempo pasó cada persona en la oficina, sumando espera y atención. Es lo que realmente "
             "vive el usuario durante su visita."),
        frec("tiempos", P_CITA, "Tiempo para conseguir cita", _categorias_tiempo(P_CITA),
             "Cuánto tardaron los usuarios en conseguir su cita. Si muchos tardan semanas, faltan citas "
             "disponibles."),
        frec("tiempos", P_HORARIO, "Horario de la cita", _categorias_tiempo(P_HORARIO),
             "En qué horario fueron las citas. Muestra en qué horas llega más gente."),
        # ----- Qué mejorar
        ranking("mejoras", P_MEJORA, "¿Qué mejoraría del servicio?", MEJORAS,
                "Lo que los usuarios piden mejorar. La barra naranja es lo que más se pidió: es lo primero "
                "que conviene atender."),
        ranking("mejoras", P_PROBLEMAS, "Problemas durante la visita", PROBLEMAS,
                "Los problemas que encontraron los usuarios al acudir a la oficina. La barra naranja es el "
                "problema más común. La barra gris son quienes no tuvieron ningún problema.",
                neutras=["No experimenté problemas"]),
        ranking("mejoras", P_DIFICULTADES, "Dificultades al conseguir la cita", DIFICULTADES,
                "Los obstáculos que hubo para sacar la cita. La barra naranja es la dificultad más común. "
                "La barra gris son quienes no tuvieron dificultades.",
                neutras=["No tuve dificultades"]),
        frec("mejoras", P_VISITAS, "¿Cuántas veces tuvieron que acudir?", VISITAS,
             "Cuántas visitas necesitó la gente para terminar su trámite. Si muchos tuvieron que regresar, "
             "algo se está quedando incompleto en la primera visita."),
    ]

    # ----- Tendencia con la encuesta: ¿esperar más significa pasar más tiempo en la oficina?
    try:
        minutos = convertir_a_minutos(df)
        modelo = pd.DataFrame({"Total": minutos["Permanencia total (min)"],
                               "Espera": minutos["Espera (min)"]}).dropna()
        r = minimos_cuadrados(modelo, ["Espera"], objetivo="Total")
        b0, b1 = r["beta"].ravel()
        grupos = modelo.groupby(["Espera", "Total"]).size().reset_index(name="n")
        figura = figura_ajuste(
            grupos["Total"], b0 + b1 * grupos["Espera"], x=grupos["Espera"], conteos=grupos["n"],
            nombre_x="Espera (min)", nombre_y="Tiempo total en la oficina (min)",
            titulo="¿Esperar más significa pasar más tiempo en la oficina?")
        if r["r2"] < 0.1 or b1 <= 0:
            resultado = ("En esta encuesta no se aprecia una relación clara entre esperar más y pasar más "
                         "tiempo en la oficina (la línea casi no sube). Las respuestas son por rangos de "
                         "tiempo, así que esta tendencia es solo orientativa.")
        else:
            resultado = (f"Por cada 10 minutos más de espera, el tiempo total en la oficina aumenta unos "
                         f"{_minutos(10 * b1)}. Confiabilidad de la tendencia: {_confiabilidad(r['r2'])}. "
                         "Son estimaciones a partir de rangos de tiempo, no tiempos medidos con reloj.")
        graficas.append(_grafica(
            "tendencias", "¿Esperar más significa pasar más tiempo en la oficina?",
            "Cada burbuja es un grupo de personas (más grande = más personas). La línea roja es la tendencia "
            "que calcula el sistema: si sube, esperar más va acompañado de pasar más tiempo en la oficina; "
            "si está casi plana, no hay una relación clara.",
            figura, resultado))
    except ValueError:
        pass   # muy pocas respuestas para calcular la tendencia

    return graficas


# ----------------------------------------------------------------------------
# Gráficas de los registros de atención (tendencia y demanda por hora)
# ----------------------------------------------------------------------------
def graficas_operativas(df_op):
    """Devuelve (gráficas, avisos). Necesita registros por hora con llegadas y espera."""
    graficas, avisos = [], []

    # --- Álgebra: espera según usuarios que llegan (mínimos cuadrados)
    try:
        modelo, variables = preparar_modelo(df_op)
        r = minimos_cuadrados(modelo, variables)
        b0, b1 = r["beta"].ravel()
        llegadas = modelo["Usuarios_llegaron"]
        frase = (f"Por cada usuario más que llega en una hora, la espera {'aumenta' if b1 >= 0 else 'disminuye'} "
                 f"aproximadamente {abs(b1):.1f} minutos.")
        graficas.append(_grafica(
            "tendencias", "¿Cuánto sube la espera cuando llegan más usuarios?",
            "Cada punto es una hora de atención: cuántos usuarios llegaron y cuánto se esperó. La línea roja "
            "es la tendencia que calcula el sistema; entre más inclinada, más rápido crece la espera al llegar "
            "más gente.",
            figura_ajuste(modelo["Espera"], r["estimado"], x=llegadas),
            f"{frase} Confiabilidad de la tendencia: {_confiabilidad(r['r2'])}. Solo es válida entre "
            f"{int(llegadas.min())} y {int(llegadas.max())} usuarios por hora, que es lo que se ha medido."))
        graficas.append(_grafica(
            "tendencias", "¿Qué tan confiable es la línea de tendencia?",
            "Muestra qué tanto se aleja cada dato real de la línea (arriba o abajo del 0). Si los puntos se "
            "reparten parejo alrededor de la línea de 0 y sin formar curvas, la tendencia es confiable.",
            figura_residuos(r["estimado"], r["residuos"])))
        avisos += r["avisos"]
    except ValueError as error:
        avisos.append(f"No se pudo calcular la tendencia de la espera: {error}")

    # --- Cálculo: demanda y espera por hora (derivada, punto más alto y más bajo)
    configuraciones = [
        ("llegadas", "Demanda", "Usuarios por hora", "¿A qué hora llega más gente?",
         "La curva roja es el promedio de usuarios que llegan en cada hora. La estrella marca la hora de mayor "
         "demanda. La gráfica de abajo indica si la demanda va subiendo (verde) o bajando (rojo) en cada momento.",
         "La hora con más demanda es alrededor de las {t_max} (unos {v_max:.0f} usuarios por hora) y la de menos "
         "demanda, alrededor de las {t_min} (unos {v_min:.0f})."),
        ("espera", "Espera", "Espera (min)", "¿A qué hora se espera más?",
         "La curva roja es el promedio de espera en cada hora. La estrella marca la hora en que más se espera. "
         "La gráfica de abajo indica si la espera va subiendo (verde) o bajando (rojo) en cada momento.",
         "La espera es mayor alrededor de las {t_max} (unos {v_max:.0f} minutos) y menor alrededor de las "
         "{t_min} (unos {v_min:.0f} minutos)."),
    ]
    for variable, nombre, unidad, titulo, explicacion, plantilla in configuraciones:
        try:
            horas, valores = serie_por_hora(df_op, variable)
            analisis = analizar_funcion(horas, valores, 2)
            t_max, v_max = analisis["maximo"]
            t_min, v_min = analisis["minimo"]
            frase = plantilla.format(t_max=hora_texto(t_max), v_max=max(v_max, 0),
                                     t_min=hora_texto(t_min), v_min=max(v_min, 0))
            grafica = _grafica(
                "tendencias", titulo, explicacion,
                figura_funcion(horas, valores, analisis, nombre, unidad, titulo),
                f"{frase} Solo vale entre las {hora_texto(horas.min())} y las {hora_texto(horas.max())}, "
                f"que son las horas medidas.")
            grafica["ancho_completo"] = True   # son altas: se muestran a todo lo ancho
            graficas.append(grafica)
        except ValueError as error:
            avisos.append(f"No se pudo calcular «{titulo}»: {error}")

    return graficas, avisos


# ----------------------------------------------------------------------------
# Indicadores
# ----------------------------------------------------------------------------
def indicadores(df):
    """Porcentajes clave (los indicadores sugeridos en el plan). None si no hay datos."""
    def porcentaje(pos, categorias, buenas):
        conteo = dict(zip(categorias, contar(df, pos, categorias)))
        total = sum(conteo.values())
        return sum(conteo[c] for c in buenas) / total * 100 if total else None

    return {
        "Satisfechos o muy satisfechos": porcentaje(
            P_SATISFACCION, SATISFACCION, ["Satisfecho", "Muy satisfecho"]),
        "Consideran razonable la espera": porcentaje(P_RAZONABLE, RAZONABLE, ["Sí"]),
        "Organización buena o mejor": porcentaje(
            P_ORGANIZACION, ORGANIZACION, ["Buena", "Muy buena", "Excelente"]),
    }