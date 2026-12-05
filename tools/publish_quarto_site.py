"""Refresh presentation only from aggregate HTML, without running the monthly pipeline."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import re
import uuid

from churn_pipeline.dashboard_publication import configure,publish_web,render_presentation
from churn_pipeline.reception import FileLock
from churn_pipeline.releases import digest


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--source',type=Path,required=True)
    p.add_argument('--quarto',default='quarto')
    args=p.parse_args();project=Path(__file__).resolve().parents[1];root=args.root.resolve()
    html=(args.source/'data_science.html').read_text(encoding='utf-8')
    match=re.search(r'const DATA=(.*?), MODE=',html,re.S)
    if not match:raise ValueError('Use standalone aggregate HTML as source')
    data=json.loads(match[1]);month=data['default_month']
    if month not in data['months']:raise ValueError('Invalid snapshot month')
    settings=configure(dict(format='quarto',builder=str(project/'tools/build_quarto_dashboards.py'),
        template=str(project/'templates/quarto'),executable=args.quarto),project)
    with FileLock(root/'state/operation.lock').hold():
        bundle=root/'artifacts/publications'/('web-'+str(month)+'-'+uuid.uuid4().hex)
        bundle.mkdir(parents=True)
        artifacts,result=render_presentation(args.source.resolve(),bundle,settings,60)
        receipt=dict(status='PRESENTATION_REFRESH_ONLY',month=month,artifacts=artifacts,
            at=datetime.now(timezone.utc).isoformat(),source_sha256={n:digest(args.source/(n+'.html')) for n in ('negocio','data_science')},
            presentation=result,campaign_recomputed=False)
        path=bundle/'receipt.json';path.write_text(json.dumps(receipt,indent=2),encoding='utf-8')
        publish_web(root,path)
        print(json.dumps(dict(status=receipt['status'],month=month,receipt=str(path),campaign_recomputed=False)))


if __name__=='__main__':main()
