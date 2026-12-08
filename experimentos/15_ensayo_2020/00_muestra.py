"""Corrida con muestra (en la Mac): el dataset reducido para probar el guion entero antes del ensayo.

Copia del dataset crudo (la clave "dataset" de parametros.json) solo con los clientes cuyo
numero_de_cliente es múltiplo de 20: alrededor del 5 %, los mismos en todos los meses, sin
azar. Las líneas se copian sin tocar. Lo escribe en la clave "dataset" de parametros_muestra.json.

Después, los CSV de la muestra salen del script de siempre, con los parámetros de la muestra:
  .venv/bin/python experimentos/15_ensayo_2020/00_muestra.py
  .venv/bin/python experimentos/15_ensayo_2020/00_preparar_csv.py --parametros experimentos/15_ensayo_2020/parametros_muestra.json --sin-control-filas

Con tan pocos clientes, los tiempos, las marcas de la guardia y las ganancias no valen: la
corrida solo comprueba que el guion llegue al final (README, «Corrida con muestra»).
"""
import argparse
import time
from pathlib import Path

from comun_ensayo import AQUI, parametros

CADA = 20   # un cliente de cada 20


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--parametros', type=Path, default=AQUI / 'parametros.json', help='De dónde sale el dataset completo')
    ap.add_argument('--muestra', type=Path, default=AQUI / 'parametros_muestra.json', help='Adónde va el dataset reducido')
    a = ap.parse_args()
    origen, destino = parametros(a.parametros)['dataset'], parametros(a.muestra)['dataset']
    if origen == destino:
        raise SystemExit('El dataset reducido no puede pisar al completo')
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_name(f'.{destino.name}.tmp')
    empezo, filas, clientes = time.monotonic(), 0, set()
    with origen.open('r', encoding='utf-8', newline='') as f, tmp.open('w', encoding='utf-8', newline='') as g:
        encabezado = f.readline()
        if not encabezado.startswith('numero_de_cliente,'):
            raise ValueError('El dataset no empieza con numero_de_cliente')
        g.write(encabezado)
        for linea in f:
            cliente = int(float(linea.split(',', 1)[0]))   # un cliente de 201910 viene como 4.8e+07 (etapa 25)
            if cliente % CADA == 0:
                g.write(linea)
                filas += 1
                clientes.add(cliente)
    tmp.replace(destino)
    print(f'{filas} filas de {len(clientes)} clientes (1 de cada {CADA}) en {time.monotonic() - empezo:.0f} s -> {destino}')


if __name__ == '__main__':
    main()
