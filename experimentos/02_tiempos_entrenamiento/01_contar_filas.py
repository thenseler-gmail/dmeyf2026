"""Paso 1: cuántas filas tiene cada mes de las ventanas del examen.

Solo cuenta líneas del CSV crudo por foto_mes (segundo campo), de 201903 a
202007. No lee ninguna otra columna: de 2020 se usa solo la cantidad de filas,
que fija el tamaño de cada ventana de entrenamiento. Controla los meses de 2019
contra las filas conocidas. Escribe resultados/filas_por_mes.json.

Uso (desde dmeyf2026/):  .venv/bin/python experimentos/02_tiempos_entrenamiento/01_contar_filas.py
"""
import argparse
import time
from pathlib import Path

from comun_tiempos import RESULTADOS, escribir_json, meses_de_ventana, parametros

# Filas por mes de 2019 (../experimentos_colaborativos/CLAUDE.md §4).
FILAS_2019 = {201903: 125622, 201904: 126116, 201905: 126763, 201906: 128370,
              201907: 129853, 201908: 131775, 201909: 133419, 201910: 135633}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--parametros')
    ap.add_argument('--salida', help='Por defecto resultados/filas_por_mes.json')
    a = ap.parse_args()
    p = parametros(a.parametros)
    ultimo = p['ultimo_mes_con_clase_en_el_examen']
    meses = meses_de_ventana(ultimo, max(p['ventanas_meses']))
    t0 = time.monotonic()
    cuentas = {str(m): 0 for m in meses}
    with p['dataset'].open('r', encoding='utf-8', newline='') as f:
        columnas = f.readline().rstrip('\r\n').split(',')
        if columnas[:2] != ['numero_de_cliente', 'foto_mes']:
            raise ValueError('El dataset no empieza con numero_de_cliente, foto_mes')
        for linea in f:
            mes = linea.split(',', 2)[1]
            if mes in cuentas:
                cuentas[mes] += 1
    for m, esperado in FILAS_2019.items():
        if cuentas[str(m)] != esperado:
            raise ValueError(f'{m}: {cuentas[str(m)]} filas, se esperaban {esperado}')
    faltan = [m for m, n in cuentas.items() if n == 0]
    if faltan:
        raise ValueError(f'Meses sin filas en el CSV: {faltan}')
    ventanas = {}
    for n in p['ventanas_meses']:
        ms = meses_de_ventana(ultimo, n)
        ventanas[str(n)] = dict(meses=[ms[0], ms[-1]], filas=sum(cuentas[str(m)] for m in ms))
    salida = Path(a.salida) if a.salida else RESULTADOS / 'filas_por_mes.json'
    escribir_json(salida, dict(dataset=p['dataset'].name, filas_por_mes=cuentas, ventanas=ventanas,
                               nota='Solo cantidad de filas por foto_mes; no se lee ninguna otra columna.'))
    for m in meses:
        print(f'{m}: {cuentas[str(m)]:>7} filas')
    for n, v in ventanas.items():
        print(f'Ventana de {n:>2} meses ({v["meses"][0]}–{v["meses"][1]}): {v["filas"]:>9} filas')
    print(f'Listo en {time.monotonic() - t0:.0f} s -> {salida}')


if __name__ == '__main__':
    main()
