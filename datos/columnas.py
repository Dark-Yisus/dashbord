"""Utilidades para reconocer columnas y convertir valores (tomadas del código de análisis).

Dos tipos de tabla:
  - ENCUESTA .......... formato del formulario (se lee por posición de columna).
  - REGISTROS OPERATIVOS: una fila por franja horaria, con columnas como
        Fecha | Hora | Llegadas | Atendidos | Espera_min | Origen
    (los nombres se reconocen por ALIAS; agrega aquí otros encabezados si los usas).
"""
import re

import numpy as np
import pandas as pd

from .codificacion import normalizar_texto
from .tiempos import CONVERSION

# Palabras que identifican cada columna (se comparan sin acentos ni mayúsculas)
ALIAS = {
    "espera": ["espera"],
    "llegadas": ["llegadas", "usuarios que llegaron", "usuarios llegaron"],
    "atendidos": ["atendidos", "usuarios atendidos"],
    "hora": ["hora"],
    "origen": ["origen"],
    "fecha": ["fecha"],
}


def buscar_columna(df, clave):
    """Nombre de la columna que corresponde a `clave` (o None si no existe)."""
    for columna in df.columns:
        nombre = normalizar_texto(columna).replace("_", " ")
        for alias in ALIAS[clave]:
            if re.search(rf"\b{re.escape(alias)}\b", nombre):
                return columna
    return None


def es_operativo(df):
    """True si la tabla parece de registros operativos (trae llegadas y espera)."""
    return buscar_columna(df, "llegadas") is not None and buscar_columna(df, "espera") is not None


def convertir_numero(serie):
    """Convierte a número (acepta comas decimales). Lo que no se puede queda NaN."""
    if pd.api.types.is_numeric_dtype(serie):
        return serie.astype(float)
    return pd.to_numeric(serie.astype(str).str.replace(",", ".", regex=False), errors="coerce")


def espera_a_minutos(serie):
    """Espera en minutos. Si ya son números se usan tal cual; si son categorías de la
    encuesta se convierten a su valor representativo (ver datos/tiempos.py)."""
    if pd.api.types.is_numeric_dtype(serie):
        return serie.astype(float)
    buscar = {normalizar_texto(t): m for t, m in CONVERSION[7][2].items()}
    return serie.map(lambda r: buscar.get(normalizar_texto(r), np.nan)).astype(float)


def hora_a_numero(serie):
    """Hora como número de horas: 9 -> 9.0, '09:30' -> 9.5, 14:15 (hora de Excel) -> 14.25."""
    def convertir(valor):
        if pd.isna(valor):
            return np.nan
        if hasattr(valor, "hour"):
            return valor.hour + valor.minute / 60
        if isinstance(valor, (int, float, np.integer, np.floating)):
            return float(valor)
        coincidencia = re.search(r"(\d{1,2})(?::(\d{2}))?", str(valor))
        if not coincidencia:
            return np.nan
        return int(coincidencia.group(1)) + (int(coincidencia.group(2)) / 60 if coincidencia.group(2) else 0)

    return serie.map(convertir).astype(float)


def hora_texto(t):
    """9.75 -> '9:45'."""
    horas, minutos = divmod(int(round(t * 60)), 60)
    return f"{horas}:{minutos:02d}"