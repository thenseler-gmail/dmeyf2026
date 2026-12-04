"""Paso 6: qué columnas llegan rotas en 202006 y cuánto de MAIN depende de ellas.

Sin clase: solo mira las variables del CSV. Compara 202006 con los tres meses
anteriores (la misma referencia que usa el nodo 02 del pipeline):
  - columna rota: todo en cero o faltante en 202006 (>= 99,9 %) y con valores
    en cada mes de referencia (< 99,9 %). Para cada una se marca si cumple
    además la regla de alerta del nodo 02 (>= 95 % ahora y <= 50 % en cada mes
    de referencia, docs/NODO_02_VALIDACION.md:53), que no ve las columnas que ya
    eran mayormente cero;
  - qué columnas de MAIN dependen de cada una, separando las del mes (cambian
    en 202006) de las de historia (lag1, lag2, ...: arrastran el cero a 202007-09);
  - qué parte de la ganancia de los cortes de MAIN cae en ellas, con los 20
    modelos del estático del banco (aproximación: el MAIN de producción se
    entrenó con 201903-10 y sus pesos no están en este repo);
  - qué dice el nodo 02 real: corre `churn_pipeline validar` sobre 202006 con
    el reporte de 202005 como referencia.
No mira 202007 en adelante.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/01_banco_2019/06_revisar_202006.py --guardar-resultados \\
      --release runs/vm_c2-banco/runs/banco_2019_releases/banco-estatico-201903-06-v1
"""
import argparse
import csv
import json
import re
import subprocess
import sys
from pathlib import Path

from comun import AQUI, PLAN_MAIN, REPO, escribir_json, parametros

MES = 202006
REFERENCIA = [202003, 202004, 202005]
TODO_CERO = 0.999
UMBRAL_ROTA, UMBRAL_REF = 0.95, 0.50   # regla del nodo 02


def extraer(dataset, meses, destino):
    destino.mkdir(parents=True, exist_ok=True)
    with dataset.open(encoding='utf-8', newline='') as f:
        enc = f.readline()
        salidas = {m: (destino / f'{m}.csv').open('w', encoding='utf-8', newline='') for m in meses}
        cuentas = dict.fromkeys(meses, 0)
        try:
            for s in salidas.values(): s.write(enc)
            objetivo = {str(m): m for m in meses}
            for linea in f:
                m = objetivo.get(linea.split(',', 2)[1])
                if m is not None:
                    salidas[m].write(linea); cuentas[m] += 1
        finally:
            for s in salidas.values(): s.close()
    if any('clase' in c.lower() for c in enc.strip().split(',')):
        raise ValueError('El dataset trae clase')
    return cuentas


def perfil(destino, meses, columnas):
    import duckdb
    con = duckdb.connect()
    out = {}
    for m in meses:
        con.execute(f"CREATE OR REPLACE VIEW v AS SELECT * FROM read_csv('{destino / f'{m}.csv'}', all_varchar=true, header=true)")
        partes = []
        for c in columnas:
            q = f'TRY_CAST("{c}" AS DOUBLE)'
            partes.append(f'avg(CASE WHEN {q} = 0 THEN 1.0 ELSE 0.0 END), avg(CASE WHEN {q} IS NULL THEN 1.0 ELSE 0.0 END)')
        fila = con.execute('SELECT ' + ', '.join(partes) + ' FROM v').fetchone()
        out[m] = {c: dict(ceros=fila[2 * i], faltantes=fila[2 * i + 1]) for i, c in enumerate(columnas)}
    return out


def dependencias(columnas_plan, raw):
    """Variable(s) original(es) de cada columna de MAIN, por nombre (incluye Master+Visa)."""
    rs = sorted(raw, key=len, reverse=True)
    def deps(c):
        for r in rs:
            if c == r or c.startswith(r + '_'):
                return {r}
        m = re.match(r'^(mvr?)_(.*)$', c)
        out = set()
        if m:
            rest = m.group(2)
            for pre in ('Master_', 'Visa_'):
                if rest.startswith(pre):
                    for r in rs:
                        if r == rest or rest.startswith(r + '_'):
                            return {r}
            for r in rs:
                for pre in ('Master_', 'Visa_'):
                    if r.startswith(pre) and rest.startswith(r[len(pre):]):
                        out.add(r)
        return out
    mapa = {c: deps(c) for c in columnas_plan}
    sin = [c for c, d in mapa.items() if not d]
    if sin:
        raise ValueError(f'Columnas de MAIN sin variable original: {sin[:10]}')
    return mapa


def importancia(release):
    import lightgbm as lgb
    import numpy as np
    m = json.loads((release / 'manifest.json').read_text())
    total = None
    for e in m['models']:
        b = lgb.Booster(model_file=str(release / e['file']))
        g = b.feature_importance(importance_type='gain')
        total = g if total is None else total + g
    nombres = lgb.Booster(model_file=str(release / m['models'][0]['file'])).feature_name()
    total = total / total.sum()
    return dict(zip(nombres, map(float, total))), m['release_id'], m['training_months']


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--release', required=True, type=Path, help='Paquete de modelos para la importancia')
    ap.add_argument('--parametros')
    ap.add_argument('--salida', type=Path, help='Carpeta de trabajo (por defecto runs/revision_202006)')
    ap.add_argument('--guardar-resultados', action='store_true', help='Copiar la tabla por columna a resultados/ (versionable)')
    a = ap.parse_args()
    p = parametros(a.parametros)
    trabajo = (a.salida or REPO / 'runs' / 'revision_202006').resolve()
    plan = json.loads(PLAN_MAIN.read_text(encoding='utf-8'))
    raw = plan['raw_columns']
    meses = REFERENCIA + [MES]

    print('1/4 CSV de', meses, flush=True)
    cuentas = extraer(p['dataset'], meses, trabajo / 'csv')
    print('   ', cuentas, flush=True)

    print('2/4 Perfil de ceros y faltantes', flush=True)
    pf = perfil(trabajo / 'csv', meses, raw)
    rotas, regla02 = [], set()
    for c in raw:
        x = pf[MES][c]['ceros'] + pf[MES][c]['faltantes']
        refs = [pf[m][c]['ceros'] + pf[m][c]['faltantes'] for m in REFERENCIA]
        if x >= TODO_CERO and all(r < TODO_CERO for r in refs):
            rotas.append(c)
        if x >= UMBRAL_ROTA and all(r <= UMBRAL_REF for r in refs):
            regla02.add(c)
    ya_vacias = [c for c in raw if all(pf[m][c]['ceros'] + pf[m][c]['faltantes'] >= TODO_CERO for m in meses)]
    otras_regla02 = sorted(regla02 - set(rotas))

    print('3/4 Columnas de MAIN que dependen de las rotas e importancia', flush=True)
    mapa = dependencias(plan['columns'], raw)
    imp, rel_id, rel_meses = importancia(a.release.resolve())
    lag = re.compile(r'_lag\d+$')
    filas, tot_mes, tot_hist = [], 0.0, 0.0
    dep_mes_all, dep_hist_all = set(), set()
    for c in rotas:
        dep = [f for f, d in mapa.items() if c in d]
        del_mes = [f for f in dep if not lag.search(f)]
        de_hist = [f for f in dep if f != c]
        dep_mes_all.update(del_mes); dep_hist_all.update(de_hist)
        filas.append(dict(columna=c,
            ceros_202006=round(pf[MES][c]['ceros'], 4), faltantes_202006=round(pf[MES][c]['faltantes'], 4),
            **{f'ceros_{m}': round(pf[m][c]['ceros'], 4) for m in REFERENCIA},
            ceros_max_referencia=round(max(pf[m][c]['ceros'] + pf[m][c]['faltantes'] for m in REFERENCIA), 4),
            cumple_regla_nodo02=c in regla02,
            rota_en_2019=[int(m) for m, cs in plan['broken_masks'].items() if c in cs],
            columnas_main=len(dep), columnas_del_mes=len(del_mes), columnas_de_historia=len(de_hist),
            importancia_pct=round(100 * sum(imp.get(f, 0) for f in dep), 3)))
    imp_mes = 100 * sum(imp.get(f, 0) for f in dep_mes_all)
    imp_hist = 100 * sum(imp.get(f, 0) for f in dep_hist_all)
    imp_total = 100 * sum(imp.get(f, 0) for f in dep_mes_all | dep_hist_all)
    top = sorted(((f, 100 * imp.get(f, 0)) for f in dep_mes_all | dep_hist_all), key=lambda kv: -kv[1])[:15]

    print('4/4 Nodo 02 real sobre 202006 (referencia: reporte de 202005)', flush=True)
    rep5, rep6 = trabajo / 'validacion_202005.json', trabajo / 'validacion_202006.json'
    for m, rep, extra in ((202005, rep5, []), (MES, rep6, ['--reference', rep5])):
        r = subprocess.run([sys.executable, '-m', 'churn_pipeline', 'validar', str(trabajo / 'csv' / f'{m}.csv'),
                            '--schema', str(REPO / 'config' / 'validation.json'), '--report', str(rep), *map(str, extra)],
                           cwd=REPO, capture_output=True, text=True)
        if not rep.exists():
            raise RuntimeError(f'validar {m} no dejó reporte:\n{r.stderr[-2000:]}')
    v6 = json.loads(rep6.read_text())
    avisos = [dict(code=i.get('code'), severity=i.get('severity'), column=i.get('column'), count=i.get('count'))
              for i in v6.get('issues', [])]
    col_avisadas = sorted({i['column'] for i in avisos if i['column']})

    resumen = dict(mes=MES, referencia=REFERENCIA, filas=cuentas,
        regla=f'todo en cero o faltante en {MES} (>= {TODO_CERO:.1%}) y con valores en cada mes de referencia',
        columnas_rotas=len(rotas), rotas=rotas, rotas_que_cumplen_regla_nodo02=sum(c in regla02 for c in rotas),
        otras_que_cumplen_regla_nodo02=otras_regla02, vacias_tambien_antes=ya_vacias,
        columnas_main_del_mes=len(dep_mes_all), columnas_main_de_historia=len(dep_hist_all),
        importancia_pct_del_mes=round(imp_mes, 2), importancia_pct_de_historia=round(imp_hist, 2),
        importancia_pct_total=round(imp_total, 2), importancia_de=dict(release=rel_id, meses=rel_meses),
        top_columnas_main=[dict(columna=f, importancia_pct=round(v, 3)) for f, v in top],
        nodo02=dict(status=v6.get('status'), avisos=avisos, rotas_avisadas=sorted(set(col_avisadas) & set(rotas)),
                    rotas_sin_aviso=sorted(set(rotas) - set(col_avisadas))),
        por_columna=filas)
    escribir_json(trabajo / 'revision_202006.json', resumen)
    res = trabajo / 'revision_202006.csv'
    with res.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]) if filas else ['columna'])
        w.writeheader()
        for fila in sorted(filas, key=lambda r: -r['importancia_pct']):
            w.writerow({k: (json.dumps(v) if isinstance(v, list) else v) for k, v in fila.items()})

    print(json.dumps({k: v for k, v in resumen.items() if k not in ('por_columna', 'rotas', 'nodo02', 'top_columnas_main')}, ensure_ascii=False, indent=1))
    print('Nodo 02:', v6.get('status'), '| rotas avisadas:', len(resumen['nodo02']['rotas_avisadas']), 'de', len(rotas),
          '| sin aviso:', len(resumen['nodo02']['rotas_sin_aviso']))
    print('Códigos de aviso:', sorted({(i['code'], i['severity']) for i in avisos}))
    print('Columnas rotas, por importancia:')
    for fila in sorted(filas, key=lambda r: -r['importancia_pct']):
        aviso = 'avisa' if fila['columna'] in resumen['nodo02']['rotas_avisadas'] else 'SIN AVISO'
        print(f"  {fila['columna']:<34} {fila['importancia_pct']:>6.3f} %  {fila['columnas_main']:>2} col. MAIN  ceros máx. ref. {fila['ceros_max_referencia']:.2f} -> 1.00  nodo 02: {aviso:<9} rota en 2019: {fila['rota_en_2019']}")
    if a.guardar_resultados:
        destino = AQUI / 'resultados' / 'revision_202006.csv'
        destino.parent.mkdir(exist_ok=True)
        destino.write_bytes(res.read_bytes())
        res = destino
    print(f'Guardado en {trabajo / "revision_202006.json"} y {res}')


if __name__ == '__main__':
    main()
