"""Frozen peer E0/E5 reproduction: train with imputation and missing flags.

Runs only in a new experiment directory. Never activates a pipeline release.
"""
import argparse
from datetime import datetime,timezone
import gc
import hashlib
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

PROJECT=Path(__file__).resolve().parents[2]
PEER=PROJECT/'referencias/missings_exp2_7f499d3'


def sha(path):
    result=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda:stream.read(8*1024*1024),b''):result.update(block)
    return result.hexdigest()


def save(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix(path.suffix+'.tmp')
    temp.write_text(json.dumps(value,indent=2,allow_nan=False),encoding='utf-8');os.replace(temp,path)


def state(work,phase,**kwargs):
    value=dict(phase=phase,at=datetime.now(timezone.utc).isoformat(),**kwargs)
    save(work/'STATE.json',value);print(json.dumps(value),flush=True)


def verify_resources():
    provenance=json.loads((PEER/'PROCEDENCIA.json').read_text(encoding='utf-8'))
    for item in provenance['files']:
        if sha(PEER/item['file'])!=item['local_sha256']:raise ValueError('Changed peer resource: '+item['file'])
        if item['peer_declared_sha256'] and not item['matches_peer_manifest']:
            raise ValueError('Peer code manifest mismatch: '+item['file'])
    return sha(PEER/'PROCEDENCIA.json')


def validate_protocol(config,selection,protocol):
    if config['train_months']!=protocol['train_months'] or config['test_month']!=201910:
        raise ValueError('Temporal protocol differs')
    if len(config['seeds'])!=30 or len(set(config['seeds']))!=30:raise ValueError('Expected 30 common seeds')
    if selection['best_iteration']!=361 or selection['n_selected_valid']!=4352:
        raise ValueError('Selection must stay frozen before test')
    if config['missing_indicator_lags']!=[1,2] or not config['missing_indicator_deltas']:
        raise ValueError('Missing indicator features required')


def record_effective_flags(work):
    import polars as pl
    config=json.loads((PEER/'config.json').read_text(encoding='utf-8'))
    reports=[]
    for month in config['all_months']:
        frame=pl.read_parquet(work/'E5/source'/f'{month}.parquet')
        columns=[c for c in frame.columns if c.endswith('__ausente')]
        if len(columns)!=150:raise ValueError('Missing indicator count differs')
        expressions=[]
        for flag in columns:
            base=flag.removesuffix('__ausente')
            expressions.append((pl.col(flag).cast(pl.Boolean)&pl.col(base).is_not_null()&~pl.col(base).is_nan().fill_null(False)).cast(pl.Int8).alias(base+'__imputado'))
        marks=frame.select(['numero_de_cliente','foto_mes',*columns,*expressions])
        path=work/'effective_flags'/f'{month}.parquet';path.parent.mkdir(exist_ok=True)
        marks.write_parquet(path,compression='zstd')
        counts=marks.select([pl.col(c).sum().alias(c) for c in marks.columns if c.endswith('__imputado')]).row(0,named=True)
        reports.append(dict(month=month,rows=marks.height,imputed_values=sum(counts.values()),sha256=sha(path)))
    save(work/'effective_flags/SUMMARY.json',dict(flags_used_by_models='original___ausente_and_temporal_features',
        effective_flags='diagnostic_only_to_preserve_peer_feature_schema',months=reports))


def train_method(work,config,selection,method,threads,deadline,signature):
    import lightgbm as lgb
    import numpy as np
    # Reuse the reviewed peer loader/metric functions, never its Optuna runner.
    spec=importlib.util.spec_from_file_location('peer_modeling',PEER/'04_modelar_evaluar.py')
    peer=importlib.util.module_from_spec(spec);spec.loader.exec_module(peer)
    x,y,_,ids,columns=peer.load_xy(work/method/'prepared/train.parquet',config['train_months'])
    if len(columns)!=1500 or len(set(columns))!=1500:raise ValueError('Unexpected feature schema')
    test,yt,truth,test_ids,test_columns=peer.load_xy(work/method/'prepared/test.parquet')
    if columns!=test_columns or not np.isfinite(y).all():raise ValueError('Invalid modeling matrices')
    identity=dict(train_rows=len(y),test_rows=len(yt),feature_count=len(columns),
        train_ids_sha256=hashlib.sha256(ids.tobytes()).hexdigest(),test_ids_sha256=hashlib.sha256(test_ids.tobytes()).hexdigest(),
        columns_sha256=hashlib.sha256(json.dumps(columns).encode()).hexdigest())
    save(work/method/'MATRIX_IDENTITY.json',identity)
    # Keep the complete 2019 label order and feature order fixed across methods.
    other=work/('E5' if method=='E0' else 'E0')/'MATRIX_IDENTITY.json'
    if other.exists() and json.loads(other.read_text())!=identity:raise ValueError('E0/E5 populations or schemas differ')
    dtrain=lgb.Dataset(x,label=y,params={'feature_pre_filter':False},free_raw_data=False);dtrain.construct()
    scores_sum=np.zeros(len(yt),dtype=np.float64);results=[]
    for seed in config['seeds']:
        if time.monotonic()>=deadline:raise TimeoutError('Offline training time budget exhausted')
        folder=work/method/'models'/str(seed);folder.mkdir(parents=True,exist_ok=True)
        done=folder/'DONE.json';model_path=folder/'model.txt';pred_path=folder/'scores.npy'
        if done.exists():
            item=json.loads(done.read_text())
            if item['signature']!=signature or sha(model_path)!=item['model_sha256'] or sha(pred_path)!=item['scores_sha256']:
                raise ValueError('Invalid training checkpoint')
            scores=np.load(pred_path,allow_pickle=False)
        else:
            state(work,'TRAINING',method=method,seed=seed,completed=len(results),total=len(config['seeds']))
            started=time.monotonic()
            params=dict(objective='binary',metric='auc',boosting_type='gbdt',feature_pre_filter=False,
                verbosity=-1,n_jobs=threads,seed=seed,feature_fraction_seed=seed+1,bagging_seed=seed+2,
                bagging_freq=config['optimization']['bagging_freq'],**selection['best_params'])
            model=lgb.train(params,dtrain,num_boost_round=selection['best_iteration'])
            model.save_model(str(model_path));scores=model.predict(test,num_threads=threads)
            restored=lgb.Booster(model_file=str(model_path))
            if not np.array_equal(scores,restored.predict(test,num_threads=threads)):raise ValueError('Model roundtrip differs')
            np.save(pred_path,scores,allow_pickle=False)
            metrics,_=peer.compute_curves_and_metrics(yt,truth,test_ids,scores,1072500,-27500,4352)
            order=np.lexsort((test_ids,-scores))
            expected=int(np.where(truth[order[:4352]]==1,1072500,-27500).sum())
            if metrics['gain_at_n_fijo']!=expected:raise ValueError('Independent campaign gain differs')
            item=dict(method=method,seed=seed,signature=signature,metrics=metrics,params=params,
                model_sha256=sha(model_path),scores_sha256=sha(pred_path),seconds=time.monotonic()-started)
            save(done,item);del model,restored
        if scores.shape!=scores_sum.shape or not np.isfinite(scores).all():raise ValueError('Invalid scores')
        scores_sum+=scores/len(config['seeds']);results.append(item)
        save(work/method/'PROGRESS.json',dict(completed=len(results),total=len(config['seeds']),last_seed=seed))
    metrics,curve=peer.compute_curves_and_metrics(yt,truth,test_ids,scores_sum,1072500,-27500,4352)
    result=dict(method=method,seeds=results,ensemble=metrics,curve=curve,
        seed_mean_gain=float(np.mean([r['metrics']['gain_at_n_fijo'] for r in results])),
        seed_sd_gain=float(np.std([r['metrics']['gain_at_n_fijo'] for r in results],ddof=1)))
    save(work/method/'RESULT.json',result)
    del dtrain,x,test;gc.collect();return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,required=True)
    p.add_argument('--work',type=Path,required=True)
    p.add_argument('--threads',type=int,default=8)
    p.add_argument('--time-budget-seconds',type=int,default=7200)
    p.add_argument('--allow-different-source',action='store_true',help='Explicit recreation, not exact input reproduction')
    p.add_argument('--preflight-only',action='store_true')
    args=p.parse_args()
    if not 1<=args.threads<=12 or args.time_budget_seconds<1:p.error('Invalid resource budget')
    args.work=args.work.resolve();args.work.mkdir(parents=True,exist_ok=True)
    import fcntl
    with (args.work/'experiment.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        deadline=time.monotonic()+args.time_budget_seconds
        resource_sha=verify_resources()
        config=json.loads((PEER/'config.json').read_text(encoding='utf-8'))
        selection=json.loads((PEER/'seleccion.json').read_text(encoding='utf-8'))
        protocol=json.loads(Path(__file__).with_name('protocolo.json').read_text(encoding='utf-8'))
        validate_protocol(config,selection,protocol)
        source_sha=sha(args.data);peer_source=json.loads((PEER/'run_identity.json').read_text())['data_sha256']
        if source_sha!=peer_source and not args.allow_different_source:raise ValueError('Input SHA differs; explicit recreation required')
        environment={name:importlib.metadata.version(name) for name in ['numpy','polars','pyarrow','lightgbm','scikit-learn','scipy','joblib','optuna']}
        identity=dict(protocol=protocol,config_sha256=sha(PEER/'config.json'),selection_sha256=sha(PEER/'seleccion.json'),
            source_sha256=source_sha,peer_input_identical=source_sha==peer_source,resources_sha256=resource_sha,
            runner_sha256=sha(__file__),environment=environment,python=platform.python_version(),threads=args.threads)
        identity_path=args.work/'IDENTITY.json'
        if identity_path.exists() and json.loads(identity_path.read_text())!=identity:raise ValueError('Run identity differs; use a new work directory')
        save(identity_path,identity);signature=hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()
        state(args.work,'PREFLIGHT_OK',peer_input_identical=source_sha==peer_source,environment=environment)
        if args.preflight_only:return
        env=dict(os.environ);env.pop('PIPELINE_REMOTE_URI',None);env.pop('PIPELINE_WORK_DIR',None)
        env['POLARS_MAX_THREADS']=str(args.threads);env['OMP_NUM_THREADS']=str(args.threads);env['OPENBLAS_NUM_THREADS']='4'
        os.environ.pop('PIPELINE_REMOTE_URI',None)
        for script,extra in [('01_auditar.py',['--data',str(args.data.resolve())]),('02_particionar.py',[]),
                ('03_imputar_baseline.py',[]),('03_imputar_multivariada.py',[])]:
            state(args.work,'PREPARING',script=script)
            remaining=deadline-time.monotonic()
            if remaining<=0:raise TimeoutError('Preparation budget exhausted')
            subprocess.run([sys.executable,str(PEER/script),'--work',str(args.work),'--config',str(PEER/'config.json'),*extra],
                cwd=PEER,env=env,check=True,timeout=remaining)
        record_effective_flags(args.work)
        sys.path.insert(0,str(PEER))
        results={method:train_method(args.work,config,selection,method,args.threads,deadline,signature) for method in ['E0','E5']}
        means={m:r['seed_mean_gain'] for m,r in results.items()}
        ensembles={m:r['ensemble']['gain_at_n_fijo'] for m,r in results.items()}
        final=dict(status='COMPLETED',experiment=protocol['experiment'],peer_input_identical=source_sha==peer_source,
            seed_mean_gain=means,ensemble_gain=ensembles,delta_seed_mean_gain=means['E5']-means['E0'],
            delta_ensemble_gain=ensembles['E5']-ensembles['E0'],
            deviation_from_published={m:dict(seed_mean=means[m]-protocol['published_seed_mean_gain'][m],
                ensemble=ensembles[m]-protocol['published_ensemble_gain'][m]) for m in results},
            production_activated=False,flags_used_by_model=True,trained_with_imputation=True)
        save(args.work/'FINAL_RESULT.json',final);state(args.work,'COMPLETED',**final)


if __name__=='__main__':main()
