"""Genera todas las figuras del informe técnico. Uso, desde la raíz del repositorio:

    .venv/bin/python informe/scripts/generar_todo.py

Necesita matplotlib, numpy, pandas y duckdb. Lee archivos del repositorio y escribe
solo en informe/figuras/. La figura 3 se regenera solo si están las corridas locales
del banco (runs/); si no, se conserva la versionada.
"""
import diagramas
import fig_01_mapa
import graficos
import estilo as e

if __name__ == "__main__":
    print("Figuras:")
    e.aplicar()
    e.guardar(fig_01_mapa.dibujar(), "01_mapa_completo", svg=True)
    diagramas.generar()
    graficos.generar()
