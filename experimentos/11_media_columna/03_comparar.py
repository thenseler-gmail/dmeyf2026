"""Etapa 11, paso 3: cuánto suma reparar la media columna, contra la etapa 10.

Igual que 10_senal_no_ceros/03_comparar.py, contra las corridas de la etapa 10. En el
limpio la candidata es la misma corrida de la etapa 10 (CSV idénticos), así que la
diferencia es 0 por construcción.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/11_media_columna/03_comparar.py
"""
import argparse
import importlib.util
from pathlib import Path

AQUI = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('comparar_10', AQUI.parent / '10_senal_no_ceros' / '03_comparar.py')
c10 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c10)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--esperado', type=Path, default=AQUI / 'esperado.json')
    ap.add_argument('--base-rota', type=Path, help='Otra base rota (pruebas)')
    ap.add_argument('--base-limpia', type=Path, help='Otra base limpia (pruebas)')
    a = ap.parse_args()
    c10.correr(AQUI, a.esperado, 'la etapa 10', dict(rota=a.base_rota, limpia=a.base_limpia))


if __name__ == '__main__':
    main()
