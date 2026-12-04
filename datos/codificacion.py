"""Convierte las respuestas de texto de la encuesta en una matriz numérica."""
import unicodedata

import numpy as np
import pandas as pd


def normalizar_texto(texto):
    """
    Normaliza un texto eliminando acentos y caracteres especiales.
    Args:
        texto (str): El texto a normalizar.
    Returns:
        str: El texto normalizado.
    """
    if pd.isna(texto):
        return ""
    # NORMALIZA EL TEXTO EN NFKD (NORMALIZACION FORMAT DE COMPATIBILIDAD)
    texto = unicodedata.normalize('NFKD', str(texto))
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return " ".join(texto.lower().split()).rstrip(".")


# CODIGO NUMERICO PARA LA MATRIZ
MATRIZ = {
    1: {"obtener mi pasaporte por primera vez": 1, "renovar mi pasaporte": 2},
    2: {"ya acudi a una oficina y recibi atencion": 1,
        "tengo una cita, pero todavia no acudo": 2,
        "estoy realizando el tramite y todavia no lo termino": 3},
    3: {"de 1 a 2 veces": 1, "de 3 a 5 veces": 2},
    4: {"no tuve dificultades": 0, "no habia fechas disponibles": 1,
        "no sabia que pasos debia seguir": 2, "encontre informacion confusa": 3,
        "la pagina de citas presento fallas": 4},
    5: {"menos de un dia": 1, "de 1 a 7 dias": 2, "de 8 a 15 dias": 3,
        "de 16 a 30 dias": 4, "mas de 30 dias": 5},
    6: {"enero a marzo": 1, "abril a junio": 2, "julio a septiembre": 3,
        "octubre a diciembre": 4},
    7: {"menos de 15 minutos": 1, "de 15 a 30 minutos": 2, "de 31 a 60 minutos": 3,
        "de 1 a 2 horas": 4, "mas de 2 horas": 5},
    8: {"menos de 10 minutos": 1, "de 10 a 20 minutos": 2, "de 21 a 30 minutos": 3,
        "mas de 30 minutos": 4},
    9: {"menos de 30 minutos": 1, "de 30 minutos a 1 hora": 2,
        "mas de 1 y hasta 2 horas": 3, "mas de 2 y hasta 3 horas": 4,
        "mas de 3 horas": 5},
    10: {"de 9:00 a 10:59": 1, "de 11:00 a 12:59": 2, "a partir de las 13:00": 3},
    11: {"no, lo resolvi en una sola visita": 1, "si, acudi dos veces": 2,
         "todavia no termino el tramite": 3},
    12: {"opcion no experimente problemas": 0, "no experimente problemas": 0,
         "filas largas": 1,
         "fallas en los sistemas": 2, "falta de informacion clara": 3,
         "tuve que regresar otro dia": 4, "retrasos en la atencion": 5,
         "documentacion incompleta o incorrecta": 6},
    13: {"mala": 1, "regular": 2, "buena": 3, "muy buena": 4,
         "exelente": 5, "excelente": 5},
    14: {"muy insatisfecho": 1, "insatisfecho": 2,
         "ni satisfecho ni insatisfecho": 3, "satisfecho": 4, "muy satisfecho": 5},
    15: {"no": 1, "parcialmente": 2, "si": 3},
    16: {"proporcionar informacion mas clara sobre los requisitos": 1,
         "mejorar la distribucion del personal de atencion": 2,
         "reducir los tiempos de espera": 3,
         "mejorar el funcionamiento del sistema de citas": 4,
         "mejorar la organizacion de filas y turnos": 5,
         "aumentar la disponibilidad de citas": 6},
}


# CONSTRUYE LA MATRIZ DE RESPUESTAS A PARTIR DEL DATAFRAME
def construir_matriz(df):
    """
    Construye una matriz de respuestas a partir de un DataFrame.
    Args:
        df (pd.DataFrame): El DataFrame que contiene las respuestas.
    Returns:
        np.ndarray: La matriz de respuestas.
    """
    if df.shape[1] <= max(MATRIZ):
        raise ValueError(
            f"La tabla tiene {df.shape[1]} columnas y la matriz necesita al menos "
            f"{max(MATRIZ) + 1} (formato del formulario de la encuesta)."
        )

    matriz = np.full((len(df), len(MATRIZ)), np.nan)

    # RECORREMOS CADA COLUMNA DEL DATAFRAME Y LA CONVERTIMOS A NUMEROS SEGUN LA MATRIZ
    for j, (pos, opciones) in enumerate(MATRIZ.items()):
        for i, respuesta in enumerate(df.iloc[:, pos]):
            clave = normalizar_texto(respuesta)
            if clave in opciones:
                matriz[i, j] = opciones[clave]
            else:
                print(f"Aviso: respuesta no reconocida en P{pos}, fila {i + 1}: {respuesta!r}")
    return matriz


COLUMNAS = [f"P{p}" for p in MATRIZ]