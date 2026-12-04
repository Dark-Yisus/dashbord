"""CÁLCULO DIFERENCIAL: derivadas, puntos críticos, máximos y mínimos.

Se ajusta un polinomio f(t) (por mínimos cuadrados) a la serie promedio por hora y se
analiza su razón de cambio:  f'(t) = 0 -> puntos críticos;  f''(t) < 0 máximo, > 0 mínimo.
Solo es válido dentro del rango de horas observado.
"""
import numpy as np
import pandas as pd

from .columnas import buscar_columna, convertir_numero, espera_a_minutos, hora_a_numero, hora_texto


def serie_por_hora(df_op, variable):
    """Promedio por hora de 'llegadas' (demanda) o 'espera'. Devuelve (horas, valores)."""
    col_hora = buscar_columna(df_op, "hora")
    col_valor = buscar_columna(df_op, variable)
    if col_hora is None:
        raise ValueError("No detecté la columna de hora. Agrega su encabezado a ALIAS['hora'] en datos/columnas.py.")
    if col_valor is None:
        raise ValueError(f"No detecté la columna de {variable}.")

    valores = espera_a_minutos(df_op[col_valor]) if variable == "espera" else convertir_numero(df_op[col_valor])
    datos = pd.DataFrame({"hora": hora_a_numero(df_op[col_hora]), "valor": valores}).dropna()
    promedio = datos.groupby("hora")["valor"].mean()
    return promedio.index.to_numpy(dtype=float), promedio.to_numpy(dtype=float)


def analizar_funcion(horas, valores, grado=2):
    """Ajusta un polinomio de grado `grado` y calcula derivadas y puntos críticos."""
    if len(horas) < grado + 1:
        raise ValueError(f"Con {len(horas)} horas distintas no se puede ajustar un polinomio de grado {grado}.")

    P = np.poly1d(np.polyfit(horas, valores, grado))
    dP = P.deriv()
    d2P = dP.deriv()

    ss_res = float(np.sum((valores - P(horas)) ** 2))
    ss_tot = float(np.sum((valores - valores.mean()) ** 2))
    r2 = 1 - ss_res / ss_tot if ss_tot != 0 else np.nan

    criticos = []
    if grado >= 2:
        for raiz in np.atleast_1d(dP.roots):
            if abs(np.imag(raiz)) < 1e-9 and horas.min() <= raiz.real <= horas.max():
                t = float(raiz.real)
                segunda = float(d2P(t))
                tipo = ("Máximo local" if segunda < -1e-9 else
                        "Mínimo local" if segunda > 1e-9 else "Sin conclusión (f'' = 0)")
                criticos.append({"Hora (t)": hora_texto(t), "t (horas)": round(t, 3),
                                 "f(t)": round(float(P(t)), 3), "f'(t)": round(float(dP(t)), 6),
                                 "f''(t)": round(segunda, 3), "Tipo": tipo})

    # Máximo y mínimo dentro del rango observado: extremos del intervalo + puntos críticos
    candidatos = [float(horas.min()), float(horas.max())] + [c["t (horas)"] for c in criticos]
    maximo_t = max(candidatos, key=lambda t: P(t))
    minimo_t = min(candidatos, key=lambda t: P(t))

    tabla = pd.DataFrame({"Hora": [hora_texto(t) for t in horas], "Observado": valores.round(2),
                          "f(t) ajustada": P(horas).round(2), "f'(t)": dP(horas).round(3),
                          "f''(t)": d2P(horas).round(3)})
    tabla["Tendencia"] = np.where(tabla["f'(t)"] > 1e-9, "Crece",
                                  np.where(tabla["f'(t)"] < -1e-9, "Decrece", "Estable"))

    return {"P": P, "dP": dP, "d2P": d2P, "r2": r2, "criticos": criticos,
            "tabla": tabla, "criticos_tabla": pd.DataFrame(criticos),
            "maximo": (maximo_t, float(P(maximo_t))), "minimo": (minimo_t, float(P(minimo_t)))}


def ecuacion_texto(polinomio, nombre="f", variable="t"):
    """'f(t) = -2.312t^2 + 52.100t - 280.000'."""
    coeficientes = polinomio.coeffs
    grado = len(coeficientes) - 1
    texto = ""
    for i, a in enumerate(coeficientes):
        potencia = grado - i
        parte = f"{abs(a):.3f}" + (variable if potencia == 1 else f"{variable}^{potencia}" if potencia > 1 else "")
        if i == 0:
            texto += ("-" if a < 0 else "") + parte
        else:
            texto += f" {'-' if a < 0 else '+'} {parte}"
    return f"{nombre}({variable}) = {texto}"