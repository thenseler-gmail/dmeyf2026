"""Independent payoff/rank-AUC validation of completed MAIN trained-Ridge experiments."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.stats import rankdata

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--root',type=Path,required=True)
ROOT=parser.parse_args().root.resolve()
R=ROOT/'result'
final=json.loads((R/'FINAL_RESULT.json').read_text())
protocol=json.loads((R/'PROTOCOL.json').read_text())
assert len(protocol['columns'])==2413 and len(protocol['seeds'])==20

def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def measure(ids,y,scores):
    assert len(set(ids))==len(ids) and np.isfinite(scores).all()
    assert np.all((scores>=0)&(scores<=1))
    order=np.lexsort((ids,-scores))
    hit=int(y[order[:4500]].sum());gain=hit*1072500+(4500-hit)*-27500
    npos=int(y.sum());nneg=len(y)-npos
    auc=(rankdata(scores)[y].sum()-npos*(npos+1)/2)/(npos*nneg)
    cumulative=np.r_[0,np.cumsum(np.where(y[order],1072500,-27500))]
    return dict(gain_at_4500=gain,auc_baja2=float(auc),mean_gain_band_3000_6000=float(cumulative[3000:6001].mean()))

assert sorted(r['month'] for r in final['results'])==sorted(map(int,protocol['folds']))
summary=dict(status='VERIFIED_FROM_PRIVATE_SCORES',months=[],models_verified=0,native_models_verified=0,production_activated=False)
for row in final['results']:
    m=row['month'];contract=json.loads((R/f'candidate_models/{m}/contract.json').read_text())
    assert len(contract['models'])==20
    assert 201905<=m<=201910
    assert contract['training_months']==list(range(201903,m-1))==protocol['folds'][str(m)]
    for entry in contract['models']:
        path=R/f'candidate_models/{m}'/entry['file'];assert sha(path)==entry['sha256']
        lines=path.read_text().splitlines()
        assert sum(line.startswith('Tree=') for line in lines)==451
        names=next(line for line in lines if line.startswith('feature_names=')).split('=',1)[1].split()
        assert names==protocol['columns']
        summary['models_verified']+=1
    native_folder=R/f'native_controls/models/{m}'
    if native_folder.exists():
        from churn_pipeline.releases import verify
        manifest=verify(native_folder,ROOT/'project/config/features_paq_main.json')
        assert manifest['training_months']==contract['training_months']
        assert manifest['seeds']==protocol['seeds']
        for entry in manifest['models']:
            lines=(native_folder/entry['file']).read_text().splitlines()
            assert sum(line.startswith('Tree=') for line in lines)==451
            names=next(line for line in lines if line.startswith('feature_names=')).split('=',1)[1].split()
            assert names==protocol['columns'][:1653]
            summary['native_models_verified']+=1
    verified={};seed_metrics={};identity=None
    for name in ('native','imputed','candidate_without_imputation'):
        with np.load(R/f'scores/{m}_{name}.npz',allow_pickle=False) as data:
            ids=data['ids'];truth=data['truth_baja2'].astype(bool);scores=data['scores'];per_seed=data['per_seed']
            if identity is None:identity=(ids.copy(),truth.copy())
            else:assert np.array_equal(ids,identity[0]) and np.array_equal(truth,identity[1])
            assert list(data['seeds'])==protocol['seeds'] and per_seed.shape==(20,len(ids))
            np.testing.assert_array_equal(scores,per_seed.mean(axis=0))
            checked=measure(ids,truth,scores)
            for key,value in checked.items():
                assert abs(value-row['ensembles'][name][key])<1e-10,(m,name,key)
            seed_metrics[name]=[measure(ids,truth,s) for s in per_seed]
            verified[name]=checked
    paired_deltas=[]
    for i,pair in enumerate(row['paired_seeds']):
        assert pair['seed']==protocol['seeds'][i]
        delta=seed_metrics['imputed'][i]['gain_at_4500']-seed_metrics['native'][i]['gain_at_4500']
        assert delta==pair['delta_gain'];paired_deltas.append(delta)
    assert abs(np.mean(paired_deltas)-row['delta_mean_seed_gain'])<1e-8
    meta=json.loads((R/f'imputers/{m}/manifest.json').read_text())
    assert meta['training_months']==contract['training_months']
    assert sha(R/f'imputers/{m}/imputer.joblib')==meta['payload_sha256']
    report=json.loads((R/f'reports/{m}_imputation.json').read_text())
    assert report['imputation_applied'] and not report['fallback_used']
    summary['months'].append(dict(month=m,training_months=contract['training_months'],ensembles=verified,
        delta_ensemble_gain=verified['imputed']['gain_at_4500']-verified['native']['gain_at_4500'],
        delta_mean_seed_gain=float(np.mean(paired_deltas)),seed_delta_sd=float(np.std(paired_deltas,ddof=1)),
        seeds_better=sum(d>0 for d in paired_deltas),seeds_equal=sum(d==0 for d in paired_deltas),
        seeds_worse=sum(d<0 for d in paired_deltas),fit_seconds=meta['fit_seconds'],
        transform_seconds=report['transform_seconds'],fit_warning_types=meta['warning_types']))
summary['native_total']=sum(r['ensembles']['native']['gain_at_4500'] for r in summary['months'])
summary['imputed_total']=sum(r['ensembles']['imputed']['gain_at_4500'] for r in summary['months'])
summary['delta_total']=summary['imputed_total']-summary['native_total']
assert summary['native_total']==final['native_total'] and summary['imputed_total']==final['imputed_total']
(ROOT/'FINAL_VERIFICATION.json').write_text(json.dumps(summary,indent=2))
print(json.dumps(summary,indent=2))
