"""Offline MAIN: native control vs newly trained BayesianRidge + original flags.

No production releases or 2020 selection. Reuses verified temporal native models.
"""
import argparse
import csv
import gc
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import time

import numpy as np

from churn_pipeline.features import load_plan
from churn_pipeline.features.plan import previous_month
from churn_pipeline.ingestion.duckdb import read_duckdb_sql
from churn_pipeline.releases import canonical, digest, verify
from churn_pipeline.ridge import RidgeArtifact, clean_query, prepare_imputation

_spec = importlib.util.spec_from_file_location('main_ridge_reference', Path(__file__).with_name('compare_main_ridge_2019.py'))
reference_tools = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(reference_tools)
save, progress, metrics = reference_tools.save, reference_tools.progress, reference_tools.metrics

RECIPE = dict(sample_size=60000, max_iter=10, neighbors=25, seed=100003,
              initial_strategy='median', scaler='StandardScaler', estimator='BayesianRidge',
              estimation_dtype='float64', sample='uniform_without_replacement_numpy_rng')


def evaluation_months(values):
    months=list(values)
    if not months or months!=sorted(set(months)) or any(type(m) is not int or not 201905<=m<=201910 for m in months):
        raise ValueError('Evaluation months must be unique, ordered, and within 201905..201910')
    return months


def training_months(month):
    evaluation_months([month])
    return list(range(201903,previous_month(month,2)+1))


def flag_names(columns):
    base = [c+'__was_missing' for c in columns]
    return base + [c+f'_{kind}{k}' for kind in ('lag','delta') for k in (1,2) for c in base]


def flag_panel(cleaned, columns):
    """Flags from cleaned originals, before any filling; no target or ID predictors."""
    import pandas as pd
    keys = ['foto_mes','numero_de_cliente']
    if cleaned[keys].isna().any().any() or cleaned.duplicated(keys).any():
        raise ValueError('Invalid flag panel keys')
    values = cleaned[list(columns)].to_numpy(dtype=np.float32, na_value=np.nan)
    if np.isinf(values).any():
        raise ValueError('Infinite cleaned base values')
    return pd.DataFrame(np.isnan(values).astype(np.int8),
        index=pd.MultiIndex.from_frame(cleaned[keys]), columns=[c+'__was_missing' for c in columns])


def flags_for_month(panel, month, ids):
    import pandas as pd
    ids = np.asarray(ids, dtype=np.int64)
    current = panel.reindex(pd.MultiIndex.from_arrays([np.full(len(ids),month),ids])).to_numpy(dtype=np.float32)
    if np.isnan(current).any():
        raise ValueError('Current row absent from original flag panel')
    lags = [panel.reindex(pd.MultiIndex.from_arrays([np.full(len(ids),previous_month(month,k)),ids])).to_numpy(dtype=np.float32)
            for k in (1,2)]
    return np.concatenate([current,*lags,*[current-lag for lag in lags]],axis=1)


def fit_peer_recipe(database, plan, months, output):
    """Same statistical recipe; MAIN cleaning/schema and robust Float64 are explicit adaptations."""
    import duckdb
    with duckdb.connect(str(database),read_only=True) as db:
        frame = db.execute(clean_query(plan,months)+' ORDER BY foto_mes,numero_de_cliente',months).fetchdf()
    indices = np.random.default_rng(RECIPE['seed']).choice(len(frame),min(RECIPE['sample_size'],len(frame)),replace=False)
    sample = frame.iloc[indices]
    metadata = dict(training_months=months, base_plan_sha256=plan.sha256,
        source_sha256=digest(database.parent.parent/'SOURCE.json'),
        cleaning_sql_sha256=hashlib.sha256(read_duckdb_sql('012_narrow_rank_paq.sql').encode()).hexdigest(),
        policy_id='main-trained-peer-ridge-flags-v1', sampled_rows=len(sample),
        sample_ids_sha256=hashlib.sha256(sample[['foto_mes','numero_de_cliente']].to_numpy(dtype=np.int64).tobytes()).hexdigest(),
        recipe=RECIPE, sampling=RECIPE['sample'],seed=RECIPE['seed'])
    return RidgeArtifact.fit(sample[list(plan.raw_columns)].to_numpy(dtype=np.float32,na_value=np.nan),
        list(plan.raw_columns),metadata,output,max_iter=10,neighbors=25,seed=100003)


def validate_control(manifest, reference, months, rows):
    if (manifest['training_months']!=months or manifest['training_rows']!=rows or
        manifest['source_parquet_sha256']!=reference['source_parquet_sha256'] or
        manifest['seeds']!=reference['seeds'] or manifest['num_boost_round']!=451 or
        manifest['target']!=reference['target'] or manifest['blocks']!=reference['blocks']):
        raise ValueError('Temporal baseline contract differs')
    left={k:v for k,v in manifest['params'].items() if k!='num_threads'}
    right={k:v for k,v in reference['params'].items() if k!='num_threads'}
    if left!=right:
        raise ValueError('Temporal baseline hyperparameters differ')


def predict_control(folder, seeds, native, threads):
    import lightgbm as lgb
    result={}
    for seed in seeds:
        model=lgb.Booster(model_file=str(folder/f'model_{seed}.txt'))
        result[seed]=model.predict(native,num_threads=threads)
    return result


def train_candidate(args, reference, month, months, x, truth, columns, test, fallback, ids, labels, identity):
    import lightgbm as lgb
    folder=args.output/'candidate_models'/str(month); folder.mkdir(parents=True,exist_ok=True)
    signature=hashlib.sha256(canonical(identity).encode()).hexdigest()
    state_path=folder/'state.json'
    state=json.loads(state_path.read_text()) if state_path.exists() else dict(signature=signature,models=[])
    if state['signature']!=signature:
        raise ValueError('Candidate resume identity differs')
    entries={e['seed']:e for e in state['models']}
    params=dict(reference['params'],num_threads=args.threads)
    dataset=None; scores={}; fallback_scores={}
    for seed in reference['seeds']:
        path=folder/f'model_{seed}.txt'
        if seed in entries:
            if digest(path)!=entries[seed]['sha256']:
                raise ValueError('Candidate checkpoint corrupt')
            model=lgb.Booster(model_file=str(path))
        else:
            if dataset is None:
                dataset=lgb.Dataset(x,label=np.isin(truth,['BAJA+1','BAJA+2']).astype(np.int8),
                    weight=np.where(truth=='BAJA+2',3,1).astype(np.float32),feature_name=columns,
                    params={k:params[k] for k in ('max_bin','feature_pre_filter','data_random_seed')},free_raw_data=True).construct()
            progress(args.output,'TRAINING_IMPUTED_MAIN',month=month,seed=seed,completed=len(entries),total=20)
            started=time.monotonic(); model=lgb.train(dict(params,seed=seed),dataset,num_boost_round=451)
            temporary=path.with_suffix('.tmp');model.save_model(str(temporary))
            restored=lgb.Booster(model_file=str(temporary))
            if not np.array_equal(model.predict(test[:32]),restored.predict(test[:32])):
                raise ValueError('Model roundtrip differs')
            os.replace(temporary,path)
            entry=dict(seed=seed,sha256=digest(path),file=path.name,seconds=time.monotonic()-started)
            state['models'].append(entry);entries[seed]=entry;save(state_path,state)
        scores[seed]=model.predict(test,num_threads=args.threads)
        fallback_scores[seed]=model.predict(fallback,num_threads=args.threads)
        if not np.isfinite(scores[seed]).all() or not np.isfinite(fallback_scores[seed]).all():
            raise ValueError('Invalid candidate predictions')
        del model
    save(folder/'contract.json',dict(identity=identity,signature=signature,columns=columns,models=state['models'],
        status='EXPERIMENT_NOT_ACTIVATED',training_months=months))
    del dataset;gc.collect()
    return scores,fallback_scores


def run(args):
    import duckdb
    import fcntl
    args.output.mkdir(parents=True,exist_ok=True)
    with (args.output/'experiment.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        plan=load_plan(args.plan); reference=verify(args.reference_release,args.plan)
        if len(reference['seeds'])!=20 or reference['num_boost_round']!=451:
            raise ValueError('Expected MAIN 20 seeds / 451 trees')
        args.code_version=__import__('churn_pipeline.cli',fromlist=['code_identity']).code_identity()
        selected_months=evaluation_months(getattr(args,'months',[201909,201910]))
        run_identity=dict(months=selected_months,recipe=RECIPE,runner_sha=digest(__file__),
            reference_manifest_sha=digest(args.reference_release/'manifest.json'),base_plan_sha=plan.sha256,
            code_version=args.code_version,threads=args.threads,
            train_missing_controls=getattr(args,'train_missing_controls',False))
        identity_path=args.output/'EXPERIMENT_IDENTITY.json'
        if identity_path.exists() and json.loads(identity_path.read_text())!=run_identity:
            raise ValueError('Experiment identity differs; use a new output directory')
        save(identity_path,run_identity)
        progress(args.output,'VERIFYING_SOURCE_AND_BASELINE')
        database,frame,native_all=reference_tools.prepare_source(args,plan,reference)
        cols=list(plan.columns)+flag_names(plan.raw_columns)
        if len(cols)!=2413 or len(set(cols))!=len(cols):
            raise ValueError('Expected 1653 MAIN + 760 original missing indicator features')
        with duckdb.connect(str(database),read_only=True) as db:
            clean=db.execute(clean_query(plan,list(range(201901,201911)))+' ORDER BY foto_mes,numero_de_cliente',list(range(201901,201911))).fetchdf()
        panel=flag_panel(clean,plan.raw_columns);del clean;gc.collect()
        save(args.output/'PROTOCOL.json',dict(recipe=RECIPE,columns=cols,base_plan_sha256=plan.sha256,
            folds={str(m):training_months(m) for m in selected_months},
            seeds=reference['seeds'],target=reference['target'],contact_reference=4500,
            scope='native_MAIN_vs_retrained_imputed_MAIN_with_flags',production_activated=False))
        results=[];curves=[]
        for month in selected_months:
            months=training_months(month)
            train_mask=frame.foto_mes.isin(months).to_numpy();test_mask=(frame.foto_mes.to_numpy()==month)
            ids=frame.numero_de_cliente.to_numpy()[test_mask];labels=frame.clase_ternaria.to_numpy()[test_mask]
            native=native_all[test_mask]
            control=args.baseline_root/'models'/str(month)
            if (control/'manifest.json').exists():
                control_manifest=verify(control,args.plan)
                validate_control(control_manifest,reference,months,int(train_mask.sum()))
                control_verified=True
            elif getattr(args,'train_missing_controls',False):
                control=args.output/'native_controls/models'/str(month)
                control_verified=(control/'manifest.json').exists()
                if control_verified:
                    validate_control(verify(control,args.plan),reference,months,int(train_mask.sum()))
            else:
                raise ValueError(f'Missing temporal native control for {month}')
            # Demonstrate current native SQL still reproduces the old cache exactly.
            sql_ids,sql_values=reference_tools.read_matrix(database,plan,month,threads=args.threads)
            if not np.array_equal(sql_ids,ids) or not np.array_equal(sql_values,native,equal_nan=True):
                raise ValueError('Native SQL / original cache parity failed')
            del sql_values;gc.collect()
            flags=flags_for_month(panel,month,ids)
            if args.preflight_only:
                save(args.output/f'PREFLIGHT_{month}.json',dict(control_verified=control_verified,
                    control_training_required=not control_verified,exact_native_parity=True,
                    flags_shape=list(flags.shape),candidate_features=len(cols),training_months=months))
                continue
            if not control_verified:
                from types import SimpleNamespace
                progress(args.output,'TRAINING_NATIVE_CONTROL',month=month,total=20)
                control_args=SimpleNamespace(output=args.output/'native_controls',code_version=args.code_version,
                    threads=args.threads,plan=args.plan)
                control,_=reference_tools.train_fold(control_args,reference,frame,native_all,month)
                validate_control(verify(control,args.plan),reference,months,int(train_mask.sum()))
            progress(args.output,'FITTING_TRAIN_ONLY_BAYESIAN_RIDGE',month=month)
            imputer=args.output/'imputers'/str(month)
            if not (imputer/'manifest.json').exists():fit_peer_recipe(database,plan,months,imputer)
            meta=json.loads((imputer/'manifest.json').read_text())
            if meta['training_months']!=months or meta['recipe']!=RECIPE:
                raise ValueError('Imputer temporal / recipe mismatch')
            progress(args.output,'BUILDING_IMPUTED_TRAIN_AND_TEST',month=month)
            wanted=list(range(201901,month+1))
            report=prepare_imputation(database,month,plan,imputer,args.output/'imputation_cache',months=wanted)
            save(args.output/'reports'/f'{month}_imputation.json',report)
            if report['fallback_used']:raise ValueError('Imputation failed; not a successful treatment')
            test_ids,imputed_test=reference_tools.read_matrix(database,plan,month,report['cache'],args.threads)
            if not np.array_equal(ids,test_ids):raise ValueError('Candidate test population differs')
            test=np.concatenate([imputed_test,flags],axis=1);fallback=np.concatenate([native,flags],axis=1)
            del imputed_test;gc.collect()
            count=int(train_mask.sum());x=np.empty((count,len(cols)),dtype=np.float32);offset=0
            for training_month in months:
                progress(args.output,'BUILDING_IMPUTED_TRAIN_MATRIX',month=month,training_month=training_month)
                train_ids,values=reference_tools.read_matrix(database,plan,training_month,report['cache'],args.threads)
                expected_ids=frame.numero_de_cliente.to_numpy()[frame.foto_mes.to_numpy()==training_month]
                if not np.array_equal(train_ids,expected_ids):raise ValueError('Train population or order differs')
                end=offset+len(train_ids);x[offset:end,:1653]=values
                x[offset:end,1653:]=flags_for_month(panel,training_month,train_ids);offset=end
                del values;gc.collect()
            if offset!=count or np.isinf(x).any() or np.isinf(test).any():raise ValueError('Candidate matrix invalid')
            identity=dict(month=month,training_months=months,reference_manifest_sha=digest(args.reference_release/'manifest.json'),
                native_manifest_sha=digest(control/'manifest.json'),source=digest(args.output/'SOURCE.json'),
                columns_sha=hashlib.sha256(canonical(cols).encode()).hexdigest(),imputer_sha=digest(imputer/'manifest.json'),
                runner_sha=digest(__file__),code_version=args.code_version,recipe=RECIPE,
                environment=dict(python=platform.python_version(),numpy=np.__version__,lightgbm=__import__('lightgbm').__version__))
            candidate,candidate_fallback=train_candidate(args,reference,month,months,x,frame.clase_ternaria.to_numpy()[train_mask],
                cols,test,fallback,ids,labels,identity)
            del x,test,fallback;gc.collect()
            native_scores=predict_control(control,reference['seeds'],native,args.threads)
            paired=[]
            for seed in reference['seeds']:
                a,_=metrics(labels,ids,native_scores[seed]);b,_=metrics(labels,ids,candidate[seed])
                paired.append(dict(seed=seed,native=a,imputed=b,delta_gain=b['gain_at_4500']-a['gain_at_4500']))
            ensembles={};gain_curves={}
            for name,seed_scores in [('native',native_scores),('imputed',candidate),('candidate_without_imputation',candidate_fallback)]:
                scores=np.mean([seed_scores[s] for s in reference['seeds']],axis=0)
                ensembles[name],gain_curves[name]=metrics(labels,ids,scores)
                folder=args.output/'scores';folder.mkdir(exist_ok=True)
                np.savez_compressed(folder/f'{month}_{name}.npz',ids=ids,truth_baja2=(labels=='BAJA+2'),scores=scores,
                    seeds=np.array(reference['seeds']),per_seed=np.stack([seed_scores[s] for s in reference['seeds']]))
            entry=dict(month=month,training_months=months,features_native=1653,features_candidate=len(cols),
                ensembles=ensembles,paired_seeds=paired,fit_seconds=meta['fit_seconds'],transform_seconds=report['transform_seconds'],
                delta_ensemble_gain=ensembles['imputed']['gain_at_4500']-ensembles['native']['gain_at_4500'],
                delta_mean_seed_gain=float(np.mean([r['delta_gain'] for r in paired])))
            results.append(entry);save(args.output/'results'/f'{month}.json',entry)
            for n in range(0,min(12000,len(ids))+1,50):
                curves.append(dict(month=month,contacts=n,**{k:int(v[n]) for k,v in gain_curves.items()}))
            del native,native_scores,candidate,candidate_fallback,flags;gc.collect()
        if args.preflight_only:
            progress(args.output,'PREFLIGHT_COMPLETE_NO_TRAINING');return
        final=dict(status='COMPLETED_MAIN_RETRAINED_RIDGE_FLAGS_EXPLORATORY_2019',results=results,
            native_total=sum(r['ensembles']['native']['gain_at_4500'] for r in results),
            imputed_total=sum(r['ensembles']['imputed']['gain_at_4500'] for r in results),production_activated=False)
        save(args.output/'FINAL_RESULT.json',final)
        with (args.output/'curves.csv').open('w',newline='') as out:
            writer=csv.DictWriter(out,fieldnames=['month','contacts','native','imputed','candidate_without_imputation'])
            writer.writeheader();writer.writerows(curves)
        progress(args.output,'COMPLETED',native_total=final['native_total'],imputed_total=final['imputed_total'])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('source','reference-release','baseline-root','plan','output'):
        p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--threads',type=int,default=8);p.add_argument('--preflight-only',action='store_true')
    p.add_argument('--months',type=int,nargs='+',default=[201909,201910])
    p.add_argument('--train-missing-controls',action='store_true',help='Train new temporal native controls only after feature parity checks')
    args=p.parse_args()
    if not 1<=args.threads<=12:p.error('Threads must be 1..12')
    try:run(args)
    except BaseException as error:
        save(args.output/'FAILURE.json',dict(error_type=type(error).__name__,error=str(error)))
        progress(args.output,'FAILED',error_type=type(error).__name__)
        raise
