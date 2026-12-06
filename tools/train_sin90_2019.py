"""Release offline de la estrategia de comparación `control_sin90`: MAIN sin las 90 columnas de toda la historia.

Copia de tools/train_main_2019.py (que queda intacto) con estos cambios:
  - las 90 columnas del bloque ACH_T (relmaxT, relmediaT, desdemaxT) quedan vacías (NaN) al
    entrenar: el modelo conserva las 1.653 columnas de la receta (el pipeline lo puntúa con la
    receta de MAIN) pero no las usa, y se controla que su importancia sea 0;
  - 3 semillas, las tres primeras de la lista de producción;
  - id de estrategia `control_sin90`;
  - --meses: por defecto 201903-201910, como MAIN. Otros meses contiguos sirven solo para
    controlar la reproducción (con 201903-06 tiene que dar los mismos archivos que el paquete
    `sin90-estatico` del banco de 2019, entrenado con experimentos/01_banco_2019/02_entrenar_main.py).
Mismas verificaciones de la fuente (huellas de los bloques, filas, clase reconstruida solo con
2019, nada de clase después de 201910), mismos hiperparámetros y árboles que MAIN, peso 3 para
BAJA+2. Se retoma por semilla si se corta. Nunca lo llama el pipeline mensual.

Uso (desde dmeyf2026/; Linux o Mac con LightGBM 4.7.0):
  .venv/bin/python tools/train_sin90_2019.py --source runs/fuente_main --plan config/features_paq_main.json \\
      --output artifacts/models/releases/sin90-estatico-201903-10-v1 --release-id sin90-estatico-201903-10-v1
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import time

BLOCKS = ['AC', 'CURADA', 'ACH_V', 'ACH_Q', 'ACH_T', 'ACH_Z', 'MVH', 'R']
HASHES = ['955c386c90580edbe8934d8260da4903','7a304da5333ade4dcb6a4391cf21f164',
          '566c26e7b6a2bbd302ab522360a56450','c3b5a0d9a2fd3e9c27c8c1a0510c3cba',
          '0bf9ab4209286cc35551629d43f8d27c','0d5b5bbff416a883d9331ec846af31b9',
          'c733fb853a4cf9bd18f7ce710e5e0cd6','317fbab9bc1a2cd8f394fe33206de956']
PARAMS = dict(objective='binary', metric='auc', boosting='gbdt', max_bin=31,
              bagging_freq=1, lambda_l1=0.0, lambda_l2=0.0, min_gain_to_split=0.0,
              feature_pre_filter=False, num_threads=8, deterministic=True,
              force_col_wise=True, verbose=-1, num_leaves=113,
              min_data_in_leaf=1852, learning_rate=0.01391671442151648,
              feature_fraction=0.29874911813255606,
              bagging_fraction=0.7560705071238571, data_random_seed=979201)
STRATEGY = 'control_sin90'
EMPTIED = ['ACH_T']          # las 90 columnas de toda la historia (etapa 03 del banco)
SEEDS = 3
ROUNDS = 451
MONTHS = list(range(201903, 201911))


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


def train(args):
    import fcntl
    import duckdb
    import lightgbm as lgb
    import numpy as np
    require(lgb.__version__ == '4.7.0', 'Se espera LightGBM 4.7.0')
    require(re.fullmatch(r'[a-z0-9][a-z0-9-]{0,99}', args.release_id), 'release-id: minúsculas, números y guiones')
    months = args.meses or MONTHS
    require(months == sorted(set(months)) and months[0] >= 201903 and months[-1] <= 201910,
            'Meses de entrenamiento fuera de 201903..201910 (último mes con clase)')
    params = dict(PARAMS, num_threads=args.hilos)
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    with (out/'training.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        started = time.monotonic()
        plan = json.loads(args.plan.read_text(encoding='utf-8'))
        require(plan['recipe'] == 'PAQ_MAIN' and len(plan['columns']) == 1653,
                'Se espera la receta PAQ MAIN congelada')
        blocks = args.source/'exp/pipeline/bloques'
        parquet = args.source/'data/base_2019.parquet'
        print('PREFLIGHT: fuente, columnas y clase', flush=True)
        con = duckdb.connect()
        con.read_parquet(str(parquet)).create_view('base')
        require(con.execute('SELECT min(foto_mes),max(foto_mes),count(*) FROM base').fetchone()
                == (201901,201912,1563565), 'Rango o población inesperados en la base de 2019')
        require(con.execute('SELECT count(*) FROM base WHERE foto_mes>201910 AND clase_ternaria IS NOT NULL').fetchone()[0]==0,
                'Hay clase después de 201910')
        # Clase reconstruida solo con la secuencia de clientes de 2019 (igual que train_main_2019.py).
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
        with np.load(blocks/'filas.npz', allow_pickle=False) as info:
            require(np.array_equal(info['mes_fila'],frame.foto_mes.to_numpy()) and
                    np.array_equal(info['cliente'],frame.numero_de_cliente.to_numpy()),
                    'Las filas de los bloques difieren de la fuente')
        idx = np.flatnonzero(np.isin(frame.foto_mes.to_numpy(), months))
        require(len(idx) > 0 and idx[-1]-idx[0]+1 == len(idx), 'Los meses elegidos no son contiguos en los bloques')
        lo, hi = int(idx[0]), int(idx[-1])+1
        classes = frame.clase_ternaria.to_numpy()[lo:hi]
        require(set(classes)=={'CONTINUA','BAJA+1','BAJA+2'}, 'Clases inesperadas')
        arrays, columns, evidence, emptied = [], [], [], []
        for name, expected in zip(BLOCKS,HASHES):
            a = np.load(blocks/(name+'.npy'), mmap_mode='r', allow_pickle=False)
            names = json.loads((blocks/(name+'.json')).read_text())
            require(a.dtype == np.float32 and a.shape == (len(frame),len(names)), 'Bloque inválido '+name)
            h = hashlib.blake2b(digest_size=16)
            for start in range(0,len(a),20000):
                chunk = a[start:start+20000]
                require(not np.isinf(chunk).any(), 'Valor infinito en '+name)
                h.update(chunk.tobytes(order='C'))
            require(h.hexdigest()==expected, 'Huella distinta en el bloque '+name)
            arrays.append(a); columns.extend(names)
            if name in EMPTIED:
                emptied.extend(names)
            evidence.append(dict(block=name,blake2b16=expected,columns=len(names),verified=True))
            print('VERIFICADO',name,a.shape,flush=True)
        require(columns == plan['columns'], 'Nombres u orden de columnas distintos del plan SQL')
        require(len(emptied) == 90, 'Se esperaban 90 columnas de toda la historia')
        sieve = np.ones(1_000_000,dtype=bool); sieve[:2]=False
        for i in range(2,1001):
            if sieve[i]: sieve[i*i::i]=False
        primes = np.flatnonzero(sieve[100_000:])+100_000
        all_seeds = np.random.default_rng(979201).choice(primes,size=20,replace=False).tolist()
        require(all_seeds[:10]==[294103,342929,161093,677561,431077,330679,511579,312773,118147,567529],
                'Cambió la generación de semillas de producción')
        seeds = all_seeds[:SEEDS]
        provenance = dict(schema_version=1,release_id=args.release_id,strategy=STRATEGY,
            source_commit=plan['source_commit'],training_months=months,
            source_months=list(range(201901,201913)),training_rows=hi-lo,
            label_counts={c:int((classes==c).sum()) for c in sorted(set(classes))},
            target=dict(positive=['BAJA+1','BAJA+2'],weight_baja2=3,
                        score_semantics='weighted_binary_score_not_calibrated_baja2_probability'),
            feature_plan=plan,feature_plan_sha256=hashlib.sha256(canonical(plan).encode()).hexdigest(),
            source_parquet_sha256=sha(parquet),blocks=evidence,params=params,
            num_boost_round=ROUNDS,seeds=seeds,seed_offset=0,aggregation='arithmetic_mean',
            purpose='PRODUCCION_COMPARACION',trainer='tools/train_sin90_2019.py',
            environment=dict(python=platform.python_version(),numpy=np.__version__,
                             duckdb=duckdb.__version__,lightgbm=lgb.__version__,
                             machine=platform.machine(),system=platform.system()),
            campaign_policy=None,
            emptied_blocks=dict(blocks=EMPTIED,columns=len(emptied),value='NaN'))
        signature = hashlib.sha256(canonical(provenance).encode()).hexdigest()
        state_path = out/'state.json'
        state = json.loads(state_path.read_text()) if state_path.exists() else dict(signature=signature,models=[])
        require(state['signature']==signature,'Ya hay otra corrida con otra firma en esta carpeta')
        for entry in state['models']:
            require(entry['seed'] in seeds and sha(out/entry['file'])==entry['sha256'], 'Checkpoint inválido')
        atomic_json(out/'training.json',provenance)
        atomic_json(state_path,state)
        if args.validate_only:
            print('PREFLIGHT_OK', signature, 'filas', hi-lo, 'semillas', seeds, flush=True)
            return
        completed = {m['seed'] for m in state['models']}
        if len(completed)==len(seeds):
            print('Ya estaba completo; checkpoints verificados',flush=True)
        else:
            X = np.empty((hi-lo,len(columns)),dtype=np.float32)
            offset=0
            for name, a in zip(BLOCKS, arrays):
                X[:,offset:offset+a.shape[1]] = np.nan if name in EMPTIED else a[lo:hi]
                offset+=a.shape[1]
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
    parser.add_argument('--meses',type=int,nargs='+',help='Por defecto 201903-201910; otros meses solo para controlar la reproducción')
    parser.add_argument('--hilos',type=int,default=8,help='Entra en los parámetros del modelo: 8, como MAIN y el banco')
    parser.add_argument('--validate-only',action='store_true')
    train(parser.parse_args())
