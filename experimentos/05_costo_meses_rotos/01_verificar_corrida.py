"""Etapa 05, paso 1: controles de la corrida del banco con los meses rotos.

Corta con error (la comparación no vale) si:
  1. los CSV rotos de la VM no son los de la Mac (sha256 de esperado.json);
  2. la base limpia no es la de la fase B: su oficial tiene que publicar
     215,05 / 268,95 / 300,85 M;
  3. el refresco de 201908 no reproduce la fase A. Entrena con 201903-06, que no
     están rotos: sus modelos tienen que ser idénticos (mismo hash, semilla por
     semilla) a refresco-4m-201908. Así se comprueba que el código actual de
     tp3-pipeline reentrena igual que el de la fase B.

Informa, sin cortar (son resultados):
  - si algún mes no se publicó (el pipeline se frenó);
  - por mes: de dónde salió el modelo del refresco (reentrenado o respaldo), con
    qué meses, cuánto tardó, y si el mes entró en 900 s;
  - las advertencias del nodo 02 (validación del CSV) de cada mes.

Escribe resultados/corrida.json.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/05_costo_meses_rotos/01_verificar_corrida.py
"""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
BANCO = AQUI.parent / '01_banco_2019'
sys.path.insert(0, str(BANCO))
from comun import escribir_json, parametros, sha256  # noqa: E402

PARAMETROS_ROTO = AQUI.parent / '04_meses_rotos' / 'parametros_roto.json'


def modulo(nombre, archivo):
    spec = importlib.util.spec_from_file_location(nombre, BANCO / archivo)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def ganancias(ev, runtime, p):
    """Ganancia de lo publicado, por mes y estrategia: {(mes, estrategia): (ganancia, envíos, paquete)}."""
    import numpy as np
    publicado, _, release = ev.publicado(runtime)
    y = ev.clase(p, p['meses_nuevos'])
    acierto, otro = ev.cargar_economia()
    out = {}
    for (mes, est), (ids, _, enviar) in publicado.items():
        clase = np.array([y[mes].get(int(i), 0) for i in ids], dtype=np.int8)
        hits, n = int(clase[enviar == 1].sum()), int(enviar.sum())
        out[(mes, est)] = (round(hits * acierto + (n - hits) * otro), n, release[(mes, est)])
    return out


def avisos_nodo02(runtime):
    import duckdb
    db = duckdb.connect(str(runtime / 'state' / 'churn.duckdb'), read_only=True)
    try:
        filas = db.execute('''SELECT r.month, i.code, i.severity, i.column_name, i.occurrence_count
            FROM ops.validation_runs r JOIN ops.validation_issues i USING (run_id)
            WHERE r.run_id LIKE 'raw:%' ORDER BY r.month, i.issue_no''').fetchall()
    finally:
        db.close()
    out = {}
    for mes, code, sev, col, n in filas:
        out.setdefault(int(mes), []).append(dict(codigo=code, severidad=sev, columna=col, veces=int(n)))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--parametros', type=Path, default=PARAMETROS_ROTO)
    ap.add_argument('--esperado', type=Path, default=AQUI / 'esperado.json')
    ap.add_argument('--base-limpia', type=Path, help='Corrida limpia de la fase B (por defecto, la de esperado.json)')
    a = ap.parse_args()
    p = parametros(a.parametros)
    e = json.loads(a.esperado.read_text(encoding='utf-8'))
    limpia = (a.base_limpia or (a.esperado.parent / e['base_limpia'])).resolve()
    roto = p['runtime']
    oficial, comparacion = e['estrategias']['oficial'], e['estrategias']['comparacion']
    ev = modulo('evaluar_banco', 'evaluar_banco.py')
    modulo('banco', '03_banco.py').parche_borde()
    problemas = []

    print('1/4 CSV rotos', flush=True)
    csv = {m: sha256(p['csv'] / f'{m}.csv') for m in e['csv_rotos_sha256']}
    distintos = sorted(m for m, h in csv.items() if h != e['csv_rotos_sha256'][m])
    if distintos:
        problemas.append(f'CSV rotos distintos de los de la Mac: {distintos}')
    print(f'    {len(csv) - len(distintos)} de {len(csv)} iguales a los de la Mac', flush=True)

    print('2/4 Base limpia (fase B)', flush=True)
    g_limpia = ganancias(ev, limpia, p)
    for mes, esperada in e['ganancia_limpia_oficial'].items():
        obtenida = g_limpia.get((int(mes), oficial), (None,))[0]
        if obtenida != esperada:
            problemas.append(f'base limpia, {mes}: la oficial publicó {obtenida} y se esperaba {esperada}')
    print('    ' + ', '.join(f'{m}: {g_limpia.get((m, oficial), (0,))[0] / 1e6:.2f} M' for m in p['meses_nuevos']), flush=True)

    print('3/4 Corrida rota', flush=True)
    g_roto = ganancias(ev, roto, p)
    sin_publicar = [m for m in p['meses_nuevos'] for s in (oficial, comparacion) if (m, s) not in g_roto]
    filas = []
    for mes in p['meses_nuevos']:
        ruta = roto / 'banco' / f'procesado_{mes}.json'
        proc = json.loads(ruta.read_text(encoding='utf-8')) if ruta.exists() else {}
        ref = proc.get('refresco') or {}
        fila = dict(mes=mes, publicado=ruta.exists(), refresco=ref.get('source'), paquete_refresco=ref.get('release_id'),
                    meses_entrenamiento=ref.get('training_months'), segundos_refresco=ref.get('seconds'),
                    error_refresco=ref.get('error_type'), segundos_mes=proc.get('segundos_llegada_a_artefactos'),
                    dentro_de_900=proc.get('dentro_de_900'), paralelo=proc.get('paralelo'))
        filas.append(fila)
        print('    ' + json.dumps(fila, ensure_ascii=False), flush=True)

    print('4/4 Refresco de 201908 contra la fase A', flush=True)
    primero = p['meses_nuevos'][0]
    ref = filas[0]
    fase_a = json.loads((p['releases'] / e['paquete_refresco_201908'] / 'manifest.json').read_text(encoding='utf-8'))
    if ref['refresco'] != 'REFRESHED' or not ref['paquete_refresco']:
        problemas.append(f'{primero}: el refresco no reentrenó ({ref["refresco"]}); no se puede controlar el código')
        iguales = {}
    else:
        nuevo = json.loads((roto / 'artifacts/models/releases' / ref['paquete_refresco'] / 'manifest.json').read_text(encoding='utf-8'))
        hashes = {m['seed']: m['sha256'] for m in fase_a['models']}
        iguales = {str(m['seed']): m['sha256'] == hashes.get(m['seed']) for m in nuevo['models']}
        if nuevo['training_months'] != fase_a['training_months']:
            problemas.append(f'{primero}: el refresco usó {nuevo["training_months"]}, la fase A {fase_a["training_months"]}')
        if len(iguales) != len(hashes) or not all(iguales.values()):
            problemas.append(f'{primero}: modelos del refresco distintos de la fase A {iguales}')
    print(f'    modelos idénticos a {e["paquete_refresco_201908"]}: {iguales}', flush=True)

    avisos = avisos_nodo02(roto)
    salida = dict(base_limpia=str(limpia), corrida_rota=str(roto), csv_iguales_a_la_mac=not distintos,
                  meses_sin_publicar=sin_publicar, meses=filas, refresco_201908_identico_fase_a=iguales,
                  avisos_nodo02={str(m): v for m, v in avisos.items()},
                  ganancia_limpia={f'{m}_{s}': g[0] for (m, s), g in sorted(g_limpia.items())},
                  ganancia_rota={f'{m}_{s}': g[0] for (m, s), g in sorted(g_roto.items())},
                  problemas=problemas, ok=not problemas)
    escribir_json(AQUI / 'resultados' / 'corrida.json', salida)
    for m, v in sorted(avisos.items()):
        print(f'    nodo 02, {m}: ' + ', '.join(f'{x["codigo"]}{"(" + x["columna"] + ")" if x["columna"] else ""}' for x in v))
    if sin_publicar:
        print(f'ATENCIÓN: sin publicar {sin_publicar} (cuenta como ganancia 0)')
    if problemas:
        raise SystemExit('FALLÓ:\n  ' + '\n  '.join(problemas))
    print('CORRIDA VERIFICADA: CSV iguales a los de la Mac, base limpia correcta y refresco de 201908 idéntico a la fase A')


if __name__ == '__main__':
    main()
