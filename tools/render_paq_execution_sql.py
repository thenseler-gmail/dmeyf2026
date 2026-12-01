"""Reproduce execution-only PAQ migrations. Never overwrite an installed catalog."""
import argparse
from pathlib import Path
import re


def generate(source):
    materialized=source.replace('CREATE MACRO features.paq_main_v1','CREATE OR REPLACE MACRO features.paq_main_v1')
    for name in ('clean','mv_base','mv','history','inputs'):
        materialized=materialized.replace(name+' AS (\nSELECT',name+' AS MATERIALIZED (\nSELECT')
    materialized=materialized.replace('-- MAIN feature recipe;', '-- Explicit CTE materialization prevents macro expression expansion; formulas unchanged.\n-- MAIN feature recipe;')
    prefix,tail=materialized.rsplit('\nSELECT numero_de_cliente,\n',1)
    features,suffix=tail.rsplit('\nFROM inputs ORDER BY numero_de_cliente',1)
    ctes=[]; selections=[]; joins=[]
    for line in features.splitlines():
        line=line.strip().removesuffix(',')
        match=re.fullmatch(r'(.+) AS "([^"]+)"',line)
        if not match: raise ValueError('Unexpected feature expression')
        expression,name=match.groups()
        if ' OVER' in expression:
            i=len(ctes); cte=f'narrow_rank_{i:03d}'; value=f'rank_value_{i:03d}'
            columns=sorted(set(re.findall(r'"([^"]+)"',expression)))
            if len(columns)!=1: raise ValueError('Expected one rank input')
            projection='numero_de_cliente,'+','.join('"'+c+'"' for c in columns)
            ctes.append(f'{cte} AS MATERIALIZED (\nSELECT numero_de_cliente,{expression} AS "{value}"\nFROM (SELECT {projection} FROM inputs) narrow\n)')
            selections.append(f'"{value}" AS "{name}"'); joins.append(f'LEFT JOIN {cte} USING(numero_de_cliente)')
        else: selections.append(line)
    if len(ctes)!=90 or len(selections)!=1653: raise ValueError('Unexpected feature counts')
    narrow=prefix+',\n'+',\n'.join(ctes)+'\nSELECT numero_de_cliente,\n    '+',\n    '.join(selections)+'\nFROM inputs\n'+'\n'.join(joins)+'\nORDER BY numero_de_cliente'+suffix
    narrow=narrow.replace('-- Explicit CTE materialization prevents macro expression expansion; formulas unchanged.',
                          '-- Compute 90 rank features on narrow customer/value inputs; expressions and float32 semantics unchanged.')
    return {'011_materialized_paq.sql':materialized,'012_narrow_rank_paq.sql':narrow}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check',action='store_true')
    mode.add_argument('--out-dir',type=Path)
    a=p.parse_args();root=Path(__file__).resolve().parents[1]
    catalog=root/'src/churn_pipeline/sql/duckdb'
    result=generate((catalog/'008_features_paq_main.sql').read_text(encoding='utf-8'))
    if a.check:
        for name,sql in result.items():
            if (catalog/name).read_text(encoding='utf-8')!=sql: raise ValueError('Generated SQL differs: '+name)
        print('Verified: 1653 unchanged feature expressions; 90 narrow rank inputs')
    else:
        target=a.out_dir.resolve()
        if target.is_relative_to(root/'src'): p.error('Use a draft directory outside src; review migrations separately')
        target.mkdir(parents=True,exist_ok=True)
        for name,sql in result.items():
            with (target/name).open('x',encoding='utf-8',newline='\n') as output: output.write(sql)


if __name__=='__main__': main()
