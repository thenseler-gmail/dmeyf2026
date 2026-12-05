"""Etapa 06, paso 1: el rango normal de cada señal, para cada columna.

Usa los cambios entre meses sanos de 2019, en los CSV limpios del banco: 201902 contra
201901, ..., 201907 contra 201906 (6 cambios). Se excluyen las celdas (mes, columna) que
el plan de MAIN ya marca como rotas (`broken_masks`), y una columna rota en el mes de
referencia se compara con su último mes sano.

Escribe resultados/rangos_normales.csv: columna, señal, mínimo, máximo y cuántos
cambios entraron.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/06_detector_columnas/01_rangos_normales.py
"""
import argparse
import time
from pathlib import Path

from detector import (REPO, RANGOS, SENALES, Meses, columnas_csv, guardar_rangos, plan_main, rango_normal,
                      restar_meses)

MESES_RANGO = [201902, 201903, 201904, 201905, 201906, 201907]


def calcular(carpeta, salida=RANGOS):
    _, mascaras = plan_main()
    cols = columnas_csv(Path(carpeta) / f'{MESES_RANGO[0]}.csv')
    meses = Meses(cols)
    valores = {c: {s: [] for s in SENALES} for c in cols}
    t0 = time.monotonic()
    for mes in MESES_RANGO:
        por_ref = {}
        for c in cols:
            if (mes, c) in mascaras:
                continue
            r = restar_meses(mes, 1)
            while (r, c) in mascaras:
                r = restar_meses(r, 1)
            por_ref.setdefault(r, []).append(c)
        for r, cs in por_ref.items():
            sen = meses.senales(meses.tabla('limpio', carpeta, mes), meses.tabla('limpio', carpeta, r), cs)
            for c, s in sen.items():
                for k in SENALES:
                    valores[c][k].append(s[k])
        print(f'{mes}: {sum(len(v) for v in por_ref.values())} columnas', flush=True)
    rangos = {c: {s: rango_normal(v[s]) for s in SENALES} for c, v in valores.items()}
    guardar_rangos(rangos, salida)
    print(f'Rangos de {len(rangos)} columnas en {time.monotonic() - t0:.1f} s -> {salida}')
    return rangos


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--csv', type=Path, default=REPO / 'runs' / 'banco_2019_csv', help='CSV limpios del banco')
    ap.add_argument('--salida', type=Path, default=RANGOS)
    a = ap.parse_args()
    calcular(a.csv.resolve(), a.salida)


if __name__ == '__main__':
    main()
