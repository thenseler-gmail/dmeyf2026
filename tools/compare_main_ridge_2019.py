"""Paired 2019 temporal evaluation: SAME MAIN weights, native vs Ridge inputs.

Offline experiment; does not publish marketing campaigns or tune on 2020.
"""
from pathlib import Path
from datetime import datetime,timezone
import argparse,csv,gc,hashlib,json,os,platform,time
import numpy as np

from churn_pipeline.database import install_catalog
from churn_pipeline.features import load_plan,DuckDBFeatureReader
from churn_pipeline.features.plan import previous_month
from churn_pipeline.releases import canonical,digest,verify
from churn_pipeline.scoring import NativeEnsemble
from churn_pipeline.ridge import fit_from_database,prepare_imputation

BLOCKS=['AC','CURADA','ACH_V','ACH_Q','ACH_T','ACH_Z','MVH','R']

def save(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_text(json.dumps(value,indent=2,allow_nan=False),encoding='utf-8');os.replace(tmp,path)

def progress(root,phase,**info):
    value=dict(phase=phase,at=datetime.now(timezone.utc).isoformat(),**info)
    save(root/'STATE.json',value);print(json.dumps(value),flush=True)

def prepare_source(args,plan,reference):
    import duckdb
    parquet=args.source/'data/base_2019.parquet'
    source_sha=digest(parquet)
    if source_sha!=reference['source_parquet_sha256']:raise ValueError('Wrong 2019 source fingerprint')
    signature=dict(source_parquet_sha256=source_sha,base_plan_sha256=plan.sha256,mode='OFFLINE_2019_NO_PRODUCTION_PUBLICATIONS')
    meta=args.output/'SOURCE.json'
    if meta.exists() and json.loads(meta.read_text())!=signature:raise ValueError('Another source already used')
    save(meta,signature)
    database=args.output/'state/validation.duckdb';database.parent.mkdir(exist_ok=True)
    install_catalog(database,code_revision=args.code_version)
    with duckdb.connect(str(database)) as db:
        db.execute('SET threads=8');db.execute('SET enable_progress_bar=false')
        db.read_parquet(str(parquet)).create_view('_original')
        if db.execute('SELECT min(foto_mes),max(foto_mes),count(*) FROM _original').fetchone()!=(201901,201912,1563565):raise ValueError('Unexpected source coverage')
        if db.execute('SELECT count(*) FROM _original WHERE foto_mes>201910 AND clase_ternaria IS NOT NULL').fetchone()[0]:raise ValueError('Labels outside allowed horizon')
        fields=['foto_mes','numero_de_cliente',*plan.raw_columns]
        names=','.join('"'+c+'"' for c in fields)
        if db.execute('SELECT count(*) FROM core.clientes_mes').fetchone()[0]==0:
            db.execute('BEGIN TRANSACTION')
            db.execute('INSERT INTO core.clientes_mes('+names+') SELECT '+names+' FROM _original')
            counts=db.execute('SELECT foto_mes,count(*) FROM core.clientes_mes GROUP BY 1 ORDER BY 1').fetchall()
            for month,count in counts:
                # Lineage is explicitly a verified parquet slice, not a fictional CSV.
                part_sha=hashlib.sha256(canonical(dict(source=source_sha,month=month,fields=fields)).encode()).hexdigest()
                db.execute('INSERT INTO ops.ingestions VALUES (?,?,?,?,?,?,?,?,?)',
                    [month,'offline-parquet-'+str(month),part_sha,source_sha,plan.sha256,args.code_version,'OFFLINE_2019',count,datetime.now(timezone.utc).isoformat()])
            db.execute('COMMIT')
        frame=db.execute('SELECT foto_mes,numero_de_cliente,clase_ternaria FROM _original WHERE foto_mes BETWEEN 201903 AND 201910 ORDER BY foto_mes,numero_de_cliente').fetchdf()
        mismatch=db.execute('''SELECT count(*) FROM _original a WHERE a.foto_mes BETWEEN 201903 AND 201910
            AND a.clase_ternaria IS DISTINCT FROM CASE
              WHEN NOT EXISTS(SELECT 1 FROM _original b WHERE b.numero_de_cliente=a.numero_de_cliente AND b.foto_mes=a.foto_mes+1) THEN 'BAJA+1'
              WHEN NOT EXISTS(SELECT 1 FROM _original c WHERE c.numero_de_cliente=a.numero_de_cliente AND c.foto_mes=a.foto_mes+2) THEN 'BAJA+2'
              ELSE 'CONTINUA' END''').fetchone()[0]
        if mismatch:raise ValueError('Original classes disagree with independent t+2 reconstruction')
    blocks=args.source/'exp/pipeline/bloques'
    with np.load(blocks/'filas.npz',allow_pickle=False) as ids:
        if not np.array_equal(ids['mes_fila'],frame.foto_mes.to_numpy()) or not np.array_equal(ids['cliente'],frame.numero_de_cliente.to_numpy()):raise ValueError('Cached row identities differ')
    matrix=np.empty((len(frame),len(plan.columns)),dtype=np.float32);columns=[];offset=0
    reference_blocks={b['block']:b for b in reference['blocks']}
    for name in BLOCKS:
        array=np.load(blocks/(name+'.npy'),mmap_mode='r',allow_pickle=False)
        labels=json.loads((blocks/(name+'.json')).read_text());h=hashlib.blake2b(digest_size=16)
        if array.dtype!=np.float32 or array.shape!=(len(frame),len(labels)):raise ValueError('Invalid cached matrix '+name)
        for start in range(0,len(array),20000):h.update(array[start:start+20000].tobytes(order='C'))
        if h.hexdigest()!=reference_blocks[name]['blake2b16']:raise ValueError('Cached block fingerprint '+name)
        matrix[:,offset:offset+len(labels)]=array;offset+=len(labels);columns.extend(labels)
    if columns!=list(plan.columns):raise ValueError('Cached feature order differs')
    return database,frame,matrix

def train_fold(args,reference,frame,x,month):
    import lightgbm as lgb
    last=previous_month(month,2);train_months=list(range(201903,last+1))
    mask=frame.foto_mes.isin(train_months).to_numpy();classes=frame.clase_ternaria.to_numpy()[mask]
    folder=args.output/'models'/str(month);folder.mkdir(parents=True,exist_ok=True)
    provenance={k:v for k,v in reference.items() if k not in ['models','status','training_signature']}
    provenance.update(release_id=f'main-temporal-{month}-20-v1',training_months=train_months,
        training_rows=int(mask.sum()),label_counts={c:int((classes==c).sum()) for c in sorted(set(classes))},
        evaluation_month=month,source_code_version=args.code_version,
        environment=dict(python=platform.python_version(),numpy=np.__version__,duckdb=__import__('duckdb').__version__,lightgbm=lgb.__version__))
    params=dict(reference['params'],num_threads=args.threads)
    provenance['params']=params
    signature=hashlib.sha256(canonical(provenance).encode()).hexdigest()
    state_path=folder/'state.json';state=json.loads(state_path.read_text()) if state_path.exists() else dict(signature=signature,models=[])
    if state['signature']!=signature:raise ValueError('Training resume signature differs')
    for entry in state['models']:
        if digest(folder/entry['file'])!=entry['sha256']:raise ValueError('Corrupt training checkpoint')
    done={e['seed'] for e in state['models']}
    if len(done)<20:
        subset=x[mask]
        sample=subset[::max(1,len(subset)//64)][:64].copy()
        dataset=lgb.Dataset(subset,label=np.isin(classes,['BAJA+1','BAJA+2']).astype(np.int8),
            weight=np.where(classes=='BAJA+2',3,1).astype(np.float32),feature_name=list(reference['feature_plan']['columns']),
            params={k:params[k] for k in ['max_bin','feature_pre_filter','data_random_seed']},free_raw_data=True).construct()
        del subset;gc.collect()
        for seed in reference['seeds']:
            if seed in done:continue
            progress(args.output,'TRAINING_MAIN',month=month,completed=len(state['models']),total=20,seed=seed)
            started=time.monotonic();model=lgb.train(dict(params,seed=seed),dataset,num_boost_round=reference['num_boost_round'])
            file=f'model_{seed}.txt';temporary=folder/(file+'.tmp');model.save_model(str(temporary))
            restored=lgb.Booster(model_file=str(temporary))
            if not np.array_equal(model.predict(sample,num_threads=args.threads),restored.predict(sample,num_threads=args.threads)):
                raise ValueError('Native roundtrip failed')
            if restored.current_iteration()!=451:raise ValueError('Unexpected tree count')
            os.replace(temporary,folder/file)
            state['models'].append(dict(seed=seed,file=file,sha256=digest(folder/file),roundtrip_exact=True,seconds=time.monotonic()-started))
            save(state_path,state)
        del dataset;gc.collect()
    manifest=dict(provenance,training_signature=signature,models=state['models'],status='TRAINED_NOT_ACTIVATED')
    save(folder/'manifest.json',manifest)
    verify(folder,args.plan)
    return folder,train_months

def read_matrix(database,plan,month,cache=None,threads=8):
    with DuckDBFeatureReader(database,threads=threads,memory_limit_gb=96,imputation_cache=cache).rows(month,plan,allow_missing_history=True) as (cursor,info):
        values=np.empty((info['rows'],len(plan.columns)),dtype=np.float32);ids=np.empty(info['rows'],dtype=np.int64)
        batch=[];offset=0
        def flush():
            nonlocal offset
            end=offset+len(batch);ids[offset:end]=[r[0] for r in batch]
            values[offset:end]=np.asarray([r[1:] for r in batch],dtype=np.float32);offset=end;batch.clear()
        for row in cursor:
            batch.append(row)
            if len(batch)==2048:flush()
        if batch:flush()
        if offset!=info['rows'] or np.isinf(values).any():raise ValueError('Feature coverage or non-finite values')
    return ids,values

def metrics(labels,ids,scores):
    from sklearn.metrics import roc_auc_score
    order=np.lexsort((ids,-scores));positive=labels=='BAJA+2'
    gain=np.r_[0,np.cumsum(np.where(positive[order],1072500,-27500),dtype=np.int64)]
    result=dict(auc_baja2=float(roc_auc_score(positive,scores)),gain_at_4500=int(gain[4500]),
        mean_gain_band_3000_6000=float(gain[3000:6001].mean()),clients=len(ids),positives=int(positive.sum()),
        contacted_baja2_at_4500=int(positive[order[:4500]].sum()))
    return result,gain

def run(args):
    import fcntl
    args.output.mkdir(parents=True,exist_ok=True)
    with (args.output/'experiment.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        plan=load_plan(args.plan);reference=verify(args.reference_release,args.plan)
        if len(reference['seeds'])!=20:raise ValueError('Expected the original 20 seeds')
        args.code_version=__import__('churn_pipeline.cli',fromlist=['code_identity']).code_identity()
        progress(args.output,'PREPARING_VERIFIED_2019')
        database,frame,x=prepare_source(args,plan,reference)
        native_cache={}
        for evaluated_month in [201909,201910]:
            progress(args.output,'VERIFYING_REAL_SQL_FEATURE_PARITY',month=evaluated_month)
            started=time.monotonic()
            ids,values=read_matrix(database,plan,evaluated_month,threads=args.threads)
            chosen=frame.foto_mes.to_numpy()==evaluated_month
            if not np.array_equal(ids,frame.numero_de_cliente.to_numpy()[chosen]):raise ValueError('Validation IDs differ')
            expected=x[chosen]
            if not np.array_equal(values,expected,equal_nan=True):
                counts=(~np.isclose(values,expected,rtol=0,atol=0,equal_nan=True)).sum(axis=0)
                save(args.output/'PARITY_FAILURE.json',dict(month=evaluated_month,features={c:int(n) for c,n in zip(plan.columns,counts) if n}))
                raise ValueError('Real SQL/native-cache parity failed before training')
            native_cache[evaluated_month]=(ids,values,time.monotonic()-started)
            del expected
        save(args.output/'PREFLIGHT_OK.json',dict(months=[201909,201910],exact_feature_parity=True,source_verified=True))
        if args.preflight_only:
            progress(args.output,'PREFLIGHT_COMPLETE_NO_TRAINING');return
        results=[];curves=[]
        for month in [201909,201910]:
            progress(args.output,'FOLD_STARTED',month=month)
            model_path,train_months=train_fold(args,reference,frame,x,month)
            model=NativeEnsemble(model_path,args.plan,threads=args.threads)
            imputer=args.output/'imputers'/str(month)
            if not (imputer/'manifest.json').exists():
                progress(args.output,'FITTING_IMPUTER_OFFLINE',month=month)
                fit_from_database(database,plan,train_months,imputer)
            imputer_meta=json.loads((imputer/'manifest.json').read_text())
            if imputer_meta['training_months']!=train_months:raise ValueError('Imputer temporal leakage')
            progress(args.output,'WARMING_HISTORICAL_INPUTS',month=month)
            warm=prepare_imputation(database,previous_month(month,1),plan,imputer,args.output/'imputation_cache')
            save(args.output/'reports'/f'{month}_history.json',warm)
            if warm['fallback_used']:raise ValueError('Historical imputation failed; experiment cannot claim treatment success')
            progress(args.output,'SCORING_NATIVE',month=month)
            native_ids,native,feature_seconds=native_cache.pop(month)
            started=time.monotonic()
            chosen=frame.foto_mes.to_numpy()==month;truth=frame.clase_ternaria.to_numpy()[chosen]
            if not np.array_equal(native_ids,frame.numero_de_cliente.to_numpy()[chosen]):raise ValueError('Validation IDs differ')
            native_scores=np.asarray(model.predict(native));native_seconds=feature_seconds+time.monotonic()-started
            native_metrics,native_curve=metrics(truth,native_ids,native_scores)
            # Force the operational failure path and verify SAME weights, SAME native scores.
            failure=prepare_imputation(database,month,plan,args.output/'intentionally_missing_imputer',args.output/'unused_cache')
            if not failure['fallback_used'] or failure['cache'] is not None:raise ValueError('Fallback contract')
            fallback_scores=np.asarray(model.predict(native))
            if not np.array_equal(fallback_scores,native_scores):raise ValueError('Fallback changed the model predictions')
            del native,fallback_scores;gc.collect()
            progress(args.output,'APPLYING_IMPUTATION',month=month)
            report=prepare_imputation(database,month,plan,imputer,args.output/'imputation_cache')
            save(args.output/'reports'/f'{month}_transform.json',report)
            if report['fallback_used']:raise ValueError('Experiment treatment failed; fallback is not an imputed result')
            started=time.monotonic();imputed_ids,imputed=read_matrix(database,plan,month,report['cache'],args.threads)
            if not np.array_equal(imputed_ids,native_ids):raise ValueError('Treatments have different populations')
            imputed_scores=np.asarray(model.predict(imputed));imputed_seconds=time.monotonic()-started
            imputed_metrics,imputed_curve=metrics(truth,native_ids,imputed_scores)
            scores_dir=args.output/'scores';scores_dir.mkdir(exist_ok=True)
            np.savez_compressed(scores_dir/f'{month}.npz',ids=native_ids,truth_baja2=(truth=='BAJA+2'),native=native_scores,imputed=imputed_scores)
            entry=dict(month=month,training_months=train_months,seeds=reference['seeds'],same_weights=True,
                model_manifest_sha256=digest(model_path/'manifest.json'),imputer_manifest_sha256=digest(imputer/'manifest.json'),
                fit_seconds=imputer_meta['fit_seconds'],imputer_iterations=imputer_meta['iterations'],
                transform_seconds=report['transform_seconds'],imputation_node_seconds=report['node_seconds'],
                native_features_scoring_seconds=native_seconds,imputed_features_scoring_seconds=imputed_seconds,
                flags_recorded=True,flags_used_by_model=False,fallback_warning_verified=True,fallback_identical_scores=True,
                native=native_metrics,imputed=imputed_metrics,
                delta_gain_at_4500=imputed_metrics['gain_at_4500']-native_metrics['gain_at_4500'],
                delta_gain_band=imputed_metrics['mean_gain_band_3000_6000']-native_metrics['mean_gain_band_3000_6000'],
                delta_auc=imputed_metrics['auc_baja2']-native_metrics['auc_baja2'],
                imputation_warnings=report['issues'])
            save(args.output/'results'/f'{month}.json',entry);results.append(entry)
            for n in range(0,min(12000,len(native_ids))+1,50):
                curves.append(dict(month=month,contacts=n,native=int(native_curve[n]),imputed=int(imputed_curve[n])))
            save(args.output/'CURVES.json',curves)
            del imputed,model;gc.collect()
        final=dict(status='COMPLETED_PAIRED_2019_EXPLORATORY',source_code_version=args.code_version,
            methodology='SAME_WEIGHTS_NATIVE_VS_RIDGE_INPUTS; all 2019 previously explored',
            production_activated=False,flags_used_by_model=False,results=results,
            native_total=sum(r['native']['gain_at_4500'] for r in results),
            imputed_total=sum(r['imputed']['gain_at_4500'] for r in results))
        save(args.output/'FINAL_RESULT.json',final)
        with (args.output/'curves.csv').open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=['month','contacts','native','imputed']);writer.writeheader();writer.writerows(curves)
        render_report(args.output,final,curves)
        progress(args.output,'COMPLETE',result=str(args.output/'FINAL_RESULT.json'))

def render_report(root,result,curves):
    data=json.dumps(dict(result=result,curves=curves),allow_nan=False).replace('<','\\u003c')
    html='''<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>MAIN · imputación Ridge</title><style>body{font:16px system-ui;max-width:1150px;margin:30px auto;padding:20px;color:#18334e;background:#f3f6fb}table{width:100%;border-collapse:collapse;background:white}td,th{padding:12px;border-bottom:1px solid #ddd;text-align:right}th:first-child,td:first-child{text-align:left}svg{background:white;width:100%;height:auto}.note{padding:16px;background:#fff3cd}select{font:inherit;padding:8px}.legend{display:flex;gap:24px;margin:14px 0}</style><h1>MAIN: mismos pesos, con y sin imputación</h1><p class="note">Validación temporal 2019, exploratoria. Ridge ajustado solo con entrenamiento. No se reentrena MAIN entre tratamientos. Los indicadores se registran, pero no entran al modelo de 1.653 features. La comparación de 30 semillas es otra prueba.</p><h2>Curva de ganancia</h2><label>Mes <select id="month"></select></label><div class="legend"><span style="color:#176b99">━ Sin imputación</span><span style="color:#d66b24">━ Con Ridge</span></div><svg id="plot" viewBox="0 0 1000 440" role="img" aria-label="Ganancia según contactos"></svg><p>La zona 3.000–6.000 es la banda de evaluación. Los 4.500 contactos son una referencia común; no se elige un corte mirando el mes evaluado.</p><h2>Comparación mensual</h2><div id="metrics"></div><h2>Tiempo de aplicación</h2><div id="times"></div><p id="total"></p><p>Los dos meses ya fueron consultados en experimentos previos. No representan un test nuevo e intacto ni garantizan desempeño futuro. El tiempo de features/scoring no incluye una corrida mensual completa desde CSV: no acredita por sí solo el SLA de 900 segundos.</p><script>const DATA=__DATA__;const fmt=n=>new Intl.NumberFormat('es-AR',{maximumFractionDigits:2}).format(n);const sel=document.getElementById('month');for(const r of DATA.result.results){let o=document.createElement('option');o.value=r.month;o.textContent=r.month;sel.append(o)}let all=document.createElement('option');all.value='all';all.textContent='Suma de meses';sel.append(all);function table(id,headers,rows){let t=document.createElement('table');for(let row of [headers,...rows]){let tr=document.createElement('tr');for(let v of row){let c=document.createElement(row===headers?'th':'td');c.textContent=v;tr.append(c)}t.append(tr)}document.getElementById(id).replaceChildren(t)}table('metrics',['Mes','Ganancia sin','Ganancia Ridge','Diferencia','AUC sin','AUC Ridge'],DATA.result.results.map(r=>[r.month,fmt(r.native.gain_at_4500),fmt(r.imputed.gain_at_4500),fmt(r.delta_gain_at_4500),r.native.auc_baja2.toFixed(6),r.imputed.auc_baja2.toFixed(6)]));table('times',['Mes','Ajuste offline (s)','Transform (s)','Nodo completo (s)','Features+score sin (s)','Features+score Ridge (s)'],DATA.result.results.map(r=>[r.month,fmt(r.fit_seconds),fmt(r.transform_seconds),fmt(r.imputation_node_seconds),fmt(r.native_features_scoring_seconds),fmt(r.imputed_features_scoring_seconds)]));document.getElementById('total').textContent='Ganancia acumulada a 4.500 por mes: sin imputación '+fmt(DATA.result.native_total)+'; Ridge '+fmt(DATA.result.imputed_total)+'.';function draw(){let rows;if(sel.value==='all'){let by=new Map();for(let r of DATA.curves){let a=by.get(r.contacts)||{contacts:r.contacts,native:0,imputed:0};a.native+=r.native;a.imputed+=r.imputed;by.set(r.contacts,a)}rows=[...by.values()]}else rows=DATA.curves.filter(r=>r.month===Number(sel.value));const svg=document.getElementById('plot');svg.replaceChildren();const ns='http://www.w3.org/2000/svg',min=Math.min(0,...rows.flatMap(r=>[r.native,r.imputed])),max=Math.max(1,...rows.flatMap(r=>[r.native,r.imputed])),xn=rows.at(-1).contacts;const X=x=>80+x/xn*880,Y=y=>360-(y-min)/(max-min)*320;function el(tag,attrs,text){let e=document.createElementNS(ns,tag);for(let [k,v]of Object.entries(attrs))e.setAttribute(k,v);if(text!==undefined)e.textContent=text;svg.append(e);return e}el('rect',{x:X(3000),y:30,width:X(6000)-X(3000),height:330,fill:'#edf1f5'});for(let i=0;i<=5;i++){let v=min+(max-min)*i/5;el('line',{x1:80,y1:Y(v),x2:960,y2:Y(v),stroke:'#ddd'});el('text',{x:70,y:Y(v)+5,'text-anchor':'end','font-size':12},fmt(v/1e6)+' M')}for(let n=0;n<=xn;n+=2000)el('text',{x:X(n),y:390,'text-anchor':'middle','font-size':12},fmt(n));for(let [key,color]of [['native','#176b99'],['imputed','#d66b24']])el('polyline',{points:rows.map(r=>X(r.contacts)+','+Y(r[key])).join(' '),fill:'none',stroke:color,'stroke-width':2});el('text',{x:500,y:425,'text-anchor':'middle'},'Clientes contactados por mes');}sel.addEventListener('change',draw);draw();</script></html>'''
    (root/'comparacion_main_ridge.html').write_text(html.replace('__DATA__',data),encoding='utf-8')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,required=True);p.add_argument('--reference-release',type=Path,required=True)
    p.add_argument('--plan',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--threads',type=int,default=8)
    p.add_argument('--preflight-only',action='store_true')
    a=p.parse_args()
    try:run(a)
    except BaseException as error:
        save(a.output/'FAILURE.json',dict(error_type=type(error).__name__,error=str(error)))
        raise
