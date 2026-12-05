"""Etapa 11, paso 1: CSV del banco reparados como en la etapa 10, más la media columna.

Mismo detector que la etapa 10 (con la señal nueva). Además de sus reparaciones, en cada
columna marcada con vacíos que suben (y sin ceros que suben) llena solo las celdas vacías
con el valor del cliente en el mes de referencia.

Escribe <csv>/manifiesto_reparaciones.json y resultados/reparaciones_<escenario>.csv.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/11_media_columna/01_reparar_csv.py --escenario rota
  .venv/bin/python experimentos/11_media_columna/01_reparar_csv.py --escenario limpia
"""
import argparse
import importlib.util
import time
from pathlib import Path

from media import AQUI, a_reparar_11, escribir_reparados

spec = importlib.util.spec_from_file_location('reparar_10', AQUI.parent / '10_senal_no_ceros' / '01_reparar_csv.py')
r10 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r10)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--escenario', choices=('rota', 'limpia'), required=True)
    ap.add_argument('--parametros', type=Path, help='Otros parámetros (pruebas)')
    ap.add_argument('--rangos', type=Path, default=r10.RANGOS_07)
    ap.add_argument('--resultados', type=Path, default=AQUI / 'resultados')
    a = ap.parse_args()
    p = r10.rutas(a.escenario, a.parametros, aqui=AQUI)
    t0 = time.monotonic()
    res = r10.detectar_escenario(p, a.rangos)
    lista = a_reparar_11(res)
    media = [r for r in lista if r['modo'] == 'vacias']
    print(f'Detector de la etapa 10 sobre {p["csv_sin_reparar"]}: {len(lista)} columnas a reparar '
          f'({len(lista) - len(media)} como la etapa 10; {len(media)} de media columna, solo las celdas vacías)', flush=True)
    meses_banco = p['meses_historia'] + p['meses_nuevos']
    info = escribir_reparados(p['csv_sin_reparar'], p['csv'], meses_banco, lista)
    for r in media:
        print(f'  media columna: {r["mes"]} {r["columna"]} referencia {r["referencia"]}: llegaron vacías {r["llegaron_vacias"]}, '
              f'llenadas {r["cambiadas"]}, siguen vacías {r["vacias"]} de {r["filas"]}', flush=True)
    r10.escribir_json(p['csv'] / 'manifiesto_reparaciones.json', dict(
        escenario=a.escenario, csv_sin_reparar=str(p['csv_sin_reparar']),
        detector='el de la etapa 10 (etapa 07 + señal de distintos de cero)', rangos=str(a.rangos), meses=info,
        reparaciones=lista,
        reparaciones_como_10=[f'{r["mes"]} {r["columna"]} {r["referencia"]}' for r in lista if r['modo'] == 'columna'],
        reparaciones_media_columna=[f'{r["mes"]} {r["columna"]} {r["referencia"]}' for r in media],
        segundos_detector={str(m): res[m]['segundos'] for m in res}))
    r10.tabla(a.resultados / f'reparaciones_{a.escenario}.csv', lista,
              campos=('mes', 'columna', 'referencia', 'modo', 'filas', 'llegaron_vacias', 'cambiadas', 'vacias'))
    print(f'Listo en {time.monotonic() - t0:.0f} s -> {p["csv"]}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
