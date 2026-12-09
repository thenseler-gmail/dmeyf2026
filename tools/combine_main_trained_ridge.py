"""Merge disjoint, completed MAIN experiments with an identical frozen protocol."""
import argparse
import csv
import json
from pathlib import Path


def combine(inputs, output):
    reference=None;source=None;results={};curves={};provenance=[]
    keys=('recipe','columns','base_plan_sha256','seeds','target','contact_reference','scope','production_activated')
    for root in inputs:
        protocol=json.loads((root/'PROTOCOL.json').read_text())
        contract={k:protocol[k] for k in keys}
        current_source=json.loads((root/'SOURCE.json').read_text())
        if reference is None:reference,source=contract,current_source
        if contract!=reference or current_source!=source:
            raise ValueError('Cannot merge different experiment recipes, schemas, populations or sources')
        final=json.loads((root/'FINAL_RESULT.json').read_text())
        if final['status']!='COMPLETED_MAIN_RETRAINED_RIDGE_FLAGS_EXPLORATORY_2019' or final['production_activated']:
            raise ValueError('Only complete, non-activated experiments may be merged')
        for name in ('native','imputed'):
            if final[name+'_total']!=sum(r['ensembles'][name]['gain_at_4500'] for r in final['results']):
                raise ValueError('Input totals disagree with monthly results')
        for row in final['results']:
            month=row['month']
            if month in results:raise ValueError('Duplicate evaluated month')
            expected=list(range(201903,month-1))
            if row['training_months']!=expected or protocol['folds'][str(month)]!=expected:
                raise ValueError('Training does not end at t-2')
            results[month]=row
        with (root/'curves.csv').open(newline='') as stream:
            for row in csv.DictReader(stream):
                row={k:int(v) for k,v in row.items()};key=(row['month'],row['contacts'])
                if key in curves:raise ValueError('Duplicate curve point')
                curves[key]=row
        provenance.append(str(root.resolve()))
    if sorted(results)!=list(range(201905,201911)):
        raise ValueError('Expected exactly six months, May through October 2019')
    if {m for m,n in curves}!=set(results):
        raise ValueError('Curve months do not match result months')
    for month,row in results.items():
        anchor=curves.get((month,4500),{})
        for name in ('native','imputed'):
            if anchor.get(name)!=row['ensembles'][name]['gain_at_4500']:
                raise ValueError('Curve at 4500 disagrees with metrics')
    output.mkdir(parents=True,exist_ok=False)
    combined=dict(status='COMPLETED_MAIN_RETRAINED_RIDGE_FLAGS_EXPLORATORY_2019',
        results=[results[m] for m in sorted(results)],source_experiments=provenance,production_activated=False,
        native_total=sum(r['ensembles']['native']['gain_at_4500'] for r in results.values()),
        imputed_total=sum(r['ensembles']['imputed']['gain_at_4500'] for r in results.values()))
    (output/'FINAL_RESULT.json').write_text(json.dumps(combined,indent=2))
    (output/'PROTOCOL.json').write_text(json.dumps(dict(reference,folds={str(m):results[m]['training_months'] for m in sorted(results)}),indent=2))
    with (output/'curves.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=['month','contacts','native','imputed','candidate_without_imputation'])
        writer.writeheader();writer.writerows(curves[k] for k in sorted(curves))
    print(json.dumps(dict(months=sorted(results),native_total=combined['native_total'],imputed_total=combined['imputed_total'])))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--inputs',type=Path,nargs='+',required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();combine(a.inputs,a.output)
