"""Explicit development tool; requires NumPy/Pandas. No training or runtime use."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import warnings

import numpy as np
import pandas as pd

root=Path(__file__).resolve().parents[1]
p=json.loads((root/'config/features_paq_main.json').read_text(encoding='utf-8'))
reference=root/'referencias/experimentos_main_4c661f5/features_original.py'
spec=importlib.util.spec_from_file_location('paq_reference',reference)
original=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=original
spec.loader.exec_module(original)
months=list(range(201903,201913))+[202001]
rows=[]
for mi,month in enumerate(months):
    for client in range(1,6):
        if (client==5 and month!=202001) or (client==4 and mi%3==0) or (client==3 and month==201912):
            continue
        row={'foto_mes':month,'numero_de_cliente':client}
        for j,v in enumerate(p['raw_columns']):
            value=float((mi+1)*(client+1)*(j%17+1))
            if j%7==0: value=-value
            if j%19==0: value=0.
            if (j+mi+client)%29==0: value=None
            row[v]=value
        row['mcaja_ahorro']=float(mi%3-1) if client in (1,2) else 0.
        row['mcuentas_saldo']=float(1000000000+mi)
        row['Visa_status']=None if mi%3==0 else float(client%3)
        row['Master_status']=None if mi%4==0 else float(client%2)
        rows.append(row)
frame=pd.DataFrame(rows).sort_values(['foto_mes','numero_de_cliente']).reset_index(drop=True)
raw=p['raw_columns']
frame[raw]=frame[raw].astype(np.float32)
for month,columns in p['broken_masks'].items():
    frame.loc[frame.foto_mes==int(month),columns]=np.nan
period=frame.foto_mes.to_numpy(np.int64)//100*12+frame.foto_mes.to_numpy(np.int64)%100
keys=frame.numero_de_cliente.to_numpy(np.int64)*100000+period
magnitudes=[v for v in raw if v not in original.BANDERAS+original.ESTADOS+original.FECHAS+original.EDADES]
d=original.Datos(np.asfortranarray(frame[raw].to_numpy(np.float32)),frame.foto_mes.to_numpy(),keys,pd.Index(keys),
                 np.zeros(len(frame),dtype=np.int8),raw,magnitudes,p['curated'],
                 [(v,int(month)) for month,columns in p['broken_masks'].items() for v in columns])
params=SimpleNamespace(BLOQUE_FILAS=20000,EPSILON=p['epsilon'],MINIMO_PREVIOS=p['minimum_previous'],
                       FOTOS=9,LAGS_MV=[1,2],LAGS_R=[1,2],ROTO_NUEVO=tuple(p['extra_mv_mask']))
current=np.flatnonzero(d.foto_mes==202001)
blocks={}
with warnings.catch_warnings():
    warnings.simplefilter('ignore',RuntimeWarning)
    for producer in (original.bloque_ac,original.bloque_curada,original.bloques_ach4,original.bloque_mvh,original.bloque_r):
        blocks.update(producer(d,current,params))
order=['AC','CURADA','ACH_V','ACH_Q','ACH_T','ACH_Z','MVH','R']
columns=[name for block in order for name in blocks[block][1]]
expected=np.hstack([blocks[block][0] for block in order])
assert columns==p['columns'],[(a,b) for a,b in zip(columns,p['columns']) if a!=b][:10]
golden=dict(reference_sha256=hashlib.sha256(reference.read_bytes()).hexdigest(),
            source_commit=p['source_commit'],numpy=np.__version__,pandas=pd.__version__,
            input_rows=rows,columns=columns,ids=frame.iloc[current].numero_de_cliente.tolist(),
            expected=[[None if np.isnan(v) else float(v) for v in row] for row in expected])
target=root/'tests/fixtures/features_paq_golden.json'
target.parent.mkdir(parents=True,exist_ok=True)
target.write_text(json.dumps(golden,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
current_june=np.flatnonzero(d.foto_mes==201906)
blocks_june={}
with warnings.catch_warnings():
    warnings.simplefilter('ignore',RuntimeWarning)
    for producer in (original.bloque_ac,original.bloque_curada,original.bloques_ach4,original.bloque_mvh,original.bloque_r):
        blocks_june.update(producer(d,current_june,params))
june=np.hstack([blocks_june[block][0] for block in order])
golden['additional_cases']={'201906':dict(ids=frame.iloc[current_june].numero_de_cliente.tolist(),expected=[[None if np.isnan(v) else float(v) for v in row] for row in june])}
target.write_text(json.dumps(golden,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
print('Synthetic PAQ oracle generated from frozen source; never regenerate to hide a regression')
