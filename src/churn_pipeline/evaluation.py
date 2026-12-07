"""Delayed observed outcomes. Never used to train, score, or choose campaign strategy."""
import csv,hashlib,json
from pathlib import Path

from .database import require_catalog
from .reception.domain import parse_month
from .releases import canonical,digest


def future_month(month,lag=2):
    parse_month(f'{month}.csv')
    year,offset=divmod(month//100*12+month%100-1+lag,12)
    return year*100+offset+1


def register_delivery(path,campaigns,official_strategy,*,official_campaign_id=None):
    """Registra las campañas entregadas del mes; una sola es la oficial.

    Sin official_campaign_id, la oficial es la de official_strategy (como siempre). Con él (etapa 23),
    la oficial es esa campaña: por ejemplo, la de la comparación cuando falló todo MAIN."""
    import duckdb
    if official_campaign_id is None:
        if not campaigns or sum(c['strategy']==official_strategy for c in campaigns)!=1:
            raise ValueError('Definir una sola campaña oficial')
        is_official=lambda c:c['strategy']==official_strategy
    else:
        if not campaigns or sum(c['campaign_id']==official_campaign_id for c in campaigns)!=1:
            raise ValueError('Definir una sola campaña oficial')
        is_official=lambda c:c['campaign_id']==official_campaign_id
    with duckdb.connect(str(path)) as db:
        db.execute('BEGIN TRANSACTION');require_catalog(db)
        for c in campaigns:
            row=db.execute('''SELECT s.month,s.strategy FROM core.campaign_batches c
                JOIN core.score_batches s USING(score_batch_id) WHERE c.campaign_id=?''',[c['campaign_id']]).fetchone()
            if row!=(c['month'],c['strategy']): raise ValueError('Campaña y entrega incompatibles')
            value=(c['campaign_id'],is_official(c))
            old=db.execute('SELECT campaign_id,is_official FROM core.delivery_campaigns WHERE month=? AND strategy=?',row).fetchone()
            if old and old!=value: raise ValueError('La selección publicada no se reemplaza')
            if not old:
                db.execute('INSERT INTO core.delivery_campaigns VALUES (?,?,?,?)',[*row,*value])
        db.execute('COMMIT')


def validate_source(source):
    month=source['month'];parse_month(f'{month}.csv');parse_month(f"{source['label_as_of']}.csv")
    if (source['label_as_of']<future_month(month) or source.get('for_evaluation_only') is not True or
            source.get('source_type') not in ('OBSERVED_COMPLETE_SNAPSHOTS','OFFICIAL_LABELS')):
        raise ValueError('Etiquetas no maduras o sin procedencia de evaluación')
    if source['source_type']=='OBSERVED_COMPLETE_SNAPSHOTS':
        if source.get('source_months')!=[future_month(month,k) for k in (0,1,2)]:
            raise ValueError('Se requieren t,t+1,t+2 completos')
        counts=source.get('monthly_counts',[])
        if len(counts)!=3 or [r[0] for r in counts]!=source['source_months'] or any(r[1]<1 or r[1]!=r[2] for r in counts):
            raise ValueError('Fotos mensuales incompletas o duplicadas')
    return month


def evaluate(path,labels,source,economics):
    import duckdb
    month=validate_source(source)
    if (economics.get('positive_label')!='BAJA+2' or
            type(economics.get('profit_contact_baja2')) is not int or economics['profit_contact_baja2']<0 or
            type(economics.get('profit_other_contact')) is not int or economics['profit_other_contact']>0):
        raise ValueError('Economía inválida')
    labels=Path(labels); data_hash=digest(labels)
    with labels.open(newline='',encoding='utf-8') as f:
        if next(csv.reader(f),None)!=['numero_de_cliente','clase_ternaria']: raise ValueError('Cabecera de feedback inválida')
    feedback_id=hashlib.sha256(canonical(dict(source=source,labels_sha256=data_hash)).encode()).hexdigest()
    economics_sha=hashlib.sha256(canonical(economics).encode()).hexdigest()
    db=duckdb.connect(str(path));db.execute('SET enable_progress_bar=false')
    try:
        db.execute('BEGIN TRANSACTION');require_catalog(db)
        campaigns=db.execute('SELECT campaign_id FROM core.delivery_campaigns WHERE month=? ORDER BY strategy',[month]).fetchall()
        if not campaigns: raise ValueError('No hay campañas entregadas para este mes')
        db.read_csv(str(labels),header=True,columns={'numero_de_cliente':'VARCHAR','clase_ternaria':'VARCHAR'},
                    auto_detect=False,strict_mode=True).create_view('_feedback_csv')
        db.execute('CREATE TEMP TABLE feedback_stage AS SELECT * FROM _feedback_csv')
        invalid=db.execute("""SELECT count(*) FROM feedback_stage WHERE numero_de_cliente IS NULL
            OR NOT regexp_full_match(numero_de_cliente,'0|[1-9][0-9]*') OR try_cast(numero_de_cliente AS BIGINT) IS NULL
            OR clase_ternaria IS NULL OR clase_ternaria NOT IN ('BAJA+1','BAJA+2','CONTINUA')""").fetchone()[0]
        rows,unique=db.execute('SELECT count(*),count(DISTINCT numero_de_cliente) FROM feedback_stage').fetchone()
        if invalid or not rows or rows!=unique: raise ValueError('Feedback inválido o duplicado')
        diff=db.execute('''SELECT count(*) FROM (
            (SELECT cast(numero_de_cliente AS BIGINT) FROM feedback_stage EXCEPT SELECT numero_de_cliente FROM core.clientes_mes WHERE foto_mes=?)
            UNION ALL
            (SELECT numero_de_cliente FROM core.clientes_mes WHERE foto_mes=? EXCEPT SELECT cast(numero_de_cliente AS BIGINT) FROM feedback_stage))''',[month,month]).fetchone()[0]
        if diff: raise ValueError('Feedback no cubre la población exacta del mes')
        if digest(labels)!=data_hash: raise ValueError('Feedback cambiado durante lectura')
        if not db.execute('SELECT 1 FROM core.feedback_batches WHERE feedback_id=?',[feedback_id]).fetchone():
            db.execute('INSERT INTO core.feedback_batches(feedback_id,month,label_as_of,labels_sha256,source_json,rows) VALUES (?,?,?,?,?,?)',
                       [feedback_id,month,source['label_as_of'],data_hash,canonical(source),rows])
            db.execute('INSERT INTO core.feedback_labels SELECT ?,cast(numero_de_cliente AS BIGINT),clase_ternaria FROM feedback_stage',[feedback_id])
        results=[]
        for (campaign_id,) in campaigns:
            counts=db.execute('''WITH data AS (
                SELECT d.probabilidad AS score,(f.clase_ternaria='BAJA+2') AS positive
                FROM core.campaign_decisions d JOIN core.feedback_labels f USING(numero_de_cliente)
                WHERE d.campaign_id=? AND f.feedback_id=?), ranked AS (
                SELECT *,rank() OVER(ORDER BY score)+(count(*) OVER(PARTITION BY score)-1)/2.0 AS average_rank FROM data)
                SELECT count(*),count(*) FILTER(WHERE positive),sum(average_rank) FILTER(WHERE positive) FROM ranked''',
                [campaign_id,feedback_id]).fetchone()
            n,npos,ranks=counts;nneg=n-npos
            if n!=rows: raise ValueError('Cobertura de evaluación inválida')
            auc=(float(ranks)-npos*(npos+1)/2)/(npos*nneg) if npos and nneg else None
            gain,tp=db.execute('''SELECT coalesce(sum(CASE WHEN d.enviar=0 THEN 0
                WHEN f.clase_ternaria='BAJA+2' THEN ? ELSE ? END),0),
                count(*) FILTER(WHERE d.enviar=1 AND f.clase_ternaria='BAJA+2')
                FROM core.campaign_decisions d JOIN core.feedback_labels f USING(numero_de_cliente)
                WHERE d.campaign_id=? AND f.feedback_id=?''',
                [economics['profit_contact_baja2'],economics['profit_other_contact'],campaign_id,feedback_id]).fetchone()
            eid=hashlib.sha256(canonical(dict(campaign_id=campaign_id,feedback_id=feedback_id,economics=economics_sha)).encode()).hexdigest()
            if not db.execute('SELECT 1 FROM core.campaign_evaluations WHERE evaluation_id=?',[eid]).fetchone():
                db.execute('''INSERT INTO core.campaign_evaluations(evaluation_id,campaign_id,feedback_id,economics_sha256,economics_json,
                    rows,positives,negatives,auc,month_gain,contacted_positives) VALUES(?,?,?,?,?,?,?,?,?,?,?)''',
                    [eid,campaign_id,feedback_id,economics_sha,canonical(economics),n,npos,nneg,auc,gain,tp])
            results.append(dict(campaign_id=campaign_id,auc=auc,month_gain=gain,contacted_baja2=tp,positives=npos,rows=n))
        db.execute('COMMIT')
        return dict(month=month,label_as_of=source['label_as_of'],feedback_id=feedback_id,source=source,economics=economics,results=results)
    except BaseException:
        db.execute('ROLLBACK');raise
    finally: db.close()


def evaluate_matured(path,directory,economics):
    """Update earlier delivered months after t+2 snapshots arrive; no rescoring."""
    import duckdb
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    with duckdb.connect(str(path),read_only=True) as db:
        delivered=[r[0] for r in db.execute('SELECT DISTINCT month FROM core.delivery_campaigns ORDER BY month').fetchall()]
        available={r[0]:r[1] for r in db.execute('SELECT month,rows FROM ops.ingestions').fetchall()}
    results=[]
    for month in delivered:
        months=[future_month(month,k) for k in (0,1,2)]
        if any(m not in available for m in months): continue
        with duckdb.connect(str(path),read_only=True) as db:
            db.execute('SET enable_progress_bar=false')
            counts=[(m,*db.execute('SELECT count(*),count(DISTINCT numero_de_cliente) FROM core.clientes_mes WHERE foto_mes=?',[m]).fetchone()) for m in months]
            if any(n!=available[m] or n!=unique for m,n,unique in counts):
                raise ValueError('Fotos completas requeridas para evaluar')
            sources=db.execute('SELECT month,input_sha256 FROM ops.ingestions WHERE month IN (?,?,?) ORDER BY month',months).fetchall()
            source=dict(month=month,label_as_of=months[-1],source_type='OBSERVED_COMPLETE_SNAPSHOTS',
                source_months=months,monthly_counts=counts,input_sha256=sources,
                definition='MAIN_presence_t_t1_absence_t2_v1',for_evaluation_only=True)
            path_csv=directory/f'{month}.csv'
            temporary=path_csv.with_suffix('.csv.tmp')
            db.sql('''SELECT a.numero_de_cliente,CASE WHEN b.numero_de_cliente IS NULL THEN 'BAJA+1'
                WHEN c.numero_de_cliente IS NULL THEN 'BAJA+2' ELSE 'CONTINUA' END AS clase_ternaria
                FROM (SELECT numero_de_cliente FROM core.clientes_mes WHERE foto_mes=?) a
                LEFT JOIN (SELECT numero_de_cliente FROM core.clientes_mes WHERE foto_mes=?) b USING(numero_de_cliente)
                LEFT JOIN (SELECT numero_de_cliente FROM core.clientes_mes WHERE foto_mes=?) c USING(numero_de_cliente)
                ORDER BY a.numero_de_cliente''',params=months).write_csv(str(temporary),header=True)
        temporary.replace(path_csv)
        results.append(evaluate(path,path_csv,source,economics))
        (directory/f'{month}.source.json').write_text(json.dumps(source,indent=2),encoding='utf-8')
    return results
