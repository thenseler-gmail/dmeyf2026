"""Mature historical gain curves, with immutable monthly policy resolutions."""
import hashlib
import json
import math

from .releases import canonical
from .refresh import shift_month


def gain_curve(ordered_labels, fractions, positive_profit, other_profit):
    cumulative=[0]
    for label in ordered_labels:
        cumulative.append(cumulative[-1]+(positive_profit if label=='BAJA+2' else other_profit))
    return [cumulative[math.floor(p*(len(cumulative)-1))] for p in fractions]


def validate_adaptive(policy):
    grid=policy.get('fractions')
    if (policy.get('history_months')!=3 or policy.get('target_strategy')!='tp_main_optuna27' or
        type(policy.get('fallback_contact_limit')) is not int or policy['fallback_contact_limit']<1 or
        policy.get('profit_contact_baja2')!=1072500 or policy.get('profit_other_contact')!=-27500 or
        not isinstance(grid,list) or len(grid)!=151 or
        any(type(p) not in (float,int) or not math.isfinite(p) for p in grid) or
        any(abs(p-(.005+i*.0005))>1e-12 for i,p in enumerate(grid)) or
        any(a>=b for a,b in zip(grid,grid[1:]))):
        raise ValueError('Contrato de porcentaje adaptativo inválido')
    history=policy.get('bootstrap_history',[])
    if not isinstance(history,list) or len({r.get('month') for r in history})!=len(history):
        raise ValueError('Historia inicial inválida o duplicada')
    for row in history:
        month=row.get('month')
        if (type(month) is not int or not 201901<=month<=201910 or not 1<=month%100<=12 or
            row.get('label_as_of')!=shift_month(month,2) or
            type(row.get('rows')) is not int or row['rows']<1 or
            row.get('strategy')!=policy['target_strategy'] or
            not isinstance(row.get('gains'),list) or len(row['gains'])!=len(grid) or
            any(type(v) is not int for v in row['gains']) or
            not row.get('provenance')):
            raise ValueError('Curva inicial sin contrato o procedencia')


def historical_curves(db,month,strategy,policy):
    latest=shift_month(month,-2)
    curves={r['month']:dict(r,origin='BOOTSTRAP_2019') for r in policy.get('bootstrap_history',[])
            if r['month']<=latest and r['label_as_of']<=month}
    # One delivered scoring batch per strategy/month. Select labels by logical availability,
    # never by the newest feedback regardless of when its targets became available.
    available=db.execute('''SELECT s.month,s.score_batch_id,s.rows,f.feedback_id,f.rows,f.label_as_of
        FROM core.delivery_campaigns d JOIN core.campaign_batches c USING(campaign_id)
        JOIN core.score_batches s USING(score_batch_id)
        JOIN core.feedback_batches f ON f.month=s.month
        WHERE s.strategy=? AND s.month<=? AND f.label_as_of<=?
        QUALIFY row_number() OVER(PARTITION BY s.month ORDER BY f.label_as_of DESC,f.feedback_id)=1
        ORDER BY s.month DESC LIMIT 3''',[strategy,latest,month]).fetchall()
    # No month is repeated across bootstrap and database. Check exact identity coverage.
    for m,batch,rows,feedback,label_rows,label_as_of in available:
        labels=db.execute('''SELECT f.clase_ternaria FROM core.scores s
            JOIN core.feedback_labels f ON f.numero_de_cliente=s.numero_de_cliente AND f.feedback_id=?
            WHERE s.score_batch_id=? ORDER BY s.score DESC,s.numero_de_cliente ASC''',[feedback,batch]).fetchall()
        if rows!=label_rows or len(labels)!=rows:
            raise ValueError('Historia con feedback incompleto')
        gains=gain_curve((r[0] for r in labels),policy['fractions'],
                         policy['profit_contact_baja2'],policy['profit_other_contact'])
        curves[m]=dict(month=m,rows=rows,label_as_of=label_as_of,gains=gains,
                       score_batch_id=batch,feedback_id=feedback,origin='MATURED_DATABASE')
    return [curves[m] for m in sorted(curves)[-policy['history_months']:]]


def resolve(db,month,strategy,rows,policy,policy_sha):
    old=db.execute('''SELECT rows,contact_limit,decision_json FROM core.send_policy_resolutions
        WHERE month=? AND strategy=? AND policy_sha256=?''',[month,strategy,policy_sha]).fetchone()
    if old:
        if old[0]!=rows: raise ValueError('Población cambiada para decisión adaptativa ya fijada')
        decision=json.loads(old[2])
        if decision['contact_limit']!=old[1]: raise ValueError('Decisión adaptativa inconsistente')
        return decision
    history=[]; fraction=None; warning=None
    if strategy!=policy['target_strategy']:
        reason='NON_TARGET_STRATEGY'
    else:
        try:
            history=historical_curves(db,month,strategy,policy)
            reason='ADAPTIVE' if history else 'NO_MATURE_HISTORY'
        except ValueError:
            reason='INVALID_HISTORY'; warning='ADAPTIVE_HISTORY_INVALID'
        if history:
            # Equal weight by month. Dividing all totals by month count cannot change argmax.
            totals=[sum(r['gains'][i] for r in history) for i in range(len(policy['fractions']))]
            index=max(range(len(totals)),key=totals.__getitem__)
            fraction=policy['fractions'][index]
        elif reason=='NO_MATURE_HISTORY': warning='ADAPTIVE_HISTORY_UNAVAILABLE'
    limit=math.floor(fraction*rows) if fraction is not None else min(rows,policy['fallback_contact_limit'])
    decision=dict(month=month,strategy=strategy,reason=reason,contact_limit=limit,fraction=fraction,
        history_months=[r['month'] for r in history],
        history=[{k:v for k,v in r.items() if k!='gains'} for r in history],
        history_sha256=hashlib.sha256(canonical(history).encode()).hexdigest(),
        warning=warning,policy_sha256=policy_sha,rows=rows)
    db.execute('INSERT INTO core.send_policy_resolutions VALUES(?,?,?,?,?,?)',
               [month,strategy,policy_sha,rows,limit,canonical(decision)])
    return decision
