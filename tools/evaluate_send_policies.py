"""Evaluate frozen send-policy algorithms; keep peer cross-pairs separate from time tests."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE/'experimentos/01_banco_2019'))
from comun import restar_meses, escribir_json
import evaluar_banco as ev


def peer_module():
    spec=importlib.util.spec_from_file_location('peer_send17',HERE/'experimentos/17_envios_calibrados/01_calibrar.py')
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def top(score, ids, k):
    out=np.zeros(len(score),dtype=np.int8)
    out[np.lexsort((ids,-score))[:max(0,min(int(k),len(score)))]]=1
    return out


GRID=np.arange(0.005,0.08001,0.0005)


def curve_fraction(data, months):
    """Equal weight per month; predetermined grid and smallest fraction on ties."""
    if not months:
        raise ValueError('No mature calibration history')
    curves=[]
    for m in months:
        d=data[m]
        order=np.lexsort((d['ids'],-d['score']))
        gain=np.r_[0,np.cumsum(np.where(d['y2'][order],1072500,-27500))]
        k=np.floor(GRID*len(order)).astype(int)
        curves.append(gain[k])
    return float(GRID[int(np.argmax(np.mean(curves,axis=0)))])


def estimate_counts(peer, data, month, calibration):
    d=data[month]
    scores=np.concatenate([data[m]['score'] for m in calibration])
    estimates=[]
    for target in ['y1','y2']:
        labels=np.concatenate([data[m][target] for m in calibration])
        a,b=peer.platt(scores,labels.astype(float))
        estimates.append(float(peer.probabilidad(d['score'],a,b).sum()))
    return estimates


def features(n, counts):
    # Three predictors; no current observed labels enter these values.
    return np.array([n/130000, counts[0]/n, counts[1]/n],dtype=float)


def fit_regression(peer,data):
    rows=[]
    for month in sorted(data):
        history=[m for m in sorted(data) if m<=restar_meses(month,2)]
        if not history:
            continue
        counts=estimate_counts(peer,data,month,history)
        rows.append((month,features(len(data[month]['ids']),counts),curve_fraction(data,[month])))
    if len(rows)<3:
        return None,dict(status='INSUFFICIENT_HISTORY',training_months=[r[0] for r in rows])
    x=np.array([r[1] for r in rows]); y=np.array([r[2] for r in rows])
    mu=x.mean(axis=0); scale=x.std(axis=0); scale[scale==0]=1
    z=(x-mu)/scale
    # Fixed strong shrinkage; no alpha search using either period.
    beta=np.linalg.solve(z.T@z+10*np.eye(z.shape[1]),z.T@(y-y.mean()))
    model=dict(mu=mu.tolist(),scale=scale.tolist(),beta=beta.tolist(),intercept=float(y.mean()),alpha=10,
               training_months=[r[0] for r in rows],exploratory_few_months=len(rows)<10)
    return model,dict(status='FITTED_EXPLORATORY',**model)


def predict_fraction(model,x):
    value=model['intercept']+((x-np.array(model['mu']))/np.array(model['scale']))@np.array(model['beta'])
    return float(np.clip(value,GRID[0],GRID[-1]))


def load_data(runtime, source=None):
    import duckdb
    pub,official,_=ev.publicado(runtime)
    con=duckdb.connect(str(runtime/'state/churn.duckdb'),read_only=True)
    if source:
        labels=con.execute('SELECT foto_mes,numero_de_cliente,clase_ternaria FROM read_parquet(?) WHERE foto_mes<=201910',
                           [str(source/'data/base_2019.parquet')]).fetchdf()
        lookup={(int(m),int(k)):str(y) for m,k,y in labels.itertuples(index=False,name=None)}
    else:
        labels=con.execute('''SELECT b.month,l.numero_de_cliente,l.clase_ternaria
          FROM core.feedback_batches b JOIN core.feedback_labels l USING(feedback_id)
          QUALIFY row_number() OVER(PARTITION BY b.month,l.numero_de_cliente ORDER BY b.recorded_at DESC)=1''').fetchdf()
        lookup={(int(m),int(k)):str(y) for m,k,y in labels.itertuples(index=False,name=None)}
    con.close()
    data={}
    for (month,strategy),(ids,score,send) in sorted(pub.items()):
        if strategy!=official[month]:
            continue
        if len(np.unique(ids))!=len(ids) or not np.isfinite(score).all():
            raise ValueError('Invalid identities or scores')
        y=[lookup.get((month,int(k))) for k in ids]
        if any(v is None for v in y):
            if source:
                raise ValueError(f'Missing 2019 labels {month}')
            continue # Future months without mature labels are not zero-gain months.
        if not np.array_equal(send,top(score,ids,4500)):
            raise ValueError(f'Published campaign differs from deterministic top4500: {month}')
        data[month]=dict(ids=ids,score=score,send=send,
                         y1=np.array([v=='BAJA+1' for v in y],dtype=np.int8),
                         y2=np.array([v=='BAJA+2' for v in y],dtype=np.int8))
    return data


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root',type=Path,required=True)
    args=ap.parse_args(); root=args.root.resolve()
    peer=peer_module()
    result=dict(status='EVALUATED',bootstrap_replicas=1000,bootstrap_seed=20191001,
                scenario_weights=dict(broken=.75,clean=.25),scenarios={})
    for scenario in ['clean','broken']:
        p=json.loads((root/f'{scenario}.json').read_text())
        p={k:Path(v) if k in ('runtime','fuente_bloques','csv','releases','dataset') else v for k,v in p.items()}
        data=load_data(root/scenario,p['fuente_bloques'])
        if sorted(data)!=list(range(201906,201911)):
            raise ValueError('Incomplete 2019 bank')
        # Original experiment17, using exactly its implementation and original month pairs.
        oldp=dict(p,meses_nuevos=[201908,201909,201910])
        published={str(m):ev.metricas(data[m]['y2'],data[m]['score'],data[m]['send'],1072500,-27500)['ganancia']
                   for m in oldp['meses_nuevos']}
        replica,_=peer.escenario(root/scenario,oldp,1072500,-27500,published)
        if replica['problemas']:
            raise ValueError(f'Peer controls failed: {replica["problemas"]}')
        fixed=curve_fraction(data,sorted(data))
        regression,reg_report=fit_regression(peer,data)
        learned=dict(fixed_fraction=fixed,regression=reg_report,fit_months=sorted(data),
                     grid=GRID.tolist(),adaptive_last_mature_months=3,
                     calibration='Platt on all mature scores; original single-month Platt reported separately')
        # Save training decisions before opening any 2020 data.
        frozen=root/'results'/f'{scenario}_FROZEN_2019.json'
        if frozen.exists():
            if json.loads(frozen.read_text())!=learned:
                raise ValueError('Frozen 2019 parameters changed: refuse holdout evaluation')
        else:
            escribir_json(frozen,learned)
        summary=dict(peer_replica=replica,learned=learned,temporal_2019={},holdout_2020={})
        for m in sorted(data):
            hist=[h for h in sorted(data) if h<=restar_meses(m,2)]
            if not hist:
                summary['temporal_2019'][str(m)]=dict(status='INSUFFICIENT_HISTORY'); continue
            d=data[m]; n=len(d['ids']); a,b=peer.platt(data[hist[-1]]['score'],data[hist[-1]]['y2'].astype(float))
            adaptive=curve_fraction(data,hist[-3:])
            sends=top(d['score'],d['ids'],np.floor(adaptive*n))
            calibrated=(peer.probabilidad(d['score'],a,b)>.025).astype(np.int8)
            summary['temporal_2019'][str(m)]=dict(adaptive_fraction=adaptive,
                adaptive=ev.metricas(d['y2'],d['score'],sends,1072500,-27500),
                experiment17=ev.metricas(d['y2'],d['score'],calibrated,1072500,-27500))
        rt=root/'holdout_2020'
        if rt.exists() and (rt/'state/churn.duckdb').exists():
            test=load_data(rt)
            all_data={**data,**test}
            differences={k:{} for k in ['fixed_fraction','adaptive_fraction','monthly_regression','platt17']}
            for m,d in sorted(test.items()):
                history=[h for h in sorted(all_data) if h<=restar_meses(m,2)]
                # Same online rules, frozen before seeing 2020 results; coefficients stay fit on2019.
                adapted=curve_fraction(all_data,history[-3:])
                calmonth=history[-1]
                a,b=peer.platt(all_data[calmonth]['score'],all_data[calmonth]['y2'].astype(float))
                if a<=0:
                    raise ValueError('Non-monotone Platt calibration')
                masks=dict(control=d['send'],fixed_fraction=top(d['score'],d['ids'],int(fixed*len(d['ids']))),
                    adaptive_fraction=top(d['score'],d['ids'],int(adapted*len(d['ids']))),
                    platt17=(peer.probabilidad(d['score'],a,b)>.025).astype(np.int8))
                if regression is not None:
                    counts=estimate_counts(peer,all_data,m,history)
                    fraction=predict_fraction(regression,features(len(d['ids']),counts))
                    masks['monthly_regression']=top(d['score'],d['ids'],int(fraction*len(d['ids'])))
                output={}
                baseline=peer.ganancia_cliente(d['y2'],d['send'],1072500,-27500)
                for name,mask in masks.items():
                    metrics=ev.metricas(d['y2'],d['score'],mask,1072500,-27500)
                    delta=peer.ganancia_cliente(d['y2'],mask,1072500,-27500)-baseline
                    metrics['difference']=float(delta.sum())
                    output[name]=metrics
                    if name in differences: differences[name][m]=delta
                summary['holdout_2020'][str(m)]=dict(calibration_month=calmonth,history=history,policies=output)
            summary['holdout_summary']={}
            for name,diffs in differences.items():
                if not diffs:
                    summary['holdout_summary'][name]=dict(status='NOT_EVALUABLE'); continue
                reps=ev.bootstrap_pareado(diffs)
                values=np.mean(list(reps.values()),axis=0)
                mean=float(np.mean([d.sum() for d in diffs.values()]))
                summary['holdout_summary'][name]=dict(months=sorted(diffs),mean_difference=mean,
                    total_difference=float(sum(d.sum() for d in diffs.values())),
                    mean_difference_ic95=np.percentile(values,[2.5,97.5]).tolist(),
                    historical_team_criterion_positive=mean>0)
        result['scenarios'][scenario]=summary
    # No claim of two independent 2020 worlds: the real holdout runtime is shared.
    result['holdout_note']='Same observed 2020 scores; clean/broken denote the 2019 fitting histories, not new 2020 corruptions.'
    escribir_json(root/'results'/'RESULT.json',result)
    print(json.dumps(dict(status=result['status'],scenarios=list(result['scenarios']))),flush=True)


if __name__=='__main__':
    main()
