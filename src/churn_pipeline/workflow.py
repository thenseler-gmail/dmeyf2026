"""Single-lock trial workflow: CSV to two scorers, decisions and HTML dashboards."""
from concurrent.futures import TimeoutError
from datetime import datetime,timezone
import hashlib,json,multiprocessing,os,re,shutil,time,uuid
from pathlib import Path

from .campaign import CampaignStore,load_policy,policy_hash
from .dashboards import render
from .dashboard_publication import configure as configure_presentation,publish_web,render_presentation
from .evaluation import register_delivery,evaluate_matured
from .features import DuckDBFeatureReader,load_plan
from .ingestion import DuckDBIngestor
from .pipeline import validate_received
from .preprocessing import preserve_missing
from .quality import QualityStore,MATRIX_NODE,SCORE_NODE,PERSIST_NODE
from .reception.domain import Status,parse_month,metadata_hash
from .reception.files import FileStore,stable_copy
from .releases import canonical,digest
from .score_store import ScoreStore
from .scoring import NativeEnsemble,score_matrix,score_month
from .validation import load_schema
from .validation.report import write_report

MISSING_NODE='03B_IMPUTACION'
# Etapa 22: el armado de columnas que corre junto con el reentrenamiento le cede la máquina:
# menos hilos de DuckDB y menor prioridad. No cambia los valores, solo el reparto de los núcleos.
SHARED_BUILDER_THREADS=2
SHARED_BUILDER_NICE=10
SEND_NODE='08_ESTRATEGIA_ENVIO'
DASHBOARD_NODE='09_DASHBOARDS'


class DirectInputStore(FileStore):
    def archive(self,source,attempt_id):
        source=Path(source).resolve()
        if source.parent!=self.input_dir:
            return super().archive(source,attempt_id)
        parse_month(source.name)
        return stable_copy(source,self.root/'raw'/attempt_id/'original.csv')


def load_workflow(path):
    path=Path(path).resolve(); cfg=json.loads(path.read_text(encoding='utf-8'))
    strategies=cfg.get('strategies',[])
    ids=[s.get('id') for s in strategies]
    if (cfg.get('mode')!='END_TO_END_TRIAL' or len(ids)!=2 or len(set(ids))!=2 or
            cfg.get('official_strategy') not in ids or type(cfg.get('parallel')) is not bool or
            type(cfg.get('worker_threads')) is not int or not 1<=cfg['worker_threads']<=8 or
            type(cfg.get('timeout_seconds')) is not int or not 1<=cfg['timeout_seconds']<=900):
        raise ValueError('Configuración del ensayo inválida')
    for s in strategies:
        if not re.fullmatch(r'[a-z0-9_\-]+',s['id']) or type(s.get('comparison_only')) is not bool:
            raise ValueError('Estrategia inválida')
        if s['id']==cfg['official_strategy'] and s['comparison_only']:
            raise ValueError('La estrategia oficial exige contrato completo')
        for field in ('plan','release'): s[field]=str((path.parent/s[field]).resolve())
    for field in ('schema','policy'): cfg[field]=str((path.parent/cfg[field]).resolve())
    cfg.setdefault('first_production_month',202001)
    cfg.setdefault('shared_matrix',True)
    if type(cfg['shared_matrix']) is not bool: raise ValueError('shared_matrix tiene que ser true o false')
    parse_month(f"{cfg['first_production_month']}.csv")
    cfg['economics']=str((path.parent/cfg.get('economics','evaluation_main.json')).resolve())
    cfg['presentation']=configure_presentation(cfg.get('presentation'),path.parent)
    if cfg.get('imputation'):
        im=cfg['imputation']
        if im.get('strategy') not in ids or not isinstance(im.get('artifact'),str):
            raise ValueError('Invalid imputation configuration')
        im['artifact']=str((path.parent/im['artifact']).resolve())
        if not re.fullmatch('[0-9a-f]{64}',im.get('manifest_sha256','')):
            raise ValueError('Pin the imputer manifest SHA256')
    if cfg.get('refresh') is not None:
        from .refresh import validate_config
        cfg['refresh']=validate_config(cfg['refresh'],strategies,cfg['official_strategy'])
        if cfg.get('imputation') and cfg['imputation']['strategy']==cfg['refresh']['strategy']:
            raise ValueError('Refresco e imputación en la misma estrategia: todavía no soportado')
    if cfg.get('guard') is not None:
        from .guard import validate_config as validate_guard
        cfg['guard']=validate_guard(cfg['guard'],path.parent)
    load_policy(cfg['policy']); load_schema(cfg['schema'])
    return cfg


def score_worker(args):
    db,root,month,strategy,threads,run_id,code_version=args
    if (strategy.get('matrix_cache') or {}).get('nice'):
        os.nice(strategy['matrix_cache']['nice'])
    plan=load_plan(strategy['plan'])
    model=NativeEnsemble(strategy['release'],strategy['plan'],threads=threads,
                         allow_unverified_comparison=strategy['comparison_only'])
    if model.manifest['strategy']!=strategy['id']:
        raise ValueError('ID de estrategia y release diferentes')
    reader=DuckDBFeatureReader(db,threads=threads,memory_limit_gb=96,imputation_cache=strategy.get('imputation_cache'))
    output=Path(root)/'artifacts/scores'/model.manifest['release_id']/str(month)/(run_id+'.csv')
    sinks=[]; factory=None
    if strategy.get('matrix_cache'):
        from .refresh import MatrixSink
        def factory(rows):
            sinks.append(MatrixSink(root,month,plan,rows,prune_before=strategy['matrix_cache'].get('prune_before')))
            return sinks[-1]
    try:
        result=score_month(reader,month,plan,model,output,sink_factory=factory)
    except Exception as error:
        if strategy.get('imputation_cache') is None: raise
        reader=DuckDBFeatureReader(db,threads=threads,memory_limit_gb=96)
        result=score_month(reader,month,plan,model,output,sink_factory=factory)
        result['imputation_runtime_fallback']=dict(error_type=type(error).__name__,
            status='VALID_WITH_WARNINGS',passed=True,imputation_applied=False,fallback_used=True,
            issues=[dict(code='IMPUTATION_SKIPPED_FALLBACK_NATIVE',severity='WARNING',count=1)])
    if sinks:
        # Columnas del mes para los refrescos siguientes. Si fallan, el mes sigue: el refresco usará el respaldo.
        try:
            t=time.monotonic(); saved=sinks[-1].save(result['source_ingestions'])
            result['matrix_cache']=dict(saved,saved=True,seconds=round(time.monotonic()-t,3))
        except Exception as error:
            result['matrix_cache']=dict(saved=False,error_type=type(error).__name__)
        if strategy['matrix_cache'].get('share'):
            result['_matrix_validation']=sinks[-1].validation   # para el otro modelo (etapa 22); no se registra
    result.update(code_version=code_version,engine='duckdb',comparison_only=strategy['comparison_only'])
    return result


def shared_matrix_builder(cfg):
    """La estrategia que arma las columnas del mes para las dos (etapa 22), o None.

    Solo con reentrenamiento, el mismo plan en las dos estrategias y sin imputación: entonces
    la de comparación arma, valida y guarda la tabla mientras se reentrena la oficial."""
    rc=cfg.get('refresh')
    if not cfg.get('shared_matrix') or not rc or cfg.get('imputation'): return None
    main=next(s for s in cfg['strategies'] if s['id']==rc['strategy'])
    other=next(s for s in cfg['strategies'] if s['id']!=rc['strategy'])
    return other if other['plan']==main['plan'] else None


def score_from_shared_matrix(db,root,month,strategy,threads,run_id,code_version,built,validation):
    """La oficial puntúa con las columnas que guardó el armado. Si la tabla no se puede leer,
    devuelve None y la oficial se puntúa como antes; un error del modelo sí se propaga."""
    import duckdb
    from .refresh import load_matrix
    plan=load_plan(strategy['plan'])
    try:
        db_read=duckdb.connect(str(db),read_only=True)
        try:
            ids,matrix,meta=load_matrix(db_read,root,plan,month)
        finally:
            db_read.close()
        if meta['rows']!=built['rows'] or meta['source_ingestions']!=built['source_ingestions']:
            raise ValueError('La tabla guardada no es la que se puntuó')
    except Exception as error:
        return None,type(error).__name__
    model=NativeEnsemble(strategy['release'],strategy['plan'],threads=threads,
                         allow_unverified_comparison=strategy['comparison_only'])
    if model.manifest['strategy']!=strategy['id']:
        raise ValueError('ID de estrategia y release diferentes')
    output=Path(root)/'artifacts/scores'/model.manifest['release_id']/str(month)/(run_id+'.csv')
    result=score_matrix(ids,matrix,month,plan,model,output,validation=validation,
                        source_ingestions=built['source_ingestions'],input_treatment=built.get('input_treatment'))
    result.update(code_version=code_version,engine='duckdb',comparison_only=strategy['comparison_only'],
                  matrix_source=dict(mode='SHARED',built_by=built['strategy']))
    return result,None


def verify_publication(path):
    receipt=json.loads(Path(path).read_text(encoding='utf-8'))
    for entry in receipt['artifacts'].values():
        if digest(entry['path'])!=entry['sha256']: raise ValueError('Artefacto publicado alterado')
    return receipt


def process_month(source,root,config,*,arrival_at=None):
    from .cli import build_reception,code_identity,database_path
    root=Path(root).resolve(); cfg=load_workflow(config); source=Path(source).resolve()
    if parse_month(source.name)<cfg['first_production_month']:
        raise ValueError('El bootstrap histórico no genera campañas')
    schema=load_schema(cfg['schema']); policy=load_policy(cfg['policy'])
    db=database_path(root,'duckdb'); code=code_identity()
    reception=build_reception(root,schema=schema,engine='duckdb')
    reception.files=DirectInputStore(root)
    reception.config_version=metadata_hash(cfg)
    if arrival_at is not None:
        original_clock=reception.clock; first=[True]
        def clock():
            if first[0]: first[0]=False; return arrival_at
            return original_clock()
        reception.clock=clock
    started=time.monotonic()
    with reception.session(source) as receipt:
        if receipt.status==Status.ALREADY_PUBLISHED:
            previous=verify_publication(receipt.publication.reference)
            publish_web(root,receipt.publication.reference)
            return dict(previous,status='ALREADY_PUBLISHED',recomputed=False)
        run_id=receipt.attempt_id; month=receipt.month
        report_dir=root/'reports/workflow'/run_id; report_dir.mkdir(parents=True)
        quality=QualityStore(db,code_version=code)
        def record(node,contract,report,suffix):
            p=report_dir/(suffix+'.json'); write_report(p,report)
            quality.record(month=month,node=node,contract_sha256=contract,report=report,
                           run_id=run_id+'_'+suffix,report_path=p)
            return p
        try:
            t=time.monotonic()
            validated=validate_received(receipt,schema,quality_store=quality)
            ingested=DuckDBIngestor(db,schema).load(receipt,validated.report)
            ingestion_seconds=time.monotonic()-t
            guarded=None
            if cfg.get('guard'):
                # Guardia (etapa 12): repara columnas en cero antes de todo lo que lee el mes. Si falla, sigue sin reparar.
                from .guard import GUARD_NODE,contract_sha256,failure_report,plan_masks,run_guard
                g=cfg['guard']; t=time.monotonic()
                official_plan=next(s for s in cfg['strategies'] if s['id']==cfg['official_strategy'])['plan']
                try:
                    # Familias (etapa 21): si están, repara también la columna que se movió sola en su familia.
                    guarded=run_guard(db,month,g['ranges'],plan_masks(official_plan),expected_sha=g['ranges_sha256'],
                                      families_path=g.get('families'),families_sha=g.get('families_sha256'))
                except Exception as error:
                    guarded=failure_report(month,error,time.monotonic()-t)
                record(GUARD_NODE,contract_sha256(g),guarded,'guard')
            if cfg.get('imputation'):
                from .ridge import prepare_imputation
                im=cfg['imputation'];strategy=next(s for s in cfg['strategies'] if s['id']==im['strategy'])
                missing=prepare_imputation(db,month,load_plan(strategy['plan']),im['artifact'],
                    root/'state/imputation',expected_sha=im['manifest_sha256'])
                strategy['imputation_cache']=missing['cache']
                missing['strategy']=strategy['id'];missing['seconds']=missing['node_seconds']
            else:
                missing=preserve_missing(); missing.update(month=month,seconds=0.0)
            record(MISSING_NODE,missing['policy_sha256'],missing,'missing')
            refreshed=None; scored=None
            builder=shared_matrix_builder(cfg)
            if cfg.get('refresh'):
                from .refresh import REFRESH_NODE,prune_matrices,run_refresh,shift_month
                rc=cfg['refresh']; main=next(s for s in cfg['strategies'] if s['id']==rc['strategy'])
                prune_before=shift_month(month,-rc['window_months']) if rc['prune_matrices'] else None
                if builder is None:
                    refreshed,_=run_refresh(db,root,month,cfg)
                    main['release']=refreshed['release']
                    main['matrix_cache']=dict(prune_before=prune_before)
                    record(REFRESH_NODE,refreshed['contract_sha256'],refreshed,'refresh')
                else:
                    # Etapa 22: la comparación arma, valida y guarda las columnas del mes mientras se
                    # reentrena la oficial; la oficial puntúa después desde esa tabla. No se poda
                    # durante el reentrenamiento: el hijo todavía puede estar leyendo esas tablas.
                    builder['matrix_cache']=dict(prune_before=None,share=True)
                    if cfg['parallel']:
                        builder['matrix_cache']['nice']=SHARED_BUILDER_NICE
                        bargs=(str(db),str(root),month,builder,min(SHARED_BUILDER_THREADS,cfg['worker_threads']),
                               run_id+'_'+builder['id'],code)
                        with multiprocessing.get_context('spawn').Pool(processes=1) as pool:
                            pending=pool.apply_async(score_worker,(bargs,))
                            refreshed,_=run_refresh(db,root,month,cfg,passive=True)
                            left=cfg['timeout_seconds']-(time.monotonic()-started)
                            if left<=0: raise TimeoutError('Presupuesto mensual agotado antes de modelos')
                            try:
                                built=pending.get(timeout=left)
                            except multiprocessing.TimeoutError as error:
                                raise TimeoutError('Presupuesto de scoring agotado') from error
                    else:
                        refreshed,_=run_refresh(db,root,month,cfg)
                        if cfg['timeout_seconds']-(time.monotonic()-started)<=0:
                            raise TimeoutError('Presupuesto mensual agotado antes de modelos')
                        built=score_worker((str(db),str(root),month,builder,cfg['worker_threads'],
                                            run_id+'_'+builder['id'],code))
                    # Recién ahora nadie más lee la base: se puede escribir.
                    main['release']=refreshed['release']
                    record(REFRESH_NODE,refreshed['contract_sha256'],refreshed,'refresh')
                    cache=built.pop('matrix_cache',None); shared=built.pop('_matrix_validation',None)
                    threads=min(8,2*cfg['worker_threads']) if cfg['parallel'] else cfg['worker_threads']
                    official,reason=None,'MATRIX_NOT_SAVED'
                    if cache and cache.get('saved') and shared is not None:
                        official,reason=score_from_shared_matrix(db,root,month,main,threads,run_id+'_'+main['id'],
                                                                 code,built,shared)
                    if official is None:
                        # La tabla no está o no se puede leer: la oficial se puntúa como antes y la guarda.
                        main['matrix_cache']=dict(prune_before=prune_before)
                        official=score_worker((str(db),str(root),month,main,threads,run_id+'_'+main['id'],code))
                        official['matrix_source']=dict(mode='OWN',reason=reason)
                    else:
                        cache['pruned']=prune_matrices(root,load_plan(main['plan']).sha256,prune_before)
                        official['matrix_cache']=cache
                    by_id={main['id']:official,builder['id']:built}
                    scored=[by_id[s['id']] for s in cfg['strategies']]
            if scored is None:   # cada estrategia arma sus columnas (sin reentrenamiento o con shared_matrix=false)
                args=[(str(db),str(root),month,s,cfg['worker_threads'],run_id+'_'+s['id'],code) for s in cfg['strategies']]
                left=cfg['timeout_seconds']-(time.monotonic()-started)
                if left<=0: raise TimeoutError('Presupuesto mensual agotado antes de modelos')
                if cfg['parallel']:
                    with multiprocessing.get_context('spawn').Pool(processes=2) as pool:
                        try:
                            scored=pool.map_async(score_worker,args).get(timeout=left)
                        except multiprocessing.TimeoutError as error:
                            raise TimeoutError('Presupuesto de scoring agotado') from error
                else:
                    scored=[score_worker(a) for a in args]
            for result in scored: result.pop('_matrix_validation',None)
            campaigns=[]
            for result in scored:
                sid=result['strategy']
                if result.get('imputation_runtime_fallback'):
                    attempted=missing.get('changed_values',0)
                    missing.update(result['imputation_runtime_fallback'])
                    missing.update(cache=None,strategy=sid,changed_values=0,attempted_changed_values=attempted)
                    record(MISSING_NODE,missing['policy_sha256'],missing,sid+'_missing_runtime_fallback')
                contract=metadata_hash(dict(plan=result['plan_sha256'],manifest=result['manifest_sha256']))
                record(MATRIX_NODE,result['plan_sha256'],result,sid+'_matrix')
                record(SCORE_NODE,contract,result,sid+'_scores')
                stored=ScoreStore(db).persist(result)
                record(PERSIST_NODE,contract,dict(stored,status='VALID',storage_status=stored['status'],issues=[],passed=True),sid+'_stored')
                campaign=CampaignStore(db).apply(stored['score_batch_id'],policy,root/'artifacts/campaigns'/run_id/(sid+'.csv'))
                campaigns.append(campaign)
                record(SEND_NODE,campaign['policy_sha256'],dict(campaign,status='VALID_WITH_WARNINGS',passed=True,
                    issues=[dict(code='PROVISIONAL_MAIN_TOP_K_POLICY',severity='WARNING',count=1)]),sid+'_send')
            official=next(c for c in campaigns if c['strategy']==cfg['official_strategy'])
            register_delivery(db,campaigns,cfg['official_strategy'])
            economics_path=Path(cfg['economics'])
            matured=evaluate_matured(db,root/'feedback',json.loads(economics_path.read_text())) if economics_path.exists() else []
            bundle=root/'artifacts/publications'/run_id; bundle.mkdir(parents=True)
            marketing=bundle/f'churn_{month}.csv'; shutil.copyfile(official['output'],marketing)
            dashboards=render(db,bundle,month=month,official_strategy=cfg['official_strategy'],elapsed_seconds=time.monotonic()-started)
            presentation=None
            if cfg['presentation']:
                first=datetime.fromisoformat(receipt.first_arrival_at)
                remaining=min(cfg['timeout_seconds']-(time.monotonic()-started),
                    cfg['timeout_seconds']-(datetime.now(timezone.utc)-first).total_seconds())
                dashboards,presentation=render_presentation(bundle,bundle,cfg['presentation'],remaining)
                if (datetime.now(timezone.utc)-first).total_seconds()>cfg['timeout_seconds']:
                    raise TimeoutError('Presupuesto agotado al generar presentación')
            record(DASHBOARD_NODE,metadata_hash(dict(month=month,config=reception.config_version)),
                   dict(status='VALID',passed=True,issues=[],month=month,artifacts=dashboards),'dashboards')
            artifacts=dict(marketing=dict(path=str(marketing),sha256=digest(marketing)),**dashboards)
            finished=datetime.now(timezone.utc)
            first=datetime.fromisoformat(receipt.first_arrival_at)
            summary=dict(status='TRIAL_COMPLETED',month=month,attempt_id=run_id,
                official_strategy=cfg['official_strategy'],strategies=[r['strategy'] for r in scored],
                campaigns=campaigns,artifacts=artifacts,missing_policy=missing,matured_evaluations=matured,
                ingestion_seconds=ingestion_seconds,seconds=time.monotonic()-started,
                guard=None if guarded is None else {k:guarded.get(k) for k in ('status','error_type','already_guarded','repaired','seconds')},
                arrival_to_artifacts_seconds=(finished-first).total_seconds(),
                budget_seconds=cfg['timeout_seconds'],
                within_budget=(finished-first).total_seconds()<=cfg['timeout_seconds'],
                first_arrival_at=receipt.first_arrival_at,code_version=code,
                presentation=presentation,
                refresh=None if refreshed is None else {k:refreshed.get(k) for k in ('source','release_id','seconds','error_type','training_months')},
                matrix_cache=[dict(strategy=r['strategy'],**r['matrix_cache']) for r in scored if r.get('matrix_cache')],
                campaign_generated=True,production_approved=False,
                pending=['final_send_policy','BASE_EQ_target_provenance','imputation_definition','real_quality_evaluation'])
            manifest=bundle/'receipt.json'; write_report(manifest,summary)
            verify_publication(manifest)
            # Expose conventional paths only after all immutable bundle files verify.
            targets={marketing:root/'output'/marketing.name,
                     Path(dashboards['negocio']['path']):root/'dashboards/negocio.html',
                     Path(dashboards['data_science']['path']):root/'dashboards/data_science.html',
                     Path(dashboards['warnings']['path']):root/'dashboards/warnings.html'}
            for original,target in targets.items():
                target.parent.mkdir(parents=True,exist_ok=True)
                tmp=target.with_name('.'+target.name+'.'+run_id)
                shutil.copyfile(original,tmp); os.replace(tmp,target)
            reception.registry.record_publication(receipt,published_at=finished.isoformat(),reference=str(manifest))
            publish_web(root,manifest)
            write_report(root/'output'/f'churn_{month}.ready.json',dict(receipt=str(manifest),sha256=digest(manifest)))
            summary['receipt_path']=str(manifest)
            return summary
        except Exception as error:
            failure=dict(month=month,status='ERROR',passed=False,error_type=type(error).__name__,
                campaign_generated=False,issues=[dict(code='WORKFLOW_FAILED',severity='ERROR',count=1)])
            record(DASHBOARD_NODE,metadata_hash(cfg),failure,'failure')
            raise


def watch_once(root,config,*,poll_seconds=1,wait_seconds=300):
    from .cli import database_path
    from .reception import DuckDBRegistry
    root=Path(root).resolve(); directory=root/'input'; directory.mkdir(parents=True,exist_ok=True)
    if type(wait_seconds) is not int or wait_seconds<1: raise ValueError('wait_seconds inválido')
    first_month=load_workflow(config)['first_production_month']
    registry=DuckDBRegistry(database_path(root,'duckdb')); deadline=time.monotonic()+wait_seconds
    while time.monotonic()<deadline:
        for path in sorted(directory.glob('*.csv')):
            month=parse_month(path.name)
            if month>=first_month and registry.publication(month) is None:
                return process_month(path,root,config,arrival_at=datetime.now(timezone.utc).isoformat())
        time.sleep(poll_seconds)
    raise TimeoutError('No llegó un CSV completo dentro del plazo')
