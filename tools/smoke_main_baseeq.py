"""Installed-package rehearsal of MAIN PAQ + Clara B0 features, without training."""

import argparse
import csv
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import churn_pipeline


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True)
    args=parser.parse_args()
    root=args.root.resolve()
    if root.exists():
        parser.error('Usar un root nuevo; ensayos anteriores se conservan')
    if not Path(churn_pipeline.__file__).resolve().is_relative_to(Path(sys.prefix).resolve()):
        parser.error('Ejecutar el paquete instalado sin PYTHONPATH=src')
    project=Path(__file__).resolve().parents[1]
    fixture=json.loads((project/'tests/fixtures/features_paq_golden.json').read_text(encoding='utf-8'))
    root.mkdir(parents=True)
    (root/'inbox').mkdir()
    env=dict(os.environ)
    env.pop('PYTHONPATH',None)
    env['PYTHONUTF8']='1'
    def command(arguments):
        result=subprocess.run([sys.executable,'-B','-m','churn_pipeline',*arguments,'--root',str(root)],
                              env=env,capture_output=True,text=True,encoding='utf-8')
        if result.returncode:
            raise RuntimeError(f'CLI exit {result.returncode}: {result.stderr}')
        return json.loads(result.stdout)
    command(['inicializar-bd'])
    metrics=[]
    for month in list(range(201903,201913))+list(range(202001,202007)):
        started=time.perf_counter()
        source_month=min(month,202001)
        rows=[dict(row,foto_mes=month) for row in fixture['input_rows'] if row['foto_mes']==source_month]
        path=root/'inbox'/f'{month}.csv'
        with path.open('x',encoding='utf-8',newline='') as handle:
            writer=csv.DictWriter(handle,fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        command(['cargar',str(path),'--engine','duckdb','--schema',str(project/'config/validation.json')])
        if month<202001:
            continue
        stages={}
        for name,plan,count in [('main_paq','features_paq_main.json',1653),('clara_b0','features_b0.json',634)]:
            report=command(['features',str(month),'--engine','duckdb','--plan',str(project/'config'/plan),'--export-csv'])
            assert report['feature_count']==count and report['validation']['passed']
            assert report['validation']['eligible_for_model_validation']
            stages[name]=dict(feature_count=count,rows=report['rows'],validation_run_id=report['validation_run_id'])
            if name=='main_paq' and month==202001:
                with Path(report['output']).open(encoding='utf-8',newline='') as handle:
                    matrix=list(csv.reader(handle))
                assert matrix[0]==['numero_de_cliente',*fixture['columns']]
                assert [[None if x=='' else float(x) for x in row[1:]] for row in matrix[1:]]==fixture['expected']
        metrics.append(dict(month=month,seconds=round(time.perf_counter()-started,3),recipes=stages))
        print('Synthetic feature rehearsal completed:',month,flush=True)
    report=root/'reports/main_baseeq_smoke.json'
    report.write_text(json.dumps(dict(dataset='SYNTHETIC',phase='FEATURES_ONLY_NO_MODELS',months=metrics,
                                      january_paq_exact_reference=True,campaign_generated=False),indent=2),encoding='utf-8')
    print('Evidence:',report)


if __name__=='__main__':
    main()
