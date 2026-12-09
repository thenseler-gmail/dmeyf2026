"""Export only aggregate 2019 gain curves from a read-only experimental bank."""
import argparse
import hashlib
import json
import math
from pathlib import Path


def main():
    import duckdb
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--bank',type=Path,required=True)
    ap.add_argument('--parquet',type=Path,required=True)
    ap.add_argument('--policy',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    a=ap.parse_args(); policy=json.loads(a.policy.read_text(encoding='utf-8'))
    with a.parquet.open('rb') as f: source_sha=hashlib.file_digest(f,'sha256').hexdigest()
    db=duckdb.connect(str(a.bank/'state/churn.duckdb'),read_only=True)
    curves=[]
    for month in [201908,201909,201910]:
        batch=db.execute('''SELECT s.score_batch_id,s.rows,s.release_id,r.manifest_sha256,r.model_count
           FROM core.delivery_campaigns d JOIN core.campaign_batches c USING(campaign_id)
           JOIN core.score_batches s USING(score_batch_id) JOIN core.model_releases r USING(release_id)
           WHERE s.month=? AND s.strategy=?''',[month,policy['target_strategy']]).fetchall()
        if len(batch)!=1 or batch[0][4]!=3: raise ValueError('Expected unique three-seed MAIN batch')
        sid,rows,release,manifest,_=batch[0]
        data=db.execute('''SELECT s.score,p.clase_ternaria FROM core.scores s
           JOIN read_parquet(?) p ON p.numero_de_cliente=s.numero_de_cliente AND p.foto_mes=?
           WHERE s.score_batch_id=? ORDER BY s.score DESC,s.numero_de_cliente ASC''',
           [str(a.parquet),month,sid]).fetchall()
        if len(data)!=rows or any(label not in ('CONTINUA','BAJA+1','BAJA+2') for _,label in data):
            raise ValueError('Incomplete source labels')
        cumulative=[0]
        for _,label in data:
            cumulative.append(cumulative[-1]+(policy['profit_contact_baja2'] if label=='BAJA+2' else policy['profit_other_contact']))
        curves.append(dict(month=month,label_as_of=month+2,rows=rows,strategy=policy['target_strategy'],
            gains=[cumulative[math.floor(p*rows)] for p in policy['fractions']],
            provenance=dict(scenario='clean_2019',score_batch_id=sid,release_id=release,
                            manifest_sha256=manifest,source_parquet_sha256=source_sha)))
    db.close();policy['bootstrap_history']=curves
    a.output.write_text(json.dumps(policy,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print('EXPORTED_AGGREGATES_ONLY',[(r['month'],r['rows']) for r in curves])


if __name__=='__main__':main()
