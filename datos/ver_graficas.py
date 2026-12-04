"""Genera un tablero INTERACTIVO con las gráficas de la encuesta (y su explicación) y lo abre en el navegador.

Uso (desde la carpeta del proyecto, donde está app.py):
    python ver_graficas.py                 -> lee el enlace de Google Sheets
    python ver_graficas.py archivo.xlsx    -> lee un Excel de tu computadora
"""
import html
import sys
import webbrowser
from pathlib import Path

import plotly.io as pio

from datos import fuentes
from datos.graficas import graficas_encuesta, indicadores

URL = "https://docs.google.com/spreadsheets/d/e/2PACX-1vSyXB9ZEtP-QyugRFqkFpzi3Ca7hSxX_UxHXiUkivcv_O8SDNvuiUbYHAH42BY_3WbHw_lZrj0y_nPM/pub?output=xlsx"
SALIDA = Path("graficas_encuesta.html")

PLANTILLA = """<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><title>Encuesta de pasaportes</title>
<style>
  body {{ font-family: Segoe UI, Arial, sans-serif; margin: 0; background: #f4f6f8; color: #222; }}
  header {{ padding: 20px 32px 8px; }}
  h1 {{ margin: 0 0 4px; font-size: 24px; }}
  .tarjetas {{ display: flex; gap: 16px; flex-wrap: wrap; padding: 8px 32px 16px; }}
  .tarjeta {{ background: white; border-radius: 10px; padding: 12px 20px; box-shadow: 0 1px 4px #0002; }}
  .tarjeta b {{ display: block; font-size: 26px; }}
  .tarjeta span {{ font-size: 13px; color: #555; }}
  .rejilla {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(560px, 1fr)); gap: 16px; padding: 0 32px 32px; }}
  .grafica {{ background: white; border-radius: 10px; padding: 6px 6px 14px; box-shadow: 0 1px 4px #0002; }}
  .grafica p {{ margin: 6px 14px 0; font-size: 14px; line-height: 1.4; }}
  .resultado {{ background: #e8f5e9; border-radius: 6px; padding: 8px 10px; }}
  p.nota {{ padding: 0 32px; color: #555; font-size: 13px; margin: 0; }}
</style></head><body>
<header><h1>Encuesta de servicios de pasaportes ({n} respuestas)</h1></header>
<p class="nota">Gráficas interactivas: pasa el cursor para ver los valores, acerca con el mouse y haz clic en la leyenda para ocultar series.</p>
<div class="tarjetas">{tarjetas}</div>
<div class="rejilla">{bloques}</div>
</body></html>"""


def main():
    df = fuentes.cargar_excel(sys.argv[1]) if len(sys.argv) > 1 else fuentes.cargar_excel_url(URL)
    print(f"\n{len(df)} respuestas leídas.\n")

    tarjetas = ""
    print("INDICADORES")
    for nombre, valor in indicadores(df).items():
        texto = f"{valor:.1f} %" if valor is not None else "sin datos"
        print(f"  {nombre}: {texto}")
        tarjetas += f'<div class="tarjeta"><b>{texto}</b><span>{nombre}</span></div>'

    bloques = ""
    for i, grafica in enumerate(graficas_encuesta(df)):
        # La librería de Plotly se incluye una sola vez, en la primera gráfica
        figura = pio.to_html(grafica["figura"], full_html=False, include_plotlyjs=(i == 0))
        texto = f'<p>💡 <b>Qué indica:</b> {html.escape(grafica["explicacion"])}</p>'
        if grafica.get("resultado"):
            texto += f'<p class="resultado">📝 <b>En palabras:</b> {html.escape(grafica["resultado"])}</p>'
        bloques += f'<div class="grafica">{figura}{texto}</div>'

    SALIDA.write_text(PLANTILLA.format(n=len(df), tarjetas=tarjetas, bloques=bloques), encoding="utf-8")
    print(f"\nGuardado: {SALIDA} (en esta carpeta). Abriendo en el navegador...")
    webbrowser.open(SALIDA.resolve().as_uri())


if __name__ == "__main__":
    main()