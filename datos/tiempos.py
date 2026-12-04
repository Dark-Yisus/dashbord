"""Convierte a MINUTOS las respuestas de tiempo de la encuesta.

La encuesta pregunta por rangos ("De 15 a 30 minutos"), no por tiempos exactos.
Por eso cada respuesta se reemplaza por un VALOR REPRESENTATIVO de su categoría:
  - Rango cerrado ........ punto medio (ej. 15–30 -> 22.5; 31–60 -> 45.5).
  - "Menos de X" ......... X / 2.
  - Categoría abierta .... límite inferior + la mitad del ancho de la categoría
                           anterior (ej. "Más de 2 horas" -> 120 + 30 = 150).
Son ESTIMACIONES, no tiempos medidos. Los valores de espera coinciden con los
del plan matemático (7.5, 22.5, 45.5, 90 y 150 minutos).
"""
import numpy as np
import pandas as pd

from .codificacion import normalizar_texto

# posición de la columna -> (pregunta, nombre de la columna en minutos, {respuesta: minutos})
CONVERSION = {
    5: ("¿Cuánto tiempo tardaste en conseguir una cita?",
        "Conseguir cita (min)",
        {"Menos de un día": 720,          # 0.5 día
         "De 1 a 7 días": 5760,           # 4 días
         "De 8 a 15 días": 16560,         # 11.5 días
         "De 16 a 30 días": 33120,        # 23 días
         "Más de 30 días": 53280}),       # 37 días
    7: ("¿Cuánto tiempo esperaste desde tu llegada hasta que comenzó tu atención?",
        "Espera (min)",
        {"Menos de 15 minutos": 7.5,
         "De 15 a 30 minutos": 22.5,
         "De 31 a 60 minutos": 45.5,
         "De 1 a 2 horas": 90,
         "Más de 2 horas": 150}),
    8: ("¿Cuánto tiempo duró aproximadamente tu atención en ventanilla?",
        "Atención en ventanilla (min)",
        {"Menos de 10 minutos": 5,
         "De 10 a 20 minutos": 15,
         "De 21 a 30 minutos": 25.5,
         "Más de 30 minutos": 35}),
    9: ("¿Cuánto tiempo permaneciste en total en la oficina durante tu visita?",
        "Permanencia total (min)",
        {"Menos de 30 minutos": 15,
         "De 30 minutos a 1 hora": 45,
         "Más de 1 y hasta 2 horas": 90,
         "Más de 2 y hasta 3 horas": 150,
         "Más de 3 horas": 210}),
    10: ("¿En qué horario acudiste a tu cita?",
         "Horario de la cita (min desde 00:00)",
         {"De 9:00 a 10:59": 600,         # 10:00
          "De 11:00 a 12:59": 720,        # 12:00
          "A partir de las 13:00": 840}), # 14:00
}

COLUMNAS_MINUTOS = [nombre for _, nombre, _ in CONVERSION.values()]


def convertir_a_minutos(df):
    """Devuelve un DataFrame con las 5 variables de tiempo en minutos
    (una fila por encuestado). Lo que no se reconoce queda como NaN."""
    if df.shape[1] <= max(CONVERSION):
        raise ValueError(
            f"La tabla tiene {df.shape[1]} columnas y la conversión a minutos necesita al "
            f"menos {max(CONVERSION) + 1} (formato del formulario de la encuesta)."
        )

    resultado = pd.DataFrame(index=df.index)
    for pos, (_, nombre, valores) in CONVERSION.items():
        buscar = {normalizar_texto(texto): minutos for texto, minutos in valores.items()}
        resultado[nombre] = [buscar.get(normalizar_texto(r), np.nan) for r in df.iloc[:, pos]]
        for r in sorted({str(r) for r in df.iloc[:, pos] if normalizar_texto(r) not in buscar}):
            print(f"Aviso: {nombre} no reconoce {r!r}")
    return resultado


def tabla_de_conversion():
    """Tabla con todos los valores usados (para mostrarla y documentarla)."""
    filas = [
        {"Pregunta": pregunta, "Respuesta": texto, "Minutos": minutos}
        for pregunta, _, valores in CONVERSION.values()
        for texto, minutos in valores.items()
    ]
    return pd.DataFrame(filas)


def estadisticas_tiempos(minutos):
    """Resumen descriptivo de cada variable de tiempo."""
    resumen = pd.DataFrame({
        "n": minutos.count(),
        "Media": minutos.mean(),
        "Mediana": minutos.median(),
        "Desv. estándar": minutos.std(),
        "Mínimo": minutos.min(),
        "P25": minutos.quantile(0.25),
        "P75": minutos.quantile(0.75),
        "P90": minutos.quantile(0.90),
        "Máximo": minutos.max(),
    })
    return resumen.round(2)