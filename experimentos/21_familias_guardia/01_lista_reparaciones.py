"""Etapa 21, paso 1: qué repara la regla de familias en el banco de 2019, antes de la VM.

Para un escenario (rota o limpia), con los CSV sin reparar:
  1. carga 201901-10 en una base con `churn_pipeline cargar` y la copia: base A y base B;
  2. corre la guardia mes por mes en las dos (201907 con los rangos sin 201907, como el
     banco; 201908-10 con config/guard_ranges.csv):
       A sin familias: lo que hace hoy tp3-pipeline (etapa 12);
       B con config/guard_families.json: la regla de la etapa 21;
  3. controla que A repare lo mismo que la etapa 09/12 (09_reparar_ceros/esperado.json) y que
     A y B marquen las mismas columnas (la regla cambia qué se repara, no qué se detecta);
  4. informa qué repara B de más, mes por mes, qué familias se movieron juntas, las filas de
     core.clientes_mes que cambian entre A y B, y, con el manifiesto de la etapa 04 (solo en
     la rota), cuántas roturas quedan marcadas y reparadas por tipo y cuántas reparaciones son
     falsas (columnas que no se rompieron ese mes).

Si en la limpia B no repara nada de más, su base queda idéntica a la de A celda por celda:
el escenario limpio da 0 por construcción y la VM corre solo la rota.

El código que corre es el de este checkout (PYTHONPATH=src), no el que tenga instalado el venv.
Las bases van a una carpeta de trabajo que se borra al terminar (unos 6 GB por escenario).
Escribe resultados/lista_reparaciones_<escenario>.json.

Uso (desde la raíz del repo; unos 5 minutos por escenario en la Mac):
  PYTHONPATH=src <venv>/bin/python experimentos/21_familias_guardia/01_lista_reparaciones.py --escenario rota --runs <carpeta runs>
  PYTHONPATH=src <venv>/bin/python experimentos/21_familias_guardia/01_lista_reparaciones.py --escenario limpia --runs <carpeta runs>
`--muestra K` usa solo los clientes con numero_de_cliente múltiplo de K (prueba rápida; no
compara con la etapa 09 ni escribe en resultados/).
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
REPO = AQUI.parents[1]
CONFIG = REPO / 'config'
ETAPA_09 = AQUI.parent / '09_reparar_ceros'
RANGOS_201907 = AQUI.parent / '12_integrar_guardia' / 'rangos_sin_201907.csv'
MESES = [201901, 201902, 201903, 201904, 201905, 201906, 201907, 201908, 201909, 201910]
HISTORIA_GUARDADA = 201907
NUEVOS = [201908, 201909, 201910]
CARPETAS = dict(rota='banco_2019_csv_roto', limpia='banco_2019_csv')

sys.path.insert(0, str(REPO / 'src'))
from churn_pipeline import guard as G  # noqa: E402  (el de este checkout)


def cli(*args):
    env = dict(os.environ, PYTHONPATH=str(REPO / 'src') + os.pathsep + os.environ.get('PYTHONPATH', ''))
    r = subprocess.run([sys.executable, '-m', 'churn_pipeline', *map(str, args)], cwd=REPO,
                       capture_output=True, text=True, env=env)
    if r.returncode != 0:
        raise RuntimeError(f'churn_pipeline {args[0]} falló:\n{r.stderr[-3000:]}')
    return r.stdout


def muestrear(origen, destino, k):
    """CSV con los clientes múltiplos de k, texto intacto (solo para la prueba rápida)."""
    import duckdb
    destino.mkdir(parents=True)
    con = duckdb.connect()
    for m in MESES:
        src, dst = str(origen / f'{m}.csv').replace("'", "''"), str(destino / f'{m}.csv').replace("'", "''")
        con.execute(f"COPY (SELECT * FROM read_csv('{src}', header=true, all_varchar=true) "
                    f"WHERE CAST(numero_de_cliente AS BIGINT) % {int(k)} = 0) TO '{dst}' (HEADER, DELIMITER ',')")
    con.close()


def cargar(root, carpeta):
    cli('inicializar-bd', '--root', root)
    for m in MESES:
        cli('cargar', carpeta / f'{m}.csv', '--root', root, '--engine', 'duckdb', '--schema', CONFIG / 'validation.json')


def correr_guardia(db, familias):
    cfg = json.loads((CONFIG / 'e2e_trial.json').read_text(encoding='utf-8'))
    g = cfg['guard']
    fam = dict(families_path=CONFIG / g['families'], families_sha=g['families_sha256']) if familias else {}
    mascaras = G.plan_masks(CONFIG / 'features_paq_main.json')
    reportes = {HISTORIA_GUARDADA: G.run_guard(db, HISTORIA_GUARDADA, RANGOS_201907, mascaras, **fam)}
    for m in NUEVOS:
        reportes[m] = G.run_guard(db, m, CONFIG / g['ranges'], mascaras, expected_sha=g['ranges_sha256'], **fam)
    return reportes


def filas_distintas(a, b):
    import duckdb
    con = duckdb.connect()
    try:
        con.execute(f"ATTACH '{a}' AS a (READ_ONLY)")
        con.execute(f"ATTACH '{b}' AS b (READ_ONLY)")
        por_mes = con.execute('SELECT foto_mes, count(*) FROM (SELECT * FROM b.core.clientes_mes EXCEPT ALL '
                              'SELECT * FROM a.core.clientes_mes) GROUP BY 1 ORDER BY 1').fetchall()
    finally:
        con.close()
    return {str(m): n for m, n in por_mes}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--escenario', choices=('rota', 'limpia'), required=True)
    ap.add_argument('--runs', type=Path, default=REPO / 'runs', help='Carpeta runs/ con los CSV del banco')
    ap.add_argument('--trabajo', type=Path, help='Carpeta de trabajo (por defecto, runs/etapa_21_lista/<escenario> de este checkout)')
    ap.add_argument('--muestra', type=int, help='Prueba rápida con los clientes múltiplos de K')
    ap.add_argument('--conservar', action='store_true', help='No borrar las bases al terminar')
    a = ap.parse_args()
    t0 = time.monotonic()
    runs = a.runs.resolve()
    carpeta = runs / CARPETAS[a.escenario]
    trabajo = (a.trabajo or REPO / 'runs' / 'etapa_21_lista' / a.escenario).resolve()
    if trabajo.exists():
        raise SystemExit(f'Ya existe {trabajo}: borrarla para empezar de cero')
    problemas = []

    if a.muestra:
        print(f'0/4 Muestra: clientes múltiplos de {a.muestra}', flush=True)
        muestrear(carpeta, trabajo / 'csv_muestra', a.muestra)
        carpeta = trabajo / 'csv_muestra'

    print('1/4 Carga de 201901-10 y copia de la base', flush=True)
    base_a, base_b = trabajo / 'sin_familias', trabajo / 'con_familias'
    cargar(base_a, carpeta)
    shutil.copytree(base_a, base_b)
    db_a, db_b = base_a / 'state' / 'churn.duckdb', base_b / 'state' / 'churn.duckdb'

    print('2/4 Guardia sin familias (hoy) y con familias (etapa 21)', flush=True)
    rep_a, rep_b = correr_guardia(db_a, False), correr_guardia(db_b, True)

    print('3/4 Controles', flush=True)
    lista_a = [f'{m} {c} {r["reference"]}' for m in rep_a for c, r in sorted(rep_a[m]['repaired'].items())]
    if not a.muestra:
        esperado = json.loads((ETAPA_09 / 'esperado.json').read_text(encoding='utf-8'))['escenarios'][a.escenario]['reparaciones']
        if lista_a != esperado:
            problemas.append(f'Sin familias, la guardia no repara lo de la etapa 09/12: solo ahora {sorted(set(lista_a) - set(esperado))}, '
                             f'solo antes {sorted(set(esperado) - set(lista_a))}')
    for m in rep_a:
        if sorted(rep_a[m]['marks']) != sorted(rep_b[m]['marks']):
            problemas.append(f'{m}: las marcas cambian con las familias')
        nuevas_ceros = {c for c, r in rep_b[m]['repaired'].items() if r.get('rule') != 'familia'}
        if nuevas_ceros != set(rep_a[m]['repaired']):
            problemas.append(f'{m}: la reparación de ceros cambia con las familias')

    print('4/4 Qué repara la regla y contra qué roturas', flush=True)
    familia_de, _ = G.load_families(CONFIG / 'guard_families.json')
    roturas = {}
    if a.escenario == 'rota':
        manifiesto = json.loads((runs / CARPETAS['rota'] / 'manifiesto_roturas.json').read_text(encoding='utf-8'))
        roturas = {(r['mes'], r['columna']): r for r in manifiesto['roturas']}
    por_mes = {}
    for m, r in rep_b.items():
        por_familia = {c: v for c, v in r['repaired'].items() if v.get('rule') == 'familia'}
        por_mes[str(m)] = dict(
            marcadas=len(r['marks']),
            reparadas_ceros=sorted(c for c, v in r['repaired'].items() if v.get('rule') != 'familia'),
            reparadas_familia={c: dict(familia=familia_de[c], tipos=r['marks'][c]['types'], referencia=v['reference'],
                                       clientes=v['with_reference'], rota_a_proposito=(m, c) in roturas)
                               for c, v in sorted(por_familia.items())},
            movidas_con_su_familia={c: dict(familia=familia_de[c], tipos=r['marks'][c]['types'],
                                            rota_a_proposito=(m, c) in roturas)
                                    for c in r['family_moved_not_repaired']},
            marcadas_sin_reparar={c: r['marks'][c]['types'] for c in sorted(r['marks'])
                                  if c not in r['repaired'] and c not in r['family_moved_not_repaired']},
            segundos=r['seconds'])
    resumen_roturas = {}
    for (m, c), x in sorted(roturas.items()):
        if m not in rep_b:
            continue
        marca = rep_b[m]['marks'].get(c)
        estado = ('sin marcar' if marca is None else
                  'reparada (ceros)' if c in rep_b[m]['repaired'] and rep_b[m]['repaired'][c].get('rule') != 'familia' else
                  'reparada (familia)' if c in rep_b[m]['repaired'] else
                  'movida con su familia' if c in rep_b[m]['family_moved_not_repaired'] else 'marcada sin reparar')
        resumen_roturas[f'{m} {c}'] = dict(tipo=x['tipo'], importancia_pct=x.get('importancia_pct'), familia=familia_de.get(c),
                                           alarmas=None if marca is None else marca['alarms'], estado=estado)
    falsas = [f'{m} {c}' for m, v in por_mes.items() for c, d in v['reparadas_familia'].items() if not d['rota_a_proposito']]
    distintas = filas_distintas(db_a, db_b)
    salida = dict(
        escenario=a.escenario, muestra=a.muestra, ok=not problemas, problemas=problemas,
        reparaciones_sin_familias=lista_a,
        reparaciones_familia=[f'{m} {c}' for m, v in por_mes.items() for c in v['reparadas_familia']],
        reparaciones_familia_falsas=falsas,
        movidas_con_su_familia=[f'{m} {c}' for m, v in por_mes.items() for c in v['movidas_con_su_familia']],
        filas_distintas_por_mes=distintas,
        limpio_identico=a.escenario == 'limpia' and not distintas,
        roturas_del_escenario=resumen_roturas, por_mes=por_mes,
        segundos=round(time.monotonic() - t0, 1))
    if not a.muestra:
        destino = AQUI / 'resultados' / f'lista_reparaciones_{a.escenario}.json'
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(json.dumps(salida, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    if not a.conservar:
        shutil.rmtree(trabajo)
    print(json.dumps({k: salida[k] for k in ('escenario', 'ok', 'problemas', 'reparaciones_familia', 'reparaciones_familia_falsas',
                                             'movidas_con_su_familia', 'filas_distintas_por_mes', 'segundos')},
                     indent=2, ensure_ascii=False))
    if roturas:
        for k, v in resumen_roturas.items():
            print(f'  {k}: {v["tipo"]} → {v["estado"]}')
    return 0 if not problemas else 1


if __name__ == '__main__':
    raise SystemExit(main())
