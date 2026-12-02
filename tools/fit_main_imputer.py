"""Explicit offline fit, never called by monthly processing."""
from pathlib import Path
import argparse,json
from churn_pipeline.features import load_plan
from churn_pipeline.ridge import fit_from_database

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--database',type=Path,required=True);p.add_argument('--plan',type=Path,required=True)
    p.add_argument('--train-months',nargs='+',type=int,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--sample-size',type=int,default=60000);p.add_argument('--max-iter',type=int,default=10)
    p.add_argument('--neighbors',type=int,default=25)
    a=p.parse_args();m=fit_from_database(a.database,load_plan(a.plan),a.train_months,a.output,
        sample_size=a.sample_size,max_iter=a.max_iter,neighbors=a.neighbors)
    print(json.dumps(m,indent=2))
