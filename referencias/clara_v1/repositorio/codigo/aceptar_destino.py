"""Ensayo completo en el equipo destino; no consulta etiquetas ni entrena."""
import argparse,subprocess,sys,time,shutil,platform
from pathlib import Path
import pandas as pd
import numpy as np
from runtime import HERE,save,read,sha,K

def main():
 p=argparse.ArgumentParser();p.add_argument('--snapshot',required=True);p.add_argument('--inputs',required=True);p.add_argument('--instance',required=True);p.add_argument('--expected');p.add_argument('--result',required=True);a=p.parse_args()
 root=Path(a.instance).resolve();inputs=Path(a.inputs).resolve()
 subprocess.run([sys.executable,str(HERE/'operar.py'),'restaurar','--snapshot',a.snapshot,'--instance',str(root)],check=True)
 expected={r['month']:r for r in read(a.expected)['months']} if a.expected else {}
 results=[];previous={}
 for month in range(202001,202007):
  source=inputs/f'{month}.csv';incoming=root/'input'/source.name
  started=time.monotonic();shutil.copyfile(source,incoming)
  subprocess.run([sys.executable,str(HERE/'operar.py'),'procesar','--instance',str(root),'--input',str(incoming),'--month',str(month)],check=True)
  seconds=time.monotonic()-started;out=root/'output'/f'churn_{month}.csv';df=pd.read_csv(out)
  ids=pd.read_csv(source,usecols=['numero_de_cliente']).numero_de_cliente
  assert list(df)==['numero_de_cliente','probabilidad','enviar']
  np.testing.assert_array_equal(df.numero_de_cliente,ids.sort_values())
  assert df.numero_de_cliente.is_unique and np.isfinite(df.probabilidad).all() and df.probabilidad.between(0,1).all()
  assert df.enviar.isin([0,1]).all() and df.enviar.sum()==min(K,len(df))
  ranking=df.sort_values(['probabilidad','numero_de_cliente'],ascending=[False,True])
  assert set(df.loc[df.enviar.eq(1),'numero_de_cliente'])==set(ranking.head(K).numero_de_cliente)
  state=read(root/'current/state.json');record=state['months'][str(month)]
  assert state['last_month']==month and record['two_strategies_completed'] and (root/'reporte.html').is_file()
  for old,digest in previous.items():assert sha(root/'output'/f'churn_{old}.csv')==digest
  digest=sha(out);previous[month]=digest
  if expected:assert expected[month]['campaign_sha256']==digest
  assert seconds<900
  results.append({'month':month,'seconds_copy_to_report':seconds,'rows':len(df),'contacts':int(df.enviar.sum()),'strategy':record['strategy'],'status':record['status'],'campaign_sha256':digest,'input_sha256':sha(source),'strategies':record['successful_strategies']})
  save(a.result,{'status':'IN_PROGRESS','python':platform.python_version(),'platform':platform.platform(),'months':results,'independent_profit_validation':False})
 subprocess.run([sys.executable,str(HERE/'operar.py'),'verificar','--instance',str(root)],check=True)
 # Identical replay must retain all published hashes.
 subprocess.run([sys.executable,str(HERE/'operar.py'),'procesar','--instance',str(root),'--input',str(root/'input/202006.csv'),'--month','202006'],check=True)
 assert sha(root/'output/churn_202006.csv')==previous[202006]
 final=read(a.result);final['status']='PASS_LOCAL_TECHNICAL';final['integrity_and_idempotence']='PASS';save(a.result,final)
if __name__=='__main__':main()
