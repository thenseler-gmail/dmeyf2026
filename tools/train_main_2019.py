"""Offline MAIN release: verified 2019 cache, native models, resumable per seed.

Run on Linux with LightGBM 4.7.0. Never called by the monthly pipeline.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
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
    require(lgb.__version__ == '4.7.0', 'Expected LightGBM 4.7.0')
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    with (out/'training.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        started = time.monotonic()
        plan = json.loads(args.plan.read_text(encoding='utf-8'))
        require(plan['recipe'] == 'PAQ_MAIN' and len(plan['columns']) == 1653,
                'Expected frozen PAQ MAIN recipe')
        blocks = args.source/'exp/pipeline/bloques'
        parquet = args.source/'data/base_2019.parquet'
        print('PREFLIGHT: validating source, columns and labels', flush=True)
        con = duckdb.connect()
        con.read_parquet(str(parquet)).create_view('base')
        require(con.execute('SELECT min(foto_mes),max(foto_mes),count(*) FROM base').fetchone()
                == (201901,201912,1563565), 'Unexpected base date range or population')
        require(con.execute('SELECT count(*) FROM base WHERE foto_mes>201910 AND clase_ternaria IS NOT NULL').fetchone()[0]==0,
                'Labels after 201910 are forbidden')
        # Reconstruct target solely from the complete 2019 customer sequence.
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
        require(mismatch == 0, 'Stored targets differ from independent 2019 reconstruction')
        frame = con.execute('SELECT foto_mes,numero_de_cliente,clase_ternaria FROM base WHERE foto_mes BETWEEN 201903 AND 201910 ORDER BY foto_mes,numero_de_cliente').fetchdf()
        con.close()
        with np.load(blocks/'filas.npz', allow_pickle=False) as info:
            require(np.array_equal(info['mes_fila'],frame.foto_mes.to_numpy()) and
                    np.array_equal(info['cliente'],frame.numero_de_cliente.to_numpy()),
                    'Cached row identities differ from source')
        classes = frame.clase_ternaria.to_numpy()
        require(set(classes)=={'CONTINUA','BAJA+1','BAJA+2'}, 'Unexpected target classes')
        arrays, columns, evidence = [], [], []
        for name, expected in zip(BLOCKS,HASHES):
            a = np.load(blocks/(name+'.npy'), mmap_mode='r', allow_pickle=False)
            names = json.loads((blocks/(name+'.json')).read_text())
            require(a.dtype == np.float32 and a.shape == (len(frame),len(names)), 'Invalid block '+name)
            h = hashlib.blake2b(digest_size=16)
            for start in range(0,len(a),20000):
                chunk = a[start:start+20000]
                require(not np.isinf(chunk).any(), 'Infinite feature in '+name)
                h.update(chunk.tobytes(order='C'))
            require(h.hexdigest()==expected, 'Source fingerprint mismatch '+name)
            arrays.append(a); columns.extend(names)
            evidence.append(dict(block=name,blake2b16=expected,columns=len(names)))
            print('VERIFIED',name,a.shape,flush=True)
        require(columns == plan['columns'], 'Feature names/order differ from SQL plan')
        sieve = np.ones(1_000_000,dtype=bool); sieve[:2]=False
        for i in range(2,1001):
            if sieve[i]: sieve[i*i::i]=False
        primes = np.flatnonzero(sieve[100_000:])+100_000
        seeds = np.random.default_rng(979201).choice(primes,size=20,replace=False).tolist()
        require(seeds[:10]==[294103,342929,161093,677561,431077,330679,511579,312773,118147,567529],
                'Production seed generation changed')
        provenance = dict(schema_version=1,release_id=args.release_id,strategy='tp_main_optuna27',
            source_commit=plan['source_commit'],training_months=list(range(201903,201911)),
            source_months=list(range(201901,201913)),training_rows=len(frame),
            label_counts={c:int((classes==c).sum()) for c in sorted(set(classes))},
            target=dict(positive=['BAJA+1','BAJA+2'],weight_baja2=3,
                        score_semantics='weighted_binary_score_not_calibrated_baja2_probability'),
            feature_plan=plan,feature_plan_sha256=hashlib.sha256(canonical(plan).encode()).hexdigest(),
            source_parquet_sha256=sha(parquet),blocks=evidence,params=PARAMS,
            num_boost_round=451,seeds=seeds,aggregation='arithmetic_mean',
            environment=dict(python=platform.python_version(),numpy=np.__version__,
                             duckdb=duckdb.__version__,lightgbm=lgb.__version__),
            campaign_policy=None)
        signature = hashlib.sha256(canonical(provenance).encode()).hexdigest()
        state_path = out/'state.json'
        state = json.loads(state_path.read_text()) if state_path.exists() else dict(signature=signature,models=[])
        require(state['signature']==signature,'Existing run has another training signature')
        for entry in state['models']:
            require(entry['seed'] in seeds and sha(out/entry['file'])==entry['sha256'], 'Invalid resume checkpoint')
        atomic_json(out/'training.json',provenance)
        atomic_json(state_path,state)
        if args.validate_only:
            print('PREFLIGHT_OK', signature, flush=True)
            return
        completed = {m['seed'] for m in state['models']}
        if len(completed)==len(seeds):
            print('Already complete; verified all checkpoints',flush=True)
        else:
            X = np.empty((len(frame),len(columns)),dtype=np.float32)
            offset=0
            for a in arrays:
                X[:,offset:offset+a.shape[1]]=a; offset+=a.shape[1]
            sample=X[::max(1,len(X)//256)][:256].copy()
            y=np.isin(classes,['BAJA+1','BAJA+2']).astype(np.int8)
            weight=np.where(classes=='BAJA+2',3,1).astype(np.float32)
            d=lgb.Dataset(X,label=y,weight=weight,feature_name=columns,
                params={k:PARAMS[k] for k in ('max_bin','feature_pre_filter','data_random_seed')},
                free_raw_data=True).construct()
            del X
            for seed in seeds:
                if seed in completed: continue
                t=time.monotonic()
                print('TRAINING',seed,'completed',len(state['models']),'/20',flush=True)
                model=lgb.train(dict(PARAMS,seed=seed),d,num_boost_round=451)
                filename=f'model_{seed}.txt'; tmp=out/(filename+'.tmp')
                model.save_model(str(tmp))
                restored=lgb.Booster(model_file=str(tmp))
                pred=model.predict(sample,num_threads=8)
                pred2=restored.predict(sample,num_threads=8)
                require(np.array_equal(pred,pred2) and np.isfinite(pred).all() and
                        ((pred>=0)&(pred<=1)).all(), 'Native model roundtrip failed')
                require(restored.feature_name()==columns and restored.current_iteration()==451,
                        'Saved model contract mismatch')
                os.replace(tmp,out/filename)
                entry=dict(seed=seed,file=filename,sha256=sha(out/filename),
                           seconds=round(time.monotonic()-t,3),roundtrip_exact=True)
                state['models'].append(entry)
                atomic_json(state_path,state)
                print('SAVED',json.dumps(entry),flush=True)
        manifest=dict(provenance,training_signature=signature,models=state['models'],status='TRAINED_NOT_ACTIVATED')
        require(len(manifest['models'])==20,'Incomplete ensemble')
        atomic_json(out/'manifest.json',manifest)
        print('COMPLETE',len(state['models']),'models; seconds',round(time.monotonic()-started),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--plan',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--release-id',required=True)
    parser.add_argument('--validate-only',action='store_true')
    train(parser.parse_args())
