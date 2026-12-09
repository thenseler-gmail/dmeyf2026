"""Single-lock trial workflow: CSV to two scorers, decisions and HTML dashboards."""
from concurrent.futures import TimeoutError
from datetime import datetime,timezone
import copy,hashlib,json,multiprocessing,os,re,shutil,time,uuid
from pathlib import Path

from .campaign import CampaignStore,load_policy,policy_hash
from .dashboards import render
from .dashboard_publication import configure as configure_presentation,publish_web,render_presentation
from .evaluation import register_delivery,evaluate_matured
from .features import DuckDBFeatureReader,load_plan
from .ingestion import DuckDBIngestor
from .pipeline import validate_received
from .preprocessing import preserve_missing
from .quality import QualityStore,MATRIX_NODE,SCORE_NODE,PERSIST_NODE,PROVISIONAL_NODE,CLOSING_NODE
from .reception.domain import Status,parse_month,metadata_hash
from .reception.files import FileStore,stable_copy
from .releases import canonical,digest
from .score_store import ScoreStore
from .scoring import NativeEnsemble,build_matrix,score_matrix,score_month
from .validation import load_schema
from .validation.report import write_report

MISSING_NODE='03B_IMPUTACION'
# Etapa 22: el armado de columnas que corre junto con el reentrenamiento le cede la máquina:
# menos hilos de DuckDB y menor prioridad. No cambia los valores, solo el reparto de los núcleos.
SHARED_BUILDER_THREADS=2
SHARED_BUILDER_NICE=10
# Etapa 23: la cadena de la oficial solo intenta un escalón si entra antes del cierre del mes.
# Etapa 24: la misma reserva corta el reentrenamiento y la espera del armado. Cierre medido en la VM
# (202007 sintético): unos 24 s, con Quarto en 7-8 s; si se corta el reentrenamiento, hasta 10 s más.
CLOSING_RESERVE_SECONDS=90
COMPARISON_MIN_SECONDS=15        # con menos tiempo, la comparación no se guarda (la oficial ya está)
PRESENTATION_TAIL_SECONDS=10     # lo que queda después de Quarto: recibo, copias y publicación (<1 s medido)
PRESENTATION_MIN_SECONDS=10      # Quarto tarda 7-8 s en la VM: con menos, ni se intenta
REPAGE_MIN_SECONDS=6             # rearmar las páginas sin Quarto con su aviso: unos 3 s en la VM
SECONDS_PER_SEED_FROM_TABLE=3    # puntuar desde la tabla: 5 s con 3 semillas y 40 s con 20 (VM, etapa 22)
OWN_SCORING_SECONDS=300          # rearmar las columnas y puntuar: unos 240 s en la VM (etapa 15)
OFFICIAL_MARGIN_SECONDS=5        # entre el fin de la espera del armado y la cadena: cortar el hijo y registrar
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
    # Etapa 29: la exploración del dashboard. Opcional; si el archivo falta, el dashboard lo avisa.
    if cfg.get('exploration') is not None:
        if not isinstance(cfg['exploration'],str) or not cfg['exploration']: raise ValueError('exploration tiene que ser una ruta')
        cfg['exploration']=str((path.parent/cfg['exploration']).resolve())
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
    result.update(code_version=code_version,engine='duckdb',comparison_only=strategy['comparison_only'])
    return result


def shared_matrix_builder(cfg):
    """La estrategia que arma las columnas del mes para las dos (etapa 22), o None.

    Solo con reentrenamiento, el mismo plan en las dos estrategias y sin imputación: entonces el
    armado (build_worker, etapa 23) arma, valida y guarda la tabla mientras se reentrena la
    oficial, y desde ella puntúa el provisorio y la comparación."""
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
    result=score_columns(root,month,strategy,plan,ids,matrix,validation,built,threads,run_id,code_version)
    result['matrix_source']=dict(mode='SHARED',built_by=built['strategy'])
    return result,None


def score_columns(root,month,strategy,plan,ids,matrix,validation,source,threads,run_id,code_version,suffix=''):
    """Un modelo puntúa columnas ya armadas y validadas del mes. Un error del modelo se propaga."""
    model=NativeEnsemble(strategy['release'],strategy['plan'],threads=threads,
                         allow_unverified_comparison=strategy['comparison_only'])
    if model.manifest['strategy']!=strategy['id']:
        raise ValueError('ID de estrategia y release diferentes')
    output=Path(root)/'artifacts/scores'/model.manifest['release_id']/str(month)/(run_id+suffix+'.csv')
    result=score_matrix(ids,matrix,month,plan,model,output,validation=validation,
                        source_ingestions=source['source_ingestions'],input_treatment=source.get('input_treatment'))
    result.update(code_version=code_version,engine='duckdb',comparison_only=strategy['comparison_only'])
    return result


# ---------------------------------------------------------------- etapa 23: provisorio y cadena
def marketing_list(scores_csv,policy,target):
    """La lista para marketing desde un CSV de puntajes, con la misma regla de envíos que
    CampaignStore (apply_send_policy.sql), los mismos tipos y la misma escritura. Corre en una
    DuckDB en memoria: no toca la base del pipeline, que durante el armado no admite escrituras.
    Con el mismo modelo, el CSV sale byte a byte igual a la campaña."""
    import duckdb
    policy_hash(policy)   # valida la política
    target=Path(target); target.parent.mkdir(parents=True,exist_ok=True)
    temporary=target.with_name('.'+target.name+'.'+uuid.uuid4().hex+'.tmp')
    db=duckdb.connect(':memory:')
    try:
        db.execute('SET enable_progress_bar=false')
        db.read_csv(str(scores_csv),header=True,columns={'numero_de_cliente':'VARCHAR','score':'VARCHAR'},
                    auto_detect=False,strict_mode=True).create_view('_score_csv')
        db.execute('CREATE TABLE scores AS SELECT cast(numero_de_cliente AS BIGINT) AS numero_de_cliente,'
                   'cast(score AS DOUBLE) AS score FROM _score_csv')
        db.execute('CREATE TABLE decisions (numero_de_cliente BIGINT NOT NULL, probabilidad DOUBLE NOT NULL,'
                   'enviar INTEGER NOT NULL, score_rank BIGINT NOT NULL)')
        db.execute('''INSERT INTO decisions SELECT numero_de_cliente,score,CASE WHEN score_rank<=? THEN 1 ELSE 0 END,score_rank
            FROM (SELECT numero_de_cliente,score,row_number() OVER(ORDER BY score DESC,numero_de_cliente ASC) AS score_rank
                  FROM scores)''',[policy['_adaptive_limit'] if policy['kind']=='adaptive_percentage' else policy['contact_limit']])
        db.sql('SELECT numero_de_cliente,probabilidad,enviar FROM decisions ORDER BY numero_de_cliente').write_csv(
            str(temporary),header=True)
        os.replace(temporary,target)
    finally:
        db.close(); temporary.unlink(missing_ok=True)
    return target


def marker_path(root,month):
    return Path(root)/'output'/f'churn_{month}.provisorio.json'


def write_marker(root,month,**fields):
    """Dice qué lista hay en output/churn_<mes>.csv mientras no está el .ready.json."""
    target=marker_path(root,month); target.parent.mkdir(parents=True,exist_ok=True)
    data=dict(month=month,updated_at=datetime.now(timezone.utc).isoformat(),
              ready_marker=f'churn_{month}.ready.json',**fields)
    temporary=target.with_name('.'+target.name+'.tmp')
    temporary.write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf-8'); os.replace(temporary,target)


def mark_month_failed(root,month,error_type):
    """En la falla: el marcador pasa a MONTH_FAILED y dice qué lista quedó. Nunca lanza."""
    try:
        target=marker_path(root,month)
        if not target.exists(): return None
        data=json.loads(target.read_text(encoding='utf-8'))
        left=data.get('state')
        data.pop('updated_at',None); data.pop('month',None); data.pop('ready_marker',None)
        write_marker(root,month,**dict(data,state='MONTH_FAILED',list_state=left,error_type=error_type))
        return left
    except Exception:
        return None


def publish_list(root,month,source,run_id):
    """Copia atómica de una lista a output/churn_<mes>.csv."""
    target=Path(root)/'output'/f'churn_{month}.csv'; target.parent.mkdir(parents=True,exist_ok=True)
    temporary=target.with_name('.'+target.name+'.'+run_id)
    shutil.copyfile(source,temporary); os.replace(temporary,target)
    return target


def write_provisional(root,month,main,plan,ids,matrix,validation,source,threads,run_id,code_version,policy,started):
    """MAIN con el respaldo del reentrenamiento (el reentrenado anterior o el fijo), desde la tabla
    del mes, a output/churn_<mes>.csv. Nunca lanza: si falla, el mes sigue y lo informa."""
    from .refresh import fallback_release
    t=time.monotonic()
    try:
        release,origin=fallback_release(root,main,month)
        scored=score_columns(root,month,dict(main,release=release),plan,ids,matrix,validation,source,
                             threads,run_id+'_'+main['id'],code_version,suffix='_provisorio')
        scored['matrix_source']=dict(mode='PROVISIONAL')
        target=marketing_list(scored['output'],policy,Path(root)/'output'/f'churn_{month}.csv')
        info=dict(status='WRITTEN',release=release,release_id=scored['release_id'],source=origin,
                  output_sha256=digest(target),seconds=round(time.monotonic()-t,3),
                  written_after_seconds=round(time.monotonic()-started,3))
        write_marker(root,month,state='PROVISIONAL',strategy=main['id'],release_id=info['release_id'],
                     source=origin,sha256=info['output_sha256'])
        return dict(info,scored=scored)
    except Exception as error:   # el texto del error puede traer datos de clientes: solo el tipo
        return dict(status='FAILED',error_type=type(error).__name__,seconds=round(time.monotonic()-t,3))


def build_worker(args):
    """El armado del mes (etapa 23): arma, valida y guarda la tabla sin ningún modelo; después
    puntúa desde ella el provisorio y la comparación. Solo lee la base del pipeline.

    Si falla el armado, no hay tabla y se propaga. Si falla el provisorio o la comparación, la
    tabla y lo otro siguen, y el error queda en el resultado."""
    from .refresh import MatrixSink
    db,root,month,builder,main,threads,run_id,code_version,policy,started=args
    if builder.get('nice'): os.nice(builder['nice'])
    t=time.monotonic(); plan=load_plan(builder['plan']); sinks=[]
    def factory(rows):
        sinks.append(MatrixSink(root,month,plan,rows)); return sinks[-1]
    reader=DuckDBFeatureReader(db,threads=threads,memory_limit_gb=96)
    validation,source=build_matrix(reader,month,plan,factory)
    sink=sinks[-1]
    built=dict(strategy=builder['id'],validation=validation,build_seconds=round(time.monotonic()-t,3),**source)
    try:
        t=time.monotonic(); saved=sink.save(source['source_ingestions'])
        built['matrix_cache']=dict(saved,saved=True,seconds=round(time.monotonic()-t,3))
    except Exception as error:   # el mes sigue: la oficial usa el provisorio y el refresco siguiente, su respaldo
        built['matrix_cache']=dict(saved=False,error_type=type(error).__name__)
    built['provisional']=write_provisional(root,month,main,plan,sink.ids,sink.matrix,validation,source,
                                           threads,run_id,code_version,policy,started)
    # Etapa 24: la tabla y el provisorio llegan antes de la comparación. Si la comparación no termina
    # a tiempo, el mes sigue con esto (sin comparación).
    send_partial(dict(built,comparison=None,comparison_error='TimeoutError'))
    from .demoras_prueba import wait
    wait('armado')   # solo en pruebas
    try:
        built['comparison']=score_columns(root,month,builder,plan,sink.ids,sink.matrix,validation,source,
                                          threads,run_id+'_'+builder['id'],code_version)
        built['comparison']['matrix_source']=dict(mode='BUILT')
    except Exception as error:
        built['comparison']=None; built['comparison_error']=type(error).__name__
    return built


class ChildFailed(RuntimeError):
    """El proceso hijo lanzó (error_type es el tipo original) o murió sin responder (ChildDied)."""
    def __init__(self,error_type,detail=''):
        super().__init__(error_type+(': '+detail if detail else '')); self.error_type=error_type


_PARTIAL=[None]
PARTIAL_GRACE_SECONDS=2   # al cortar con un parcial en mano: por si el resultado final ya viene en camino


def send_partial(value):
    """Etapa 24: desde el proceso hijo, un resultado parcial que el padre usa si el hijo no termina.
    Se manda desde un hilo: el canal se llena con un mensaje grande y el padre recién lee al terminar
    el reentrenamiento; el hijo sigue con su trabajo mientras tanto. Fuera de un proceso vigilado
    (modo en serie) no hace nada."""
    if _PARTIAL[0] is not None: _PARTIAL[0](value)


def _child_entry(target,args,conn):
    import threading
    senders=[]
    def partial(value):
        sender=threading.Thread(target=conn.send,args=(('partial',value),),daemon=True)
        sender.start(); senders.append(sender)
    _PARTIAL[0]=partial
    try:
        message=('ok',target(args))
    except BaseException as error:   # solo el tipo: el texto puede traer datos de clientes
        message=('error',type(error).__name__)
    for sender in senders: sender.join()   # el parcial sale entero antes que el final: no se mezclan
    try:
        conn.send(message)
    finally:
        conn.close()


def start_child(target,args):
    """Corre target(args) en un proceso aparte (spawn). Con wait_child se sabe enseguida si muere."""
    ctx=multiprocessing.get_context('spawn')
    receiver,sender=ctx.Pipe(duplex=False)
    process=ctx.Process(target=_child_entry,args=(target,args,sender))
    process.start(); sender.close()
    return process,receiver


def stop_child(child):
    process,receiver=child
    if process.is_alive():
        process.terminate(); process.join(10)
        if process.is_alive(): process.kill(); process.join()
    receiver.close()


def wait_child(child,timeout,*,accept_partial=False):
    """El resultado del hijo. Si lanza: ChildFailed con su tipo. Si muere sin responder (por
    ejemplo, por falta de memoria): ChildFailed('ChildDied') apenas se nota, no al agotar el
    tiempo. Si se pasa del tiempo: lo termina y lanza TimeoutError.

    accept_partial (etapa 24): si el hijo mandó un resultado parcial (send_partial) y después se
    pasa del tiempo o muere, devuelve ese parcial en lugar de lanzar."""
    process,receiver=child; deadline=time.monotonic()+max(0.0,timeout); message=None; partial=None
    timed_out=False
    try:
        while True:
            left=deadline-time.monotonic()
            ready=receiver.poll(min(1.0,max(0.0,left)))
            if not ready and not process.is_alive():
                ready=receiver.poll(0)
                if not ready: break
            if ready:
                try: message=receiver.recv()
                except EOFError: message=None
                if message is not None and message[0]=='partial':
                    partial=message[1]; message=None; continue
                break
            if left<=0:
                if accept_partial and partial is not None and receiver.poll(PARTIAL_GRACE_SECONDS):
                    continue   # el final llegó en la gracia: se lee en la vuelta siguiente
                timed_out=True; break
        if not timed_out: process.join(10)
    finally:
        stop_child(child)
    if timed_out:
        if accept_partial and partial is not None: return partial
        raise TimeoutError('El proceso hijo superó su tiempo')
    if message is None:
        if accept_partial and partial is not None:
            return dict(partial,comparison_error='ChildDied')
        raise ChildFailed('ChildDied',f'código de salida {process.exitcode}')
    if message[0]=='error':
        raise ChildFailed(message[1])
    return message[1]


def _seed_count(release):
    try:
        return len(json.loads((Path(release)/'manifest.json').read_text(encoding='utf-8'))['models'])
    except Exception:
        return 20


def build_wait_until(closing,refreshed):
    """Etapa 24: hasta cuándo se espera al armado. Si el reentrenamiento del mes terminó, la espera deja
    lugar para puntuarlo desde la tabla antes del cierre: si no, la cadena caería al reentrenado anterior
    por esperar una comparación que tampoco se guardaría (VM, escenario del armado)."""
    if refreshed.get('source')!='REFRESHED': return closing
    return (closing-SECONDS_PER_SEED_FROM_TABLE*_seed_count(refreshed['release'])
            -PARTIAL_GRACE_SECONDS-OFFICIAL_MARGIN_SECONDS)


def official_with_backup(cfg,db,root,month,main,static_release,refreshed,built,build_error,threads,
                         run_id,code,started,prune_before):
    """La cadena de la oficial (ficha 19, decisión 1; etapa 23): reentrenado del mes → reentrenado
    anterior → MAIN fijo → campaña de la comparación.

    Si el escalón es el paquete del provisorio, se reusa su puntuación (0 s, mismos bytes). Si no,
    se puntúa desde la tabla, y solo si entra antes del cierre del mes. Si la tabla no se puede
    leer, rearmar las columnas se intenta solo si entra en el tiempo. Devuelve los resultados que
    puntuaron (en el orden de la configuración) y el reporte del nodo 06P."""
    from .refresh import latest_refresh,prune_matrices
    t=time.monotonic(); built=built or {}
    provisional=built.get('provisional') or dict(status='NOT_RUN')
    comparison=built.get('comparison')
    table_saved=bool((built.get('matrix_cache') or {}).get('saved'))
    def fits(seconds):
        return cfg['timeout_seconds']-(time.monotonic()-started)-CLOSING_RESERVE_SECONDS>=seconds
    candidates=[]
    if refreshed['source']=='REFRESHED': candidates.append(('REFRESHED',refreshed['release']))
    previous=latest_refresh(root,main,month,main['plan'])
    if previous: candidates.append(('PREVIOUS_REFRESH',str(previous[1])))
    candidates.append(('STATIC',static_release))
    seen=set(); candidates=[c for c in candidates if not (Path(c[1]).resolve() in seen or seen.add(Path(c[1]).resolve()))]
    official=None; steps=[]
    for origin,release in candidates:
        step=dict(source=origin,release_id=Path(release).name)
        try:
            if provisional.get('status')=='WRITTEN' and Path(provisional['release']).resolve()==Path(release).resolve():
                official=dict(provisional['scored'])
            else:
                strategy=dict(main,release=release); result=None
                if table_saved and fits(SECONDS_PER_SEED_FROM_TABLE*_seed_count(release)):
                    result,reason=score_from_shared_matrix(db,root,month,strategy,threads,run_id+'_'+main['id'],
                                                           code,built,built['validation'])
                    if result is None: step['table_error']=reason
                if result is None and fits(OWN_SCORING_SECONDS):
                    # Sin tabla legible: la oficial arma sus columnas como antes de la etapa 22, y las guarda.
                    strategy['matrix_cache']=dict(prune_before=prune_before)
                    result=score_worker((str(db),str(root),month,strategy,threads,run_id+'_'+main['id'],code))
                    result['matrix_source']=dict(mode='OWN',reason=step.get('table_error') or
                                                 ('MATRIX_NOT_SAVED' if built else 'BUILD_FAILED'))
                if result is None:
                    steps.append(dict(step,status='SKIPPED_NO_TIME')); continue
                official=result
        except Exception as error:   # solo el tipo: el texto puede traer datos de clientes
            steps.append(dict(step,status='FAILED',error_type=type(error).__name__)); continue
        steps.append(dict(step,status='PUBLISHED',mode=official['matrix_source']['mode'])); break
    issues=[]
    if official is not None:
        published=dict(strategy=main['id'],release_id=official['release_id'],source=steps[-1]['source'],
                       mode=steps[-1]['mode'])
        if len(steps)>1:
            issues.append(dict(code='OFFICIAL_FALLBACK_'+published['source'],severity='WARNING',count=1))
        if official['matrix_source']['mode']!='OWN' and table_saved:
            official['matrix_cache']=dict(built['matrix_cache'],
                pruned=prune_matrices(root,load_plan(main['plan']).sha256,prune_before))
    elif comparison is not None:
        official=comparison
        published=dict(strategy=comparison['strategy'],release_id=comparison['release_id'],source='COMPARISON',mode='BUILT')
        issues.append(dict(code='OFFICIAL_FROM_COMPARISON',severity='WARNING',count=1))
    else:
        raise RuntimeError('Ningún escalón de la cadena pudo puntuar la oficial')
    if comparison is None:
        # Etapa 24: si la comparación no terminó a tiempo, el aviso lo dice; si falló, como antes.
        timed_out=built.get('comparison_error')=='TimeoutError'
        issues.append(dict(code='COMPARISON_SKIPPED_NO_TIME' if timed_out else 'COMPARISON_FAILED',severity='WARNING',count=1))
    if provisional.get('status')!='WRITTEN':
        issues.append(dict(code='PROVISIONAL_FAILED',severity='WARNING',count=1))
    results=[official]+([comparison] if comparison is not None and comparison is not official else [])
    order=[s['id'] for s in cfg['strategies']]
    results.sort(key=lambda r:order.index(r['strategy']))
    report=dict(month=month,status='VALID_WITH_WARNINGS' if issues else 'VALID',passed=True,issues=issues,
        published=published,chain=steps,
        provisional={k:v for k,v in provisional.items() if k!='scored'},
        comparison=dict(strategy=(comparison or {}).get('strategy'),
                        status='SCORED' if comparison is not None else
                               'SKIPPED_NO_TIME' if built.get('comparison_error')=='TimeoutError' else 'FAILED',
                        error_type=None if comparison is not None else (built.get('comparison_error') or build_error)),
        build=dict(status='BUILT' if built else 'FAILED',error_type=build_error,seconds=built.get('build_seconds'),
                   matrix_saved=table_saved),
        seconds=round(time.monotonic()-t,3))
    return results,report


def backup_contract():
    return metadata_hash(dict(node=PROVISIONAL_NODE,closing_reserve=CLOSING_RESERVE_SECONDS,
                              seconds_per_seed=SECONDS_PER_SEED_FROM_TABLE,own_scoring=OWN_SCORING_SECONDS))


def skip_comparison(scored,backup,deadline):
    """Etapa 24: si quedan menos de COMPARISON_MIN_SECONDS, la comparación no se guarda. La oficial
    (la que publicó la cadena) sigue. Modifica scored y backup en el lugar."""
    if deadline-time.monotonic()>=COMPARISON_MIN_SECONDS: return
    official=backup['published']['strategy']
    dropped=[r['strategy'] for r in scored if r['strategy']!=official]
    if not dropped: return
    scored[:]=[r for r in scored if r['strategy']==official]
    backup['issues'].append(dict(code='COMPARISON_SKIPPED_NO_TIME',severity='WARNING',count=1))
    backup.update(status='VALID_WITH_WARNINGS',comparison=dict(strategy=dropped[0],status='SKIPPED_NO_TIME',error_type=None))


def presentation_or_plain(bundle,settings,deadline,plain):
    """Etapa 24: Quarto con el tiempo que queda menos la cola del cierre. Devuelve las páginas
    (las de Quarto o las sin Quarto) y el estado. Nunca lanza."""
    from .demoras_prueba import seconds as test_delay
    t=time.monotonic(); remaining=deadline-t-PRESENTATION_TAIL_SECONDS
    if remaining<PRESENTATION_MIN_SECONDS:
        return plain,dict(status='SKIPPED_NO_TIME',remaining_seconds=round(remaining,3),seconds=0.0)
    try:
        delay=test_delay('quarto')   # solo en pruebas: Quarto lento, con el mismo tope que el real
        if delay:
            time.sleep(min(delay,remaining))
            if delay>=remaining: raise TimeoutError('Presupuesto de render agotado')
        pages,result=render_presentation(bundle,bundle,settings,remaining-(time.monotonic()-t))
        return pages,result
    except Exception as error:   # solo el tipo: el texto puede traer rutas o datos
        return plain,dict(status='FAILED',error_type=type(error).__name__,remaining_seconds=round(remaining,3),
                          seconds=round(time.monotonic()-t,3))


def closing_contract():
    return metadata_hash(dict(node=CLOSING_NODE,tail=PRESENTATION_TAIL_SECONDS,minimum=PRESENTATION_MIN_SECONDS))


def closing_report(month,issues,**fields):
    return dict(month=month,status='VALID_WITH_WARNINGS',passed=True,issues=list(issues),**fields)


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
    # Etapa 24: un solo reloj para los cortes del mes, desde que arranca este intento. Lo que se
    # informa (within_budget) sigue contando desde la primera llegada del archivo.
    deadline=started+cfg['timeout_seconds']
    closing=deadline-CLOSING_RESERVE_SECONDS   # nada largo puede seguir corriendo después de esto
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
            # Etapa 25: si el CSV tiene un error de formato, se carga una copia saneada (con avisos).
            validated=validate_received(receipt,schema,quality_store=quality,sanitize=True)
            ingested=DuckDBIngestor(db,schema).load(receipt,validated.report,source=validated.source)
            absent=validated.source.absent_columns if validated.source else ()
            ingestion_seconds=time.monotonic()-t
            matured=None; builder_policy=policy
            if policy['kind']=='adaptive_percentage':
                # Make t-2 feedback available before deciding, including the provisional CSV.
                economics=json.loads(Path(cfg['economics']).read_text())
                if any(economics[k]!=policy[k] for k in ('profit_contact_baja2','profit_other_contact')):
                    raise ValueError('Economía de política adaptativa distinta de la evaluación')
                matured=evaluate_matured(db,root/'feedback',economics)
                decision=CampaignStore(db).prepare_adaptive(month,policy['target_strategy'],policy)
                builder_policy=dict(policy,_adaptive_limit=decision['contact_limit'])
            guarded=None
            if cfg.get('guard'):
                # Guardia (etapa 12): repara columnas en cero antes de todo lo que lee el mes. Si falla, sigue sin reparar.
                from .guard import GUARD_NODE,contract_sha256,failure_report,plan_masks,run_guard
                g=cfg['guard']; t=time.monotonic()
                official_plan=next(s for s in cfg['strategies'] if s['id']==cfg['official_strategy'])['plan']
                try:
                    # Familias (etapa 21): si están, repara también la columna que se movió sola en su familia.
                    guarded=run_guard(db,month,g['ranges'],plan_masks(official_plan),expected_sha=g['ranges_sha256'],
                                      families_path=g.get('families'),families_sha=g.get('families_sha256'),
                                      max_reference_age=g.get('max_reference_age'),  # etapa 26
                                      absent_columns=absent)  # etapa 25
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
            from .demoras_prueba import wait as test_delay
            test_delay('ingesta')   # etapa 24: solo en pruebas
            refreshed=None; scored=None; backup=None; closing_issues=[]
            builder=shared_matrix_builder(cfg)
            if cfg.get('refresh'):
                from .refresh import REFRESH_NODE,run_refresh,shift_month
                rc=cfg['refresh']; main=next(s for s in cfg['strategies'] if s['id']==rc['strategy'])
                prune_before=shift_month(month,-rc['window_months']) if rc['prune_matrices'] else None
                if builder is None:
                    refreshed,_=run_refresh(db,root,month,cfg,deadline=closing)
                    main['release']=refreshed['release']
                    main['matrix_cache']=dict(prune_before=prune_before)
                    record(REFRESH_NODE,refreshed['contract_sha256'],refreshed,'refresh')
                else:
                    # Etapas 22 y 23: mientras se reentrena la oficial, el armado arma, valida y guarda
                    # las columnas del mes, escribe el CSV provisorio y puntúa la comparación. Después,
                    # la oficial puntúa con su cadena de respaldo. No se poda durante el reentrenamiento:
                    # el hijo todavía puede estar leyendo esas tablas.
                    static_release=main['release']
                    spec=copy.deepcopy(builder)
                    if cfg['parallel']: spec['nice']=SHARED_BUILDER_NICE
                    bthreads=min(SHARED_BUILDER_THREADS,cfg['worker_threads']) if cfg['parallel'] else cfg['worker_threads']
                    bargs=(str(db),str(root),month,spec,copy.deepcopy(main),bthreads,run_id,code,builder_policy,started)
                    built,build_error=None,None
                    if cfg['parallel']:
                        child=start_child(build_worker,bargs)
                        try:
                            refreshed,_=run_refresh(db,root,month,cfg,passive=True,deadline=closing)
                            if deadline-time.monotonic()<=0: raise TimeoutError('Presupuesto mensual agotado antes de modelos')
                            try:
                                # Etapa 24: el armado se espera hasta el cierre (menos lo que tarda puntuar
                                # el reentrenado del mes), no hasta los 900 s. Si no terminó, sirve lo que
                                # ya mandó (la tabla y el provisorio).
                                built=wait_child(child,build_wait_until(closing,refreshed)-time.monotonic(),
                                                 accept_partial=True)
                            except ChildFailed as error:   # el armado falló o murió: se sabe enseguida
                                build_error=error.error_type
                            except TimeoutError:   # no llegó ni la tabla: la cadena ve si entra rearmar
                                build_error='TimeoutError'
                        finally:
                            stop_child(child)
                    else:
                        refreshed,_=run_refresh(db,root,month,cfg,deadline=closing)
                        if cfg['timeout_seconds']-(time.monotonic()-started)<=0:
                            raise TimeoutError('Presupuesto mensual agotado antes de modelos')
                        try:
                            built=build_worker(bargs)
                        except Exception as error:
                            build_error=type(error).__name__
                    refresh_done=round(time.monotonic()-started,3)
                    # Recién ahora nadie más lee la base: se puede escribir.
                    main['release']=refreshed['release']
                    record(REFRESH_NODE,refreshed['contract_sha256'],refreshed,'refresh')
                    threads=min(8,2*cfg['worker_threads']) if cfg['parallel'] else cfg['worker_threads']
                    scored,backup=official_with_backup(cfg,db,root,month,main,static_release,refreshed,built,
                                                       build_error,threads,run_id,code,started,prune_before)
                    backup['refresh_finished_after_seconds']=refresh_done   # para ver si el provisorio llegó antes
                    skip_comparison(scored,backup,deadline)
                    record(PROVISIONAL_NODE,backup_contract(),backup,'provisional')
            if scored is None:   # cada estrategia arma sus columnas (sin reentrenamiento o con shared_matrix=false)
                args=[(str(db),str(root),month,s,cfg['worker_threads'],run_id+'_'+s['id'],code) for s in cfg['strategies']]
                left=cfg['timeout_seconds']-(time.monotonic()-started)
                if left<=0: raise TimeoutError('Presupuesto mensual agotado antes de modelos')
                results,errors={},{}
                if cfg['parallel']:
                    # Etapa 23: cada estrategia en su proceso; si falla la comparación, la oficial sigue.
                    children=[(a[3]['id'],start_child(score_worker,a)) for a in args]
                    try:
                        for sid,child in children:
                            try:
                                results[sid]=wait_child(child,cfg['timeout_seconds']-(time.monotonic()-started))
                            except ChildFailed as error:
                                if sid==cfg['official_strategy']: raise
                                errors[sid]=error.error_type
                            except TimeoutError as error:
                                raise TimeoutError('Presupuesto de scoring agotado') from error
                    finally:
                        for _,child in children: stop_child(child)
                else:
                    for a in args:
                        try:
                            results[a[3]['id']]=score_worker(a)
                        except Exception as error:
                            if a[3]['id']==cfg['official_strategy']: raise
                            errors[a[3]['id']]=type(error).__name__
                scored=[results[s['id']] for s in cfg['strategies'] if s['id'] in results]
                if errors:
                    official_result=results[cfg['official_strategy']]
                    backup=dict(month=month,status='VALID_WITH_WARNINGS',passed=True,
                        issues=[dict(code='COMPARISON_FAILED',severity='WARNING',count=1)],
                        published=dict(strategy=official_result['strategy'],release_id=official_result['release_id'],
                                       source=(refreshed or {}).get('source','CONFIG'),mode='OWN'),
                        chain=[],provisional=dict(status='NOT_RUN'),
                        comparison=dict(strategy=next(iter(errors)),status='FAILED',error_type=next(iter(errors.values()))),
                        build=None,seconds=0.0)
                    record(PROVISIONAL_NODE,backup_contract(),backup,'provisional')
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
                send_issues=[dict(code='PROVISIONAL_MAIN_TOP_K_POLICY' if policy['kind']=='top_k' else
                                  'ADAPTIVE_PERCENTAGE_TRIAL_POLICY',severity='WARNING',count=1)]
                decision=campaign.get('adaptive_decision')
                if decision and decision.get('warning'):
                    send_issues.append(dict(code=decision['warning'],severity='WARNING',count=1))
                record(SEND_NODE,campaign['policy_sha256'],dict(campaign,status='VALID_WITH_WARNINGS',passed=True,
                    issues=send_issues),sid+'_send')
            # La oficial es la del escalón que publicó (etapa 23); sin cadena, la de la configuración.
            published_strategy=backup['published']['strategy'] if backup else cfg['official_strategy']
            official=next(c for c in campaigns if c['strategy']==published_strategy)
            register_delivery(db,campaigns,cfg['official_strategy'],official_campaign_id=official['campaign_id'])
            # Etapa 23: la campaña oficial reemplaza al provisorio en output/ apenas se registra, antes del
            # reporte. El .ready.json sigue saliendo solo al final, con todo verificado.
            publish_list(root,month,official['output'],run_id)
            write_marker(root,month,state='OFFICIAL_NOT_VERIFIED',strategy=official['strategy'],
                         release_id=official['release_id'],source=(backup or {}).get('published',{}).get('source'),
                         sha256=official['output_sha256'])
            economics_path=Path(cfg['economics'])
            if matured is None:
                matured=evaluate_matured(db,root/'feedback',json.loads(economics_path.read_text())) if economics_path.exists() else []
            bundle=root/'artifacts/publications'/run_id; bundle.mkdir(parents=True)
            marketing=bundle/f'churn_{month}.csv'; shutil.copyfile(official['output'],marketing)
            def pages():
                return render(db,bundle,month=month,official_strategy=cfg['official_strategy'],
                              elapsed_seconds=time.monotonic()-started,exploration=cfg.get('exploration'))
            dashboards=pages()
            presentation=None
            if cfg['presentation']:
                # Etapa 24: Quarto usa lo que queda del mes. Si no entra, falla o se pasa, se publican
                # las mismas páginas sin Quarto, con un aviso, en lugar de perder el reporte.
                dashboards,presentation=presentation_or_plain(bundle,cfg['presentation'],deadline,dashboards)
                if presentation['status']!='RENDERED':
                    closing_issues.append(dict(code='PRESENTATION_PLAIN_PAGES',severity='WARNING',count=1))
                    record(CLOSING_NODE,closing_contract(),closing_report(month,closing_issues,presentation=presentation),'closing')
                    if deadline-time.monotonic()>=REPAGE_MIN_SECONDS:
                        dashboards=pages()   # el aviso entra en las páginas de este mes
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
                published=dict(strategy=official['strategy'],release_id=official['release_id'],
                               source=(backup or {}).get('published',{}).get('source')),
                backup=None if backup is None else {k:backup.get(k) for k in ('issues','chain','provisional','comparison','build','refresh_finished_after_seconds')},
                campaign_generated=True,production_approved=False,
                pending=['final_send_policy','BASE_EQ_target_provenance','imputation_definition','real_quality_evaluation'])
            if validated.source is not None:   # etapa 25: solo si hubo saneado; un mes válido no cambia
                summary['sanitized']=json.loads(validated.source.summary_path.read_text(encoding='utf-8'))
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
            if not summary['within_budget']:
                # Etapa 24: publica igual (lista y reporte) y lo deja dicho; el reporte del mes que viene lo muestra.
                closing_issues.append(dict(code='MONTH_OVER_TIME',severity='WARNING',count=1))
                record(CLOSING_NODE,closing_contract(),closing_report(month,closing_issues,presentation=presentation,
                       seconds=summary['arrival_to_artifacts_seconds']),'closing_time')
            reception.registry.record_publication(receipt,published_at=finished.isoformat(),reference=str(manifest))
            publish_web(root,manifest)
            write_report(root/'output'/f'churn_{month}.ready.json',dict(receipt=str(manifest),sha256=digest(manifest)))
            marker_path(root,month).unlink(missing_ok=True)   # con el .ready.json, el marcador ya no hace falta
            summary['receipt_path']=str(manifest)
            return summary
        except Exception as error:
            # Etapa 23: en output/ queda la mejor lista que alcanzó a estar (el provisorio o la oficial).
            left=mark_month_failed(root,month,type(error).__name__)
            failure=dict(month=month,status='ERROR',passed=False,error_type=type(error).__name__,
                campaign_generated=False,list_left_in_output=left,issues=[dict(code='WORKFLOW_FAILED',severity='ERROR',count=1)])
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
