"""Lectura de datos desde cuatro tipos de fuente: SQL, Excel, CSV y PDF.

Todas las funciones devuelven un DataFrame de pandas (el PDF devuelve una lista
de tablas, porque un PDF puede contener varias).
"""
import io
import re

import pandas as pd
import requests
from sqlalchemy import create_engine, inspect, text


# ----------------------------------------------------------------------------
# Utilidades
# ----------------------------------------------------------------------------
def _rebobinar(origen):
    """Si es un archivo subido, vuelve al inicio para poder leerlo otra vez."""
    if hasattr(origen, "seek"):
        origen.seek(0)


def _limpiar(df):
    """Quita filas totalmente vacías y espacios sobrantes en los encabezados.
    No se eliminan columnas: la matriz numérica depende de su posición."""
    df = df.dropna(how="all").reset_index(drop=True)
    df.columns = [str(c).strip() for c in df.columns]
    return df


# ----------------------------------------------------------------------------
# 1. CSV
# ----------------------------------------------------------------------------
def cargar_csv(origen):
    """Lee un CSV (ruta o archivo subido). Detecta el separador (, ; tab)
    y prueba UTF-8 y Latin-1 para no fallar con acentos."""
    ultimo_error = None
    for codificacion in ("utf-8-sig", "latin-1"):
        try:
            _rebobinar(origen)
            df = pd.read_csv(origen, sep=None, engine="python", encoding=codificacion)
            return _limpiar(df)
        except UnicodeDecodeError as error:
            ultimo_error = error
    raise ultimo_error


# ----------------------------------------------------------------------------
# 2. Excel (archivo o enlace de Google Sheets publicado como .xlsx)
# ----------------------------------------------------------------------------
def hojas_excel(origen):
    """Nombres de las hojas de un archivo Excel."""
    _rebobinar(origen)
    return pd.ExcelFile(origen).sheet_names


def cargar_excel(origen, hoja=0):
    """Lee una hoja de Excel (ruta, archivo subido o BytesIO)."""
    _rebobinar(origen)
    return _limpiar(pd.read_excel(origen, sheet_name=hoja))


def cargar_excel_url(url, hoja=0, timeout=15):
    """Descarga y lee un Excel desde un enlace (por ejemplo, Google Sheets
    publicado en la web con formato .xlsx)."""
    respuesta = requests.get(url, timeout=timeout)
    respuesta.raise_for_status()
    return cargar_excel(io.BytesIO(respuesta.content), hoja)


# ----------------------------------------------------------------------------
# 3. PDF
# ----------------------------------------------------------------------------
def _nombres_unicos(nombres):
    """Evita encabezados repetidos o vacíos al convertir una tabla de PDF."""
    vistos, resultado = {}, []
    for i, nombre in enumerate(nombres):
        nombre = " ".join(str(nombre or f"columna_{i + 1}").split())
        vistos[nombre] = vistos.get(nombre, 0) + 1
        resultado.append(nombre if vistos[nombre] == 1 else f"{nombre}_{vistos[nombre]}")
    return resultado


def _a_numerico(df):
    """Convierte a número las columnas donde TODO el contenido lo es."""
    for columna in df.columns:
        convertida = pd.to_numeric(df[columna], errors="coerce")
        if convertida.notna().any() and convertida.notna().sum() == df[columna].notna().sum():
            df[columna] = convertida
    return df


def tablas_pdf(origen):
    """Extrae todas las tablas de un PDF.
    Devuelve una lista de diccionarios: {"pagina", "numero", "df"}."""
    import pdfplumber

    _rebobinar(origen)
    encontradas = []
    with pdfplumber.open(origen) as pdf:
        for n_pagina, pagina in enumerate(pdf.pages, start=1):
            for n_tabla, tabla in enumerate(pagina.extract_tables(), start=1):
                if len(tabla) < 2:
                    continue
                df = pd.DataFrame(tabla[1:], columns=_nombres_unicos(tabla[0]))
                df = _a_numerico(_limpiar(df))
                encontradas.append({"pagina": n_pagina, "numero": n_tabla, "df": df})
    return encontradas


def texto_pdf(origen):
    """Texto completo del PDF (útil cuando no contiene tablas)."""
    import pdfplumber

    _rebobinar(origen)
    with pdfplumber.open(origen) as pdf:
        return "\n\n".join((p.extract_text() or "") for p in pdf.pages)


# ----------------------------------------------------------------------------
# 4. Base de datos SQL
# ----------------------------------------------------------------------------
# Ejemplos de cadena de conexión (SQLAlchemy):
#   SQLite      sqlite:///pasaportes.db                       (no requiere servidor)
#   PostgreSQL  postgresql+psycopg2://usuario:clave@host:5432/basedatos
#   MySQL       mysql+pymysql://usuario:clave@host:3306/basedatos
#   SQL Server  mssql+pyodbc://usuario:clave@host/basedatos?driver=ODBC+Driver+17+for+SQL+Server
URL_SQL_EJEMPLO = "sqlite:///pasaportes.db"


def listar_tablas(url):
    """Nombres de las tablas de la base de datos."""
    motor = create_engine(url)
    try:
        return inspect(motor).get_table_names()
    finally:
        motor.dispose()


def cargar_sql(url, tabla=None, consulta=None):
    """Lee una tabla completa o el resultado de una consulta SELECT."""
    if not tabla and not consulta:
        raise ValueError("Indica una tabla o una consulta SELECT.")

    motor = create_engine(url)
    try:
        with motor.connect() as conexion:
            if consulta:
                consulta = consulta.strip().rstrip(";").strip()
                if not consulta.lower().startswith("select") or ";" in consulta:
                    raise ValueError("Solo se permite una consulta SELECT.")
                df = pd.read_sql_query(text(consulta), conexion)
            else:
                df = pd.read_sql_table(tabla, conexion)
    finally:
        motor.dispose()
    return _limpiar(df)


def guardar_en_sql(df, url, tabla, modo="replace"):
    """Guarda un DataFrame en la base. modo: 'replace' (reemplaza) o 'append' (agrega)."""
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", tabla or ""):
        raise ValueError("Nombre de tabla no válido: usa letras, números y guion bajo.")
    if modo not in ("replace", "append"):
        raise ValueError("El modo debe ser 'replace' o 'append'.")

    motor = create_engine(url)
    try:
        df.to_sql(tabla, motor, if_exists=modo, index=False)
    finally:
        motor.dispose()