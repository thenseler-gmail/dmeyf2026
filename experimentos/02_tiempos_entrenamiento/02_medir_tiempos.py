"""Paso 2: cuánto tarda entrenar una semilla de MAIN según la ventana y los núcleos.

Para cada ventana del examen (4, 8, 12 y 17 meses, para predecir 202009) arma
una matriz con la cantidad real de filas de esa ventana, construye el dataset de
LightGBM y entrena las primeras semillas de producción con la receta y los
hiperparámetros de MAIN. No guarda modelos: solo se miden tiempos.

Cómo se arma una ventana sin usar 2020: las únicas filas con las 1.653 columnas
calculadas son las de 201903–201910 (bloques de Experimentos Colaborativos). Se
repiten en orden hasta llegar a las filas de la ventana (resultados/filas_por_mes.json,
paso 1). El tiempo de LightGBM depende de cuántas filas y columnas hay, no de
cuáles son; la clase es la de 2019.

Antes de las ventanas corre un control: 201903–06 tal cual (506.871 filas, sin
repetir), 1 semilla, con los hilos principales. En la VM del banco (c2d-highmem-8,
8 hilos) tardó unos 114 s por semilla: tiene que dar parecido.

Registra por corrida: filas, segundos para armar la matriz desde los archivos,
segundos para construir el dataset, segundos por semilla, hilos y memoria
máxima. Con eso calcula cuántas semillas entran en el tiempo libre del mes
(900 − mes sin reentrenar − margen, en parametros.json). Guarda después de cada
corrida, así un corte no pierde lo medido.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/02_tiempos_entrenamiento/02_medir_tiempos.py --maquina c2d-highmem-8
  # prueba corta en la Mac
  .venv/bin/python experimentos/02_tiempos_entrenamiento/02_medir_tiempos.py --maquina mac-prueba \\
      --arboles 5 --max-filas 60000 --ventanas 4 8
"""
import argparse
import gc
import json
import math
import platform
import resource
import statistics
import time
from pathlib import Path

from comun_tiempos import PLAN_MAIN, RESULTADOS, entrenar_main, escribir_json, parametros


def memoria_maxima_gb():
    r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(r / (1024 ** 3 if platform.system() == 'Darwin' else 1024 ** 2), 2)


def cargar_fuente(p, em, np):
    """Bloques en disco (mmap), nombres de columnas y clase de 201903–201910, verificados contra el plan."""
    import duckdb
    plan = json.loads(PLAN_MAIN.read_text(encoding='utf-8'))
    bloques = p['fuente_bloques'] / 'exp/pipeline/bloques'
    parquet = p['fuente_bloques'] / 'data/base_2019.parquet'
    con = duckdb.connect()
    frame = con.execute('SELECT foto_mes, numero_de_cliente, clase_ternaria FROM read_parquet(?) '
                        'WHERE foto_mes BETWEEN 201903 AND 201910 ORDER BY foto_mes, numero_de_cliente',
                        [str(parquet)]).fetchdf()
    con.close()
    with np.load(bloques / 'filas.npz', allow_pickle=False) as info:
        if not (np.array_equal(info['mes_fila'], frame.foto_mes.to_numpy())
                and np.array_equal(info['cliente'], frame.numero_de_cliente.to_numpy())):
            raise ValueError('Las filas de los bloques difieren de la base de 2019')
    arrays, columnas = [], []
    for name in em.BLOCKS:
        arr = np.load(bloques / (name + '.npy'), mmap_mode='r', allow_pickle=False)
        names = json.loads((bloques / (name + '.json')).read_text())
        if arr.dtype != np.float32 or arr.shape != (len(frame), len(names)):
            raise ValueError('Bloque inválido ' + name)
        arrays.append(arr); columnas.extend(names)
    if columnas != plan['columns']:
        raise ValueError('Nombres u orden de columnas distintos del plan de MAIN')
    return arrays, columnas, frame.foto_mes.to_numpy(), frame.clase_ternaria.to_numpy()


def armar_matriz(arrays, ncol, lo, hi, filas, np):
    """filas x ncol con las filas lo:hi de los bloques, repetidas en orden hasta completar."""
    X = np.empty((filas, ncol), dtype=np.float32)
    base = hi - lo
    off = 0
    for arr in arrays:
        w = arr.shape[1]
        for start in range(0, filas, base):
            k = min(base, filas - start)
            X[start:start + k, off:off + w] = arr[lo:lo + k]
        off += w
    return X


def repetir(v, filas, np):
    return v[np.arange(filas) % len(v)]


def medir(nombre, filas, lo, hi, hilos_lista, semillas, arrays, columnas, clases, em, args, np, lgb):
    t = time.monotonic()
    X = armar_matriz(arrays, len(columnas), lo, hi, filas, np)
    seg_matriz = time.monotonic() - t
    c = repetir(clases[lo:hi], filas, np)
    y = np.isin(c, ['BAJA+1', 'BAJA+2']).astype(np.int8)
    w = np.where(c == 'BAJA+2', 3, 1).astype(np.float32)
    params = dict(em.PARAMS, num_threads=hilos_lista[0])
    t = time.monotonic()
    d = lgb.Dataset(X, label=y, weight=w, feature_name=columnas,
                    params={k: params[k] for k in ('max_bin', 'feature_pre_filter', 'data_random_seed', 'num_threads')},
                    free_raw_data=True).construct()
    seg_dataset = time.monotonic() - t
    del X; gc.collect()
    corridas = []
    for hilos in hilos_lista:
        segs = []
        for seed in semillas:
            print(f'  {nombre}: {filas} filas, {hilos} hilos, semilla {seed}', flush=True)
            t = time.monotonic()
            lgb.train(dict(em.PARAMS, num_threads=hilos, seed=seed), d, num_boost_round=args.arboles)
            segs.append(round(time.monotonic() - t, 3))
            print(f'    {segs[-1]:.1f} s', flush=True)
        corridas.append(dict(ventana=nombre, filas=filas, hilos=hilos, semillas=list(semillas),
                             segundos_por_semilla=segs, mediana_segundos_por_semilla=round(statistics.median(segs), 3),
                             segundos_matriz=round(seg_matriz, 3), segundos_dataset=round(seg_dataset, 3),
                             hilos_dataset=hilos_lista[0], memoria_maxima_gb=memoria_maxima_gb()))
    del d; gc.collect()
    return corridas


def presupuesto(c, p):
    libre = p['limite_segundos'] - p['segundos_mes_sin_reentrenar'] - p['margen_segundos']
    preparar = c['segundos_matriz'] + c['segundos_dataset']
    entran = max(0, math.floor((libre - preparar) / c['mediana_segundos_por_semilla']))
    return dict(segundos_libres_del_mes=libre, semillas_que_entran=entran)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--maquina', required=True, help='Tipo de máquina, por ejemplo c2d-highmem-8 (va en el nombre del resultado)')
    ap.add_argument('--parametros')
    ap.add_argument('--ventanas', type=int, nargs='+', help='Solo estas ventanas, en meses (por defecto, parametros.json)')
    ap.add_argument('--sin-control', action='store_true', help='No correr el control de 201903–06')
    ap.add_argument('--arboles', type=int, help='Solo para pruebas; MAIN usa 451')
    ap.add_argument('--max-filas', type=int, help='Solo para pruebas: tope de filas por ventana')
    ap.add_argument('--salida', help='Por defecto resultados/tiempos_<maquina>.json')
    ap.add_argument('--filas', help='Otro filas_por_mes.json (por defecto, el de resultados/)')
    a = ap.parse_args()
    import numpy as np
    import lightgbm as lgb
    em = entrenar_main()
    if lgb.__version__ != '4.7.0':
        raise SystemExit('Se espera LightGBM 4.7.0')
    a.arboles = a.arboles or em.ARBOLES
    prueba = a.arboles != em.ARBOLES or a.max_filas is not None
    p = parametros(a.parametros)
    filas_json = Path(a.filas) if a.filas else RESULTADOS / 'filas_por_mes.json'
    if not filas_json.exists():
        raise SystemExit('Falta resultados/filas_por_mes.json: correr antes 01_contar_filas.py')
    ventanas = json.loads(filas_json.read_text())['ventanas']
    elegidas = a.ventanas or p['ventanas_meses']
    if any(str(n) not in ventanas for n in elegidas):
        raise SystemExit(f'Ventanas sin conteo de filas: {elegidas}')
    salida = RESULTADOS / f"tiempos_{a.maquina}{'_prueba' if prueba else ''}.json" if not a.salida else a.salida
    semillas = em.PRIMERAS_SEMILLAS[:p['semillas_por_ventana']]

    t0 = time.monotonic()
    arrays, columnas, meses_fila, clases = cargar_fuente(p, em, np)
    res = dict(maquina=a.maquina, prueba=prueba, arboles=a.arboles, columnas=len(columnas),
               python=platform.python_version(), numpy=np.__version__, lightgbm=lgb.__version__,
               sistema=platform.system(), arquitectura=platform.machine(), parametros={k: v for k, v in p.items()
               if k not in ('dataset', 'fuente_bloques')}, corridas=[])
    print(f'Fuente verificada: {len(meses_fila)} filas, {len(columnas)} columnas ({time.monotonic() - t0:.0f} s)', flush=True)

    def guardar():
        escribir_json(salida, res)

    if not a.sin_control:
        idx = np.flatnonzero(np.isin(meses_fila, [201903, 201904, 201905, 201906]))
        lo, hi = int(idx[0]), int(idx[-1]) + 1
        filas = hi - lo if a.max_filas is None else min(hi - lo, a.max_filas)
        for c in medir('control 201903-06', filas, lo, lo + filas, [p['hilos']], semillas[:1],
                       arrays, columnas, clases, em, a, np, lgb):
            res['corridas'].append(dict(c, **presupuesto(c, p), control=True)); guardar()
    for n in sorted(elegidas):
        filas = ventanas[str(n)]['filas'] if a.max_filas is None else min(ventanas[str(n)]['filas'], a.max_filas)
        hilos = [p['hilos']] + ([p['hilos_repeticion']] if n in p['ventanas_con_repeticion'] else [])
        for c in medir(f'{n} meses', filas, 0, len(meses_fila), hilos, semillas,
                       arrays, columnas, clases, em, a, np, lgb):
            res['corridas'].append(dict(c, **presupuesto(c, p), meses=ventanas[str(n)]['meses'], control=False)); guardar()

    res['total_segundos'] = round(time.monotonic() - t0, 1)
    guardar()
    libre = res['corridas'][0]['segundos_libres_del_mes'] if res['corridas'] else 0
    print(f"\n{'corrida':<18} {'filas':>9} {'hilos':>5} {'matriz s':>8} {'dataset s':>9} {'s/semilla':>9} {'GB máx':>7} {'semillas en ' + str(libre) + ' s':>17}")
    for c in res['corridas']:
        print(f"{c['ventana']:<18} {c['filas']:>9} {c['hilos']:>5} {c['segundos_matriz']:>8.1f} {c['segundos_dataset']:>9.1f} "
              f"{c['mediana_segundos_por_semilla']:>9.1f} {c['memoria_maxima_gb']:>7.1f} {c['semillas_que_entran']:>17}")
    print(f'\nGuardado en {salida} ({res["total_segundos"]:.0f} s)')


if __name__ == '__main__':
    main()
