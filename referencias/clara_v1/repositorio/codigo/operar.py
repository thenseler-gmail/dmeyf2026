"""Interfaz de entrega. Instalar y operar nunca inicia entrenamientos."""
import argparse,json,shutil,sys,subprocess,platform
from pathlib import Path
from runtime import read,save,sha,HERE

def verify(root):
 root=Path(root).resolve();initial=read(root/'init.json')
 if sha(root/'raw/initial_original.parquet')!=initial['raw_sha256']:raise ValueError('RAW_HISTORY_CHANGED')
 for name,digest in initial['code_hashes'].items():
  if sha(HERE/name)!=digest:raise ValueError('CODE_CHANGED:'+name)
 if sha(root/'models.json')!=initial['catalog_sha256']:raise ValueError('CATALOG_CHANGED')
 from runtime import SPEC
 if read(root/'spec.json')!=SPEC:raise ValueError('SPEC_CHANGED')
 for name,digest in initial.get('history_hashes',{}).items():
  if sha(root/name)!=digest:raise ValueError('HISTORY_CHANGED:'+name)
 for records in read(root/'models.json').values():
  for r in records:
   path=(root/r['file']).resolve()
   if not path.is_relative_to(root):raise ValueError('MODEL_OUTSIDE_INSTANCE')
   if sha(path)!=r['sha256']:raise ValueError('MODEL_CHANGED')
 state=read(root/'current/state.json') if (root/'current').exists() else None
 if state:
  for month,r in state['months'].items():
   generation=root/'generations'/r['generation']
   attempt_id=r['generation'].split('-',1)[1]
   if sha(root/'attempts'/attempt_id/'input.csv')!=r['input_sha256']:raise ValueError('ORIGINAL_INPUT_CHANGED:'+month)
   for name,key in [('clean.parquet','clean_sha256'),('quality.json','quality_sha256'),('output/churn_'+month+'.csv','output_sha256')]:
    if sha(generation/name)!=r[key]:raise ValueError('PUBLICATION_CHANGED:'+month+':'+name)
 return {'status':'READY_TECHNICAL_CANDIDATE','last_month':state['last_month'] if state else initial['last_month'],'profit_acceptance':'not_independent','python':platform.python_version()}

def main():
 p=argparse.ArgumentParser(description='Pipeline mensual PAQ + BASE_EQ + RED')
 sub=p.add_subparsers(dest='command',required=True)
 q=sub.add_parser('inicializar');q.add_argument('--assets',required=True);q.add_argument('--instance',required=True)
 q=sub.add_parser('verificar');q.add_argument('--instance',required=True)
 q=sub.add_parser('restaurar');q.add_argument('--snapshot',required=True);q.add_argument('--instance',required=True)
 q=sub.add_parser('procesar');q.add_argument('--instance',required=True);q.add_argument('--input',required=True);q.add_argument('--month',type=int,required=True);q.add_argument('--metadata')
 a=p.parse_args();root=Path(a.instance).resolve()
 if a.command=='inicializar':
  from motor_resiliente import initialize,parquet_read
  assets=Path(a.assets).resolve();models=read(assets/'catalog.json')
  for rs in models.values():
   for r in rs:
    source=(assets/r['file']).resolve()
    if not source.is_relative_to(assets) or sha(source)!=r['sha256']:raise ValueError('INVALID_ASSET')
  initialize(root,parquet_read(assets/'historia_2019.parquet'),models)
  shutil.copytree(assets/'models',root/'models')
  print(json.dumps(verify(root),indent=2))
 elif a.command=='restaurar':
  snapshot=Path(a.snapshot).resolve();verify(snapshot)
  if root.exists():raise FileExistsError('Destino debe ser nuevo')
  shutil.copytree(snapshot,root,symlinks=True);print(json.dumps(verify(root),indent=2))
 elif a.command=='verificar':print(json.dumps(verify(root),indent=2))
 elif a.command=='procesar':
  if Path(a.input).name!=f'{a.month}.csv':raise ValueError('Nombre esperado: yyyymm.csv')
  cmd=[sys.executable,str(HERE/'operar_prototipo.py'),'--instance',str(root),'--input',a.input,'--month',str(a.month),'--policy','technical_only']
  if a.metadata:cmd+=['--metadata',a.metadata]
  subprocess.run(cmd,check=True)
if __name__=='__main__':main()
