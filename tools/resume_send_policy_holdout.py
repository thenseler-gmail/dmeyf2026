"""Continue an inspected freeze_2019 failure, preserving all fitted 2019 artifacts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from run_send_policy_bank import save, sha


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root',type=Path,required=True)
    args=ap.parse_args(); root=args.root.resolve(); code=root/'project'
    sys.path.insert(0,str(code/'src'))
    from churn_pipeline.releases import verify,canonical
    from churn_pipeline.refresh import production_seeds
    state_path=root/'STATE.json'; state=json.loads(state_path.read_text())
    if state['status']!='FAILED' or state['stage']!='freeze_2019':
        raise RuntimeError('Only inspected freeze_2019 failure supported')
    expected={(s,m) for s in ['clean','broken'] for m in range(201906,201911)}
    if {(r['scenario'],r['month']) for r in state['months']}!=expected:
        raise RuntimeError('Incomplete 2019 evidence')
    if any(r['refresh']['source']!='REFRESHED' for r in state['months']):
        raise RuntimeError('2019 fallback found')
    preflight=json.loads((root/'PREFLIGHT.json').read_text())
    for rel,digest in preflight['code_hashes'].items():
        if rel.startswith(('src/','config/')) and sha(code/rel)!=digest:
            raise RuntimeError('Production source/config changed: '+rel)
    frozen={str(p.relative_to(root)):sha(p) for p in (root/'results').glob('*FROZEN_2019.json')}
    if len(frozen)!=2: raise RuntimeError('Missing frozen 2019 fits')
    save(root/'FREEZE_FAILED_STATE_PRESERVED.json',state)
    save(root/'FROZEN_2019_SHA256.json',frozen)
    state.update(status='RUNNING',resumed_at=time.time())
    env=dict(os.environ,PYTHONPATH=str(code/'src'),OMP_NUM_THREADS='8',OPENBLAS_NUM_THREADS='1')
    def run(name,cmd,timeout=7200):
        if shutil.disk_usage(root).free<6*1024**3: raise RuntimeError('Less than6GiB free')
        state.update(stage=name,updated_at=time.time()); save(state_path,state)
        started=time.monotonic()
        with (root/'logs'/f'{name}.log').open('w') as log:
            p=subprocess.run(list(map(str,cmd)),cwd=code,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=timeout)
        state['steps'].append(dict(name=name,returncode=p.returncode,seconds=time.monotonic()-started))
        save(state_path,state)
        if p.returncode: raise RuntimeError(name+' failed')
    try:
        run('freeze_2019_rechecked',[sys.executable,code/'tools/evaluate_send_policies.py','--root',root],3600)
        if any(sha(root/path)!=digest for path,digest in frozen.items()):
            raise RuntimeError('2019 fits changed')
        home=Path('/home/tomas_henseler'); plan=code/'config/features_paq_main.json'
        production=json.loads((code/'config/e2e_trial.json').read_text())
        seeds=production_seeds()[:3]
        old=home/'tp3_reproduction_20261208_lf/runtime/artifacts/models/releases/main-opt27-2019-rearmado-v1'
        parent=verify(old,plan); out=root/'releases/holdout_fallback'
        out.mkdir(parents=True,exist_ok=False)
        m={k:v for k,v in parent.items() if k not in ('status','models','training_signature')}
        m.update(release_id='send-policy-2020-fallback-3',seeds=seeds,seed_offset=0,
                 purpose='SEND_POLICY_HOLDOUT_STATIC_FALLBACK',parent_manifest_sha256=sha(old/'manifest.json'),
                 trainer='tools/run_send_policy_bank.py:verified_subset_no_retraining')
        m['training_signature']=hashlib.sha256(canonical(m).encode()).hexdigest()
        m['models']=[e for e in parent['models'] if e['seed'] in seeds]
        if len(m['models'])!=3: raise RuntimeError('Missing seeds')
        m['status']='TRAINED_NOT_ACTIVATED'
        for entry in m['models']: shutil.copyfile(old/entry['file'],out/entry['file'])
        save(out/'manifest.json',m); verify(out,plan)
        base=json.loads((root/'clean.json').read_text())
        holdout=dict(base,runtime=str(root/'holdout_2020'),meses_historia=list(range(201901,201913)),
                     meses_nuevos=list(range(202001,202007)),meses_entrenamiento_estatico=parent['training_months'],
                     ultimo_mes_con_clase=202006)
        save(root/'holdout.json',holdout)
        bank=code/'experimentos/01_banco_2019/03_banco.py'
        run('holdout_prepare',[sys.executable,bank,'--parametros',root/'holdout.json','preparar',
             '--refresco','--tope-refresco','900','--guardia','--familias','--antiguedad',
             '--oficial',out,'--control',root/'releases/bank_infrastructure'])
        cfg_path=root/'holdout_2020/workflow.json'; cfg=json.loads(cfg_path.read_text())
        cfg['refresh'].update({k:v for k,v in production['refresh'].items()
                              if k in ('max_positive_rate','exclude_positive_rate')})
        save(cfg_path,cfg)
        for month in holdout['meses_nuevos']:
            run(f'holdout_{month}',[sys.executable,bank,'--parametros',root/'holdout.json','procesar',str(month)],1800)
            report=json.loads((root/'holdout_2020/banco'/f'procesado_{month}.json').read_text())
            state['months'].append(dict(scenario='holdout_2020',month=month,refresh=report.get('refresco'),
                                        seconds=report['segundos_copia_a_salida']))
            save(state_path,state)
        run('evaluate',[sys.executable,code/'tools/evaluate_send_policies.py','--root',root],3600)
        if any(sha(root/path)!=digest for path,digest in frozen.items()):
            raise RuntimeError('2019 fits changed during holdout')
        state.update(status='COMPLETED',stage='completed',finished_at=time.time())
        save(state_path,state)
    except BaseException as error:
        state.update(status='FAILED',error_type=type(error).__name__,error=str(error),finished_at=time.time())
        save(state_path,state)
        raise


if __name__=='__main__': main()
