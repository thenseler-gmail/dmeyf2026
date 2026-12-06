"""Etapa 10, paso 1: CSV del banco reparados con el detector de la señal nueva.

Igual que 09_reparar_ceros/01_reparar_csv.py, con el detector de senal.py: además de las
columnas con ceros que suben, repara las que marca la señal nueva (valores distintos de
cero que caen a menos de la mitad del mínimo sano) sin vacíos que suben. Informa qué
reparaciones agrega o saca contra la etapa 09.

Escribe <csv>/manifiesto_reparaciones.json y resultados/reparaciones_<escenario>.csv.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/10_senal_no_ceros/01_reparar_csv.py --escenario rota
  .venv/bin/python experimentos/10_senal_no_ceros/01_reparar_csv.py --escenario limpia
"""
import argparse
import json
import time
from pathlib import Path

from senal import (AQUI, FACTOR, PISO, RANGOS_07, a_reparar, columnas_csv, detectar, escribir_json,
                   escribir_reparados, leer, minimos_sanos, parametros, rangos_sin)


def rutas(escenario, path=None, aqui=AQUI):
    path = Path(path) if path else aqui / f'parametros_{escenario}.json'
    p = parametros(path)
    crudo = json.loads(path.read_text(encoding='utf-8'))
    for k in ('csv_sin_reparar', 'csv_limpio'):
        p[k] = (path.parent / crudo[k]).resolve()
    if p['csv'] in (p['csv_sin_reparar'], p['csv_limpio']):
        raise SystemExit('La carpeta de salida no puede ser la de los CSV sin reparar ni la de los limpios')
    return p


def detectar_escenario(p, rangos_path):
    """Detector con la señal nueva sobre los CSV sin reparar. Devuelve (resultado por mes, reparaciones de la etapa 09)."""
    rangos = leer(rangos_path)
    sin_07 = rangos_sin(p['csv_limpio'], 201907)
    cols = columnas_csv(p['csv_limpio'] / '201901.csv')
    minimos = minimos_sanos(p['csv_limpio'], cols)
    res = detectar(p['csv_sin_reparar'], minimos, rangos, sin_07)
    return res


def tabla(path, lista, campos=('mes', 'columna', 'referencia', 'filas', 'cambiadas', 'vacias')):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='\n') as f:
        f.write(','.join(campos) + '\n')
        for r in lista:
            f.write(','.join(str(r.get(k, '')) for k in campos) + '\n')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--escenario', choices=('rota', 'limpia'), required=True)
    ap.add_argument('--parametros', type=Path, help='Otros parámetros (pruebas)')
    ap.add_argument('--rangos', type=Path, default=RANGOS_07)
    ap.add_argument('--resultados', type=Path, default=AQUI / 'resultados')
    a = ap.parse_args()
    p = rutas(a.escenario, a.parametros)
    t0 = time.monotonic()
    res = detectar_escenario(p, a.rangos)
    lista = a_reparar(res)
    clave = lambda r: (r['mes'], r['columna'], r['referencia'])
    de_09 = [r for r in lista if 'ceros_sube' in r['alarmas']]
    nuevas = [r for r in lista if 'ceros_sube' not in r['alarmas']]
    print(f'Detector con la señal nueva sobre {p["csv_sin_reparar"]}: {len(lista)} columnas a reparar '
          f'({len(de_09)} con ceros que suben, como la etapa 09; {len(nuevas)} solo por la señal nueva)', flush=True)
    for r in nuevas:
        x = res[r['mes']]['nocero_baja'][r['columna']]
        print(f'  nueva: {r["mes"]} {r["columna"]} (distintos de cero {x["no_ceros"]:.4f}, mínimo sano {x["minimo_sano"]:.4f}, '
              f'referencia {r["referencia"]})', flush=True)
    sin_reparar = [(m, c, x['alarmas']) for m in res for c, x in sorted(res[m]['marcas'].items())
                   if 'nocero_baja' in x['alarmas'] and 'vacios_sube' in x['alarmas']]
    for m, c, al in sin_reparar:
        print(f'  señal nueva con vacíos que suben (media columna, queda para la etapa 11): {m} {c} {al}', flush=True)

    meses_banco = p['meses_historia'] + p['meses_nuevos']
    info = escribir_reparados(p['csv_sin_reparar'], p['csv'], meses_banco, lista)
    escribir_json(p['csv'] / 'manifiesto_reparaciones.json', dict(
        escenario=a.escenario, csv_sin_reparar=str(p['csv_sin_reparar']),
        detector=f'etapa 07 (rangos por distancia; 201907 con rangos sin 201907) + señal nueva '
                 f'(distintos de cero < {FACTOR} x mínimo sano, si el mínimo es al menos {PISO})',
        rangos=str(a.rangos), meses=info, reparaciones=lista,
        reparaciones_como_09=[f'{m} {c} {r}' for m, c, r in map(clave, de_09)],
        reparaciones_nuevas=[f'{m} {c} {r}' for m, c, r in map(clave, nuevas)],
        senal_nueva={str(m): res[m]['nocero_baja'] for m in res},
        senal_nueva_con_media_columna=[f'{m} {c}' for m, c, _ in sin_reparar],
        segundos_detector={str(m): res[m]['segundos'] for m in res}))
    tabla(a.resultados / f'reparaciones_{a.escenario}.csv', lista)
    print(f'Listo en {time.monotonic() - t0:.0f} s -> {p["csv"]}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
