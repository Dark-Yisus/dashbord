"""ÁLGEBRA LINEAL: modelo de mínimos cuadrados  espera = β0 + β1·(llegadas) [+ β2·(atendidos)].

Matriz de diseño A (primera columna de unos para el intercepto) y sistema Aβ ≈ b.
Ecuaciones normales:  (AᵀA) β = Aᵀb.  Se resuelve con la pseudoinversa (no exige que AᵀA sea invertible).
"""
import numpy as np
import pandas as pd

from .columnas import buscar_columna, convertir_numero, espera_a_minutos


def preparar_modelo(df_op, usar_atendidos=False):
    """Arma la tabla del modelo (Espera + variables) sin filas incompletas."""
    col_espera = buscar_columna(df_op, "espera")
    col_llegadas = buscar_columna(df_op, "llegadas")
    col_atendidos = buscar_columna(df_op, "atendidos")

    if col_espera is None:
        raise ValueError("No detecté la columna de tiempo de espera. "
                         "Agrega su encabezado a ALIAS['espera'] en datos/columnas.py.")
    if col_llegadas is None:
        raise ValueError("No detecté la columna de usuarios que llegaron. "
                         "Agrega su encabezado a ALIAS['llegadas'] en datos/columnas.py.")

    variables = pd.DataFrame({"Usuarios_llegaron": convertir_numero(df_op[col_llegadas])})
    if usar_atendidos:
        if col_atendidos is None:
            raise ValueError("No detecté la columna de usuarios atendidos.")
        variables["Usuarios_atendidos"] = convertir_numero(df_op[col_atendidos])

    modelo = pd.concat([espera_a_minutos(df_op[col_espera]).rename("Espera"), variables], axis=1).dropna()
    return modelo, list(variables.columns)


def minimos_cuadrados(modelo, variables, objetivo="Espera"):
    """Ajusta el modelo y devuelve matrices, coeficientes, residuos, R² y RMSE.
    `objetivo` es la columna que se quiere explicar (por defecto, la espera)."""
    if len(modelo) < len(variables) + 2:
        raise ValueError(f"Hay muy pocos datos ({len(modelo)} filas) para estimar "
                         f"{len(variables) + 1} coeficientes.")

    y = modelo[objetivo].to_numpy(dtype=float)
    X = modelo[variables].to_numpy(dtype=float)

    A = np.column_stack([np.ones(len(X)), X])     # matriz de diseño
    b = y.reshape(-1, 1)

    At = A.T
    AtA = At @ A
    Atb = At @ b

    beta = np.linalg.pinv(A) @ b                  # solución estable (pseudoinversa)
    estimado = A @ beta
    residuos = b - estimado

    ss_res = float(np.sum(residuos ** 2))
    ss_tot = float(np.sum((b - np.mean(b)) ** 2))
    r2 = 1 - ss_res / ss_tot if ss_tot != 0 else np.nan
    rmse = float(np.sqrt(np.mean(residuos ** 2)))

    determinante = float(np.linalg.det(AtA))
    rango = int(np.linalg.matrix_rank(A))
    # Comprobación: resolver las ecuaciones normales directamente (solo si AtA es invertible)
    beta_normales = np.linalg.solve(AtA, Atb) if rango == A.shape[1] else None

    nombres = ["Intercepto"] + list(variables)
    avisos = []
    if len(modelo) < 10:
        avisos.append("Hay pocos datos (menos de 10 filas): el ajuste es solo exploratorio.")
    if rango < A.shape[1]:
        avisos.append("Las columnas de A no son independientes (rango incompleto): "
                      "los coeficientes no son únicos.")

    return {
        "A": A, "At": At, "AtA": AtA, "Atb": Atb, "beta": beta,
        "estimado": estimado, "residuos": residuos, "r2": r2, "rmse": rmse,
        "determinante": determinante, "rango": rango, "beta_normales": beta_normales,
        "coeficientes": pd.DataFrame({"Coeficiente": nombres, "Valor": beta.flatten()}),
        "tabla": pd.DataFrame({"Observado": y, "Estimado": estimado.flatten(),
                               "Residuo": residuos.flatten()}).round(3),
        "n": len(modelo), "avisos": avisos,
    }


def ecuacion_modelo(coeficientes):
    """'Espera = 6.1 + 1.8·Usuarios_llegaron'."""
    valores = coeficientes["Valor"].to_list()
    nombres = coeficientes["Coeficiente"].to_list()
    texto = f"Espera = {valores[0]:.3f}"
    for valor, nombre in zip(valores[1:], nombres[1:]):
        texto += f" {'+' if valor >= 0 else '-'} {abs(valor):.3f}·{nombre}"
    return texto