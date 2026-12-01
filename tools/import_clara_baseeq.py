"""Import only three native BASE_EQ weights from the private snapshot archive."""
import argparse,hashlib,json,os
from pathlib import Path
import platform,tarfile

from churn_pipeline.releases import canonical,digest


def main():
    import lightgbm as lgb
    import numpy as np
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',type=Path,required=True)
    p.add_argument('--plan',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    if a.output.exists(): p.error('Usar output nuevo; no se reemplazan releases')
    a.output.mkdir(parents=True)
    plan=json.loads(a.plan.read_text(encoding='utf-8')); seeds=[161093,294103,342929]
    found={}
    with tarfile.open(a.archive,mode='r|gz') as tar:
        for member in tar:
            if not member.isfile(): continue
            for seed in seeds:
                for filename in ('record.json','model.txt'):
                    if member.name.endswith(f'snapshot_201912/models/BASE_EQ_{seed}/{filename}'):
                        if member.size>50_000_000: raise ValueError('Miembro demasiado grande')
                        key=(seed,filename)
                        if key in found: raise ValueError('Miembro duplicado')
                        found[key]=tar.extractfile(member).read()
            if len(found)==6: break
    if len(found)!=6: raise ValueError('Snapshot BASE_EQ incompleto')
    models=[]; records=[]
    sample=np.array([[np.nan]*len(plan['columns']),[0.0]*len(plan['columns'])],dtype=np.float32)
    for seed in seeds:
        record=json.loads(found[seed,'record.json']); raw=found[seed,'model.txt']
        if (hashlib.sha256(raw).hexdigest()!=record['sha256'] or record['columns']!=plan['columns']
                or record['kind']!='BASE_EQ' or record['train_months']!=list(range(201903,201911))
                or record['seed']!=seed or record['rounds']!=297):
            raise ValueError('Contrato privado BASE_EQ incompatible')
        name=f'model_{seed}.txt'; path=a.output/name; path.write_bytes(raw)
        model=lgb.Booster(model_file=str(path))
        restored=lgb.Booster(model_str=model.model_to_string())
        if (model.feature_name()!=plan['columns'] or model.current_iteration()!=297
                or not np.array_equal(model.predict(sample,num_threads=2),restored.predict(sample,num_threads=2))):
            raise ValueError('Roundtrip nativo falló')
        models.append(dict(seed=seed,file=name,sha256=digest(path),roundtrip_exact=True))
        records.append({k:v for k,v in record.items() if k not in ('columns','file')})
    provenance=dict(schema_version=1,release_id='clara-base-eq-2019-import-v1',strategy='clara_base_eq',
        training_months=list(range(201903,201911)),source_months=list(range(201901,201913)),
        source_archive_sha256=digest(a.archive),source_records=records,feature_plan=plan,
        feature_plan_sha256=hashlib.sha256(canonical(plan).encode()).hexdigest(),
        environment=dict(lightgbm=lgb.__version__,training_environment='NOT_DECLARED',
                         import_python=platform.python_version()),
        num_boost_round=297,seeds=seeds,aggregation='arithmetic_mean',campaign_policy=None,
        target=dict(positive=None,weight_baja2=None,score_semantics='opaque_binary_score_target_unverified'),
        comparison_only=True,target_provenance_status='PENDING_COMPLETE_CONTRACT')
    manifest=dict(provenance,status='TRAINED_NOT_ACTIVATED',models=models,
                  training_signature=hashlib.sha256(canonical(provenance).encode()).hexdigest())
    (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print(json.dumps(dict(release_id=manifest['release_id'],models=3,target_provenance='PENDING',comparison_only=True)))


if __name__=='__main__': main()
