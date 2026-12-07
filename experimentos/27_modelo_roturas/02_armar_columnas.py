"""Etapa 27, paso 2: las columnas de entrenamiento de un juego, armadas con el código del pipeline.

  1. Base DuckDB nueva en <trabajo>/<juego>/runtime (`churn_pipeline inicializar-bd`).
  2. Carga cada CSV del juego (`churn_pipeline cargar`, la misma validación de producción): los
     rotos de 01_romper_entrenamiento.py o, en el juego control, los limpios.
  3. Arma y guarda las 1.653 columnas de MAIN de cada mes de entrenamiento con
     `refresh.save_history_matrix`, lo mismo que hace la carga inicial del reentrenamiento. Usa la
     adaptación del borde de 03_banco.py: 201903 pide meses de 2018, que no están en el dataset;
     sus columnas quedan vacías, como en los bloques con los que se entrenó MAIN. Las máscaras del
     plan para los meses rotos de verdad (201904, 201905, 201907, 201910) quedan, como en los bloques.
  4. Control (siempre en el juego control; con --control en cualquiera): compara cada mes de
     entrenamiento con sus filas en los bloques de MAIN. En el control tienen que ser idénticas.

Escribe <trabajo>/<juego>/columnas.json (tiempos, filas, huellas) y, en el control,
resultados/control_columnas.json.

Uso (desde la raíz del repo; la VM, por el disco: unos 860 MB por mes de entrenamiento):
  PYTHONPATH=src .venv/bin/python experimentos/27_modelo_roturas/02_armar_columnas.py --juego banco_sin_solapamiento
"""
import argparse
import json
import time
from pathlib import Path

from comun27 import (AQUI, CSV_LIMPIO, DISENO, FUENTE, PLAN_MAIN, REPO, TRABAJO, banco, carpeta_juego,
                     escribir_json, leer_diseno, sha256)

BLOCKS = ['AC', 'CURADA', 'ACH_V', 'ACH_Q', 'ACH_T', 'ACH_Z', 'MVH', 'R']


def comparar_con_bloques(root, fuente, mes):
    """Celdas distintas entre las columnas guardadas del mes y sus filas en los bloques de MAIN."""
    import numpy as np
    from churn_pipeline.features import load_plan
    from churn_pipeline.refresh import matrix_dir
    plan = load_plan(PLAN_MAIN)
    carpeta = matrix_dir(root, plan.sha256)
    ids = np.load(carpeta / f'{mes}.ids.npy')
    x = np.load(carpeta / f'{mes}.npy', mmap_mode='r')
    bloques = Path(fuente) / 'exp/pipeline/bloques'
    with np.load(bloques / 'filas.npz', allow_pickle=False) as info:
        sel = np.flatnonzero(info['mes_fila'] == mes)
        clientes = info['cliente'][sel]
    lo, hi = int(sel[0]), int(sel[-1]) + 1
    if not np.array_equal(np.sort(clientes), ids):
        return dict(mes=mes, clientes_iguales=False)
    orden = np.argsort(clientes)
    columnas, distintas, celdas, offset = [], {}, 0, 0
    for nombre in BLOCKS:
        b = np.load(bloques / (nombre + '.npy'), mmap_mode='r')[lo:hi][orden]
        nombres = json.loads((bloques / (nombre + '.json')).read_text())
        parte = np.asarray(x[:, offset:offset + b.shape[1]])
        iguales = (parte == b) | (np.isnan(parte) & np.isnan(b))
        por_col = (~iguales).sum(axis=0)
        for j in np.flatnonzero(por_col):
            distintas[nombres[j]] = int(por_col[j])
        celdas += int(por_col.sum()); columnas += nombres; offset += b.shape[1]
    if columnas != list(plan.columns):
        raise ValueError('Orden de columnas distinto entre bloques y plan')
    return dict(mes=mes, clientes=int(len(ids)), clientes_iguales=True, columnas_distintas=len(distintas),
                celdas_distintas=celdas, detalle=dict(sorted(distintas.items(), key=lambda kv: -kv[1])[:30]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--juego', required=True)
    ap.add_argument('--diseno', type=Path, default=DISENO)
    ap.add_argument('--trabajo', type=Path, default=TRABAJO)
    ap.add_argument('--csv-limpio', type=Path, default=CSV_LIMPIO)
    ap.add_argument('--fuente', type=Path, default=FUENTE)
    ap.add_argument('--hilos', type=int, default=8)
    ap.add_argument('--memoria-gb', type=int, default=96, help='Límite de memoria de DuckDB (con 8 se queda corto aun con una muestra)')
    ap.add_argument('--control', action='store_true', help='Comparar también con los bloques (siempre en el juego control)')
    a = ap.parse_args()
    t0 = time.monotonic()
    diseno = leer_diseno(a.diseno)
    j = diseno['juegos'][a.juego]
    carpeta = carpeta_juego(a.trabajo, a.juego).resolve()
    csv = a.csv_limpio.resolve() if j.get('sin_roturas') else carpeta / 'csv'
    if not j.get('sin_roturas'):
        manifiesto = json.loads((carpeta / 'manifiesto_roturas.json').read_text(encoding='utf-8'))
        if [m['mes'] for m in manifiesto['meses']] != j['meses'] or manifiesto['problemas']:
            raise SystemExit('Faltan meses rotos o hubo problemas: correr antes 01_romper_entrenamiento.py')
    root = carpeta / 'runtime'
    if root.exists():
        raise SystemExit(f'Ya existe {root}: borrarla para empezar de cero')
    b = banco()
    print(f'1/3 Base nueva en {root}', flush=True)
    b.cli('inicializar-bd', '--root', root, salida=root / 'logs' / 'inicializar.json')
    print(f'2/3 Carga de {len(j["meses"])} meses desde {csv}', flush=True)
    cargas = []
    for mes in j['meses']:
        t = time.monotonic()
        b.cli('cargar', csv / f'{mes}.csv', '--root', root, '--engine', 'duckdb',
              '--schema', REPO / 'config' / 'validation.json', salida=root / 'logs' / f'cargar-{mes}.json')
        cargas.append(dict(mes=mes, sha256_csv=sha256(csv / f'{mes}.csv'), segundos=round(time.monotonic() - t, 1)))
        print(f'    {mes} cargado en {cargas[-1]["segundos"]} s', flush=True)
    print(f'3/3 Columnas de {j["meses_entrenamiento"]}', flush=True)
    from churn_pipeline.refresh import save_history_matrix
    b.parche_borde()
    columnas = []
    for mes in j['meses_entrenamiento']:
        r = save_history_matrix(root / 'state' / 'churn.duckdb', root, mes, PLAN_MAIN,
                                threads=a.hilos, memory_limit_gb=a.memoria_gb)
        columnas.append(r)
        print(f'    {mes}: {r["rows"]} filas en {r["seconds"]:.1f} s', flush=True)
    control = None
    if j.get('sin_roturas') or a.control:
        control = [comparar_con_bloques(root, a.fuente, mes) for mes in j['meses_entrenamiento']]
        for c in control:
            print(f'    control {c["mes"]}: clientes iguales {c["clientes_iguales"]}, '
                  f'{c.get("columnas_distintas")} columnas y {c.get("celdas_distintas")} celdas distintas de los bloques')
        if j.get('sin_roturas'):
            escribir_json(AQUI / 'resultados' / 'control_columnas.json',
                          dict(juego=a.juego, meses=control, identicas=all(c['clientes_iguales'] and c['celdas_distintas'] == 0
                                                                          for c in control)))
    resumen = dict(juego=a.juego, csv=str(csv), cargas=cargas, columnas=columnas, control=control,
                   segundos=round(time.monotonic() - t0, 1))
    escribir_json(carpeta / 'columnas.json', resumen)
    if j.get('sin_roturas') and not all(c['clientes_iguales'] and c['celdas_distintas'] == 0 for c in control):
        raise SystemExit('CONTROL: las columnas armadas desde el CSV no son las de los bloques')
    print(f'Listo en {time.monotonic() - t0:.0f} s')


if __name__ == '__main__':
    main()
