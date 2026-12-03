"""Paso 1a del banco: un CSV por mes de 2019, tal como llegaría al pipeline.

Copia las líneas del dataset crudo sin tocarlas (mismo texto, mismo orden de
columnas, sin clase): el pipeline recibe lo que recibiría en producción,
incluido algún numero_de_cliente en notación científica, que el nodo 02
interpreta solo. Escribe <csv>/<yyyymm>.csv y <csv>/manifiesto.json.

Uso:  .venv/bin/python experimentos/01_banco_2019/01_preparar_csv.py
"""
import argparse
import json
import time

from comun import escribir_json, parametros, sha256

# Filas por mes de 2019 (../experimentos_colaborativos/CLAUDE.md §4).
FILAS = {201901: 123916, 201902: 125020, 201903: 125622, 201904: 126116,
         201905: 126763, 201906: 128370, 201907: 129853, 201908: 131775,
         201909: 133419, 201910: 135633}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--parametros', help='Otro parametros.json')
    ap.add_argument('--meses', type=int, nargs='+', help='Solo estos meses (para probar)')
    a = ap.parse_args()
    p = parametros(a.parametros)
    meses = a.meses or (p['meses_historia'] + p['meses_nuevos'])
    destino = p['csv']
    destino.mkdir(parents=True, exist_ok=True)
    empezo = time.monotonic()

    with p['dataset'].open('r', encoding='utf-8', newline='') as fuente:
        encabezado = fuente.readline()
        columnas = encabezado.rstrip('\r\n').split(',')
        if columnas[:2] != ['numero_de_cliente', 'foto_mes'] or len(columnas) != 154:
            raise ValueError('El dataset no tiene las 154 columnas esperadas')
        if any('clase' in c.lower() for c in columnas):
            raise ValueError('El dataset trae una columna de clase: el pipeline no puede recibirla')
        salidas, cuentas = {}, {m: 0 for m in meses}
        tmp = {m: destino / f'.{m}.csv.tmp' for m in meses}
        try:
            for m in meses:
                salidas[m] = tmp[m].open('w', encoding='utf-8', newline='')
                salidas[m].write(encabezado)
            objetivo = {str(m): m for m in meses}
            for linea in fuente:
                mes = objetivo.get(linea.split(',', 2)[1])
                if mes is not None:
                    salidas[mes].write(linea)
                    cuentas[mes] += 1
        finally:
            for f in salidas.values():
                f.close()

    for m in meses:
        esperado = FILAS.get(m)
        if esperado is not None and cuentas[m] != esperado:
            raise ValueError(f'{m}: {cuentas[m]} filas, se esperaban {esperado}')
        tmp[m].replace(destino / f'{m}.csv')

    manifiesto_path = destino / 'manifiesto.json'
    manifiesto = json.loads(manifiesto_path.read_text()) if manifiesto_path.exists() else {}
    manifiesto['dataset'] = str(p['dataset'])
    manifiesto.setdefault('meses', {})
    for m in meses:
        manifiesto['meses'][str(m)] = dict(filas=cuentas[m], sha256=sha256(destino / f'{m}.csv'))
    escribir_json(manifiesto_path, manifiesto)
    for m in meses:
        print(f'{m}: {cuentas[m]:>7} filas')
    print(f'Listo en {time.monotonic() - empezo:.0f} s -> {destino}')


if __name__ == '__main__':
    main()
