"""Generate the optional temporary PAQ macro; baseline migrations stay immutable."""
from pathlib import Path
import json,hashlib

def generate(root):
    plan=json.loads((root/'config/features_paq_main.json').read_text())
    original=(root/'src/churn_pipeline/sql/duckdb/012_narrow_rank_paq.sql').read_text()
    head,rest=original.split('clean AS MATERIALIZED (\n',1)
    clean,tail=rest.split('\n),\nmv_base AS MATERIALIZED (',1)
    condition=clean.split('\nFROM core.clientes_mes WHERE ',1)[1]
    projection='SELECT foto_mes,numero_de_cliente,'+','.join('CAST("'+c+'" AS DOUBLE) AS "'+c+'"' for c in plan['raw_columns'])
    head=head.replace('CREATE OR REPLACE MACRO features.paq_main_v1','CREATE OR REPLACE TEMP MACRO paq_main_ridge_v1')
    sql=head+'clean AS MATERIALIZED (\n'+projection+'\nFROM _ridge_values WHERE '+condition+'\n),\nmv_base AS MATERIALIZED ('+tail
    return sql

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--check',action='store_true');a=p.parse_args()
    root=Path(__file__).resolve().parents[1];dest=root/'src/churn_pipeline/sql/duckdb/features_paq_main_imputed.sql';sql=generate(root)
    if a.check:
        if dest.read_text()!=sql:raise SystemExit('Generated Ridge SQL differs')
    else:dest.write_text(sql,encoding='utf-8')
    print('Ridge PAQ SQL: original 1653 expressions, cleaned/imputed input relation')
