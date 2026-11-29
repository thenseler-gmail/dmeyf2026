"""Motor experimental: raw inmutable, historia saneada y publicación atómica."""
import gc,hashlib,html,json,os,shutil,time,uuid
from pathlib import Path
import numpy as np
import pandas as pd
import duckdb
from runtime import HERE,SPEC,SEEDS,build,red_features,read,save,sha,K,predict
from calidad import Checked,check,sequence,quality_features,previous


def segment_changes(current,history):
    """Compara segmentos sin confundir cambio de mezcla con un defecto probado."""
    changes=[];month=current.report['month']
    recent=[h for h in history if previous(month,3)<=h.report['month']<month]
    for row in current.report.get('segments',[]):
        refs=[r for h in recent for r in h.report.get('segments',[]) if (r['segment'],r['source'])==(row['segment'],row['source'])]
        if not refs:continue
        deltas={metric:row[metric]-float(np.median([r[metric] for r in refs])) for metric in ['missing_fraction','zero_fraction']}
        changes.append({'segment':row['segment'],'source':row['source'],'clients':row['clients'],'delta':deltas,
                        'alert_review_only':any(abs(v)>=.2 for v in deltas.values()),'automatic_correction':False})
    return changes


def score(current,history,models,primary='PAQ',disable=(),policy='technical_only'):
    if policy not in ('stress_v1','technical_only'):raise ValueError('UNKNOWN_ROUTING_POLICY')
    month=current.report['month'];prior=[h for h in history if h.report['month']<month]
    if len(prior)!=len(history):raise ValueError('FUTURE_OR_CURRENT_HISTORY')
    observed=current.clean.drop(columns=['numero_de_cliente','foto_mes']).to_numpy(float)
    if not np.isfinite(observed).any():raise ValueError('NO_OBSERVED_FEATURES')
    checked=prior+[current]
    frame=pd.concat([h.clean for h in checked],ignore_index=True)
    ids=current.clean.numero_de_cliente.to_numpy(np.int64)
    results={};errors={};timings={};paq_matrix=None;paq_names=None
    # Respaldo se puntúa primero; también queda disponible si el principal falla.
    for kind in ['RED','BASE_EQ','PAQ','PAQ_Q']:
        if kind not in models:continue
        t=time.monotonic()
        try:
            if kind in disable:raise RuntimeError('SIMULATED_MODEL_UNAVAILABLE')
            for record in models[kind]:
                cutoff=record.get('cutoff',record.get('identity',{}).get('cutoff'))
                if cutoff is None or cutoff>previous(month,2):raise ValueError('MODEL_TEMPORAL_LEAKAGE')
            if kind=='RED':xids,x,names=red_features(current.rank_view,month)
            elif kind=='BASE_EQ':xids,x,names=build(frame,month,SPEC,'B0')
            else:
                if paq_matrix is None:
                    xids,paq_matrix,paq_names=build(frame,month,SPEC,'PAQ')
                    np.testing.assert_array_equal(ids,xids)
                xids=ids;x=paq_matrix;names=list(paq_names)
                if kind=='PAQ_Q':
                    qids,q,qn=quality_features(checked,month,SPEC);np.testing.assert_array_equal(qids,xids)
                    x=np.column_stack([x,q]);names+=qn
            np.testing.assert_array_equal(ids,xids)
            if any(r['columns']!=names for r in models[kind]):raise ValueError('FEATURE_SCHEMA_MISMATCH')
            result=predict(models[kind],x)
            if not np.isfinite(result).all() or not ((result>=0)&(result<=1)).all():raise ValueError('INVALID_SCORES')
            if len(result)>1 and np.ptp(result)==0:raise ValueError('CONSTANT_SCORES_NO_RANKING')
            results[kind]=result
            del x;gc.collect()
        except Exception as error:
            errors[kind]=str(error)
        timings[kind]=time.monotonic()-t
    if not results:raise RuntimeError('NO_VALID_STRATEGY:'+str(errors))
    issue_types={x['type'] for x in current.report['issues']}
    # Regla técnica previa al resultado: pérdida de escala o historia -> respaldo
    # que no usa magnitudes monetarias absolutas ni historia. No mira el target.
    needs_red=primary not in results or (policy=='stress_v1' and (bool(current.report['scale_factors']) or 'HISTORY_GAP' in issue_types))
    selected='RED' if needs_red and 'RED' in results else primary if primary in results else next(iter(results))
    if selected=='RED':reason='scale_or_history_gap' if primary in results else 'primary_unavailable'
    elif needs_red:reason='backup_unavailable_limited_recovery'
    else:reason='primary_available'
    values=results[selected];order=np.lexsort((ids,-values));send=np.zeros(len(ids),dtype='int8');send[order[:min(K,len(ids))]]=1
    output=pd.DataFrame({'numero_de_cliente':ids,'probabilidad':values,'enviar':send})
    selected_ids=set(ids[send==1].tolist());summaries={}
    for kind,probabilities in results.items():
        contacts=set(ids[np.lexsort((ids,-probabilities))[:min(K,len(ids))]].tolist())
        summaries[kind]={'score_mean':float(np.mean(probabilities)),
                         'score_quantiles':np.quantile(probabilities,[0,.01,.1,.5,.9,.99,1]).tolist(),
                         'contacts_in_common_with_campaign':len(contacts&selected_ids),
                         'contacts_different_from_campaign':len(contacts-selected_ids),
                         'gain_status':'pending_no_labels'}
    return output,{'strategy':selected,'reason':reason,'successful_strategies':list(results),'errors':errors,
                   'routing_policy':policy,
                   'model_seconds':timings,'contacts':int(send.sum()),'rows':len(ids),
                   'strategies_summary':summaries,
                   'segment_changes':segment_changes(current,prior),
                   'status':'DEGRADED' if needs_red or current.report['issues'] or current.report['status']=='DEGRADED' or errors else 'NORMAL',
                   'two_strategies_completed':len(results)>=2,'gain':'pending_no_labels'},results


def parquet_write(frame,path):
    c=duckdb.connect(config={'threads':2});c.register('monthly_frame',frame)
    c.execute('COPY monthly_frame TO ? (FORMAT PARQUET)',[str(path)]);c.close()


def parquet_read(path):
    c=duckdb.connect(config={'threads':2});f=c.execute('SELECT * FROM read_parquet(?)',[str(path)]).df();c.close();return f


def initialize(root,raw_history,models):
    if set(models)!={'PAQ','BASE_EQ','RED'} or any(len(records)!=3 for records in models.values()):raise ValueError('INVALID_RELEASE_CATALOG')
    root=Path(root).resolve()
    if root.exists():raise FileExistsError('Instancia ya existente')
    root.mkdir(parents=True)
    for name in ('input','raw','history','generations','attempts'): (root/name).mkdir()
    # El original exportado se conserva antes del saneamiento.
    parquet_write(raw_history,root/'raw/initial_original.parquet')
    checked=sequence(raw_history,SPEC)
    for h in checked:
        month=h.report['month'];parquet_write(h.clean,root/'history'/f'{month}.parquet')
        save(root/'history'/f'{month}.json',h.report)
    save(root/'models.json',models);save(root/'spec.json',SPEC)
    save(root/'init.json',{'last_month':checked[-1].report['month'],'raw_sha256':sha(root/'raw/initial_original.parquet'),'quality_code_sha256':sha(HERE/'calidad.py'),'motor_code_sha256':sha(HERE/'motor_resiliente.py'),'history_months':[h.report['month'] for h in checked],'catalog_sha256':sha(root/'models.json'),'history_hashes':{str(p.relative_to(root)):sha(p) for p in (root/'history').glob('*')},'code_hashes':{str(p.relative_to(HERE)):sha(p) for p in HERE.rglob('*.py') if not p.name.startswith('test_')}})
    os.symlink('current/output',root/'output');os.symlink('current/report.html',root/'reporte.html')
    return root


def load_history(root,month=None):
    reports={p.stem:p for p in (root/'history').glob('*.json')}
    if (root/'current').exists():
        state=read(root/'current/state.json')
        for recorded_month,record in state['months'].items():reports[recorded_month]=root/'generations'/record['generation']/'quality.json'
    # PAQ llega a 9 meses calendario; calidad usa 3 y disponibilidad usa 6.
    # El archivo histórico completo permanece en disco, sin aumentar la memoria cada mes.
    oldest=previous(month,9) if month is not None else 0
    checked=[]
    for historic_month,path in sorted(reports.items()):
        if int(historic_month)<oldest:continue
        data_path=path.with_suffix('.parquet') if path.parent==root/'history' else path.parent/'clean.parquet'
        initial=read(root/'init.json')
        if path.parent==root/'history':
            for checked_path in (path,data_path):
                expected=initial.get('history_hashes',{}).get(str(checked_path.relative_to(root)))
                if expected and sha(checked_path)!=expected:raise ValueError('HISTORY_CHANGED')
        else:
            record=state['months'][historic_month]
            if record.get('clean_sha256') and sha(data_path)!=record['clean_sha256']:raise ValueError('HISTORY_CHANGED')
            if record.get('quality_sha256') and sha(path)!=record['quality_sha256']:raise ValueError('QUALITY_REPORT_CHANGED')
        frame=parquet_read(data_path)
        checked.append(Checked(frame,frame,read(path)))
    return checked


def render(state):
    rows=[];details=[]
    for month,r in sorted(state['months'].items()):
        rows.append('<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in [month,r['status'],r['strategy'],r['reason'],r['rows'],r['contacts'],round(r['seconds_before_publish'],2),r['successful_strategies'],r['issue_types']])+'</tr>')
        details.append('<h2>'+month+'</h2><pre>'+html.escape(json.dumps({k:r.get(k) for k in ['strategies_summary','segments','segment_changes','source_freshness','catalog_sha256','quality_code_sha256','motor_code_sha256']},indent=2,ensure_ascii=False))+'</pre>')
    return '<!doctype html><html lang="es"><meta charset="utf-8"><title>Seguimiento resiliente</title><h1>Pipeline candidato con protección de datos</h1><p>Ganancia pendiente: las entradas no contienen etiquetas. No inferir bajas desde un mes incompleto. NORMAL o DEGRADED describe operación, no certifica rentabilidad. Los scores no son probabilidades calibradas de BAJA+2.</p><table border="1"><tr>'+''.join('<th>'+h+'</th>' for h in ['Mes','Estado','Campaña','Motivo','Clientes','Envíos','Segundos antes de publicación','Estrategias completas','Incidentes'])+'</tr>'+''.join(rows)+'</table><p>El cierre completo, incluyendo publicación, queda en el recibo del intento. Raw original conservado. Historia usa valores saneados; los ceros marcados como sospechosos se excluyen de la historia. Es una política experimental: no confirma defectos de origen.</p>'+''.join(details)+'</html>'


def run_month(root,source_csv,month,metadata=None,primary='PAQ',disable=(),policy='technical_only'):
    import fcntl
    if primary!='PAQ' or policy!='technical_only':raise ValueError('POLICY_NOT_APPROVED_FOR_THIS_RELEASE')
    root=Path(root).resolve();started=time.monotonic();attempt=uuid.uuid4().hex
    with (root/'operation.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        folder=root/'attempts'/attempt;folder.mkdir()
        metadata_digest=hashlib.sha256(json.dumps(metadata or {},sort_keys=True,allow_nan=False).encode()).hexdigest()
        source_csv=Path(source_csv);shutil.copyfile(source_csv,folder/'input.csv');digest=sha(folder/'input.csv')
        prior=read(root/'current/state.json') if (root/'current').exists() else {'months':{},'last_month':read(root/'init.json')['last_month']}
        published=False
        try:
            if str(month) in prior['months']:
                if prior['months'][str(month)].get('metadata_sha256',metadata_digest)!=metadata_digest:raise ValueError('CONFIRMED_MONTH_DIFFERENT_METADATA')
                if prior['months'][str(month)]['input_sha256']!=digest:raise ValueError('CONFIRMED_MONTH_DIFFERENT_INPUT')
                receipt={'status':'ALREADY_COMMITTED','month':month,'input_sha256':digest}
                save(folder/'receipt.json',receipt);return receipt
            if month<=prior['last_month']:raise ValueError('OUT_OF_ORDER_MONTH')
            if prior.get('routing_policy') and prior['routing_policy']!=policy:raise ValueError('ROUTING_POLICY_CHANGED')
            if sha(HERE/'calidad.py')!=read(root/'init.json')['quality_code_sha256']:raise ValueError('QUALITY_VERSION_CHANGED')
            motor_version=read(root/'init.json').get('motor_code_sha256')
            if motor_version and motor_version!=sha(HERE/'motor_resiliente.py'):raise ValueError('MOTOR_VERSION_CHANGED')
            if (root/'spec.json').exists() and read(root/'spec.json')!=SPEC:raise ValueError('SPEC_VERSION_CHANGED')
            initial=read(root/'init.json')
            if initial.get('catalog_sha256') and sha(root/'models.json')!=initial['catalog_sha256']:raise ValueError('CATALOG_CHANGED')
            for name,digest_code in initial.get('code_hashes',{}).items():
                if sha(HERE/name)!=digest_code:raise ValueError('CODE_CHANGED:'+name)
            frame=pd.read_csv(folder/'input.csv');history=load_history(root,month)
            current=check(frame,month,SPEC,history,metadata)
            model_config=read(root/'models.json')
            for records in model_config.values():
                for record in records:record['file']=str(root/record['file'])
            active_models=model_config['by_month'][str(month)] if 'by_month' in model_config else model_config
            output,result,_=score(current,history,active_models,primary,disable,policy)
            if not result['two_strategies_completed']:raise RuntimeError('FEWER_THAN_TWO_VALID_STRATEGIES')
            generation=str(month)+'-'+attempt;g=root/'generations'/generation;g.mkdir();(g/'output').mkdir()
            output.to_csv(g/'output'/f'churn_{month}.csv',index=False)
            parquet_write(current.clean,g/'clean.parquet');save(g/'quality.json',current.report)
            result.update(metadata_sha256=metadata_digest,clean_sha256=sha(g/'clean.parquet'),quality_sha256=sha(g/'quality.json'),output_sha256=sha(g/'output'/f'churn_{month}.csv'),generation=generation,input_sha256=digest,seconds_before_publish=time.monotonic()-started,
                          catalog_sha256=sha(root/'models.json'),quality_code_sha256=sha(HERE/'calidad.py'),
                          motor_code_sha256=sha(HERE/'motor_resiliente.py'),
                          source_freshness=current.report.get('source_freshness'),segments=current.report.get('segments'),
                          issue_types=[i['type'] for i in current.report['issues']],population_suspect=current.report['population_suspect'])
            state={'last_month':month,'routing_policy':policy,'months':{**prior['months'],str(month):result}}
            for old,r in prior['months'].items():
                os.symlink('../../'+r['generation']+'/output/churn_'+old+'.csv',g/'output'/f'churn_{old}.csv')
            save(g/'state.json',state);(g/'report.html').write_text(render(state))
            temp=root/('.current-'+attempt);os.symlink('generations/'+generation,temp);os.replace(temp,root/'current');published=True
            final={'month':month,'status':result['status'],'strategy':result['strategy'],'seconds_copy_to_publication':time.monotonic()-started,
                   'input_sha256':digest,'campaign_sha256':sha(root/'output'/f'churn_{month}.csv'),'two_strategies_completed':result['two_strategies_completed']}
            save(folder/'receipt.json',final);return final
        except Exception as error:
            save(folder/'failure.json',{'month':month,'error':str(error),'input_sha256':digest,'seconds':time.monotonic()-started,'new_month_published':published,'previous_publication_preserved':not published})
            raise
