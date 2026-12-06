"""Etapa 12, paso 2: la guardia del pipeline repara igual que el script de la etapa 09.

Para un escenario (rota o limpia), con los CSV sin reparar:
  A. base con la guardia: `churn_pipeline cargar` de 201901-10 y `churn_pipeline guardia`
     mes por mes (201907 con los rangos sin 201907; 201908-10 con config/guard_ranges.csv);
  B. base de la etapa 09: los CSV reparados por su script (se rehacen y se controla que
     sus sha256 sean los de 09_reparar_ceros/esperado.json), cargados con `cargar`.
Controla que:
  1. las reparaciones (mes, columna, mes de referencia) sean las de la etapa 09;
  2. `core.clientes_mes` sea idéntica en A y B, celda por celda (vacíos incluidos);
  3. correr la guardia otra vez sobre un mes no cambie nada.
Informa los segundos de la guardia por mes.

Las bases van a una carpeta de trabajo que se borra al terminar (unos 3 GB por escenario).
Escribe resultados/verificacion_mac_<escenario>.json.

Uso (desde dmeyf2026/; unos 10 minutos por escenario en la Mac):
  .venv/bin/python experimentos/12_integrar_guardia/02_verificar_mac.py --escenario rota
  .venv/bin/python experimentos/12_integrar_guardia/02_verificar_mac.py --escenario limpia
"""
import argparse
import importlib.util
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
REPO = AQUI.parents[1]
ETAPA_09 = AQUI.parent / '09_reparar_ceros'
CONFIG = REPO / 'config'
MESES = [201901, 201902, 201903, 201904, 201905, 201906, 201907, 201908, 201909, 201910]
HISTORIA_GUARDADA = 201907
NUEVOS = [201908, 201909, 201910]


def modulo(nombre, path):
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(nombre, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def cli(*args):
    r = subprocess.run([sys.executable, '-m', 'churn_pipeline', *map(str, args)], cwd=REPO,
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f'churn_pipeline {args[0]} falló:\n{r.stderr[-3000:]}')
    return r.stdout


def cargar_base(root, carpeta):
    cli('inicializar-bd', '--root', root)
    for m in MESES:
        cli('cargar', Path(carpeta) / f'{m}.csv', '--root', root, '--engine', 'duckdb',
            '--schema', CONFIG / 'validation.json')


def guardia(root, mes, rangos=None):
    extra = ['--ranges', rangos] if rangos else []
    return json.loads(cli('guardia', mes, '--root', root, '--config', CONFIG / 'e2e_trial.json', *extra))


def diferencias(a, b):
    import duckdb
    con = duckdb.connect()
    try:
        con.execute(f"ATTACH '{a}' AS a (READ_ONLY)")
        con.execute(f"ATTACH '{b}' AS b (READ_ONLY)")
        filas = con.execute('SELECT (SELECT count(*) FROM a.core.clientes_mes), (SELECT count(*) FROM b.core.clientes_mes)').fetchone()
        solo_a = con.execute('SELECT count(*) FROM (SELECT * FROM a.core.clientes_mes EXCEPT ALL SELECT * FROM b.core.clientes_mes)').fetchone()[0]
        solo_b = con.execute('SELECT count(*) FROM (SELECT * FROM b.core.clientes_mes EXCEPT ALL SELECT * FROM a.core.clientes_mes)').fetchone()[0]
        por_mes = con.execute('SELECT foto_mes, count(*) FROM (SELECT * FROM a.core.clientes_mes EXCEPT ALL '
                              'SELECT * FROM b.core.clientes_mes) GROUP BY 1 ORDER BY 1').fetchall()
    finally:
        con.close()
    return dict(filas_a=filas[0], filas_b=filas[1], filas_solo_en_guardia=solo_a, filas_solo_en_09=solo_b,
                meses_con_diferencias={str(m): n for m, n in por_mes})


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--escenario', choices=('rota', 'limpia'), required=True)
    ap.add_argument('--trabajo', type=Path, default=REPO / 'runs' / 'etapa_12_verificacion')
    ap.add_argument('--conservar', action='store_true', help='No borrar las bases al terminar')
    a = ap.parse_args()
    t0 = time.monotonic()
    esperado = json.loads((ETAPA_09 / 'esperado.json').read_text(encoding='utf-8'))['escenarios'][a.escenario]
    reparar = modulo('reparar_09', ETAPA_09 / 'reparar.py')
    pasos = modulo('reparar_csv_09', ETAPA_09 / '01_reparar_csv.py')
    p = pasos.rutas(a.escenario)
    trabajo = (a.trabajo / a.escenario).resolve()
    if trabajo.exists():
        raise SystemExit(f'Ya existe {trabajo}: borrarla para empezar de cero')
    problemas = []

    print('1/4 CSV reparados por el script de la etapa 09', flush=True)
    rangos_201907 = modulo('cascada_07', AQUI.parent / '07_detector_cascada' / 'cascada.py').leer(AQUI / 'rangos_sin_201907.csv')
    lista, _, _, _ = reparar.reparaciones(p['csv_sin_reparar'], reparar.leer(CONFIG / 'guard_ranges.csv'), rangos_201907)
    csv_09 = trabajo / 'csv_09'
    reparar.escribir_reparados(p['csv_sin_reparar'], csv_09, MESES, lista)
    distintos = sorted(str(m) for m in MESES if reparar.sha256(csv_09 / f'{m}.csv') != esperado['csv_reparados_sha256'][str(m)])
    if distintos:
        problemas.append(f'CSV reparados distintos de los de la etapa 09: {distintos}')
    lista_09 = [f"{r['mes']} {r['columna']} {r['referencia']}" for r in lista]
    if lista_09 != esperado['reparaciones']:
        problemas.append('El script de la etapa 09 no reproduce sus reparaciones')

    print('2/4 Base con la guardia (CSV sin reparar)', flush=True)
    base_a = trabajo / 'guardia'
    cargar_base(base_a, p['csv_sin_reparar'])
    reportes = {HISTORIA_GUARDADA: guardia(base_a, HISTORIA_GUARDADA, AQUI / 'rangos_sin_201907.csv')}
    for m in NUEVOS:
        reportes[m] = guardia(base_a, m)
    lista_guardia = [f'{m} {c} {r["reference"]}' for m in reportes for c, r in sorted(reportes[m]['repaired'].items())]
    if lista_guardia != esperado['reparaciones']:
        problemas.append(f'Reparaciones de la guardia distintas de las de la etapa 09: '
                         f'solo guardia {sorted(set(lista_guardia) - set(esperado["reparaciones"]))}, '
                         f'solo 09 {sorted(set(esperado["reparaciones"]) - set(lista_guardia))}')
    otra_vez = guardia(base_a, NUEVOS[-1])
    if not otra_vez['already_guarded']:
        problemas.append('La guardia volvió a correr sobre un mes ya revisado')

    print('3/4 Base con los CSV reparados de la etapa 09', flush=True)
    base_b = trabajo / 'etapa_09'
    cargar_base(base_b, csv_09)

    print('4/4 core.clientes_mes, celda por celda', flush=True)
    dif = diferencias(base_a / 'state' / 'churn.duckdb', base_b / 'state' / 'churn.duckdb')
    if dif['filas_a'] != dif['filas_b'] or dif['filas_solo_en_guardia'] or dif['filas_solo_en_09']:
        problemas.append(f'core.clientes_mes distinta: {dif}')

    salida = dict(escenario=a.escenario, ok=not problemas, problemas=problemas,
                  reparaciones=len(lista_guardia), reparaciones_iguales_a_09=lista_guardia == esperado['reparaciones'],
                  csv_09_iguales_a_esperado=not distintos, clientes_mes=dif,
                  repetir_mes_no_cambia=otra_vez['already_guarded'],
                  guardia_por_mes={str(m): dict(marcadas=len(r['marks']), reparadas=len(r['repaired']),
                                                segundos_deteccion=r['detect_seconds'], segundos_reparacion=r['repair_seconds'],
                                                segundos=r['seconds']) for m, r in reportes.items()},
                  segundos=round(time.monotonic() - t0, 1))
    destino = AQUI / 'resultados' / f'verificacion_mac_{a.escenario}.json'
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(salida, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    if not a.conservar:
        shutil.rmtree(trabajo)
    print(json.dumps({k: salida[k] for k in ('escenario', 'ok', 'problemas', 'reparaciones', 'guardia_por_mes')},
                     indent=2, ensure_ascii=False))
    return 0 if not problemas else 1


if __name__ == '__main__':
    raise SystemExit(main())
