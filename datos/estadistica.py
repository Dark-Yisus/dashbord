"""ESTADÍSTICA: resumen descriptivo, frecuencias, tablas cruzadas y tamaño de muestra."""
import numpy as np
import pandas as pd

from .graficas import clave_categoria

Z = {0.90: 1.645, 0.95: 1.96, 0.99: 2.576}


def resumen_estadistico(serie):
    """Tabla Medida/Resultado de una variable en minutos (media, mediana, moda, varianza...)."""
    valores = serie.dropna()
    if valores.empty:
        raise ValueError("No se pudieron convertir los tiempos de espera.")
    moda = valores.mode()
    medidas = [
        ("Registros totales", len(serie)),
        ("Esperas válidas", len(valores)),
        ("Media (min)", valores.mean()),
        ("Mediana (min)", valores.median()),
        ("Moda (min)", moda.iloc[0] if not moda.empty else np.nan),
        ("Mínimo (min)", valores.min()),
        ("Máximo (min)", valores.max()),
        ("Varianza muestral", valores.var(ddof=1)),
        ("Desviación estándar muestral", valores.std(ddof=1)),
        ("Percentil 25", valores.quantile(0.25)),
        ("Percentil 75", valores.quantile(0.75)),
        ("Percentil 90", valores.quantile(0.90)),
    ]
    return pd.DataFrame({"Medida": [m for m, _ in medidas],
                         "Resultado": [round(float(v), 2) for _, v in medidas]})


def tabla_frecuencias(serie, categorias, nombre):
    """Frecuencia y porcentaje de cada categoría, respetando las categorías originales."""
    claves = serie.map(lambda r: clave_categoria(r) if pd.notna(r) else None)
    filas = [(c, int((claves == clave_categoria(c)).sum())) for c in categorias]
    otras = len(serie) - sum(f for _, f in filas)
    if otras:
        filas.append(("Sin respuesta / otra", otras))
    tabla = pd.DataFrame(filas, columns=[nombre, "Frecuencia"])
    tabla["Porcentaje"] = (tabla["Frecuencia"] / len(serie) * 100).round(1)
    return tabla


def tabla_cruzada(df, pos_x, cats_x, pos_y, cats_y):
    """Conteo de personas por cada combinación de dos preguntas."""
    kx, ky = [clave_categoria(c) for c in cats_x], [clave_categoria(c) for c in cats_y]
    tabla = pd.crosstab(df.iloc[:, pos_x].map(clave_categoria), df.iloc[:, pos_y].map(clave_categoria))
    tabla = tabla.reindex(index=kx, columns=ky, fill_value=0)
    tabla.index, tabla.columns = cats_x, cats_y
    return tabla


def tamano_muestra(confianza=0.95, p=0.5, error=0.05):
    """n = Z² p q / e²  (población infinita), redondeado hacia arriba."""
    return int(np.ceil(Z[confianza] ** 2 * p * (1 - p) / error ** 2))


def margen_error(n, confianza=0.95, p=0.5):
    """Margen de error aproximado para n respuestas: Z · sqrt(p q / n)."""
    return Z[confianza] * np.sqrt(p * (1 - p) / n)