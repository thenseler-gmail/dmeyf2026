"""Etapa 07, paso 1: rangos normales a 1, 2, 3 y 4 meses de distancia.

  - 1 mes: copia del de la etapa 06 (así el único cambio de la etapa son las distancias
    mayores).
  - 2, 3 y 4 meses: todos los pares de meses sanos a esa distancia exacta en 201901-07
    (5, 4 y 3 pares) de los CSV limpios, sin las celdas de `broken_masks` (ni en el mes
    ni en la referencia).

Escribe resultados/rangos_por_distancia.csv.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/07_detector_cascada/01_rangos_por_distancia.py
"""
import argparse
import time
from pathlib import Path

from cascada import (DISTANCIAS, MESES_SANOS, RANGOS, RANGOS_06, REPO, SENALES, Meses, columnas_csv, guardar,
                     leer_rangos, plan_main, rango_normal, restar_meses)


def calcular(carpeta, rangos_06=RANGOS_06, salida=RANGOS):
    _, mascaras = plan_main()
    cols = columnas_csv(Path(carpeta) / f'{MESES_SANOS[0]}.csv')
    uno = leer_rangos(rangos_06)
    if sorted(uno) != sorted(cols):
        raise SystemExit('Los rangos de la etapa 06 no tienen las mismas columnas que los CSV')
    rangos = {(c, 1): uno[c] for c in cols}
    meses = Meses(cols)
    t0 = time.monotonic()
    for d in DISTANCIAS[1:]:
        valores = {c: {s: [] for s in SENALES} for c in cols}
        pares = [(t, restar_meses(t, d)) for t in MESES_SANOS if restar_meses(t, d) in MESES_SANOS]
        for t, r in pares:
            sanas = [c for c in cols if (t, c) not in mascaras and (r, c) not in mascaras]
            sen = meses.senales(meses.tabla('limpio', carpeta, t), meses.tabla('limpio', carpeta, r), sanas)
            for c, s in sen.items():
                for k in SENALES:
                    valores[c][k].append(s[k])
        for c in cols:
            rangos[(c, d)] = {s: rango_normal(valores[c][s]) for s in SENALES}
        print(f'{d} meses: {len(pares)} pares {pares}', flush=True)
    guardar(rangos, salida)
    print(f'Rangos de {len(cols)} columnas a {list(DISTANCIAS)} meses en {time.monotonic() - t0:.1f} s -> {salida}')
    return rangos


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--csv', type=Path, default=REPO / 'runs' / 'banco_2019_csv', help='CSV limpios del banco')
    ap.add_argument('--rangos-06', type=Path, default=RANGOS_06)
    ap.add_argument('--salida', type=Path, default=RANGOS)
    a = ap.parse_args()
    calcular(a.csv.resolve(), a.rangos_06, a.salida)


if __name__ == '__main__':
    main()
