"""ASISTENTE DE VENTANILLAS: ¿alcanzan las ventanillas abiertas para los usuarios que se esperan?

Usa un modelo de filas de espera (Erlang C, «M/M/c»), el estándar para dimensionar ventanillas:
    λ  usuarios que llegan por hora            μ  usuarios que atiende una ventanilla por hora (60 / minutos por atención)
    c  ventanillas con trabajador              ρ = λ / (c·μ)  ocupación de las ventanillas

Es una ESTIMACIÓN para apoyar la decisión del personal: supone que los usuarios llegan al azar. Si llegan con cita
a horas fijas, la espera real suele ser menor. Los límites (espera máxima aceptable y ocupación máxima) se pueden
ajustar y conviene acordarlos con los responsables de la oficina.
"""
import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from .columnas import buscar_columna, convertir_numero, hora_a_numero, hora_texto
from .graficas import (DIFICULTADES, MEJORAS, P_DIFICULTADES, P_MEJORA, P_PROBLEMAS, PROBLEMAS, contar)
from .tiempos import convertir_a_minutos

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]

AZUL, ROJO, VERDE, NARANJA, GRIS = "#2b7bba", "#d62728", "#2ca02c", "#e07b00", "#b0b7bf"


def _n(cantidad, singular, plural):
    """_n(1, 'ventanilla', 'ventanillas') -> '1 ventanilla';  _n(3, ...) -> '3 ventanillas'."""
    return f"{cantidad} {singular if cantidad == 1 else plural}"


def fecha_texto(fecha):
    """date(2026, 12, 2) -> 'miércoles 2 de diciembre de 2026'."""
    return f"{DIAS[fecha.weekday()]} {fecha.day} de {MESES[fecha.month - 1]} de {fecha.year}"


# ----------------------------------------------------------------------------
# Matemáticas de la fila de espera
# ----------------------------------------------------------------------------
def probabilidad_espera(c, a):
    """Erlang C: probabilidad de que un usuario tenga que esperar (c ventanillas, carga a = λ/μ)."""
    rho = a / c
    if rho >= 1:
        return 1.0
    b = 1.0                                  # Erlang B por recurrencia (numéricamente estable)
    for k in range(1, c + 1):
        b = a * b / (k + a * b)
    return b / (1 - rho * (1 - b))


def espera_estimada(c, lam, mu):
    """Minutos de espera promedio en la fila. None si la fila crece sin control (ρ ≥ 1)."""
    if c <= 0 or lam <= 0:
        return None if c <= 0 else 0.0
    a = lam / mu
    if a >= c:
        return None
    return probabilidad_espera(c, a) / (c * mu - lam) * 60


def ventanillas_necesarias(lam, mu, espera_max, ocupacion_max, tope=60):
    """Menor número de ventanillas que cumple la espera máxima y la ocupación máxima. None si pasa del tope."""
    if lam <= 0:
        return 0
    for c in range(1, tope + 1):
        if lam / (c * mu) > ocupacion_max:
            continue
        espera = espera_estimada(c, lam, mu)
        if espera is not None and espera <= espera_max:
            return c
    return None


# ----------------------------------------------------------------------------
# Datos de apoyo (encuesta y registros de atención)
# ----------------------------------------------------------------------------
def tiempo_atencion_encuesta(df):
    """Minutos promedio de atención en ventanilla según la encuesta (None si no se puede calcular)."""
    try:
        minutos = convertir_a_minutos(df)["Atención en ventanilla (min)"].dropna()
    except ValueError:
        return None
    return float(minutos.mean()) if len(minutos) else None


def demanda_historica(df_op, fecha, h_inicio, h_fin):
    """Usuarios por hora que suelen llegar en ese horario, según los registros de atención.
    Devuelve None si no hay registros utilizables."""
    col_hora, col_llegadas = buscar_columna(df_op, "hora"), buscar_columna(df_op, "llegadas")
    if col_hora is None or col_llegadas is None:
        return None
    datos = pd.DataFrame({"hora": hora_a_numero(df_op[col_hora]),
                          "llegadas": convertir_numero(df_op[col_llegadas])})
    col_fecha = buscar_columna(df_op, "fecha")
    datos["dia"] = pd.to_datetime(df_op[col_fecha], errors="coerce").dt.weekday if col_fecha else np.nan
    datos = datos.dropna(subset=["hora", "llegadas"])
    if datos.empty:
        return None

    en_horario = (datos["hora"] >= math.floor(h_inicio)) & (datos["hora"] < h_fin)
    mismo_dia = en_horario & (datos["dia"] == fecha.weekday())
    usar_dia = mismo_dia.sum() >= 3                      # basta con el mismo día de la semana si hay suficientes
    seleccion = datos[mismo_dia] if usar_dia else datos[en_horario]
    if seleccion.empty:
        return None

    por_hora = datos.groupby("hora")["llegadas"].mean()
    hora_pico = float(por_hora.idxmax())
    return {"promedio": float(seleccion["llegadas"].mean()), "registros": int(len(seleccion)),
            "mismo_dia": bool(usar_dia), "hora_pico": hora_pico,
            "incluye_pico": math.floor(h_inicio) <= hora_pico < h_fin}


ACCIONES_PROBLEMAS = {
    "Filas largas": "Usa números de turno y pon a una persona que oriente en la fila para agilizarla.",
    "Fallas en los sistemas": "Reporta las fallas al área de sistemas y ten un plan de respaldo (registro manual) "
                              "para no detener la atención.",
    "Falta de información clara": "Coloca letreros o folletos con los requisitos y los pasos del trámite en un "
                                  "lugar visible.",
    "Tuve que regresar otro día": "Revisa los documentos antes de pasar a ventanilla para que el trámite se "
                                  "concluya en una sola visita.",
    "Retrasos en la atención": "Revisa qué trámites tardan más y refuerza las ventanillas en las horas de mayor "
                               "demanda.",
    "Documentación incompleta o incorrecta": "Pon un módulo de revisión previa de documentos, antes de llegar a "
                                             "la ventanilla.",
}
ACCIONES_MEJORAS = {
    "Proporcionar información más clara sobre los requisitos": "Publica una guía sencilla de requisitos, en la "
                                                              "oficina y en la página de citas.",
    "Mejorar la distribución del personal de atención": "Ajusta cuántos trabajadores hay en cada horario según la "
                                                        "demanda (este asistente te ayuda con eso).",
    "Reducir los tiempos de espera": "Abre más ventanillas en las horas pico y reparte las citas de forma más "
                                     "pareja durante el día.",
    "Mejorar el funcionamiento del sistema de citas": "Reporta las fallas del sistema de citas y revisa que las "
                                                      "fechas se liberen a tiempo.",
    "Mejorar la organización de filas y turnos": "Usa turnos numerados y señala claramente dónde formarse "
                                                 "según el trámite.",
    "Aumentar la disponibilidad de citas": "Libera más citas en los horarios con poca demanda.",
}
ACCIONES_DIFICULTADES = {
    "No había fechas disponibles": "Libera más citas, sobre todo en los horarios con poca demanda.",
    "No sabía qué pasos debía seguir": "Explica el procedimiento paso a paso en la página de citas y en la oficina.",
    "Encontré información confusa": "Revisa y simplifica la información que se publica sobre el trámite.",
    "La página de citas presentó fallas": "Reporta las fallas de la página de citas al área de sistemas.",
}


def consejos_encuesta(df):
    """Los puntos que más mencionan los usuarios en la encuesta, con una acción sugerida."""
    consejos = []
    temas = ((P_PROBLEMAS, PROBLEMAS, ACCIONES_PROBLEMAS, "Problema más común", {"No experimenté problemas"}),
             (P_DIFICULTADES, DIFICULTADES, ACCIONES_DIFICULTADES, "Dificultad más común al sacar cita",
              {"No tuve dificultades"}),
             (P_MEJORA, MEJORAS, ACCIONES_MEJORAS, "Mejora que más piden", set()))
    for pos, categorias, acciones, tema, ignorar in temas:
        conteo = {c: n for c, n in zip(categorias, contar(df, pos, categorias)) if c not in ignorar and n > 0}
        if conteo:
            mejor = max(conteo, key=conteo.get)
            consejos.append({"tema": tema, "texto": mejor, "personas": conteo[mejor],
                             "porcentaje": conteo[mejor] / len(df) * 100, "accion": acciones[mejor]})
    return consejos


# ----------------------------------------------------------------------------
# Evaluación
# ----------------------------------------------------------------------------
def evaluar(trabajadores, ventanillas, usuarios, horas, minutos_atencion, espera_max=30.0,
            ocupacion_max=0.85, ventanillas_totales=None, historico=None):
    """Evalúa si alcanzan las ventanillas y devuelve el diagnóstico con recomendaciones en palabras."""
    mu = 60 / minutos_atencion                           # usuarios por hora que atiende una ventanilla
    lam = usuarios / horas                               # usuarios por hora que llegan
    efectivas = min(ventanillas, trabajadores)           # una ventanilla sin trabajador no atiende
    sin_personal = max(ventanillas - trabajadores, 0)
    trabajadores_libres = max(trabajadores - ventanillas, 0)
    capacidad = efectivas * mu * horas

    ocupacion = lam / (efectivas * mu) if efectivas else math.inf
    espera = espera_estimada(efectivas, lam, mu) if efectivas else None
    necesarias = ventanillas_necesarias(lam, mu, espera_max, ocupacion_max)
    tope_fisico = ventanillas_totales if ventanillas_totales else None
    fila_final = max(usuarios - capacidad, 0)

    # ----- Semáforo
    if usuarios == 0:
        estado, titulo = "verde", "No hay usuarios por atender en este horario"
    elif efectivas == 0:
        estado, titulo = "rojo", "No hay ninguna ventanilla atendiendo"
    elif ocupacion >= 1:
        estado, titulo = "rojo", "Las ventanillas no alcanzan: la fila va a crecer"
    elif espera > espera_max:
        estado, titulo = "rojo", (f"La espera estimada ({espera:.0f} min) pasa del máximo aceptable "
                                  f"({espera_max:.0f} min)")
    elif ocupacion > ocupacion_max:
        estado, titulo = "amarillo", "Carga alta: las ventanillas están casi al límite"
    else:
        estado, titulo = "verde", "Las ventanillas alcanzan para los usuarios esperados"

    # ----- Recomendaciones
    recomendaciones = []

    def agregar(nivel, texto):
        recomendaciones.append({"nivel": nivel, "texto": texto})

    if sin_personal:
        agregar("urgente", f"Hay **{_n(sin_personal, 'ventanilla abierta', 'ventanillas abiertas')} sin trabajador**. "
                           "Una ventanilla sin personal no atiende: asigna trabajadores o ciérrala.")

    if usuarios > 0 and necesarias is None:
        agregar("urgente", "La demanda ingresada es muy alta para el tiempo de atención indicado. "
                           "Revisa los datos que escribiste.")
    elif usuarios > 0 and necesarias > efectivas:
        if tope_fisico and necesarias > tope_fisico:
            abrir = max(tope_fisico - ventanillas, 0)
            if abrir:
                agregar("urgente", f"Abre **{_n(abrir, 'ventanilla', 'ventanillas')} más** (hasta usar las "
                                   f"{tope_fisico} que tiene la oficina).")
            agregar("urgente", f"Aun con todas las ventanillas abiertas no alcanzan: para este horario lo ideal "
                               f"serían **{necesarias}**. Considera pasar parte de las citas a horas con menos "
                               "demanda, ampliar el horario de atención o reducir el tiempo por trámite "
                               "(por ejemplo, con revisión previa de documentos).")
        else:
            faltan = necesarias - efectivas
            abrir = max(necesarias - ventanillas, 0)             # ventanillas que todavía no están abiertas
            if abrir:
                agregar("urgente", f"Abre **{_n(abrir, 'ventanilla', 'ventanillas')} más**: para este horario lo "
                                   f"ideal son **{necesarias}** ventanillas atendiendo.")
            else:
                agregar("urgente", f"Para este horario lo ideal son **{necesarias}** ventanillas atendiendo. "
                                   "Ya tienes suficientes abiertas: lo que falta es personal en ellas.")
            falta_personal = max(necesarias - trabajadores, 0)
            if falta_personal:
                agregar("urgente", f"Te faltan **{_n(falta_personal, 'trabajador', 'trabajadores')}** para "
                                   "atenderlas: pide apoyo o reasigna personal de otras áreas.")
            elif trabajadores_libres:
                asignar = min(trabajadores_libres, faltan)
                agregar("consejo", f"Ya tienes personal para hacerlo: pasa a ventanilla a "
                                   f"{_n(asignar, 'trabajador', 'trabajadores')} de los que hoy no están en una.")
    elif usuarios > 0 and necesarias is not None and trabajadores > necesarias and ocupacion < 0.4:
        sobrantes = trabajadores - max(necesarias, 1)
        agregar("consejo", f"Hay más ventanillas de las necesarias: con **{max(necesarias, 1)}** alcanzaría. "
                           f"{_n(sobrantes, 'trabajador', 'trabajadores')} más pueden orientar en la fila o revisar "
                           "documentos antes de la ventanilla.")
    elif trabajadores_libres:
        agregar("consejo", f"Tienes {_n(trabajadores_libres, 'trabajador', 'trabajadores')} sin ventanilla. Su apoyo "
                           "sirve para orientar en la fila o revisar documentos antes de la ventanilla.")

    if usuarios > 0 and ocupacion >= 1 and efectivas:
        extra = fila_final / (efectivas * mu) * 60
        agregar("info", f"Con las ventanillas actuales se atenderían unos **{capacidad:.0f} de {usuarios}** "
                        f"usuarios en este horario. Quedarían unos {fila_final:.0f} esperando al final "
                        f"(el último esperaría cerca de {extra:.0f} minutos más).")
    elif usuarios > 0 and espera is not None:
        agregar("info", f"La espera promedio estimada es de **{espera:.0f} minutos** y las ventanillas estarían "
                        f"ocupadas el {ocupacion * 100:.0f} % del tiempo.")

    if estado in ("rojo", "amarillo") and efectivas and minutos_atencion > 5:
        capacidad_mejor = efectivas * (60 / (minutos_atencion * 0.8)) * horas
        agregar("consejo", f"Otra forma de ayudar: si cada atención tardara 20 % menos ({minutos_atencion * 0.8:.0f} "
                           f"min en vez de {minutos_atencion:.0f}), las ventanillas atenderían unos "
                           f"{capacidad_mejor:.0f} usuarios en lugar de {capacidad:.0f}. Revisa qué trámites o pasos "
                           "alargan la atención (por ejemplo, documentos incompletos).")

    if historico:
        por_hora = usuarios / horas
        normal = historico["promedio"]
        origen = "los mismos días de la semana" if historico["mismo_dia"] else "todos los días"
        if normal > 0:
            cambio = por_hora / normal - 1
            if cambio > 0.25:
                agregar("aviso", f"Hoy esperas **{por_hora:.0f} usuarios por hora**, un {cambio * 100:.0f} % más de "
                                 f"lo normal en este horario (unos {normal:.0f}, según {historico['registros']} "
                                 f"registros de {origen}). Conviene reforzar la atención.")
            elif cambio < -0.25:
                agregar("info", f"Esperas {por_hora:.0f} usuarios por hora, un {abs(cambio) * 100:.0f} % menos de "
                                f"lo normal en este horario (unos {normal:.0f}). Es un horario tranquilo.")
            else:
                agregar("info", f"Esperas {por_hora:.0f} usuarios por hora, una carga normal para este horario "
                                f"(unos {normal:.0f}, según {historico['registros']} registros).")
        if historico["incluye_pico"]:
            agregar("aviso", f"Este horario incluye la **hora de mayor demanda** de los registros "
                             f"(alrededor de las {hora_texto(historico['hora_pico'])}).")

    return {
        "estado": estado, "titulo": titulo, "recomendaciones": recomendaciones, "mu": mu, "lam": lam,
        "horas": horas, "usuarios": usuarios, "efectivas": efectivas, "ventanillas": ventanillas,
        "trabajadores": trabajadores, "sin_personal": sin_personal, "trabajadores_libres": trabajadores_libres,
        "capacidad": capacidad, "ocupacion": ocupacion, "espera": espera, "necesarias": necesarias,
        "fila_final": fila_final, "espera_max": espera_max, "ocupacion_max": ocupacion_max,
        "tope_fisico": tope_fisico, "minutos_atencion": minutos_atencion,
    }


def resumen_texto(fecha, h_inicio, h_fin, resultado):
    """Texto corto para copiar y pegar en un reporte o mensaje."""
    r = resultado
    acciones = [x["texto"].replace("**", "") for x in r["recomendaciones"] if x["nivel"] in ("urgente", "consejo")]
    lineas = [f"{fecha_texto(fecha)} · {hora_texto(h_inicio)} a {hora_texto(h_fin)}",
              f"{r['trabajadores']} trabajadores · {r['ventanillas']} ventanillas abiertas · {r['usuarios']} usuarios por atender",
              f"Resultado: {r['titulo']}"]
    lineas += [f"- {a}" for a in acciones] or ["- Sin acciones necesarias."]
    return "\n".join(lineas)


# ----------------------------------------------------------------------------
# Gráficas
# ----------------------------------------------------------------------------
def _rango_ventanillas(r):
    tope = max(r["necesarias"] or 1, r["efectivas"], r["ventanillas"]) + 2
    tope = max(tope, 5)
    if r["tope_fisico"]:
        tope = max(r["tope_fisico"], r["efectivas"], 1)
    return list(range(1, min(tope, 20) + 1))


def _formato(fig, titulo):
    fig.update_layout(title=dict(text=f"<b>{titulo}</b>", x=0.02, font=dict(size=15)), height=400,
                      template="plotly_white", hoverlabel=dict(font_size=13), margin=dict(l=50, r=20, t=70, b=50))
    return fig


def figura_capacidad(r):
    """¿Cuántos usuarios se pueden atender con cada número de ventanillas?"""
    ventanillas = _rango_ventanillas(r)
    capacidad = [c * r["mu"] * r["horas"] for c in ventanillas]
    necesarias = r["necesarias"]
    colores = [VERDE if (necesarias is not None and c >= necesarias) else "#e8a0a0" for c in ventanillas]
    contorno = [3 if c == r["efectivas"] else 0 for c in ventanillas]

    fig = go.Figure(go.Bar(
        x=[str(c) for c in ventanillas], y=capacidad, marker_color=colores,
        marker_line=dict(color="black", width=contorno),
        text=[f"{x:.0f}" for x in capacidad], textposition="outside", cliponaxis=False,
        hovertemplate="Con %{x} ventanilla(s) se pueden atender unos %{y:.0f} usuarios<extra></extra>"))
    fig.add_hline(y=r["usuarios"], line_dash="dash", line_color=NARANJA, line_width=3,
                  annotation_text=f"Usuarios por atender: {r['usuarios']}", annotation_position="top left",
                  annotation_font_color=NARANJA)
    fig.update_xaxes(title_text="Número de ventanillas atendiendo")
    fig.update_yaxes(title_text="Usuarios que se pueden atender",
                     range=[0, max(capacidad + [r["usuarios"]]) * 1.25 or 1])
    return _formato(fig, "¿Cuántos usuarios se pueden atender?")


def figura_espera(r):
    """¿Cuánto se esperaría con cada número de ventanillas?"""
    ventanillas = _rango_ventanillas(r)
    esperas = [espera_estimada(c, r["lam"], r["mu"]) if r["usuarios"] > 0 else 0.0 for c in ventanillas]
    finitas = [e for e in esperas if e is not None]
    techo = max(finitas + [r["espera_max"]]) * 1.3

    fig = go.Figure()
    x_ok = [str(c) for c, e in zip(ventanillas, esperas) if e is not None]
    fig.add_trace(go.Scatter(
        x=x_ok, y=[min(e, techo) for e in finitas], mode="lines+markers", name="Espera estimada",
        line=dict(color=AZUL, width=3), marker=dict(size=10),
        hovertemplate="Con %{x} ventanilla(s): espera de unos %{y:.0f} minutos<extra></extra>"))
    x_mal = [str(c) for c, e in zip(ventanillas, esperas) if e is None]
    if x_mal:
        fig.add_trace(go.Scatter(
            x=x_mal, y=[techo] * len(x_mal), mode="markers", name="La fila crece sin control",
            marker=dict(symbol="x", size=14, color=ROJO),
            hovertemplate="Con %{x} ventanilla(s) la fila crece sin control<extra></extra>"))
    fig.add_hline(y=r["espera_max"], line_dash="dash", line_color=NARANJA, line_width=3,
                  annotation_text=f"Espera máxima aceptable: {r['espera_max']:.0f} min",
                  annotation_position="top right", annotation_font_color=NARANJA)
    fig.update_xaxes(title_text="Número de ventanillas atendiendo", type="category",
                     categoryorder="array", categoryarray=[str(c) for c in ventanillas])
    fig.update_yaxes(title_text="Espera estimada (min)", range=[0, techo * 1.05])
    return _formato(fig, "¿Cuánto se esperaría?")