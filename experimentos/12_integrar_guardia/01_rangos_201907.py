"""Etapa 12, paso 1: los rangos de la guardia sin 201907, para revisar 201907 en el banco.

En el banco, 201907 es un mes de historia que hace de 202006 (ya llega roto). Para
revisarlo sin usar información de ese mismo mes, la etapa 09 recalculó los rangos del
detector con 201901-06 limpios. Este script los escribe en un archivo, con el formato
de config/guard_ranges.csv, para que el banco los pase a `churn_pipeline guardia`.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/12_integrar_guardia/01_rangos_201907.py
"""
import argparse
import importlib.util
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ETAPA_09 = AQUI.parent / '09_reparar_ceros'
SALIDA = AQUI / 'rangos_sin_201907.csv'


def modulo(nombre, path):
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(nombre, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--csv-limpio', type=Path, default=AQUI.parents[1] / 'runs' / 'banco_2019_csv')
    ap.add_argument('--salida', type=Path, default=SALIDA)
    a = ap.parse_args()
    reparar = modulo('reparar_09', ETAPA_09 / 'reparar.py')
    rangos = reparar.rangos_sin(a.csv_limpio.resolve(), 201907)
    cascada = modulo('cascada_07', AQUI.parent / '07_detector_cascada' / 'cascada.py')
    cascada.guardar(rangos, a.salida)
    print(f'{len(rangos)} pares (columna, distancia) -> {a.salida} (sha256 {reparar.sha256(a.salida)})')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
