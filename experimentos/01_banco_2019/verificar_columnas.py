"""Control del banco: columnas que arma el pipeline contra los bloques del laboratorio.

Para un mes ya cargado en la base del banco, calcula las 1.653 columnas de MAIN
con el lector del pipeline (con la adaptación del borde de 03_banco.py) y las
compara con las filas de ese mes en los bloques de Experimentos Colaborativos,
que son las columnas con las que se entrenan los modelos.

Esperado: idénticas en 201908 y 201909. En 201910 difieren solo las columnas
que dependen de las 14 variables que el banco deja sin máscara (los bloques se
calcularon con la máscara de 201910). En un mes de historia de entrenamiento
(por ejemplo 201906) tienen que ser idénticas: es la comparación directa entre
las filas con las que se entrenó y lo que arma el pipeline. Usa unos 16 GB.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/01_banco_2019/verificar_columnas.py 201908
  .venv/bin/python experimentos/01_banco_2019/verificar_columnas.py 201906 --runtime runs/vm_c2-banco/runs/banco_2019
"""
import argparse
import importlib.util
import json
from pathlib import Path

from comun import AQUI, PLAN_MAIN, escribir_json, parametros

BLOCKS = ['AC', 'CURADA', 'ACH_V', 'ACH_Q', 'ACH_T', 'ACH_Z', 'MVH', 'R']


def main():
    import numpy as np
    from churn_pipeline.features import DuckDBFeatureReader, load_plan
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('mes', type=int)
    ap.add_argument('--parametros')
    ap.add_argument('--runtime', help='Base del banco a revisar (por defecto, runtime de parametros.json)')
    a = ap.parse_args()
    p = parametros(a.parametros)
    if a.runtime:
        p['runtime'] = Path(a.runtime).resolve()
    if not (p['runtime'] / 'state' / 'churn.duckdb').exists():
        raise SystemExit(f'No hay una base del banco en {p["runtime"]}')
    spec = importlib.util.spec_from_file_location('banco', AQUI / '03_banco.py')
    banco = importlib.util.module_from_spec(spec); spec.loader.exec_module(banco)
    banco.parche_borde()

    plan = load_plan(PLAN_MAIN)
    # Misma configuración que score_worker del pipeline (workflow.py).
    reader = DuckDBFeatureReader(p['runtime'] / 'state' / 'churn.duckdb', threads=min(p['hilos'], 8), memory_limit_gb=96)
    with reader.rows(a.mes, plan) as (cursor, summary):
        filas = list(cursor)
    ids = np.array([r[0] for r in filas], dtype=np.int64)
    banco_x = np.array([[np.nan if v is None else v for v in r[1:]] for r in filas], dtype=np.float32)

    bloques = p['fuente_bloques'] / 'exp/pipeline/bloques'
    with np.load(bloques / 'filas.npz', allow_pickle=False) as info:
        sel = np.flatnonzero(info['mes_fila'] == a.mes)
        clientes = info['cliente'][sel]
    lo, hi = int(sel[0]), int(sel[-1]) + 1
    columnas, partes = [], []
    for name in BLOCKS:
        partes.append(np.load(bloques / (name + '.npy'), mmap_mode='r')[lo:hi])
        columnas += json.loads((bloques / (name + '.json')).read_text())
    lab_x = np.hstack(partes)
    if columnas != list(plan.columns):
        raise ValueError('Orden de columnas distinto entre bloques y plan')
    orden = np.argsort(clientes)
    if not np.array_equal(clientes[orden], ids):
        raise ValueError('Los clientes del mes no coinciden')
    lab_x = lab_x[orden]

    iguales = (banco_x == lab_x) | (np.isnan(banco_x) & np.isnan(lab_x))
    por_columna = (~iguales).sum(axis=0)
    distintas = {columnas[j]: int(por_columna[j]) for j in np.flatnonzero(por_columna)}
    resumen = dict(mes=a.mes, clientes=len(ids), columnas=len(columnas),
                   columnas_distintas=len(distintas), celdas_distintas=int(por_columna.sum()),
                   meses_antes_del_dataset=summary.get('banco_meses_antes_del_dataset'),
                   detalle=dict(sorted(distintas.items(), key=lambda kv: -kv[1])))
    escribir_json(p['runtime'] / 'banco' / f'verificar_columnas_{a.mes}.json', resumen)
    print(json.dumps({k: v for k, v in resumen.items() if k != 'detalle'}, ensure_ascii=False))
    for k, v in list(resumen['detalle'].items())[:20]:
        print(f'  {k}: {v} clientes distintos')


if __name__ == '__main__':
    main()
