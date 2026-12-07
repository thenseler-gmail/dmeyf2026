"""Etapa 22: una muestra chica de los CSV del ensayo, para probar en la Mac que los dos caminos
dan los mismos puntajes con los modelos de producción.

Copia el encabezado y las líneas de los clientes con numero_de_cliente divisible por --cada
(los mismos clientes en todos los meses), sin tocar las líneas.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/22_columnas_una_vez/00_muestra.py --origen runs/ensayo_2020_csv \
      --destino runs/muestra_22_csv --cada 20 201901 ... 202003
"""
import argparse
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--origen', type=Path, required=True)
    ap.add_argument('--destino', type=Path, required=True)
    ap.add_argument('--cada', type=int, default=20)
    ap.add_argument('meses', nargs='+')
    a = ap.parse_args()
    a.destino.mkdir(parents=True, exist_ok=True)
    for mes in a.meses:
        filas = 0
        with (a.origen / f'{mes}.csv').open('rb') as f, (a.destino / f'{mes}.csv').open('wb') as g:
            encabezado = f.readline()
            if not encabezado.startswith(b'numero_de_cliente,'):
                raise SystemExit(f'{mes}.csv: la primera columna no es numero_de_cliente')
            g.write(encabezado)
            for linea in f:
                if int(float(linea.split(b',', 1)[0])) % a.cada == 0:   # hay ids como 4.8e+07
                    g.write(linea); filas += 1
        print(f'{mes}: {filas} clientes')


if __name__ == '__main__':
    main()
