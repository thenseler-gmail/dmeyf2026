"""Versioned BayesianRidge imputation. fit is offline; monthly apply never fits."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib,json,re,time,warnings

from .releases import canonical,digest
from .features.plan import previous_month
from .ingestion.duckdb import read_duckdb_sql

POLICY_ID='main-bayesian-ridge-60k-10-25-v1'

def quote(name):
    return '"'+name.replace('"','""')+'"'

def clean_query(plan,months):
    """Use the exact reviewed MAIN cleaning projection, before imputing."""
    sql=read_duckdb_sql('012_narrow_rank_paq.sql')
    if not sql.startswith('-- plan_sha256: '+plan.sha256+'\n'):
        raise ValueError('Cleaning recipe and plan differ')
    clean=sql.split('clean AS MATERIALIZED (\n',1)[1].split('\n),\nmv_base AS MATERIALIZED (',1)[0]
    projection=clean.split('\nFROM core.clientes_mes WHERE ',1)[0]
    return projection+'\nFROM core.clientes_mes WHERE foto_mes IN ('+','.join('?' for _ in months)+')'

def fit_from_database(database,plan,months,output,*,sample_size=60000,max_iter=10,neighbors=25,seed=100003):
    import duckdb,numpy as np
    months=sorted(months)
    if not months or len(set(months))!=len(months) or any(not 201901<=m<=201911 for m in months):
        raise ValueError('Fit requires explicit labeled training months in 2019')
    if any(type(x) is not int or x<1 for x in (sample_size,max_iter,neighbors)):
        raise ValueError('Invalid imputer parameters')
    with duckdb.connect(str(database),read_only=True) as db:
        db.execute('SET enable_progress_bar=false');db.execute('SET threads=4')
        source=db.execute('SELECT month,rows,input_sha256 FROM ops.ingestions WHERE month IN ('+
            ','.join('?' for _ in months)+') ORDER BY month',months).fetchall()
        if [r[0] for r in source]!=months:raise ValueError('Training snapshots missing')
        # Deterministic, target-free sample, independent of physical scan order.
        frame=db.execute('SELECT * FROM ('+clean_query(plan,months)+') c ORDER BY hash(foto_mes,numero_de_cliente,?) LIMIT ?',
            [*months,seed,sample_size]).fetchdf()
    x=frame[list(plan.raw_columns)].to_numpy(dtype=np.float32,na_value=np.nan)
    source_sha=hashlib.sha256(canonical(source).encode()).hexdigest()
    metadata=dict(training_months=months,source_sha256=source_sha,base_plan_sha256=plan.sha256,
        cleaning_sql_sha256=hashlib.sha256(read_duckdb_sql('012_narrow_rank_paq.sql').encode()).hexdigest(),
        sampled_rows=len(x),sample_ids_sha256=hashlib.sha256(frame[['foto_mes','numero_de_cliente']].to_numpy(dtype=np.int64).tobytes()).hexdigest(),
        sampling='deterministic_hash_month_customer_seed_without_target',policy_id=POLICY_ID,
        max_iter=max_iter,n_nearest_features=neighbors,seed=seed)
    return RidgeArtifact.fit(x,list(plan.raw_columns),metadata,output,max_iter=max_iter,neighbors=neighbors,seed=seed)

class RidgeArtifact:
    def __init__(self,scaler,imputer,manifest,manifest_sha256):
        self.scaler,self.imputer,self.manifest,self.sha256=scaler,imputer,manifest,manifest_sha256

    @classmethod
    def fit(cls,values,columns,metadata,output,*,max_iter=10,neighbors=25,seed=100003):
        import numpy as np,sklearn,joblib
        from sklearn.experimental import enable_iterative_imputer  # noqa: F401
        from sklearn.impute import IterativeImputer
        from sklearn.linear_model import BayesianRidge
        from sklearn.preprocessing import StandardScaler
        from threadpoolctl import threadpool_limits
        x=np.asarray(values,dtype=np.float32)
        if x.ndim!=2 or x.shape[1]!=len(columns) or not len(x) or np.isinf(x).any():
            raise ValueError('Invalid training matrix')
        if len(set(columns))!=len(columns):raise ValueError('Duplicate columns')
        output=Path(output);output.parent.mkdir(parents=True,exist_ok=True)
        if output.exists():raise ValueError('Imputer release already exists; never overwrite')
        start=time.monotonic()
        with warnings.catch_warnings(record=True) as caught,threadpool_limits(limits=4):
            warnings.simplefilter('always')
            scaler=StandardScaler();scaled=scaler.fit_transform(x.astype(np.float64))
            empty=np.isnan(x).all(axis=0)
            scaler.mean_[empty]=0.;scaler.scale_[empty]=1.;scaler.var_[empty]=0.
            imputer=IterativeImputer(estimator=BayesianRidge(),max_iter=max_iter,
                n_nearest_features=min(neighbors,max(1,len(columns)-1)),initial_strategy='median',
                keep_empty_features=True,random_state=seed)
            imputer.fit(scaled)
        with TemporaryDirectory(prefix='.ridge-fit-',dir=output.parent) as temporary:
            stage=Path(temporary)/output.name;stage.mkdir()
            joblib.dump(dict(scaler=scaler,imputer=imputer),stage/'imputer.joblib')
            manifest=dict(metadata,schema_version=1,status='FITTED_OFFLINE',columns=columns,
                sklearn_version=sklearn.__version__,numpy_version=np.__version__,joblib_version=joblib.__version__,
                payload_sha256=digest(stage/'imputer.joblib'),fit_seconds=time.monotonic()-start,
                iterations=int(imputer.n_iter_),empty_fit_columns=[c for c,e in zip(columns,empty) if e],
                warning_types=sorted(set(type(w.message).__name__ for w in caught)),
                observed_values='preserved_float32',estimation_dtype='float64',bounds='unconstrained_peer_E5',empty_fit_policy='standardized_zero_peer_E5')
            (stage/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
            stage.rename(output)
        return manifest

    @classmethod
    def load(cls,path,columns,plan_sha,*,expected_sha=None):
        import sklearn,joblib
        path=Path(path);manifest_path=path/'manifest.json'
        actual=digest(manifest_path)
        if expected_sha and actual!=expected_sha:raise ValueError('Imputer manifest checksum')
        manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
        if (manifest['schema_version']!=1 or manifest['status']!='FITTED_OFFLINE' or
            manifest['columns']!=list(columns) or manifest['base_plan_sha256']!=plan_sha or
            manifest['sklearn_version']!=sklearn.__version__ or
            manifest['cleaning_sql_sha256']!=hashlib.sha256(read_duckdb_sql('012_narrow_rank_paq.sql').encode()).hexdigest()):
            raise ValueError('Imputer contract/version mismatch')
        payload=path/'imputer.joblib'
        if payload.is_symlink() or manifest_path.is_symlink() or digest(payload)!=manifest['payload_sha256']:
            raise ValueError('Imputer payload checksum')
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            bundle=joblib.load(payload)  # Only a verified, trusted private artifact fitted by this project.
        if bundle['imputer'].n_features_in_!=len(columns):raise ValueError('Imputer width mismatch')
        result=cls(bundle['scaler'],bundle['imputer'],manifest,actual)
        result.load_warning_types=sorted(set(type(w.message).__name__ for w in caught))
        return result

    def transform(self,values):
        import numpy as np
        from threadpoolctl import threadpool_limits
        x=np.asarray(values,dtype=np.float32)
        if x.ndim!=2 or x.shape[1]!=len(self.manifest['columns']) or np.isinf(x).any():
            raise ValueError('Invalid imputation input')
        missing=np.isnan(x)
        with threadpool_limits(limits=4):
            estimated=self.scaler.inverse_transform(self.imputer.transform(self.scaler.transform(x.astype(np.float64))))
        if estimated.shape!=x.shape:raise ValueError('Imputer changed schema')
        result=np.where(missing,estimated,x).astype(np.float32)
        if np.isinf(result).any() or not np.array_equal(result[~missing],x[~missing]):
            raise ValueError('Invalid imputation output')
        return result,missing,(missing&~np.isnan(result))

def prepare_imputation(database,month,plan,artifact,cache_root,*,expected_sha=None,months=None):
    """03B application node. Any imputation failure returns a warning + native route."""
    import duckdb,numpy as np
    start=time.monotonic()
    policy=dict(policy_id=POLICY_ID,artifact=str(artifact),base_plan_sha256=plan.sha256,expected_manifest_sha256=expected_sha)
    report=dict(month=month,operation='transform',policy=policy,policy_sha256=hashlib.sha256(canonical(policy).encode()).hexdigest(),
        status='VALID',passed=True,issues=[],imputation_applied=False,fallback_used=False,changed_values=0,
        transform_seconds=0.,node_seconds=0.,cache=None,flags_used_by_model=False)
    try:
        import pandas as pd
        t=time.monotonic();model=RidgeArtifact.load(artifact,plan.raw_columns,plan.sha256,expected_sha=expected_sha)
        report['load_seconds']=time.monotonic()-t;report['artifact_sha256']=model.sha256
        if model.load_warning_types:
            report['issues'].append(dict(code='IMPUTER_LOAD_WARNING',severity='WARNING',count=len(model.load_warning_types)))
            report['load_warning_types']=model.load_warning_types
        if model.manifest['warning_types']:
            report['issues'].append(dict(code='IMPUTER_FIT_WARNING',severity='WARNING',count=len(model.manifest['warning_types'])))
            report['fit_warning_types']=model.manifest['warning_types']
        with duckdb.connect(str(database),read_only=True) as source:
            source.execute('SET enable_progress_bar=false');source.execute('SET threads=4')
            wanted=months or [previous_month(month,k) for k in range(plan.max_lag+1)]
            info=source.execute('SELECT month,rows,input_sha256 FROM ops.ingestions WHERE month IN ('+
                ','.join('?' for _ in wanted)+') ORDER BY month',wanted).fetchall()
            if not info or month not in [m for m,n,h in info]:raise ValueError('Current month not ingested')
            cache=Path(cache_root)/model.sha256/'values.duckdb';cache.parent.mkdir(parents=True,exist_ok=True)
            with duckdb.connect(str(cache)) as target:
                target.execute('SET enable_progress_bar=false')
                target.execute('CREATE TABLE IF NOT EXISTS batches(month INTEGER PRIMARY KEY,input_sha256 VARCHAR,rows BIGINT,report_json JSON)')
                transformed=[]
                for m,n,input_sha in info:
                    old=target.execute('SELECT input_sha256,rows,report_json FROM batches WHERE month=?',[m]).fetchone()
                    if old:
                        if old[:2]!=(input_sha,n):raise ValueError('Immutable imputation cache differs')
                        stats=json.loads(old[2]);stats=dict(stats,cache_hit=True,current_call_transform_seconds=0.)
                    else:
                        frame=source.execute(clean_query(plan,[m])+' ORDER BY numero_de_cliente',[m]).fetchdf()
                        if len(frame)!=n or frame.numero_de_cliente.nunique()!=n:raise ValueError('Imputation population differs')
                        x=frame[list(plan.raw_columns)].to_numpy(dtype=np.float32,na_value=np.nan)
                        t=time.monotonic();values,missing,filled=model.transform(x);seconds=time.monotonic()-t
                        numeric={c:values[:,i] for i,c in enumerate(plan.raw_columns)}
                        flags={c+'__was_missing':missing[:,i] for i,c in enumerate(plan.raw_columns)}
                        flags.update({c+'__imputed':filled[:,i] for i,c in enumerate(plan.raw_columns)})
                        data=pd.DataFrame(dict(foto_mes=frame.foto_mes.to_numpy(),numero_de_cliente=frame.numero_de_cliente.to_numpy(),**numeric,**flags))
                        stats=dict(month=m,rows=n,changed_values=int(filled.sum()),transform_seconds=seconds,
                            current_call_transform_seconds=seconds,cache_hit=False,
                            columns=[dict(column=c,missing=int(missing[:,i].sum()),imputed=int(filled[:,i].sum())) for i,c in enumerate(plan.raw_columns)])
                        target.register('_ridge_batch',data)
                        target.execute('BEGIN TRANSACTION')
                        try:
                            target.execute('CREATE TABLE IF NOT EXISTS imputed_values AS SELECT * FROM _ridge_batch WHERE false')
                            target.execute('INSERT INTO imputed_values SELECT * FROM _ridge_batch')
                            target.execute('INSERT INTO batches VALUES (?,?,?,?)',[m,input_sha,n,json.dumps(stats)])
                            target.execute('COMMIT')
                        except BaseException:
                            target.execute('ROLLBACK');raise
                        finally:target.unregister('_ridge_batch')
                    transformed.append(stats)
            current=next(x for x in transformed if x['month']==month)
            report.update(imputation_applied=True,changed_values=current['changed_values'],transform_seconds=current['current_call_transform_seconds'],
                original_transform_seconds=current['transform_seconds'],cache_hit=current['cache_hit'],months=transformed,
                cache=dict(path=str(cache.resolve()),artifact_sha256=model.sha256,months=[m for m,n,h in info],base_plan_sha256=plan.sha256))
    except Exception as error:
        report.update(status='VALID_WITH_WARNINGS',fallback_used=True,error_type=type(error).__name__,cache=None,
            issues=[dict(code='IMPUTATION_SKIPPED_FALLBACK_NATIVE',severity='WARNING',count=1)])
    if report['issues']:report['status']='VALID_WITH_WARNINGS'
    report['node_seconds']=time.monotonic()-start
    return report
