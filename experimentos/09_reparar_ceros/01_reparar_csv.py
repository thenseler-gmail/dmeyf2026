"""Etapa 09, paso 1: CSV del banco con las columnas en cero reparadas.

Lee los CSV de `csv_sin_reparar` (parámetros del escenario), corre el detector de la
etapa 07 en 201907-10 y escribe en `csv` los CSV reparados: en cada columna marcada con
ceros a la suba, cada cliente recibe su valor del mes de referencia del detector.

Sin fuga: los rangos de la etapa 07 salen de 201901-07 limpios, y 201907 es un mes del
banco. Por eso 201907 se revisa con rangos recalculados sin 201907 (solo 201901-06), y
201908-10 con los de la etapa 07, que son todos anteriores. Se informa además qué marcaría
en 201907 el detector con los rangos de la etapa 07, para ver la diferencia.

Escribe <csv>/manifiesto_reparaciones.json y resultados/reparaciones_<escenario>.csv.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/09_reparar_ceros/01_reparar_csv.py --escenario rota
  .venv/bin/python experimentos/09_reparar_ceros/01_reparar_csv.py --escenario limpia
"""
import argparse
import time
from pathlib import Path

from reparar import (AQUI, MESES_DETECTOR, PRIMER_MES, RANGOS_07, detectar_por_distancia, escribir_json,
                     escribir_reparados, leer, parametros, plan_main, rangos_sin, reparaciones)


def rutas(escenario, path=None):
    path = Path(path) if path else AQUI / f'parametros_{escenario}.json'
    p = parametros(path)
    import json
    crudo = json.loads(path.read_text(encoding='utf-8'))
    for k in ('csv_sin_reparar', 'csv_limpio'):
        p[k] = (path.parent / crudo[k]).resolve()
    if p['csv'] in (p['csv_sin_reparar'], p['csv_limpio']):
        raise SystemExit('La carpeta de salida no puede ser la de los CSV sin reparar ni la de los limpios')
    return p


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--escenario', choices=('rota', 'limpia'), required=True)
    ap.add_argument('--parametros', type=Path, help='Otros parámetros (pruebas)')
    ap.add_argument('--rangos', type=Path, default=RANGOS_07)
    ap.add_argument('--resultados', type=Path, default=AQUI / 'resultados')
    a = ap.parse_args()
    p = rutas(a.escenario, a.parametros)
    t0 = time.monotonic()
    rangos = leer(a.rangos)
    print('Rangos sin 201907, para revisar 201907', flush=True)
    sin_07 = rangos_sin(p['csv_limpio'], 201907)
    lista, segundos, meses, _ = reparaciones(p['csv_sin_reparar'], rangos, sin_07)
    print(f'Detector (etapa 07) sobre {p["csv_sin_reparar"]}: {len(lista)} columnas en cero', flush=True)

    _, mascaras = plan_main()
    previas = {k for k in mascaras if k[0] < MESES_DETECTOR[0]}
    alt = detectar_por_distancia(meses, 'origen', p['csv_sin_reparar'], [201907], PRIMER_MES, previas, rangos)
    ceros_07 = sorted(c for c, x in alt[201907]['marcas'].items() if 'ceros_sube' in x['alarmas'])
    ceros_sin = sorted(r['columna'] for r in lista if r['mes'] == 201907)
    fuga = dict(iguales=ceros_sin == ceros_07, sin_201907_en_los_rangos=ceros_sin, con_rangos_07=ceros_07,
                solo_sin_201907=sorted(set(ceros_sin) - set(ceros_07)), solo_con_rangos_07=sorted(set(ceros_07) - set(ceros_sin)))
    print(f'  201907: {len(ceros_sin)} columnas en cero con rangos sin 201907; con los de la etapa 07, {len(ceros_07)}. '
          f'Solo sin 201907: {fuga["solo_sin_201907"]}; solo con los de la etapa 07: {fuga["solo_con_rangos_07"]}', flush=True)

    meses_banco = p['meses_historia'] + p['meses_nuevos']
    info = escribir_reparados(p['csv_sin_reparar'], p['csv'], meses_banco, lista)
    for r in lista:
        print(f'  {r["mes"]} {r["columna"]:<28} referencia {r["referencia"]}: {r["cambiadas"]} celdas cambiadas, '
              f'{r["vacias"]} vacías', flush=True)
    escribir_json(p['csv'] / 'manifiesto_reparaciones.json', dict(
        escenario=a.escenario, csv_sin_reparar=str(p['csv_sin_reparar']), detector='etapa 07 (rangos por distancia)',
        rangos=str(a.rangos), rangos_201907='recalculados sin 201907 (201901-06 limpios)', meses=info, reparaciones=lista, segundos_detector=segundos, rangos_201907_comparacion=fuga))
    tabla = a.resultados / f'reparaciones_{a.escenario}.csv'
    tabla.parent.mkdir(parents=True, exist_ok=True)
    with tabla.open('w', encoding='utf-8', newline='\n') as f:
        f.write('mes,columna,referencia,filas,cambiadas,vacias\n')
        for r in lista:
            f.write(f'{r["mes"]},{r["columna"]},{r["referencia"]},{r["filas"]},{r["cambiadas"]},{r["vacias"]}\n')
    print(f'Listo en {time.monotonic() - t0:.0f} s -> {p["csv"]}; tabla {tabla}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
