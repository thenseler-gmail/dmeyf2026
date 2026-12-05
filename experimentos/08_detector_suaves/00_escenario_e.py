"""Etapa 08, paso 0: el escenario E, que nadie miró al definir la regla nueva.

Usa el mismo paso de la etapa 06 (06_detector_columnas/00_escenario_confirmacion.py),
sin modificarlo, con el escenario y los parámetros de esta carpeta:
  1. escribe los CSV rotos de escenario_e.json en runs/banco_2019_csv_roto_e/;
  2. corre los controles de la etapa 04 y guarda el resultado en
     resultados/verificacion_e.json de esta carpeta.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/08_detector_suaves/00_escenario_e.py
"""
import importlib.util
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
PASO_06 = AQUI.parent / '06_detector_columnas' / '00_escenario_confirmacion.py'


def main():
    spec = importlib.util.spec_from_file_location('escenario_06', PASO_06)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.ESCENARIO = AQUI / 'escenario_e.json'
    m.PARAMETROS = AQUI / 'parametros_e.json'
    m.SALIDA = AQUI / 'resultados' / 'verificacion_e.json'
    return m.main()


if __name__ == '__main__':
    sys.exit(main())
