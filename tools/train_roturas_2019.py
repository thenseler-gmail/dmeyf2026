"""Release offline de la estrategia de comparación `modelo_roturas`: MAIN fijo entrenado con columnas rotas a propósito.

Copia de tools/train_sin90_2019.py (que queda intacto) con estos cambios (etapa 27):
  - las columnas no salen de los bloques de Experimentos Colaborativos: salen de los CSV de 2019
    rotos a propósito (experimentos/27_modelo_roturas/01_romper_entrenamiento.py), cargados en una
    base propia y armados con el código del pipeline (02_armar_columnas.py). En cada mes, 5 columnas
    importantes rotas, una por cada tipo de la clase (cero, media columna, mezcla, ruido, escala);
  - la clase sale de base_2019.parquet, cruzada por cliente, con la misma reconstrucción de control;
  - el manifiesto lleva la lista de roturas (mes, tipo, columna, fuerza) y la huella de su manifiesto.
Igual que control_sin90: las 90 columnas del bloque ACH_T vacías (NaN) al entrenar (importancia 0,
controlada), 3 semillas (las tres primeras de producción), mismos hiperparámetros y árboles que MAIN,
peso 3 para BAJA+2, 8 hilos. Con el juego `control` (CSV limpios) tiene que dar los mismos modelos
que el paquete sin90-estatico del banco. Se retoma por semilla si se corta. Nunca lo llama el
pipeline mensual.

Si no están las columnas del juego, las arma: corre 01_romper_entrenamiento.py y 02_armar_columnas.py
(necesita runs/banco_2019_csv, los CSV de 2019 del banco). Así lo puede llamar rearmar_modelos.sh
con los mismos argumentos que los otros entrenadores.

Uso (desde dmeyf2026/; Linux o Mac con LightGBM 4.7.0):
  .venv/bin/python tools/train_roturas_2019.py --source runs/fuente_main --plan config/features_paq_main.json \\
      --output artifacts/models/releases/roturas-estatico-201903-10-v1 --release-id roturas-estatico-201903-10-v1
  # modelos del banco: --juego banco_sin_solapamiento (o banco_libre, control) y su release-id
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import time

REPO = Path(__file__).resolve().parents[1]
E27 = REPO / 'experimentos' / '27_modelo_roturas'
PARAMS = dict(objective='binary', metric='auc', boosting='gbdt', max_bin=31,
              bagging_freq=1, lambda_l1=0.0, lambda_l2=0.0, min_gain_to_split=0.0,
              feature_pre_filter=False, num_threads=8, deterministic=True,
              force_col_wise=True, verbose=-1, num_leaves=113,
              min_data_in_leaf=1852, learning_rate=0.01391671442151648,
              feature_fraction=0.29874911813255606,
              bagging_fraction=0.7560705071238571, data_random_seed=979201)
STRATEGY = 'modelo_roturas'
EMPTIED = ['ACH_T']          # como control_sin90 (decisión 5 de la etapa 27)
SEEDS = 3
ROUNDS = 451


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(8*1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def atomic_json(path, value):
    path = Path(path)
    tmp = path.with_suffix(path.suffix+'.tmp')
    with tmp.open('w', encoding='utf-8') as f:
        f.write(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)+'\n')
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def preparar_columnas(args, juego, meses):
    """Corre los pasos 1 y 2 de la etapa 27 si faltan las columnas del juego."""
    from churn_pipeline.features import load_plan
    from churn_pipeline.refresh import matrix_dir
    folder = matrix_dir(args.trabajo/juego/'runtime', load_plan(args.plan).sha256)
    if all((folder/f'{m}.json').exists() for m in meses):
        return folder
    env = dict(os.environ, PYTHONPATH=str(REPO/'src'))
    comunes = ['--juego', juego, '--trabajo', str(args.trabajo)]
    if not (args.trabajo/juego/'runtime').exists():
        if not (args.trabajo/juego/'manifiesto_roturas.json').exists():
            subprocess.run([sys.executable, str(E27/'01_romper_entrenamiento.py'), *comunes], cwd=REPO, env=env, check=True)
        subprocess.run([sys.executable, str(E27/'02_armar_columnas.py'), *comunes, '--fuente', str(args.source),
                        '--hilos', str(args.hilos)], cwd=REPO, env=env, check=True)
    require(all((folder/f'{m}.json').exists() for m in meses), f'Faltan columnas guardadas en {folder}')
    return folder


def train(args):
    import fcntl
    import duckdb
    import lightgbm as lgb
    import numpy as np
    require(lgb.__version__ == '4.7.0', 'Se espera LightGBM 4.7.0')
    require(re.fullmatch(r'[a-z0-9][a-z0-9-]{0,99}', args.release_id), 'release-id: minúsculas, números y guiones')
    design_path = E27/'entrenamiento.json'
    design = json.loads(design_path.read_text(encoding='utf-8'))
    juego = design['juegos'][args.juego]
    months = [int(m) for m in juego['meses_entrenamiento']]
    require(months == sorted(set(months)) and months[0] >= 201903 and months[-1] <= 201910,
            'Meses de entrenamiento fuera de 201903..201910 (último mes con clase)')
    params = dict(PARAMS, num_threads=args.hilos)
    plan = json.loads(args.plan.read_text(encoding='utf-8'))
    require(plan['recipe'] == 'PAQ_MAIN' and len(plan['columns']) == 1653, 'Se espera la receta PAQ MAIN congelada')
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    with (out/'training.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        started = time.monotonic()
        folder = preparar_columnas(args, args.juego, months)
        if juego.get('sin_roturas'):
            breaks = dict(juego=args.juego, roturas=[], manifest_sha256=None, design_sha256=sha(design_path))
        else:
            mpath = args.trabajo/args.juego/'manifiesto_roturas.json'
            manifest = json.loads(mpath.read_text(encoding='utf-8'))
            require(not manifest['problemas'] and manifest['diseno'] == design, 'Manifiesto de roturas con problemas u otro diseño')
            breaks = dict(juego=args.juego, semilla=design['semilla'], top=design['top'], design_sha256=sha(design_path),
                          manifest_sha256=sha(mpath),
                          excluye_columnas_del_banco=bool(juego.get('excluir_roturas_del_banco')),
                          meses_rotos=[m['mes'] for m in manifest['meses']],
                          csv_sha256={str(m['mes']): dict(limpio=m['sha256_origen'], roto=m['sha256_roto']) for m in manifest['meses']},
                          roturas=[dict(mes=r['mes'], tipo=r['tipo'], columna=r['columna'], fuerza=r['fuerza'],
                                        filas_cambiadas=r['filas_cambiadas'])
                                   for m in manifest['meses'] for r in m['roturas']])
        parquet = args.source/'data/base_2019.parquet'
        print('PREFLIGHT: fuente, columnas y clase', flush=True)
        con = duckdb.connect()
        con.read_parquet(str(parquet)).create_view('base')
        require(con.execute('SELECT min(foto_mes),max(foto_mes),count(*) FROM base').fetchone()
                == (201901,201912,1563565), 'Rango o población inesperados en la base de 2019')
        require(con.execute('SELECT count(*) FROM base WHERE foto_mes>201910 AND clase_ternaria IS NOT NULL').fetchone()[0]==0,
                'Hay clase después de 201910')
        # Clase reconstruida solo con la secuencia de clientes de 2019 (igual que train_sin90_2019.py).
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
        frame = con.execute(f'SELECT foto_mes,numero_de_cliente,clase_ternaria FROM base WHERE foto_mes IN '
                            f'({",".join(map(str, months))}) ORDER BY foto_mes,numero_de_cliente').fetchdf()
        con.close()
        if args.muestra:   # solo pruebas: las columnas son de una muestra de clientes
            keep = np.zeros(len(frame), dtype=bool)
            for m in months:
                ids = np.load(folder/f'{m}.ids.npy', allow_pickle=False)
                keep |= (frame.foto_mes.to_numpy() == m) & np.isin(frame.numero_de_cliente.to_numpy(), ids)
            frame = frame[keep].reset_index(drop=True)
        # Columnas guardadas por 02_armar_columnas.py: mismos clientes, en orden, que la base de 2019.
        evidence, ids_all = [], []
        for m in months:
            meta = json.loads((folder/f'{m}.json').read_text(encoding='utf-8'))
            ids = np.load(folder/f'{m}.ids.npy', allow_pickle=False)
            mat = np.load(folder/f'{m}.npy', mmap_mode='r', allow_pickle=False)
            require(meta['plan_sha256'] and mat.shape == (meta['rows'], 1653) and mat.dtype == np.float32
                    and hashlib.sha256(ids.tobytes()).hexdigest() == meta['ids_sha256'], f'Columnas de {m} inválidas')
            require(np.array_equal(ids, frame.numero_de_cliente.to_numpy()[frame.foto_mes.to_numpy() == m]),
                    f'Los clientes de {m} difieren de la base de 2019')
            evidence.append(dict(month=m, rows=meta['rows'], ids_sha256=meta['ids_sha256'],
                                 source_ingestions=meta['source_ingestions']))
            ids_all.append(ids)
        classes = frame.clase_ternaria.to_numpy()
        require(set(classes)=={'CONTINUA','BAJA+1','BAJA+2'}, 'Clases inesperadas')
        columns = list(plan['columns'])
        emptied = json.loads((args.source/'exp/pipeline/bloques/ACH_T.json').read_text())
        require(len(emptied) == 90 and set(emptied) <= set(columns), 'Se esperaban las 90 columnas de toda la historia')
        sieve = np.ones(1_000_000,dtype=bool); sieve[:2]=False
        for i in range(2,1001):
            if sieve[i]: sieve[i*i::i]=False
        primes = np.flatnonzero(sieve[100_000:])+100_000
        all_seeds = np.random.default_rng(979201).choice(primes,size=20,replace=False).tolist()
        require(all_seeds[:10]==[294103,342929,161093,677561,431077,330679,511579,312773,118147,567529],
                'Cambió la generación de semillas de producción')
        seeds = all_seeds[:SEEDS]
        rows = int(len(frame))
        provenance = dict(schema_version=1,release_id=args.release_id,strategy=args.estrategia,
            source_commit=plan['source_commit'],training_months=months,
            source_months=[int(m) for m in juego['meses']],training_rows=rows,
            label_counts={c:int((classes==c).sum()) for c in sorted(set(classes))},
            target=dict(positive=['BAJA+1','BAJA+2'],weight_baja2=3,
                        score_semantics='weighted_binary_score_not_calibrated_baja2_probability'),
            feature_plan=plan,feature_plan_sha256=hashlib.sha256(canonical(plan).encode()).hexdigest(),
            source_parquet_sha256=sha(parquet),matrices=evidence,params=params,
            num_boost_round=ROUNDS,seeds=seeds,seed_offset=0,aggregation='arithmetic_mean',
            purpose='PRUEBA_MUESTRA' if args.muestra else ('PRODUCCION_COMPARACION' if args.juego == 'produccion' else 'BANCO_COMPARACION'),
            trainer='tools/train_roturas_2019.py',
            environment=dict(python=platform.python_version(),numpy=np.__version__,
                             duckdb=duckdb.__version__,lightgbm=lgb.__version__,
                             machine=platform.machine(),system=platform.system()),
            campaign_policy=None,
            emptied_blocks=dict(blocks=EMPTIED,columns=len(emptied),value='NaN'),
            breaks=breaks)
        signature = hashlib.sha256(canonical(provenance).encode()).hexdigest()
        state_path = out/'state.json'
        state = json.loads(state_path.read_text()) if state_path.exists() else dict(signature=signature,models=[])
        require(state['signature']==signature,'Ya hay otra corrida con otra firma en esta carpeta')
        for entry in state['models']:
            require(entry['seed'] in seeds and sha(out/entry['file'])==entry['sha256'], 'Checkpoint inválido')
        atomic_json(out/'training.json',provenance)
        atomic_json(state_path,state)
        if args.validate_only:
            print('PREFLIGHT_OK', signature, 'filas', rows, 'semillas', seeds, flush=True)
            return
        completed = {m['seed'] for m in state['models']}
        if len(completed)==len(seeds):
            print('Ya estaba completo; checkpoints verificados',flush=True)
        else:
            X = np.empty((rows,len(columns)),dtype=np.float32)
            offset = 0
            for m in months:
                mat = np.load(folder/f'{m}.npy', mmap_mode='r', allow_pickle=False)
                X[offset:offset+len(mat)] = mat; offset += len(mat)
            X[:, [columns.index(c) for c in emptied]] = np.nan
            sample=X[::max(1,len(X)//256)][:256].copy()
            y=np.isin(classes,['BAJA+1','BAJA+2']).astype(np.int8)
            weight=np.where(classes=='BAJA+2',3,1).astype(np.float32)
            # Mismos parámetros del Dataset que el paquete del banco (02_entrenar_main.py).
            d=lgb.Dataset(X,label=y,weight=weight,feature_name=columns,
                params={k:params[k] for k in ('max_bin','feature_pre_filter','data_random_seed','num_threads')},
                free_raw_data=True).construct()
            del X
            for seed in seeds:
                if seed in completed: continue
                t=time.monotonic()
                print('ENTRENANDO',seed,len(state['models']),'/',len(seeds),flush=True)
                model=lgb.train(dict(params,seed=seed),d,num_boost_round=ROUNDS)
                filename=f'model_{seed}.txt'; tmp=out/(filename+'.tmp')
                model.save_model(str(tmp))
                restored=lgb.Booster(model_file=str(tmp))
                pred=model.predict(sample,num_threads=args.hilos)
                pred2=restored.predict(sample,num_threads=args.hilos)
                require(np.array_equal(pred,pred2) and np.isfinite(pred).all() and
                        ((pred>=0)&(pred<=1)).all(), 'Falló la vuelta del modelo guardado')
                require(restored.feature_name()==columns and restored.current_iteration()==ROUNDS,
                        'El modelo guardado no cumple el contrato')
                importance=dict(zip(columns,restored.feature_importance()))
                require(all(importance[c]==0 for c in emptied), 'El modelo usa columnas que tenían que estar vacías')
                os.replace(tmp,out/filename)
                entry=dict(seed=seed,file=filename,sha256=sha(out/filename),
                           seconds=round(time.monotonic()-t,3),roundtrip_exact=True)
                state['models'].append(entry)
                atomic_json(state_path,state)
                print('GUARDADO',json.dumps(entry),flush=True)
        manifest=dict(provenance,training_signature=signature,models=state['models'],status='TRAINED_NOT_ACTIVATED')
        require(len(manifest['models'])==len(seeds),'Ensamble incompleto')
        atomic_json(out/'manifest.json',manifest)
        print('COMPLETO',len(state['models']),'modelos; segundos',round(time.monotonic()-started),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--plan',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--release-id',required=True)
    parser.add_argument('--juego',default='produccion',help='Juego de experimentos/27_modelo_roturas/entrenamiento.json')
    parser.add_argument('--estrategia',default=STRATEGY,help='Id de estrategia del manifiesto (control: control_sin90)')
    parser.add_argument('--trabajo',type=Path,default=REPO/'runs'/'27_roturas',help='CSV rotos, bases y columnas del juego')
    parser.add_argument('--hilos',type=int,default=8,help='Entra en los parámetros del modelo: 8, como MAIN y el banco')
    parser.add_argument('--validate-only',action='store_true')
    parser.add_argument('--muestra',action='store_true',help='Solo pruebas: columnas de una muestra de clientes')
    train(parser.parse_args())
