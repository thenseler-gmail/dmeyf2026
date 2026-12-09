"""Isolated 2019 bank, using existing production code and the peer corruption recipe.

Linux cloud runner. Never changes an existing runtime or publishes a policy.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time


def save(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    temp.replace(path)


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root', type=Path, required=True)
    ap.add_argument('--validated-from', type=Path, help='Reuse inspected tests and corruption from a failed initial preparation')
    a = ap.parse_args()
    root = a.root.resolve()
    code = root / 'project'
    sys.path.insert(0, str(code / 'src'))
    from churn_pipeline.releases import canonical, verify
    from churn_pipeline.refresh import production_seeds
    state_path = root / 'STATE.json'
    if state_path.exists():
        raise RuntimeError('Existing run: inspect evidence before attempting recovery')
    state = dict(status='RUNNING', stage='preflight', steps=[], months=[], started_at=time.time())
    if a.validated_from:
        prior=a.validated_from.resolve()
        prior_state=json.loads((prior/'STATE.json').read_text())
        evidence=json.loads((prior/'PREFLIGHT.json').read_text())
        if prior_state['status']!='FAILED' or prior_state['stage']!='clean_prepare' or prior_state['months']:
            raise RuntimeError('Only inspected empty initial preparation may reuse validations')
        for rel,digest in evidence['code_hashes'].items():
            if rel.startswith(('src/','config/')) and sha(code/rel)!=digest:
                raise RuntimeError('Production code/config changed: '+rel)
        for name in ['unit_tests','duckdb_tests','corrupt_csv']:
            if not any(s['name']==name and s['returncode']==0 for s in prior_state['steps']):
                raise RuntimeError('Required successful step missing: '+name)
        state['reused_validation']=dict(root=str(prior),state_sha256=sha(prior/'STATE.json'))
    save(state_path, state)
    env = dict(os.environ, PYTHONPATH=str(code / 'src'), OMP_NUM_THREADS='8', OPENBLAS_NUM_THREADS='1')

    def run(name, cmd, timeout=7200):
        if shutil.disk_usage(root).free < 6 * 1024**3:
            raise RuntimeError('Less than 6 GiB free; preserve evidence and stop')
        state.update(stage=name, updated_at=time.time())
        save(state_path, state)
        t = time.monotonic()
        log = root / 'logs' / f'{name}.log'
        log.parent.mkdir(exist_ok=True)
        with log.open('w') as output:
            proc = subprocess.run(list(map(str, cmd)), cwd=code, env=env,
                                  stdout=output, stderr=subprocess.STDOUT, timeout=timeout)
        state['steps'].append(dict(name=name, returncode=proc.returncode, seconds=time.monotonic()-t))
        save(state_path, state)
        if proc.returncode:
            raise RuntimeError(f'{name} failed; inspect {log}')

    try:
        home = Path('/home/tomas_henseler')
        source = home / 'optuna_paq_p3_20261113'
        clean = home / 'tp3_reproduction_20261208/csv'
        old = home / 'tp3_main_trained_ridge_expanded_20261208/result/native_controls/models/201906'
        plan = code / 'config/features_paq_main.json'
        original = verify(old, plan)
        if original['training_months'] != [201903, 201904]:
            raise ValueError('Unexpected fallback training window')
        seeds = production_seeds()[:3]
        members = {m['seed']: m for m in original['models']}
        for strategy, selected in [('tp_main_optuna27', seeds), ('bank_infrastructure', seeds[:1])]:
            out = root / 'releases' / strategy
            out.mkdir(parents=True, exist_ok=False)
            m = {k: v for k, v in original.items() if k not in ('status', 'models', 'training_signature')}
            m.update(release_id='send-policy-fallback-3' if len(selected)==3 else 'send-policy-infrastructure-1',
                     strategy=strategy, seeds=selected, seed_offset=0,
                     purpose='SEND_POLICY_BANK_FALLBACK' if len(selected)==3 else 'INFRASTRUCTURE_ONLY_NOT_A_CANDIDATE',
                     parent_manifest_sha256=sha(old/'manifest.json'),
                     trainer='tools/run_send_policy_bank.py:verified_subset_no_retraining')
            m['training_signature'] = hashlib.sha256(canonical(m).encode()).hexdigest()
            m['models'] = [members[s] for s in selected]
            m['status'] = 'TRAINED_NOT_ACTIVATED'
            for item in m['models']:
                shutil.copyfile(old/item['file'], out/item['file'])
            save(out/'manifest.json', m)
            verify(out, plan)
        for month in range(201901, 201911):
            if not (clean/f'{month}.csv').exists():
                raise FileNotFoundError(f'Missing original monthly CSV {month}')
        save(root/'PREFLIGHT.json', dict(
            source_parquet_sha256=sha(source/'data/base_2019.parquet'),
            fallback_parent_sha256=sha(old/'manifest.json'), seeds=seeds,
            code_hashes={str(p.relative_to(code)): sha(p) for base in ['src','config','tools','experimentos']
                         for p in (code/base).rglob('*') if p.is_file() and '__pycache__' not in str(p)},
            csv_hashes={str(m):sha(clean/f'{m}.csv') for m in range(201901,201911)},
            infrastructure_comparison='same fallback one seed, not a scientific candidate',
            source_months=[201901,201912], evaluation_2019=list(range(201906,201911))))
        # Tests run against the exact uploaded source; independent of installed editable copies.
        run('unit_tests', [sys.executable,'-m','unittest','discover','-s','tests'])
        if not a.validated_from:
            run('duckdb_tests', [sys.executable,'-m','unittest','discover','-s','duckdb_tests'])
        base = dict(dataset=str(home/'datasets/competencia_02_crudo.csv.gz'),
                    fuente_bloques=str(source), csv=str(clean), releases=str(root/'releases'),
                    runtime=str(root/'clean'), meses_historia=list(range(201901,201906)),
                    meses_nuevos=list(range(201906,201911)), meses_entrenamiento_estatico=[201903,201904],
                    ultimo_mes_con_clase=201910, semillas=3,hilos=8,ventana_meses=4,semillas_refresco=3)
        broken = dict(base, csv=str(root/'csv_broken'), csv_limpio=str(clean), runtime=str(root/'broken'))
        if a.validated_from:
            broken['csv']=str(a.validated_from.resolve()/'csv_broken')
            manifest=json.loads((Path(broken['csv'])/'manifiesto_roturas.json').read_text())
            for month,item in manifest['meses'].items():
                if sha(Path(broken['csv'])/f'{month}.csv')!=item['sha256']:
                    raise RuntimeError('Corrupted CSV evidence changed: '+month)
        save(root/'clean.json',base)
        save(root/'broken.json',broken)
        if not a.validated_from:
            run('corrupt_csv', [sys.executable,'experimentos/04_meses_rotos/01_romper_meses.py',
                               '--parametros',root/'broken.json','--destino',root/'csv_broken'])
        bank = code/'experimentos/01_banco_2019/03_banco.py'
        production = json.loads((code/'config/e2e_trial.json').read_text())
        for scenario in ['clean','broken']:
            params = root/f'{scenario}.json'
            run(f'{scenario}_prepare', [sys.executable,bank,'--parametros',params,'preparar',
                '--refresco','--tope-refresco','900','--guardia','--familias','--antiguedad',
                '--oficial',root/'releases/tp_main_optuna27',
                '--control',root/'releases/bank_infrastructure'])
            cfg_path = root/scenario/'workflow.json'
            cfg = json.loads(cfg_path.read_text())
            cfg['refresh'].update({k:v for k,v in production['refresh'].items()
                                   if k in ('max_positive_rate','exclude_positive_rate')})
            save(cfg_path,cfg)
            for month in base['meses_nuevos']:
                run(f'{scenario}_{month}',[sys.executable,bank,'--parametros',params,'procesar',str(month)],1800)
                result=json.loads((root/scenario/'banco'/f'procesado_{month}.json').read_text())
                refresh=result.get('refresco') or {}
                state['months'].append(dict(scenario=scenario,month=month,refresh=refresh,
                                             seconds=result['segundos_copia_a_salida']))
                save(state_path,state)
                if refresh.get('source') != 'REFRESHED':
                    raise RuntimeError(f'{scenario} {month}: expected fresh model, got {refresh.get("source")}')
        # Freeze all 2019 coefficients before preparing/opening holdout scoring.
        run('freeze_2019',[sys.executable,code/'tools/evaluate_send_policies.py','--root',root],3600)
        old2020=home/'tp3_reproduction_20261208_lf/runtime/artifacts/models/releases/main-opt27-2019-rearmado-v1'
        parent2020=verify(old2020,plan)
        out=root/'releases/holdout_fallback'
        out.mkdir(parents=True,exist_ok=False)
        m={k:v for k,v in parent2020.items() if k not in ('status','models','training_signature')}
        m.update(release_id='send-policy-2020-fallback-3',seeds=seeds,seed_offset=0,
                 purpose='SEND_POLICY_HOLDOUT_STATIC_FALLBACK',parent_manifest_sha256=sha(old2020/'manifest.json'),
                 trainer='tools/run_send_policy_bank.py:verified_subset_no_retraining')
        m['training_signature']=hashlib.sha256(canonical(m).encode()).hexdigest()
        m['models']=[e for e in parent2020['models'] if e['seed'] in seeds]
        if len(m['models'])!=3: raise ValueError('Missing holdout fallback seeds')
        m['status']='TRAINED_NOT_ACTIVATED'
        for entry in m['models']: shutil.copyfile(old2020/entry['file'],out/entry['file'])
        save(out/'manifest.json',m); verify(out,plan)
        holdout=dict(base,runtime=str(root/'holdout_2020'),
                     meses_historia=list(range(201901,201913)),meses_nuevos=list(range(202001,202007)),
                     meses_entrenamiento_estatico=parent2020['training_months'],ultimo_mes_con_clase=202006)
        save(root/'holdout.json',holdout)
        run('holdout_prepare',[sys.executable,bank,'--parametros',root/'holdout.json','preparar',
            '--refresco','--tope-refresco','900','--guardia','--familias','--antiguedad',
            '--oficial',out,'--control',root/'releases/bank_infrastructure'])
        cfg_path=root/'holdout_2020/workflow.json'
        cfg=json.loads(cfg_path.read_text())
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
        state.update(status='COMPLETED',stage='completed',finished_at=time.time())
        save(state_path,state)
    except BaseException as error:
        state.update(status='FAILED',error_type=type(error).__name__,error=str(error),finished_at=time.time())
        save(state_path,state)
        raise


if __name__ == '__main__':
    main()
