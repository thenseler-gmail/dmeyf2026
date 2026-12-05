"""Paso 2 del banco: entrenar MAIN con la receta de producción y otros meses.

Copia parametrizada de tools/train_main_2019.py (que queda intacto). Cambia solo:
  - los meses de entrenamiento (por defecto, los del estático del banco);
  - cuántas semillas y desde cuál de la lista de producción;
  - el id de estrategia, los hilos y, para pruebas, la cantidad de árboles;
  - opcional, --vaciar-bloque: las columnas de ese bloque quedan vacías (NaN)
    al entrenar. El modelo conserva las 1.653 columnas (el pipeline lo puntúa)
    pero no las usa. No es lo mismo que sacarlas: LightGBM sortea las columnas
    de cada árbol entre todas, también las vacías (etapa 03).
Mismas verificaciones de la fuente (huellas de los bloques, filas, clase
reconstruida), mismos hiperparámetros, peso 3 para BAJA+2 y las mismas 20
semillas de producción. El paquete que sale (manifest.json + model_<semilla>.txt)
se instala con churn_pipeline.releases, igual que el de producción.

Ejemplos (desde dmeyf2026/):
  # estático del banco, 20 semillas
  .venv/bin/python experimentos/01_banco_2019/02_entrenar_main.py --release-id banco-estatico-201903-06-v1
  # paquete de prueba: 1 semilla, la primera
  .venv/bin/python experimentos/01_banco_2019/02_entrenar_main.py --release-id banco-prueba-oficial --semillas 1
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import time

from comun import PLAN_MAIN, escribir_json, parametros, restar_meses, sha256

BLOCKS = ['AC', 'CURADA', 'ACH_V', 'ACH_Q', 'ACH_T', 'ACH_Z', 'MVH', 'R']
HASHES = ['955c386c90580edbe8934d8260da4903', '7a304da5333ade4dcb6a4391cf21f164',
          '566c26e7b6a2bbd302ab522360a56450', 'c3b5a0d9a2fd3e9c27c8c1a0510c3cba',
          '0bf9ab4209286cc35551629d43f8d27c', '0d5b5bbff416a883d9331ec846af31b9',
          'c733fb853a4cf9bd18f7ce710e5e0cd6', '317fbab9bc1a2cd8f394fe33206de956']
# Hiperparámetros de producción (prueba 27 de Optuna), idénticos a tools/train_main_2019.py.
PARAMS = dict(objective='binary', metric='auc', boosting='gbdt', max_bin=31,
              bagging_freq=1, lambda_l1=0.0, lambda_l2=0.0, min_gain_to_split=0.0,
              feature_pre_filter=False, num_threads=8, deterministic=True,
              force_col_wise=True, verbose=-1, num_leaves=113,
              min_data_in_leaf=1852, learning_rate=0.01391671442151648,
              feature_fraction=0.29874911813255606,
              bagging_fraction=0.7560705071238571, data_random_seed=979201)
ARBOLES = 451
PRIMERAS_SEMILLAS = [294103, 342929, 161093, 677561, 431077, 330679, 511579, 312773, 118147, 567529]


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def semillas_produccion(np):
    sieve = np.ones(1_000_000, dtype=bool); sieve[:2] = False
    for i in range(2, 1001):
        if sieve[i]: sieve[i*i::i] = False
    primes = np.flatnonzero(sieve[100_000:]) + 100_000
    seeds = np.random.default_rng(979201).choice(primes, size=20, replace=False).tolist()
    require(seeds[:10] == PRIMERAS_SEMILLAS, 'Cambió la generación de semillas de producción')
    return seeds


def train(a):
    import fcntl
    import duckdb
    import lightgbm as lgb
    import numpy as np
    require(lgb.__version__ == '4.7.0', 'Se espera LightGBM 4.7.0')
    p = parametros(a.parametros)
    meses = a.meses or p['meses_entrenamiento_estatico']
    require(meses == sorted(set(meses)) and 201903 <= meses[0] and meses[-1] <= p['ultimo_mes_con_clase'],
            'Meses de entrenamiento fuera de 201903..último mes con clase')
    puntua = a.puntua_desde or p['meses_nuevos'][0]
    require(puntua in p['meses_nuevos'], f'--puntua-desde tiene que ser uno de {p["meses_nuevos"]}')
    require(meses[-1] <= restar_meses(puntua, 2),
            f'Un modelo que puntúa desde {puntua} solo puede usar clase hasta {restar_meses(puntua, 2)} (t-2)')
    require(re.fullmatch(r'[a-z0-9][a-z0-9-]{0,99}', a.release_id), 'release-id: minúsculas, números y guiones')
    require(a.arboles == ARBOLES or 'prueba' in a.release_id,
            'Con otra cantidad de árboles el release-id tiene que decir "prueba"')
    hilos = a.hilos or p['hilos']
    params = dict(PARAMS, num_threads=hilos)
    out = (Path(a.salida) if a.salida else p['releases'] / a.release_id).resolve()
    out.mkdir(parents=True, exist_ok=True)
    source = p['fuente_bloques']
    with (out / 'training.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        started = time.monotonic()
        plan = json.loads(PLAN_MAIN.read_text(encoding='utf-8'))
        require(plan['recipe'] == 'PAQ_MAIN' and len(plan['columns']) == 1653, 'Se espera la receta PAQ MAIN congelada')
        blocks = source / 'exp/pipeline/bloques'
        parquet = source / 'data/base_2019.parquet'
        print('PREFLIGHT: fuente, columnas y clase', flush=True)
        con = duckdb.connect()
        con.read_parquet(str(parquet)).create_view('base')
        require(con.execute('SELECT min(foto_mes),max(foto_mes),count(*) FROM base').fetchone()
                == (201901, 201912, 1563565), 'Rango o población inesperados en la base de 2019')
        require(con.execute('SELECT count(*) FROM base WHERE foto_mes>201910 AND clase_ternaria IS NOT NULL').fetchone()[0] == 0,
                'Hay clase después de 201910')
        # Clase reconstruida solo con la secuencia de clientes de 2019 (igual que producción).
        mismatch = con.execute('''WITH seq AS (
            SELECT numero_de_cliente,foto_mes,clase_ternaria,
              (foto_mes//100)*12+foto_mes%100 AS p0,
              lead((foto_mes//100)*12+foto_mes%100) OVER w AS p1,
              lead((foto_mes//100)*12+foto_mes%100,2) OVER w AS p2
            FROM base WINDOW w AS(PARTITION BY numero_de_cliente ORDER BY foto_mes)),
          labels AS (SELECT *, CASE
            WHEN p1=p0+1 AND (p2 IS NULL OR p2>p0+2) THEN 'BAJA+2'
            WHEN p1 IS NULL OR p1>p0+1 THEN 'BAJA+1'
            ELSE 'CONTINUA' END AS expected FROM seq)
          SELECT count(*) FROM labels WHERE foto_mes<=201910
            AND clase_ternaria IS DISTINCT FROM expected''').fetchone()[0]
        require(mismatch == 0, 'La clase guardada difiere de la reconstrucción independiente')
        frame = con.execute('SELECT foto_mes,numero_de_cliente,clase_ternaria FROM base WHERE foto_mes BETWEEN 201903 AND 201910 ORDER BY foto_mes,numero_de_cliente').fetchdf()
        con.close()
        with np.load(blocks / 'filas.npz', allow_pickle=False) as info:
            require(np.array_equal(info['mes_fila'], frame.foto_mes.to_numpy()) and
                    np.array_equal(info['cliente'], frame.numero_de_cliente.to_numpy()),
                    'Las filas de los bloques difieren de la fuente')
        months = frame.foto_mes.to_numpy()
        sel = np.isin(months, meses)
        idx = np.flatnonzero(sel)
        require(len(idx) > 0 and idx[-1] - idx[0] + 1 == len(idx), 'Los meses elegidos no son contiguos en los bloques')
        lo, hi = int(idx[0]), int(idx[-1]) + 1
        classes = frame.clase_ternaria.to_numpy()[lo:hi]
        require(set(classes) == {'CONTINUA', 'BAJA+1', 'BAJA+2'}, 'Clases inesperadas')
        arrays, columns, evidence = [], [], []
        for name, expected in zip(BLOCKS, HASHES):
            arr = np.load(blocks / (name + '.npy'), mmap_mode='r', allow_pickle=False)
            names = json.loads((blocks / (name + '.json')).read_text())
            require(arr.dtype == np.float32 and arr.shape == (len(frame), len(names)), 'Bloque inválido ' + name)
            if not a.sin_huellas:
                h = hashlib.blake2b(digest_size=16)
                for start in range(0, len(arr), 20000):
                    chunk = arr[start:start+20000]
                    require(not np.isinf(chunk).any(), 'Valor infinito en ' + name)
                    h.update(chunk.tobytes(order='C'))
                require(h.hexdigest() == expected, 'Huella distinta en el bloque ' + name)
            arrays.append(arr); columns.extend(names)
            evidence.append(dict(block=name, blake2b16=expected, columns=len(names), verified=not a.sin_huellas))
            print('VERIFICADO' if not a.sin_huellas else 'SIN HUELLA', name, arr.shape, flush=True)
        require(columns == plan['columns'], 'Nombres u orden de columnas distintos del plan SQL')
        vaciar = sorted(set(a.vaciar_bloque or []))
        require(set(vaciar) <= set(BLOCKS), f'--vaciar-bloque tiene que ser uno de {BLOCKS}')
        vacias = [c for name in vaciar for c in json.loads((blocks / (name + '.json')).read_text())]
        todas = semillas_produccion(np)
        seeds = todas[a.desde:a.desde + (a.semillas or p['semillas'])]
        require(len(seeds) >= 1, 'Ninguna semilla elegida')
        provenance = dict(schema_version=1, release_id=a.release_id, strategy=a.estrategia,
            source_commit=plan['source_commit'], training_months=meses,
            source_months=list(range(201901, 201913)), training_rows=hi - lo,
            label_counts={c: int((classes == c).sum()) for c in sorted(set(classes))},
            target=dict(positive=['BAJA+1', 'BAJA+2'], weight_baja2=3,
                        score_semantics='weighted_binary_score_not_calibrated_baja2_probability'),
            feature_plan=plan, feature_plan_sha256=hashlib.sha256(canonical(plan).encode()).hexdigest(),
            source_parquet_sha256=sha256(parquet), blocks=evidence, params=params,
            num_boost_round=a.arboles, seeds=seeds, seed_offset=a.desde, aggregation='arithmetic_mean',
            purpose='BANCO_2019', trainer='experimentos/01_banco_2019/02_entrenar_main.py',
            environment=dict(python=platform.python_version(), numpy=np.__version__,
                             duckdb=duckdb.__version__, lightgbm=lgb.__version__,
                             machine=platform.machine(), system=platform.system()),
            campaign_policy=None)
        if vaciar:   # solo se agrega si se usa: los paquetes de siempre conservan su firma
            provenance['emptied_blocks'] = dict(blocks=vaciar, columns=len(vacias), value='NaN')
        signature = hashlib.sha256(canonical(provenance).encode()).hexdigest()
        state_path = out / 'state.json'
        state = json.loads(state_path.read_text()) if state_path.exists() else dict(signature=signature, models=[])
        require(state['signature'] == signature, 'Ya hay otra corrida con otra firma en esta carpeta')
        for entry in state['models']:
            require(entry['seed'] in seeds and sha256(out / entry['file']) == entry['sha256'], 'Checkpoint inválido')
        escribir_json(out / 'training.json', provenance)
        escribir_json(state_path, state)
        if a.validate_only:
            print('PREFLIGHT_OK', signature, 'filas', hi - lo, 'semillas', seeds, flush=True)
            return
        tiempos = dict(maquina=platform.machine(), sistema=platform.system(), hilos=hilos,
                       filas=hi - lo, columnas=len(columns), meses=meses, arboles=a.arboles,
                       preflight_segundos=round(time.monotonic() - started, 3))
        completed = {m['seed'] for m in state['models']}
        if len(completed) < len(seeds):
            t = time.monotonic()
            X = np.empty((hi - lo, len(columns)), dtype=np.float32)
            offset = 0
            for name, arr in zip(BLOCKS, arrays):
                if name in vaciar:
                    X[:, offset:offset + arr.shape[1]] = np.nan
                else:
                    X[:, offset:offset + arr.shape[1]] = arr[lo:hi]
                offset += arr.shape[1]
            sample = X[::max(1, len(X) // 256)][:256].copy()
            y = np.isin(classes, ['BAJA+1', 'BAJA+2']).astype(np.int8)
            weight = np.where(classes == 'BAJA+2', 3, 1).astype(np.float32)
            d = lgb.Dataset(X, label=y, weight=weight, feature_name=columns,
                params={k: params[k] for k in ('max_bin', 'feature_pre_filter', 'data_random_seed', 'num_threads')},
                free_raw_data=True).construct()
            del X
            tiempos['dataset_segundos'] = round(time.monotonic() - t, 3)
            for seed in seeds:
                if seed in completed: continue
                t = time.monotonic()
                print('ENTRENANDO', seed, len(state['models']), '/', len(seeds), flush=True)
                model = lgb.train(dict(params, seed=seed), d, num_boost_round=a.arboles)
                filename = f'model_{seed}.txt'; tmp = out / (filename + '.tmp')
                model.save_model(str(tmp))
                restored = lgb.Booster(model_file=str(tmp))
                pred = model.predict(sample, num_threads=hilos)
                pred2 = restored.predict(sample, num_threads=hilos)
                require(np.array_equal(pred, pred2) and np.isfinite(pred).all() and
                        ((pred >= 0) & (pred <= 1)).all(), 'Falló la vuelta del modelo guardado')
                require(restored.feature_name() == columns and restored.current_iteration() == a.arboles,
                        'El modelo guardado no cumple el contrato')
                if vaciar:
                    imp = dict(zip(columns, restored.feature_importance()))
                    require(all(imp[c] == 0 for c in vacias), 'El modelo usa columnas que tenían que estar vacías')
                os.replace(tmp, out / filename)
                entry = dict(seed=seed, file=filename, sha256=sha256(out / filename),
                             seconds=round(time.monotonic() - t, 3), roundtrip_exact=True)
                state['models'].append(entry)
                escribir_json(state_path, state)
                print('GUARDADO', json.dumps(entry), flush=True)
        manifest = dict(provenance, training_signature=signature, models=state['models'], status='TRAINED_NOT_ACTIVATED')
        require(len(manifest['models']) == len(seeds), 'Ensamble incompleto')
        escribir_json(out / 'manifest.json', manifest)
        segs = [m['seconds'] for m in state['models']]
        tiempos.update(segundos_por_semilla=segs, total_segundos=round(time.monotonic() - started, 3))
        escribir_json(out / 'tiempos.json', tiempos)
        print('COMPLETO', len(segs), 'modelos; segundos por semilla', segs, flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--release-id', required=True)
    ap.add_argument('--estrategia', default='tp_main_optuna27', help='Id de estrategia del pipeline')
    ap.add_argument('--meses', type=int, nargs='+', help='Por defecto: meses_entrenamiento_estatico')
    ap.add_argument('--puntua-desde', type=int, help='Primer mes nuevo que va a puntuar el modelo; controla t-2 (por defecto, el primero de meses_nuevos)')
    ap.add_argument('--semillas', type=int, help='Cuántas semillas (por defecto, parametros.json)')
    ap.add_argument('--desde', type=int, default=0, help='Primera semilla de la lista de producción (0 a 19)')
    ap.add_argument('--hilos', type=int, help='Por defecto, parametros.json')
    ap.add_argument('--arboles', type=int, default=ARBOLES, help='Solo para pruebas; producción usa 451')
    ap.add_argument('--salida', help='Carpeta del paquete (por defecto <releases>/<release-id>)')
    ap.add_argument('--parametros', help='Otro parametros.json')
    ap.add_argument('--sin-huellas', action='store_true', help='Solo para pruebas: no recalcular huellas de bloques')
    ap.add_argument('--vaciar-bloque', action='append', help='Bloque cuyas columnas quedan vacías al entrenar (repetible)')
    ap.add_argument('--validate-only', action='store_true')
    train(ap.parse_args())
