import os,json,hashlib
from pathlib import Path
import numpy as np
import pandas as pd
import lightgbm as lgb
from seleccion.features import build,previous
HERE=Path(__file__).resolve().parent
SPEC=json.loads((HERE/"spec.json").read_text())
SEEDS=[294103,342929,161093]
K=3750
def read(p): return json.loads(Path(p).read_text())
def save(p,v):
    p=Path(p);p.parent.mkdir(exist_ok=True,parents=True)
    tmp=p.with_suffix(p.suffix+'.tmp');tmp.write_text(json.dumps(v,indent=2,ensure_ascii=False,allow_nan=False));os.replace(tmp,p)
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for chunk in iter(lambda:f.read(2**20),b''):h.update(chunk)
    return h.hexdigest()
def red_features(f,month):
    cols=[c for c in SPEC['raw_columns'] if not c.startswith(('Visa_','Master_'))]
    current=f.loc[f.foto_mes.eq(month)].sort_values('numero_de_cliente')
    x=current.reindex(columns=cols).apply(pd.to_numeric,errors='coerce').replace([np.inf,-np.inf],np.nan)
    money=[c for c in cols if c.startswith('m')]
    x[money]=x[money].rank(pct=True,method='average')
    return current.numero_de_cliente.to_numpy(np.int64),x.to_numpy(np.float32),['RED_'+c for c in cols]

def predict_direct(records,x):
    predictions=[]
    for r in records:
        if sha(r['file'])!=r['sha256']:raise ValueError('MODEL_HASH_MISMATCH')
        m=lgb.Booster(model_file=r['file']);assert m.feature_name()==r['columns']
        predictions.append(m.predict(x,num_threads=6));del m
    return np.mean(predictions,axis=0)


def predict(records,x):
    """Cada estrategia tiene 180 s; si se atasca, el motor puede usar RED."""
    import subprocess,sys,tempfile
    with tempfile.TemporaryDirectory(prefix='churn-score-') as folder:
        folder=Path(folder);np.save(folder/'matrix.npy',x)
        save(folder/'models.json',records)
        try:
            done=subprocess.run([sys.executable,str(HERE/'puntuar.py'),str(folder)],timeout=180,capture_output=True,text=True)
        except subprocess.TimeoutExpired:
            raise RuntimeError('STRATEGY_TIMEOUT_180_SECONDS') from None
        if done.returncode:raise RuntimeError('STRATEGY_WORKER_FAILED:'+done.stderr[-2000:])
        values=np.load(folder/'scores.npy')
        if values.shape!=(len(x),):raise ValueError('SCORE_SHAPE_MISMATCH')
        return values
