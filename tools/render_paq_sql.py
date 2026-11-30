"""Compile the frozen MAIN PAQ recipe to a persistent DuckDB table macro."""

import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
path = root / 'config/features_paq_main.json'
p = json.loads(path.read_text(encoding='utf-8'))
raw, curated = p['raw_columns'], p['curated']
q = lambda name: '"' + name.replace('"', '""') + '"'
f32 = lambda expr: 'util.f32_v1(' + expr + ')'
non_magnitudes = ['active_quarter','cliente_vip','internet','cdescubierto_preacordado','tcallcenter','thomebanking','tmobile_app','ccajas_transacciones',
                  'tcuentas','Visa_status','Master_status','Visa_delinquency','Master_delinquency','cliente_edad','cliente_antiguedad']
non_magnitudes += [f'{card}_{name}' for card in ('Visa','Master') for name in ('Fvencimiento','Finiciomora','fultimo_cierre','fechaalta')]
magnitudes = [v for v in raw if v not in non_magnitudes]
assert len(magnitudes) == 129
sums = ['mfinanciacion_limite','msaldototal','msaldopesos','msaldodolares','mconsumospesos','mconsumosdolares',
        'mlimitecompra','madelantopesos','madelantodolares','mpagado','mpagospesos','mpagosdolares','mconsumototal','cconsumos','cadelantosefectivo','mpagominimo']
mins, maxs = ['Fvencimiento','Finiciomora'], ['fultimo_cierre','fechaalta']
ratios = [('mvr_Master_mlimitecompra','Master_mlimitecompra','mv_mlimitecompra'),('mvr_Visa_mlimitecompra','Visa_mlimitecompra','mv_mlimitecompra')]
for name, numerator, denominator in [
    ('msaldototal','msaldototal','mlimitecompra'),('msaldopesos','msaldopesos','mlimitecompra'),('msaldopesos2','msaldopesos','msaldototal'),
    ('msaldodolares','msaldodolares','mlimitecompra'),('msaldodolares2','msaldodolares','msaldototal'),
    *[(name,name,'mlimitecompra') for name in ('mconsumospesos','mconsumosdolares','madelantopesos','madelantodolares','mpagado','mpagospesos','mpagosdolares','mconsumototal','mpagominimo')]]:
    ratios.append(('mvr_'+name,'mv_'+numerator,'mv_'+denominator))

def case(condition, value):
    return f'CASE WHEN {condition} THEN {value} ELSE NULL END'
def add_cte(name, expressions, source):
    ctes.append(name + ' AS (\nSELECT\n    ' + ',\n    '.join(expressions) + '\nFROM ' + source + '\n)')
def month(lag):
    return "CAST(strftime(strptime(CAST(p_month AS VARCHAR),'%Y%m') - INTERVAL '"+str(lag)+" month','%Y%m') AS INTEGER)"
def masks(column, extra=False):
    values = [m for m, columns in p['broken_masks'].items() if column in columns]
    if extra and column == p['extra_mv_mask'][0]:
        values.append(str(p['extra_mv_mask'][1]))
    return values

ctes = []
clean = ['foto_mes','numero_de_cliente']
for v in raw:
    expr = f32(q(v))
    if masks(v):
        expr = f"CASE WHEN foto_mes IN ({','.join(masks(v))}) THEN NULL ELSE {expr} END"
    clean.append(expr+' AS '+q(v))
add_cte('clean', clean, f'core.clientes_mes WHERE foto_mes BETWEEN {month(9)} AND CAST(p_month AS INTEGER)')

ms, vs = q('Master_status'), q('Visa_status')
s = dict(zip([f'mv_status{i:02d}' for i in range(1,8)],
             [f'greatest({ms},{vs})',f'{ms}+{vs}',f'greatest(coalesce({ms},10),coalesce({vs},10))',
              f'coalesce({ms},10)+coalesce({vs},10)',f'coalesce({ms},10)+100*coalesce({vs},10)',
              f'coalesce({vs},{ms},10)',f'coalesce({ms},{vs},10)']))
for stem in sums + mins + maxs:
    a,b = q('Master_'+stem),q('Visa_'+stem)
    expr = f'coalesce({a},0)+coalesce({b},0)' if stem in sums else f'{"least" if stem in mins else "greatest"}({a},{b})'
    broken = sorted(set(masks('Master_'+stem, True)+masks('Visa_'+stem, True)))
    if broken:
        expr = f"CASE WHEN foto_mes IN ({','.join(broken)}) THEN NULL ELSE {expr} END"
    s['mv_'+stem] = expr
add_cte('mv_base', ['*']+[expr+' AS '+q(name) for name,expr in s.items()], 'clean')
mv_names = [*s, *[name for name,_,_ in ratios]]
add_cte('mv', ['foto_mes','numero_de_cliente']+[f32(q(name))+' AS '+q(name) for name in s]+
        [f32(case(f'abs({q(den)})>1e-12',f'{q(num)}/{q(den)}'))+' AS '+q(name) for name,num,den in ratios], 'mv_base')

history = ['c.numero_de_cliente']
for lag in range(10):
    needed = raw if lag <= 2 else curated
    for v in needed:
        history.append(f'h{lag}.{q(v)} AS '+q(f'h{lag}_{v}'))
for lag in range(3):
    history += [f'm{lag}.{q(v)} AS '+q(f'm{lag}_{v}') for v in mv_names]
joins = 'clean c\n' + '\n'.join(f'LEFT JOIN clean h{k} ON h{k}.numero_de_cliente=c.numero_de_cliente AND h{k}.foto_mes={month(k)}' for k in range(10))
joins += '\n' + '\n'.join(f'LEFT JOIN mv m{k} ON m{k}.numero_de_cliente=c.numero_de_cliente AND m{k}.foto_mes={month(k)}' for k in range(3))
joins += '\nWHERE c.foto_mes=CAST(p_month AS INTEGER)'
add_cte('history', history, joins)

H = lambda v,k: q(f'h{k}_{v}')
M = lambda v,k: q(f'm{k}_{v}')
def stats(values):
    n = '('+'+'.join(f'CAST({x} IS NOT NULL AS INTEGER)' for x in values)+')'
    mean = '('+'+'.join(f'coalesce({x},0)' for x in values)+f')/NULLIF({n},0)'
    var = '('+'+'.join(f'CASE WHEN {x} IS NULL THEN 0 ELSE pow({x}-({mean}),2) END' for x in values)+f')/NULLIF({n},0)'
    return n, mean, f'sqrt({var})', 'greatest('+','.join(values)+')'

blocks = {name: [] for name in ('AC','CURADA','ACH_V','ACH_Q','ACH_T','ACH_Z','MVH','R')}
def feature(block, name, expr):
    blocks[block].append((name, f32(expr)))

for v in raw:
    feature('AC',v,H(v,0))
for k in (1,2):
    for op in ('lag','delta'):
        for v in raw:
            feature('AC', f'{v}_{op}{k}', H(v,k) if op=='lag' else f'{H(v,0)}-{H(v,k)}')

intermediate = ['*']
cur_expr = {}
for v in curated:
    a,b,c,d = [H(v,k) for k in range(4)]
    n,mean,std,maximum = stats([H(v,k) for k in range(1,5)])
    ratio = f32(case(f'abs(({a}+{b}+{c})/3)>1e-12', f'{a}/(({a}+{b}+{c})/3)'))
    intermediate += [ratio+' AS '+q(v+'_ratio3'), f'({a}-{b}) AS '+q(v+'_diff1'),f'({a}-{c}) AS '+q(v+'_diff2')]
    cur_expr[v,'ratio3'] = q(v+'_ratio3')
    cur_expr[v,'z4'] = case(f'{n}>=2 AND {a} IS NOT NULL AND ({std})>1e-12', f'({a}-({mean}))/({std})')
    cur_expr[v,'relmax4'] = case(f'{n}>=2 AND {a} IS NOT NULL AND {maximum}>1e-12', f'{a}/{maximum}')
    r = q(v+'_ratio3')
    cur_expr[v,'mes_ratio3'] = case(f'{r} IS NOT NULL', f'(rank() OVER(ORDER BY {r} NULLS LAST)+(count(*) OVER(PARTITION BY {r})-1)/2.0)/NULLIF(count({r}) OVER(),0)')
    differences = [f'({a}-{b})',f'({b}-{c})',f'({c}-{d})']
    dn,dm,ds,dmax = stats(differences)
    average = f'({a}+{b}+{c})/3'
    st3 = f'sqrt((pow({a}-({average}),2)+pow({b}-({average}),2)+pow({c}-({average}),2))/3)'
    feature('ACH_V',v+'_std3', st3)
    feature('ACH_V',v+'_dstd3',case(f'{dn}>=2',ds))
    feature('ACH_Q',v+'_q4',f'({a}+{b})/2-({c}+{d})/2')
    feature('ACH_Q',v+'_peor3',case(f'{dn}>=2','least('+','.join(differences)+')'))
    feature('ACH_Q',v+'_caidas3',case(f'{dn}>=2','+'.join(f'CASE WHEN {x}<0 THEN 1 ELSE 0 END' for x in differences)))
    tn,tm,ts,tmax = stats([H(v,k) for k in range(1,10)])
    enough = f'{tn}>=2 AND {a} IS NOT NULL'
    feature('ACH_T',v+'_relmaxT',case(enough+f' AND {tmax}>1e-12', f'{a}/{tmax}'))
    feature('ACH_T',v+'_relmediaT',case(enough+f' AND abs({tm})>1e-12', f'{a}/({tm})'))
    allmax = 'greatest('+','.join(H(v,k) for k in range(10))+')'
    argmax = 'CASE '+' '.join(f'WHEN {H(v,k)}={allmax} THEN {k}' for k in range(10))+' ELSE NULL END'
    feature('ACH_T',v+'_desdemaxT',case(enough,argmax))
    for k in (1,2):
        x=q(v+f'_diff{k}')
        sign=f'CASE WHEN {x}>0 THEN 1 WHEN {x}<0 THEN -1 WHEN {x}=0 THEN 0 ELSE NULL END'
        rank=f'(rank() OVER(PARTITION BY {sign} ORDER BY abs({x}) NULLS LAST)+(count(*) OVER(PARTITION BY {sign},abs({x}))-1)/2.0)/count(*) OVER(PARTITION BY {sign})'
        expr=f'CASE WHEN {x}>0 THEN {rank} WHEN {x}<0 THEN -({rank}) WHEN {x}=0 THEN 0 ELSE NULL END'
        feature('ACH_Z',v+f'_zc{k}',expr)
add_cte('inputs',intermediate,'history')
for op in ('ratio3','z4','relmax4','mes_ratio3'):
    for v in curated:
        feature('CURADA',v+'_'+op,cur_expr[v,op])
for v in mv_names:
    feature('MVH',v,M(v,0))
for k in (1,2):
    for op in ('lag','delta'):
        for v in mv_names:
            feature('MVH',v+f'_{op}{k}',M(v,k) if op=='lag' else f'{M(v,0)}-{M(v,k)}')
for k in (1,2):
    for v in magnitudes:
        a,b=H(v,0),H(v,k)
        den=f'(abs({a})+abs({b}))'
        feature('R',v+f'_rel_sim{k}',f'CASE WHEN {a} IS NULL OR {b} IS NULL THEN NULL WHEN {den}=0 THEN 0 ELSE ({a}-{b})/{den} END')

ordered = [entry for block in blocks.values() for entry in block]
columns = [name for name,_ in ordered]
assert len(columns)==1653 and len(set(columns))==1653
p['columns'] = columns
path.write_text(json.dumps(p,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
sha = hashlib.sha256(json.dumps(p,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
body = 'WITH\n'+',\n'.join(ctes)+'\nSELECT numero_de_cliente,\n    '+',\n    '.join(expr+' AS '+q(name) for name,expr in ordered)+'\nFROM inputs ORDER BY numero_de_cliente'
sql = f'-- plan_sha256: {sha}\n-- MAIN feature recipe; source commit {p["source_commit"]}\nCREATE MACRO features.paq_main_v1(p_month) AS TABLE (\n'+body+'\n);\n'
target = root / 'src/churn_pipeline/sql/duckdb/008_features_paq_main.sql'
target.parent.mkdir(parents=True,exist_ok=True)
target.write_text(sql,encoding='utf-8',newline='\n')
print('PAQ SQL generated:',len(columns),'features;',len(sql),'characters')
