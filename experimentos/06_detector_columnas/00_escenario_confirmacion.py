"""Etapa 06, paso 0: el escenario de confirmación, que nadie miró al elegir las señales.

Con la herramienta de la etapa 04, sin cambiarla:
  1. escribe los CSV rotos de escenario_confirmacion.json (otra semilla, intensidad
     suave) en runs/banco_2019_csv_roto_confirmacion/, con su manifiesto;
  2. corre los controles de la etapa 04 sobre esos CSV y guarda el resultado en
     resultados/verificacion_confirmacion.json de esta carpeta (no pisa el de la etapa 04).

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/06_detector_columnas/00_escenario_confirmacion.py
"""
import importlib
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ROTURAS = AQUI.parent / '04_meses_rotos'
REPO = AQUI.parents[1]
ESCENARIO = AQUI / 'escenario_confirmacion.json'
PARAMETROS = AQUI / 'parametros_confirmacion.json'
SALIDA = AQUI / 'resultados' / 'verificacion_confirmacion.json'


def main():
    sys.path.insert(0, str(ROTURAS))
    romper = importlib.import_module('01_romper_meses')
    destino = romper.rutas(PARAMETROS)['csv']
    print(f'1/2 CSV rotos del escenario de confirmación -> {destino}', flush=True)
    subprocess.run([sys.executable, str(ROTURAS / '01_romper_meses.py'), '--escenario', str(ESCENARIO),
                    '--parametros', str(PARAMETROS), '--destino', str(destino)], cwd=REPO, check=True)

    print('2/2 Controles de la etapa 04', flush=True)
    verificar = importlib.import_module('02_verificar_roturas')
    original = verificar.escribir_json
    verificar.escribir_json = lambda _path, valor: original(SALIDA, valor)
    sys.argv = ['02_verificar_roturas.py', '--escenario', str(ESCENARIO), '--parametros', str(PARAMETROS)]
    codigo = verificar.main()
    print(f'Controles -> {SALIDA}')
    return codigo


if __name__ == '__main__':
    sys.exit(main())
