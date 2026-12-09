"""Replay the production resolver against read-only experimental scores, without training."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys


def main():
    import duckdb
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--experiment',type=Path,required=True)
    ap.add_argument('--module',type=Path,required=True)
    ap.add_argument('--policy',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    a=ap.parse_args()
    sys.path.insert(0,str(a.experiment/'project/src'))
    spec=importlib.util.spec_from_file_location('churn_pipeline.adaptive_send',a.module)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    policy=json.loads(a.policy.read_text());module.validate_adaptive(policy)
    from churn_pipeline.releases import canonical
    policy_sha=hashlib.sha256(canonical(policy).encode()).hexdigest()
    db=duckdb.connect(':memory:')
    source=str(a.experiment/'holdout_2020/state/churn.duckdb').replace("'","''")
    db.execute(f"ATTACH '{source}' AS bank (READ_ONLY)")
    db.execute('CREATE SCHEMA core')
    for table in ['delivery_campaigns','campaign_batches','score_batches','feedback_batches','scores','feedback_labels']:
        db.execute(f'CREATE VIEW core.{table} AS SELECT * FROM bank.core.{table}')
    db.execute('''CREATE TABLE core.send_policy_resolutions(month INTEGER,strategy VARCHAR,
        policy_sha256 VARCHAR,rows BIGINT,contact_limit BIGINT,decision_json JSON,
        PRIMARY KEY(month,strategy,policy_sha256))''')
    expected=json.loads((a.experiment/'results/RESULT.json').read_text())['scenarios']['clean']['holdout_2020']
    results=[]
    for month,row in expected.items():
        sid,n=db.execute('''SELECT s.score_batch_id,s.rows FROM core.delivery_campaigns d
           JOIN core.campaign_batches c USING(campaign_id) JOIN core.score_batches s USING(score_batch_id)
           WHERE s.month=? AND s.strategy=?''',[int(month),policy['target_strategy']]).fetchone()
        decision=module.resolve(db,int(month),policy['target_strategy'],n,policy,policy_sha)
        want=row['policies']['adaptive_fraction']
        if decision['contact_limit']!=want['envios']: raise ValueError('Contact count differs from original experiment')
        labels=db.execute('''SELECT l.clase_ternaria FROM core.scores s
           JOIN core.feedback_labels l USING(numero_de_cliente)
           JOIN core.feedback_batches f USING(feedback_id)
           WHERE s.score_batch_id=? AND f.month=?
           ORDER BY s.score DESC,s.numero_de_cliente''',[sid,int(month)]).fetchall()
        if len(labels)!=n: raise ValueError('Feedback not unique/complete')
        profit=sum(1072500 if label=='BAJA+2' else -27500 for (label,) in labels[:decision['contact_limit']])
        if profit!=want['ganancia']: raise ValueError('Profit differs from original experiment')
        results.append(dict(month=int(month),fraction=decision['fraction'],contacts=decision['contact_limit'],
                            gain=profit,history_months=decision['history_months']))
    db.close()
    report=dict(status='EXACT_REPLAY_MATCH',policy_sha256=policy_sha,months=results,training=False,
                source_database_mode='READ_ONLY',resolver_database='IN_MEMORY')
    a.output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))


if __name__=='__main__':main()
