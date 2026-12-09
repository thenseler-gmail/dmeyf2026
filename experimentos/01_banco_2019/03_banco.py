"""Pasos 1 y 3 del banco: el pipeline real procesando meses de 2019 como nuevos.

  preparar  base DuckDB nueva en <runtime>, adaptaciones del banco, paquetes de
            modelos instalados, workflow.json y la historia (meses_historia)
            cargada con `churn_pipeline cargar`, igual que el bootstrap de producción.
  procesar  un mes de meses_nuevos, de a uno y en orden, con el mismo
            process_month que usa el watcher. Reloj desde antes de copiar el CSV.

Dos adaptaciones, solo en la base y el proceso del banco (src/ no cambia):
  1. Historia en el borde del dataset. MAIN pide 9 meses previos; 201908 y
     201909 piden meses de 2018, que no existen. Se aceptan solo los faltantes
     anteriores a 201901 (las columnas quedan nulas, como en las filas con las
     que se entrenó); un mes de 2019 que falte sigue frenando.
  2. Máscaras de meses rotos. Las del plan (escritas mirando 2019) se quitan para
     los meses nuevos: el pipeline no tiene máscara para un mes nuevo de 2020.
     Las de los meses de historia quedan (decisión 3 de la etapa 01).
Cada adaptación queda registrada en la tabla banco.adaptaciones de la base.

Paquete por mes (etapa 03, refresco): `procesar <mes> --paquete <estrategia>=<carpeta>`
instala ese paquete y lo deja como el de la estrategia desde ese mes. Simula un
modelo que se reentrena cada mes. En cada mes, y para todas las estrategias, se
controla que el paquete use clase hasta t-2 de ese mes.

Refresco dentro del pipeline (etapa 03, fase B): `preparar --refresco` agrega el
bloque `refresh` a workflow.json (la oficial renueva su paquete cada mes, con su
paquete como respaldo) y guarda las columnas de los meses de historia que entran
en alguna ventana (carga inicial, con la adaptación del borde). `procesar <mes>
--paralelo` puntúa las dos estrategias en paralelo con 4 hilos cada una, como
producción; solo en meses que no piden historia anterior al dataset (201910).

Guardia de datos (etapa 12): `preparar --guardia` agrega el bloque `guard` a
workflow.json (el nodo 03A_GUARDIA corre en cada mes nuevo, con config/guard_ranges.csv).
`--guardia-historia 201907 --rangos-historia <csv>` corre además la guardia sobre ese mes
de historia, después de cargarlo y antes de guardar sus columnas para el refresco, con
otros rangos (para 201907, los recalculados sin 201907). Las dos, apagadas por defecto.
`--familias` (etapa 21, junto con `--guardia`) suma config/guard_families.json: la guardia
repara también la columna que se movió sola en su familia, en los meses nuevos y en el
mes de `--guardia-historia`.
`--antiguedad` (etapa 26, junto con `--guardia`) suma el límite de antigüedad de la referencia
con el k de config/e2e_trial.json (`max_reference_age`), el mismo que usa producción.

Ejemplos (desde dmeyf2026/):
  .venv/bin/python experimentos/01_banco_2019/03_banco.py preparar \\
      --oficial runs/banco_2019_releases/banco-prueba-oficial \\
      --control runs/banco_2019_releases/banco-prueba-control
  .venv/bin/python experimentos/01_banco_2019/03_banco.py procesar 201908
"""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
from importlib.resources import files
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

from comun import PLAN_MAIN, REPO, escribir_json, parametros, restar_meses, ultimo_mes_entrenable

PRIMER_MES_DATASET = 201901
CONFIG = REPO / 'config'
CASE_MASCARA = re.compile(r'CASE WHEN foto_mes IN \(([0-9,]+)\) THEN NULL ELSE (util\.f32_v1\("[^"]+"\)) END')
LISTA_IN = re.compile(r'foto_mes IN \(([0-9,]+)\)')


def cli(*args, salida=None):
    """Corre la CLI del pipeline como en producción; guarda su JSON si se pide."""
    r = subprocess.run([sys.executable, '-m', 'churn_pipeline', *map(str, args)],
                       cwd=REPO, capture_output=True, text=True)
    if salida:
        Path(salida).parent.mkdir(parents=True, exist_ok=True)
        Path(salida).write_text(r.stdout + (('\n--- stderr ---\n' + r.stderr) if r.stderr else ''), encoding='utf-8')
    if r.returncode != 0:
        raise RuntimeError(f'churn_pipeline {args[0]} falló:\n{r.stderr[-3000:]}')
    return r.stdout


def macro_sin_mascaras(texto, quitar, plan):
    """Quita los meses `quitar` de las máscaras de meses rotos del macro PAQ."""
    quitar = {str(m) for m in quitar}
    esperadas = sorted({c for m in quitar for c in plan['broken_masks'].get(m, [])})
    cambiadas = []

    def reemplazo(match):
        meses = match.group(1).split(',')
        quedan = [m for m in meses if m not in quitar]
        if len(quedan) == len(meses):
            return match.group(0)
        cambiadas.append(re.search(r'"([^"]+)"', match.group(2)).group(1))
        if not quedan:
            return match.group(2)
        return f'CASE WHEN foto_mes IN ({",".join(quedan)}) THEN NULL ELSE {match.group(2)} END'

    nuevo = CASE_MASCARA.sub(reemplazo, texto)
    if sorted(cambiadas) != esperadas:
        raise ValueError(f'Máscaras cambiadas {sorted(cambiadas)} distintas de las del plan {esperadas}')
    derivada = re.compile(r'CASE WHEN foto_mes IN \(([0-9,]+)\) THEN NULL ELSE '
                          r'(greatest\("Master_fultimo_cierre","Visa_fultimo_cierre"\)) END')
    def reemplazo_derivada(match):
        meses = match.group(1).split(',')
        for mes in quitar & set(meses):
            if not {'Master_fultimo_cierre', 'Visa_fultimo_cierre'} <= set(plan['broken_masks'].get(mes, [])):
                raise ValueError(f'Máscara derivada sin respaldo en el plan: {mes}')
        quedan = [m for m in meses if m not in quitar]
        return (f'CASE WHEN foto_mes IN ({",".join(quedan)}) THEN NULL ELSE {match.group(2)} END'
                if quedan else match.group(2))
    nuevo = derivada.sub(reemplazo_derivada, nuevo)
    restos = [l for l in LISTA_IN.findall(nuevo) if quitar & set(l.split(','))]
    if restos:
        raise ValueError(f'Quedan máscaras de meses nuevos con otro formato: {restos}')
    return nuevo, cambiadas


def preparar(a, p):
    import duckdb
    from churn_pipeline.releases import install, verify
    from churn_pipeline.workflow import load_workflow
    root = p['runtime']
    db_path = root / 'state' / 'churn.duckdb'
    if db_path.exists():
        raise SystemExit(f'Ya existe {db_path}. Para empezar de cero, borrar la carpeta {root}')
    plan = json.loads(PLAN_MAIN.read_text(encoding='utf-8'))
    for m in p['meses_historia'] + p['meses_nuevos']:
        if not (p['csv'] / f'{m}.csv').exists():
            raise SystemExit(f'Falta {p["csv"]}/{m}.csv: correr antes 01_preparar_csv.py')
    oficial, control = verify(a.oficial, PLAN_MAIN), verify(a.control, PLAN_MAIN)
    if oficial['strategy'] == control['strategy']:
        raise SystemExit('Los dos paquetes tienen el mismo id de estrategia')
    for m in (oficial, control):
        if max(m['training_months']) > ultimo_mes_entrenable(p):
            raise SystemExit(f'{m["release_id"]} usa clase posterior a t-2 del primer mes nuevo')
    root.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()

    print('1/5 Base DuckDB nueva', flush=True)
    cli('inicializar-bd', '--root', root, salida=root / 'logs' / 'banco-inicializar.json')

    print('2/5 Adaptación: macro sin máscara en los meses nuevos', flush=True)
    texto = files('churn_pipeline').joinpath('sql', 'duckdb', '012_narrow_rank_paq.sql').read_text(encoding='utf-8')
    nuevo, cambiadas = macro_sin_mascaras(texto, p['meses_nuevos'], plan)
    db = duckdb.connect(str(db_path))
    try:
        db.execute('BEGIN TRANSACTION')
        db.execute(nuevo)
        db.execute('CREATE SCHEMA IF NOT EXISTS banco')
        db.execute('CREATE TABLE IF NOT EXISTS banco.adaptaciones (nombre VARCHAR, detalle JSON, registrado TIMESTAMPTZ DEFAULT now())')
        db.execute('INSERT INTO banco.adaptaciones (nombre, detalle) VALUES (?, ?)', ['macro_sin_mascaras_meses_nuevos', json.dumps(dict(
            meses_sin_mascara=[m for m in p['meses_nuevos'] if str(m) in plan['broken_masks']],
            columnas=sorted(cambiadas), migracion_base='012_narrow_rank_paq.sql',
            sha256_original=hashlib.sha256(texto.encode()).hexdigest(),
            sha256_banco=hashlib.sha256(nuevo.encode()).hexdigest()))])
        db.execute('INSERT INTO banco.adaptaciones (nombre, detalle) VALUES (?, ?)', ['historia_borde_dataset', json.dumps(dict(
            primer_mes_dataset=PRIMER_MES_DATASET,
            regla='se aceptan solo los meses previos faltantes anteriores a 201901; se aplica en 03_banco.py procesar'))])
        db.execute('COMMIT')
    finally:
        db.close()
    print(f'    {len(cambiadas)} columnas sin máscara en {p["meses_nuevos"]}', flush=True)

    print('3/5 Paquetes de modelos', flush=True)
    instalados = {}
    for m, origen in ((oficial, a.oficial), (control, a.control)):
        instalados[m['strategy']] = install(origen, root, PLAN_MAIN)
        print(f'    {m["strategy"]}: {m["release_id"]} ({len(m["models"])} semillas, entrenado con {m["training_months"]})')

    print('4/5 workflow.json', flush=True)
    cfg = dict(mode='END_TO_END_TRIAL', official_strategy=oficial['strategy'],
        policy=str(CONFIG / 'send_main_legacy_trial.json'), schema=str(CONFIG / 'validation.json'),
        parallel=False, worker_threads=min(int(a.hilos or p['hilos']), 8), timeout_seconds=900,
        strategies=[
            dict(id=oficial['strategy'], plan=str(PLAN_MAIN), release=str(instalados[oficial['strategy']]), comparison_only=False),
            dict(id=control['strategy'], plan=str(PLAN_MAIN), release=str(instalados[control['strategy']]), comparison_only=True)],
        first_production_month=p['meses_nuevos'][0], economics=str(CONFIG / 'evaluation_main.json'))
    if a.refresco:
        cfg['refresh'] = dict(strategy=oficial['strategy'], window_months=p['ventana_meses'],
                              seeds=p['semillas_refresco'], num_boost_round=a.arboles_refresco or 451,
                              threads=min(int(a.hilos or p['hilos']), 8), max_seconds=a.tope_refresco,
                              prune_matrices=True)
    if a.guardia:
        rangos = CONFIG / 'guard_ranges.csv'
        cfg['guard'] = dict(ranges=str(rangos), ranges_sha256=hashlib.sha256(rangos.read_bytes()).hexdigest())
        if a.familias:
            familias = CONFIG / 'guard_families.json'
            cfg['guard'].update(families=str(familias), families_sha256=hashlib.sha256(familias.read_bytes()).hexdigest())
        if a.antiguedad:   # etapa 26: el k de producción
            k = json.loads((CONFIG / 'e2e_trial.json').read_text(encoding='utf-8'))['guard']['max_reference_age']
            cfg['guard'].update(max_reference_age=k)
    escribir_json(root / 'workflow.json', cfg)
    load_workflow(root / 'workflow.json')

    print('5/5 Historia', flush=True)
    for m in p['meses_historia']:
        t = time.monotonic()
        cli('cargar', p['csv'] / f'{m}.csv', '--root', root, '--engine', 'duckdb',
            '--schema', CONFIG / 'validation.json', salida=root / 'logs' / f'bootstrap-{m}.json')
        print(f'    {m} cargado en {time.monotonic() - t:.1f} s', flush=True)
    guardia_historia = None
    if a.guardia_historia:
        t = time.monotonic()
        salida = root / 'logs' / f'guardia-{a.guardia_historia}.json'
        cli('guardia', a.guardia_historia, '--root', root, '--config', root / 'workflow.json',
            '--ranges', a.rangos_historia.resolve(), salida=salida)
        guardia_historia = json.loads(salida.read_text(encoding='utf-8').split('\n--- stderr ---')[0])
        guardia_historia = dict(mes=a.guardia_historia, rangos=str(a.rangos_historia.resolve()),
                                rangos_sha256=guardia_historia['ranges_sha256'],
                                reparadas={c: r['reference'] for c, r in guardia_historia['repaired'].items()},
                                marcadas=sorted(guardia_historia['marks']))
        print(f'Guardia sobre {a.guardia_historia}: {len(guardia_historia["reparadas"])} columnas reparadas, '
              f'{len(guardia_historia["marcadas"])} marcadas, en {time.monotonic() - t:.1f} s', flush=True)
    guardadas = []
    if a.refresco:
        from churn_pipeline.refresh import save_history_matrix, window
        necesarios = sorted({m for n in p['meses_nuevos'] for m in window(n, p['ventana_meses'])} - set(p['meses_nuevos']))
        print(f'Refresco: columnas de la historia: {necesarios}', flush=True)
        parche_borde()
        for m in necesarios:
            r = save_history_matrix(db_path, root, m, PLAN_MAIN, threads=min(int(a.hilos or p['hilos']), 8))
            guardadas.append(r)
            print(f'    {m}: {r["rows"]} filas en {r["seconds"]:.1f} s', flush=True)
    escribir_json(root / 'banco' / 'preparado.json', dict(
        refresco=cfg.get('refresh'), guardia=cfg.get('guard'), guardia_historia=guardia_historia,
        columnas_guardadas=guardadas,
        oficial=oficial['release_id'], control=control['release_id'],
        meses_historia=p['meses_historia'], meses_nuevos=p['meses_nuevos'],
        columnas_sin_mascara=sorted(cambiadas), segundos=round(time.monotonic() - t0, 1)))
    print(f'Listo en {time.monotonic() - t0:.0f} s. Siguiente: 03_banco.py procesar {p["meses_nuevos"][0]}')


def parche_borde():
    """Adaptación 1: tolera solo los meses previos que caen antes del dataset."""
    from churn_pipeline.features import duckdb as fd
    from churn_pipeline.features.reader import HistoryMissing
    original = fd.DuckDBFeatureReader.rows
    vistos = {}

    @contextmanager
    def rows(self, month, plan, *, allow_missing_history=False):
        with original(self, month, plan, allow_missing_history=True) as (cursor, summary):
            faltan = summary['missing_history_months']
            dentro = [m for m in faltan if m >= PRIMER_MES_DATASET]
            if dentro and not allow_missing_history:
                raise HistoryMissing('Cargar primero los meses históricos: ' + ', '.join(map(str, dentro)))
            summary['missing_history_months'] = dentro
            summary['banco_meses_antes_del_dataset'] = [m for m in faltan if m < PRIMER_MES_DATASET]
            vistos[month] = summary['banco_meses_antes_del_dataset']
            yield cursor, summary

    fd.DuckDBFeatureReader.rows = rows
    return vistos


def cambiar_paquetes(root, mes, pedidos):
    """Instala el paquete pedido de cada estrategia y lo deja en workflow.json."""
    import duckdb
    from churn_pipeline.releases import install, verify
    if (root / 'banco' / f'procesado_{mes}.json').exists():
        raise SystemExit(f'{mes} ya se procesó: no se cambia el paquete de un mes publicado')
    ruta_cfg = root / 'workflow.json'
    cfg = json.loads(ruta_cfg.read_text(encoding='utf-8'))
    ids = {s['id']: s for s in cfg['strategies']}
    registro = []
    for pedido in pedidos:
        estrategia, _, carpeta = pedido.partition('=')
        if estrategia not in ids or not carpeta:
            raise SystemExit(f'--paquete {pedido}: se espera <estrategia>=<carpeta> con una de {sorted(ids)}')
        m = verify(Path(carpeta), PLAN_MAIN)
        if m['strategy'] != estrategia:
            raise SystemExit(f'{m["release_id"]} es de la estrategia {m["strategy"]}, no de {estrategia}')
        if max(m['training_months']) > restar_meses(mes, 2):
            raise SystemExit(f'{m["release_id"]} usa clase posterior a t-2 de {mes}')
        ids[estrategia]['release'] = str(install(Path(carpeta), root, PLAN_MAIN))
        registro.append(dict(mes=mes, estrategia=estrategia, release_id=m['release_id'],
                             training_months=m['training_months'], semillas=len(m['models'])))
        print(f'    {estrategia}: desde {mes} usa {m["release_id"]} (entrenado con {m["training_months"]})', flush=True)
    escribir_json(ruta_cfg, cfg)
    db = duckdb.connect(str(root / 'state' / 'churn.duckdb'))
    try:
        for r in registro:
            db.execute('INSERT INTO banco.adaptaciones (nombre, detalle) VALUES (?, ?)', ['paquete_por_mes', json.dumps(r)])
    finally:
        db.close()


def controlar_t2(cfg, mes):
    """Ninguna estrategia puntúa el mes con clase posterior a t-2."""
    for s in cfg['strategies']:
        m = json.loads((Path(s['release']) / 'manifest.json').read_text(encoding='utf-8'))
        if max(m['training_months']) > restar_meses(mes, 2):
            raise SystemExit(f'{s["id"]} ({m["release_id"]}) usa clase posterior a t-2 de {mes}')


def procesar(a, p):
    from churn_pipeline.workflow import load_workflow, process_month
    root = p['runtime']
    mes = int(a.mes)
    if mes not in p['meses_nuevos']:
        raise SystemExit(f'{mes} no está en meses_nuevos {p["meses_nuevos"]}')
    if a.paquete:
        cambiar_paquetes(root, mes, a.paquete)
    if a.paralelo:
        from churn_pipeline.features import load_plan
        if restar_meses(mes, load_plan(PLAN_MAIN).max_lag) < PRIMER_MES_DATASET:
            raise SystemExit(f'{mes} pide historia anterior al dataset: la adaptación del borde no llega a los procesos en paralelo')
        ruta_cfg = root / 'workflow.json'
        crudo = json.loads(ruta_cfg.read_text(encoding='utf-8'))
        crudo.update(parallel=True, worker_threads=4)
        escribir_json(ruta_cfg, crudo)
    cfg = load_workflow(root / 'workflow.json')
    controlar_t2(cfg, mes)
    if cfg['parallel'] and not a.paralelo:
        raise SystemExit('El banco necesita parallel=false: la adaptación del borde vive en este proceso')
    borde = parche_borde()
    entrada = root / 'input'
    entrada.mkdir(parents=True, exist_ok=True)
    destino = entrada / f'{mes}.csv'
    llegada = datetime.now(timezone.utc).isoformat()   # reloj desde antes de copiar, como en producción
    t0 = time.monotonic()
    if not destino.exists():
        parte = entrada / f'{mes}.csv.part'
        shutil.copyfile(p['csv'] / f'{mes}.csv', parte)
        parte.replace(destino)
    resumen = process_month(destino, root, root / 'workflow.json', arrival_at=llegada)
    total = time.monotonic() - t0
    if resumen.get('status') == 'ALREADY_PUBLISHED':
        print(f'{mes} ya estaba publicado; no se recalcula.')
        return
    campañas = {c['strategy']: {k: c.get(k) for k in ('contacts', 'rows', 'policy_id', 'output') if k in c}
                for c in resumen['campaigns']}
    paquetes = {s['id']: Path(s['release']).name for s in cfg['strategies']}
    salida = dict(mes=mes, paquetes=paquetes, segundos_copia_a_salida=round(total, 3),
                  segundos_llegada_a_artefactos=round(resumen['arrival_to_artifacts_seconds'], 3),
                  dentro_de_900=resumen['within_budget'], segundos_workflow=round(resumen['seconds'], 3),
                  segundos_ingesta=round(resumen['ingestion_seconds'], 3),
                  meses_antes_del_dataset=borde.get(mes, []), campañas=campañas,
                  paralelo=cfg['parallel'], refresco=resumen.get('refresh'), guardia=resumen.get('guard'),
                  columnas_guardadas=resumen.get('matrix_cache'),
                  evaluaciones_maduras=resumen.get('matured_evaluations'),
                  csv_marketing=str(root / 'output' / f'churn_{mes}.csv'), recibo=resumen.get('receipt_path'))
    escribir_json(root / 'banco' / f'procesado_{mes}.json', salida)
    print(json.dumps({k: salida[k] for k in ('mes', 'segundos_copia_a_salida', 'dentro_de_900',
                                             'segundos_ingesta', 'meses_antes_del_dataset')}, ensure_ascii=False))
    print(f'CSV: {salida["csv_marketing"]}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--parametros', help='Otro parametros.json')
    sub = ap.add_subparsers(dest='comando', required=True)
    pr = sub.add_parser('preparar')
    pr.add_argument('--oficial', type=Path, required=True, help='Paquete de modelos de la estrategia oficial')
    pr.add_argument('--control', type=Path, required=True, help='Paquete de la estrategia de comparación')
    pr.add_argument('--hilos', type=int, help='Hilos del scoring (máximo 8); por defecto parametros.json')
    pr.add_argument('--refresco', action='store_true', help='La oficial se reentrena cada mes dentro del pipeline (etapa 03, fase B)')
    pr.add_argument('--arboles-refresco', type=int, help='Solo para pruebas; producción usa 451')
    pr.add_argument('--tope-refresco', type=int, default=450, help='Segundos máximos del refresco antes del respaldo')
    pr.add_argument('--guardia', action='store_true', help='Nodo de guardia en los meses nuevos (etapa 12)')
    pr.add_argument('--guardia-historia', type=int, metavar='MES', help='Correr la guardia sobre este mes de historia')
    pr.add_argument('--rangos-historia', type=Path, help='Rangos de la guardia para --guardia-historia')
    pr.add_argument('--familias', action='store_true', help='Con --guardia: reparar la columna que se movió sola en su familia (etapa 21)')
    pr.add_argument('--antiguedad', action='store_true', help='Con --guardia: límite de antigüedad de la referencia, k de config/e2e_trial.json (etapa 26)')
    pc = sub.add_parser('procesar')
    pc.add_argument('mes')
    pc.add_argument('--paquete', action='append', metavar='ESTRATEGIA=CARPETA',
                    help='Desde este mes, la estrategia usa este paquete (repetible)')
    pc.add_argument('--paralelo', action='store_true', help='Las dos estrategias en paralelo, 4 hilos cada una (como producción)')
    a = ap.parse_args()
    if a.comando == 'preparar' and bool(a.guardia_historia) != bool(a.rangos_historia):
        ap.error('--guardia-historia y --rangos-historia van juntos')
    if a.comando == 'preparar' and a.familias and not a.guardia:
        ap.error('--familias va con --guardia')
    if a.comando == 'preparar' and a.antiguedad and not a.guardia:
        ap.error('--antiguedad va con --guardia')
    p = parametros(a.parametros)
    if a.comando == 'preparar' and a.guardia_historia and a.guardia_historia not in p['meses_historia']:
        ap.error(f'--guardia-historia {a.guardia_historia} no está en meses_historia')
    (preparar if a.comando == 'preparar' else procesar)(a, p)
