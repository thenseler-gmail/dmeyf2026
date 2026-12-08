"""Refresco mensual de MAIN dentro del pipeline (etapa 03 de la competencia 2).

Cuando entra el mes t, entrena la receta de MAIN (mismos hiperparámetros, peso 3
para BAJA+2, semillas de producción) con los meses t-W-1 .. t-2 y su clase madura,
instala el paquete y MAIN puntúa t con él.

- Columnas: no se recalculan. Cada mes guarda las suyas mientras MAIN lo puntúa
  (MatrixSink en scoring.score_month); los meses de historia se guardan una vez en
  la carga inicial (save_history_matrix, orden `guardar-columnas`).
- Clase: presencia del cliente en m+1 y m+2 (la misma regla que evaluation.py).
  Para m <= t-2 esos meses ya están cargados cuando llega t.
- Etapa 30: un cliente que falta en m+1 o m+2 cuenta como baja. Si a un mes le faltan clientes
  (saneado o CSV incompleto), su clase se llena de bajas falsas. Se mira la tasa de positivos
  (BAJA+1 y BAJA+2) de cada mes de la ventana: desde `max_positive_rate` queda un aviso; desde
  `exclude_positive_rate` (si está), el mes además sale del entrenamiento.
- El entrenamiento corre en un proceso aparte con tope de tiempo: el menor entre
  `max_seconds` y lo que queda del mes antes de su cierre (etapa 24). Si falla o no
  termina, MAIN puntúa con el paquete refrescado más reciente y, si no hay, con el
  estático. El pipeline nunca se frena por el refresco.
"""
import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import platform
import re
import shutil
import tempfile
import time

from .releases import canonical, digest, install, verify

REFRESH_NODE = '04_REFRESCO'
LABEL_RULE = 'presence_m1_m2_v1'
# Hiperparámetros de producción de MAIN (prueba 27 de Optuna); idénticos a
# tools/train_main_2019.py y experimentos/01_banco_2019/02_entrenar_main.py.
PARAMS = dict(objective='binary', metric='auc', boosting='gbdt', max_bin=31,
              bagging_freq=1, lambda_l1=0.0, lambda_l2=0.0, min_gain_to_split=0.0,
              feature_pre_filter=False, num_threads=8, deterministic=True,
              force_col_wise=True, verbose=-1, num_leaves=113,
              min_data_in_leaf=1852, learning_rate=0.01391671442151648,
              feature_fraction=0.29874911813255606,
              bagging_fraction=0.7560705071238571, data_random_seed=979201)
# Etapa 30: el aviso, 1,5 veces la tasa mensual de positivos más alta de 2019 (1,17 %, 201903; de
# 201901 a 201908). Los umbrales van en config/e2e_trial.json; sin las claves no hay control.
LABEL_CHECK_FILE = 'control_clase.json'
FIRST_SEEDS = [294103, 342929, 161093, 677561, 431077, 330679, 511579, 312773, 118147, 567529]


def shift_month(month, delta):
    year, index = divmod(month // 100 * 12 + month % 100 - 1 + delta, 12)
    return year * 100 + index + 1


def window(month, size):
    """Meses de entrenamiento para puntuar `month`: los `size` meses que terminan en t-2."""
    return [shift_month(month, -k) for k in range(size + 1, 1, -1)]


def production_seeds():
    import numpy as np
    sieve = np.ones(1_000_000, dtype=bool); sieve[:2] = False
    for i in range(2, 1001):
        if sieve[i]: sieve[i * i::i] = False
    primes = np.flatnonzero(sieve[100_000:]) + 100_000
    seeds = np.random.default_rng(979201).choice(primes, size=20, replace=False).tolist()
    if seeds[:10] != FIRST_SEEDS:
        raise ValueError('Cambió la generación de semillas de producción')
    return seeds


def validate_config(refresh, strategies, official):
    """Valida el bloque `refresh` de workflow.json y completa los valores por defecto."""
    if not isinstance(refresh, dict):
        raise ValueError('Configuración del refresco inválida')
    r = dict(dict(window_months=4, seeds=3, num_boost_round=451, threads=8, max_seconds=450,
                  prune_matrices=True, max_positive_rate=None, exclude_positive_rate=None), **refresh)
    for key in ('max_positive_rate', 'exclude_positive_rate'):
        rate = r[key]
        if rate is not None and (type(rate) not in (int, float) or not 0 < rate < 1):
            raise ValueError(f'{key} tiene que estar entre 0 y 1')
    if None not in (r['max_positive_rate'], r['exclude_positive_rate']) and r['exclude_positive_rate'] < r['max_positive_rate']:
        raise ValueError('exclude_positive_rate no puede ser menor que max_positive_rate')
    s = next((x for x in strategies if x['id'] == r.get('strategy')), None)
    ints = dict(window_months=(1, 17), seeds=(1, 20), num_boost_round=(1, 10000),
                threads=(1, 64), max_seconds=(1, 900))
    if (s is None or s['id'] != official or s['comparison_only']
            or any(type(r[k]) is not int or not lo <= r[k] <= hi for k, (lo, hi) in ints.items())
            or type(r['prune_matrices']) is not bool):
        raise ValueError('Configuración del refresco inválida: tiene que ser la estrategia oficial')
    return r


# ---------------------------------------------------------------- columnas guardadas
def matrix_dir(root, plan_sha256):
    return Path(root) / 'state' / 'matrices' / plan_sha256[:16]


def _ingestions(db, month):
    from .ingestion.duckdb import read_duckdb_sql
    return [dict(zip(('month', 'rows', 'input_sha256', 'schema_sha256'), r))
            for r in db.execute(read_duckdb_sql('feature_history.sql'), [month]).fetchall()]


class MatrixSink:
    """Junta las filas que se puntúan y las guarda como columnas del mes."""

    def __init__(self, root, month, plan, rows, *, prune_before=None):
        import numpy as np
        self.np, self.root, self.month, self.plan = np, Path(root), month, plan
        self.matrix = np.empty((rows, len(plan.columns)), dtype=np.float32)
        self.ids = np.empty(rows, dtype=np.int64)
        self.count, self.prune_before = 0, prune_before
        self.validation = None

    def keep_validation(self, validation):
        """El dictamen de la matriz antes de lo que agrega cada modelo (etapa 22)."""
        self.validation = validation

    def add(self, ids, matrix):
        n = len(ids)
        if self.count + n > len(self.ids):
            raise ValueError('Más filas que las declaradas')
        self.ids[self.count:self.count + n] = ids
        self.matrix[self.count:self.count + n] = matrix
        self.count += n

    def save(self, source_ingestions):
        np = self.np
        if self.count != len(self.ids):
            raise ValueError('Columnas incompletas: no se guardan')
        if not (np.diff(self.ids) > 0).all():
            raise ValueError('Clientes fuera de orden o repetidos')
        folder = matrix_dir(self.root, self.plan.sha256); folder.mkdir(parents=True, exist_ok=True)
        meta = dict(month=self.month, rows=int(self.count), columns=len(self.plan.columns),
                    plan_sha256=self.plan.sha256, source_ingestions=source_ingestions,
                    ids_sha256=hashlib.sha256(self.ids.tobytes()).hexdigest())
        for name, array in ((f'{self.month}.ids.npy', self.ids), (f'{self.month}.npy', self.matrix)):
            tmp = folder / ('.' + name + '.tmp')
            with tmp.open('wb') as f:
                np.save(f, array, allow_pickle=False); f.flush(); os.fsync(f.fileno())
            os.replace(tmp, folder / name)
        meta['bytes'] = (folder / f'{self.month}.npy').stat().st_size
        tmp = folder / f'.{self.month}.json.tmp'
        tmp.write_text(json.dumps(meta, sort_keys=True), encoding='utf-8')
        os.replace(tmp, folder / f'{self.month}.json')   # el json va último: marca el guardado completo
        pruned = prune_matrices(self.root, self.plan.sha256, self.prune_before)
        return dict(month=self.month, rows=int(self.count), bytes=meta['bytes'], pruned=pruned)


def prune_matrices(root, plan_sha256, before):
    """Borra las columnas guardadas de los meses anteriores a `before` (None: no borra nada)."""
    pruned = []
    if before is not None:
        folder = matrix_dir(root, plan_sha256)
        for meta_path in folder.glob('*.json'):
            m = int(meta_path.stem)
            if m < before:
                meta_path.unlink()
                for suffix in ('.npy', '.ids.npy'):
                    (folder / f'{m}{suffix}').unlink(missing_ok=True)
                pruned.append(m)
    return sorted(pruned)


def save_history_matrix(db_path, root, month, plan_path, *, threads=8, memory_limit_gb=96):
    """Carga inicial: calcula y guarda las columnas de un mes de historia ya cargado."""
    import numpy as np
    from .features import DuckDBFeatureReader, load_plan
    plan = load_plan(plan_path)
    reader = DuckDBFeatureReader(db_path, threads=threads, memory_limit_gb=memory_limit_gb)
    started = time.monotonic()
    with reader.rows(month, plan) as (cursor, source):
        if source['missing_history_months']:
            raise ValueError('Historia incompleta: no se guardan columnas')
        sink = MatrixSink(root, month, plan, source['rows'])
        batch = []
        for row in cursor:
            batch.append(row)
            if len(batch) == 4096:
                sink.add([r[0] for r in batch], np.asarray([r[1:] for r in batch], dtype=np.float32)); batch = []
        if batch:
            sink.add([r[0] for r in batch], np.asarray([r[1:] for r in batch], dtype=np.float32))
        result = sink.save(source['source_ingestions'])
    result['seconds'] = round(time.monotonic() - started, 3)
    return result


def load_matrix(db, root, plan, month):
    """Columnas guardadas de un mes, verificadas contra las ingestas de la base."""
    import numpy as np
    folder = matrix_dir(root, plan.sha256)
    meta_path = folder / f'{month}.json'
    if not meta_path.exists():
        raise FileNotFoundError(f'No están guardadas las columnas de {month}')
    meta = json.loads(meta_path.read_text(encoding='utf-8'))
    current = {r['month']: r for r in _ingestions(db, month)}
    if (meta['month'] != month or meta['plan_sha256'] != plan.sha256 or meta['columns'] != len(plan.columns)
            or any(current.get(r['month']) != r for r in meta['source_ingestions'])):
        raise ValueError(f'Las columnas guardadas de {month} no corresponden a la base actual')
    ids = np.load(folder / f'{month}.ids.npy', allow_pickle=False)
    matrix = np.load(folder / f'{month}.npy', mmap_mode='r', allow_pickle=False)
    if (matrix.shape != (meta['rows'], meta['columns']) or matrix.dtype != np.float32
            or hashlib.sha256(ids.tobytes()).hexdigest() != meta['ids_sha256']):
        raise ValueError(f'Columnas guardadas de {month} incompletas o alteradas')
    return ids, matrix, meta


def labels(db, month, ids):
    """Clase de cada cliente de `month` según su presencia en los dos meses siguientes."""
    import numpy as np
    m1, m2 = shift_month(month, 1), shift_month(month, 2)
    loaded = {r[0]: r[1] for r in db.execute('SELECT month, rows FROM ops.ingestions WHERE month IN (?,?,?)',
                                              [month, m1, m2]).fetchall()}
    if set(loaded) != {month, m1, m2}:
        raise ValueError(f'La clase de {month} todavía no maduró: faltan {sorted({month, m1, m2} - set(loaded))}')
    rows = db.execute('''SELECT a.numero_de_cliente, CASE WHEN b.numero_de_cliente IS NULL THEN 'BAJA+1'
        WHEN c.numero_de_cliente IS NULL THEN 'BAJA+2' ELSE 'CONTINUA' END
        FROM (SELECT numero_de_cliente FROM core.clientes_mes WHERE foto_mes=?) a
        LEFT JOIN (SELECT DISTINCT numero_de_cliente FROM core.clientes_mes WHERE foto_mes=?) b USING(numero_de_cliente)
        LEFT JOIN (SELECT DISTINCT numero_de_cliente FROM core.clientes_mes WHERE foto_mes=?) c USING(numero_de_cliente)
        ORDER BY a.numero_de_cliente''', [month, m1, m2]).fetchall()
    got = np.array([r[0] for r in rows], dtype=np.int64)
    if len(rows) != loaded[month] or not np.array_equal(got, ids):
        raise ValueError(f'Los clientes de la clase de {month} no coinciden con sus columnas')
    return np.array([r[1] for r in rows])


# ---------------------------------------------------------------- entrenamiento
def check_labels(parts, exclude_rate, *, warn_rate=None):
    """Etapa 30: qué meses de la ventana se usan. Devuelve (los que quedan, el control por mes).

    La clase de un mes depende de la presencia de sus clientes en los dos meses siguientes: si a
    uno de esos meses le faltan clientes, aparecen bajas que no existen. Un mes con más positivos
    que `warn_rate` queda marcado como sospechoso; con más que `exclude_rate`, además queda afuera.
    Sin umbrales (None) se usan todos, como antes."""
    import numpy as np
    check = []
    for m, ids, _, classes, _ in parts:
        positives = int(np.isin(classes, ['BAJA+1', 'BAJA+2']).sum())
        rate = positives / len(classes) if len(classes) else 0.0
        check.append(dict(month=m, rows=int(len(classes)), positives=positives, positive_rate=round(rate, 6),
                          suspect=any(r is not None and rate > r for r in (warn_rate, exclude_rate)),
                          excluded=exclude_rate is not None and rate > exclude_rate))
    kept = [p for p, c in zip(parts, check) if not c['excluded']]
    return kept, check


def train_package(db_path, root, month, plan_path, refresh, strategy_id, out_dir):
    """Entrena el paquete del refresco para puntuar `month`. Corre en el proceso hijo."""
    import duckdb
    import lightgbm as lgb
    import numpy as np
    from .features import load_plan
    if lgb.__version__ != '4.7.0':
        raise ValueError('Se espera LightGBM 4.7.0')
    plan = load_plan(plan_path)
    plan_json = json.loads(Path(plan_path).read_text(encoding='utf-8'))
    months = window(month, refresh['window_months'])
    times, started = {}, time.monotonic()
    db = duckdb.connect(str(db_path), read_only=True)
    try:
        db.execute('SET enable_progress_bar=false')
        parts = []
        for m in months:
            ids, matrix, meta = load_matrix(db, root, plan, m)
            parts.append((m, ids, matrix, labels(db, m, ids), meta))
    finally:
        db.close()
    times['read_seconds'] = round(time.monotonic() - started, 3)
    # Etapa 30: el control de la clase queda escrito antes de entrenar, también si no queda ningún mes.
    parts, check = check_labels(parts, refresh.get('exclude_positive_rate'), warn_rate=refresh.get('max_positive_rate'))
    excluded = [c['month'] for c in check if c['excluded']]
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    (out / LABEL_CHECK_FILE).write_text(json.dumps(dict(max_positive_rate=refresh.get('max_positive_rate'),
                                                        exclude_positive_rate=refresh.get('exclude_positive_rate'),
                                                        months=check), indent=2), encoding='utf-8')
    if not parts:
        raise ValueError('Ningún mes de la ventana tiene una clase confiable')
    months = [p[0] for p in parts]
    rows = sum(len(p[1]) for p in parts)
    classes = np.concatenate([p[3] for p in parts])
    if not set(classes) <= {'CONTINUA', 'BAJA+1', 'BAJA+2'}:
        raise ValueError('Clases inesperadas')
    seeds = production_seeds()[:refresh['seeds']]
    params = dict(PARAMS, num_threads=refresh['threads'])
    provenance = dict(schema_version=1, release_id=None, strategy=strategy_id,
        source_commit=plan_json.get('source_commit'), training_months=months,
        source_months=sorted(set(months) | {shift_month(months[-1], 1), month}),
        training_rows=int(rows), label_counts={c: int((classes == c).sum()) for c in sorted(set(classes))},
        target=dict(positive=['BAJA+1', 'BAJA+2'], weight_baja2=3,
                    score_semantics='weighted_binary_score_not_calibrated_baja2_probability'),
        feature_plan=plan_json, feature_plan_sha256=hashlib.sha256(canonical(plan_json).encode()).hexdigest(),
        matrices=[dict(month=p[0], rows=p[4]['rows'], ids_sha256=p[4]['ids_sha256'],
                       source_ingestions=p[4]['source_ingestions']) for p in parts],
        params=params, num_boost_round=refresh['num_boost_round'], seeds=seeds, seed_offset=0,
        aggregation='arithmetic_mean', purpose='REFRESCO_MENSUAL', trainer='churn_pipeline.refresh',
        refresh=dict(scores_month=month, window_months=refresh['window_months'], label_rule=LABEL_RULE,
                     **(dict(excluded_months=excluded, exclude_positive_rate=refresh['exclude_positive_rate'])
                        if excluded else {})),
        environment=dict(python=platform.python_version(), numpy=np.__version__,
                         duckdb=duckdb.__version__, lightgbm=lgb.__version__),
        campaign_policy=None)
    tag = hashlib.sha256(canonical(dict(provenance, environment=None)).encode()).hexdigest()[:10]
    provenance['release_id'] = f'refresco-{month}-{tag}'
    signature = hashlib.sha256(canonical(provenance).encode()).hexdigest()
    t = time.monotonic()
    X = np.empty((rows, len(plan.columns)), dtype=np.float32)
    offset = 0
    for p in parts:
        X[offset:offset + len(p[1])] = p[2]; offset += len(p[1])
    del parts
    sample = X[::max(1, len(X) // 256)][:256].copy()
    y = np.isin(classes, ['BAJA+1', 'BAJA+2']).astype(np.int8)
    weight = np.where(classes == 'BAJA+2', 3, 1).astype(np.float32)
    data = lgb.Dataset(X, label=y, weight=weight, feature_name=list(plan.columns),
        params={k: params[k] for k in ('max_bin', 'feature_pre_filter', 'data_random_seed', 'num_threads')},
        free_raw_data=True).construct()
    del X
    times['dataset_seconds'] = round(time.monotonic() - t, 3)
    models, seconds = [], []
    for seed in seeds:
        t = time.monotonic()
        model = lgb.train(dict(params, seed=seed), data, num_boost_round=refresh['num_boost_round'])
        name = f'model_{seed}.txt'; tmp = out / (name + '.tmp')
        model.save_model(str(tmp))
        restored = lgb.Booster(model_file=str(tmp))
        a, b = model.predict(sample, num_threads=refresh['threads']), restored.predict(sample, num_threads=refresh['threads'])
        if (not np.array_equal(a, b) or not np.isfinite(a).all() or ((a < 0) | (a > 1)).any()
                or restored.feature_name() != list(plan.columns)
                or restored.current_iteration() != refresh['num_boost_round']):
            raise ValueError('El modelo guardado no cumple el contrato')
        os.replace(tmp, out / name)
        models.append(dict(seed=seed, file=name, sha256=digest(out / name), roundtrip_exact=True))
        seconds.append(round(time.monotonic() - t, 3))
    manifest = dict(provenance, training_signature=signature, models=models, status='TRAINED_NOT_ACTIVATED')
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf-8')
    times.update(seconds_per_seed=seconds, total_seconds=round(time.monotonic() - started, 3), rows=int(rows))
    (out / 'tiempos.json').write_text(json.dumps(times, indent=2), encoding='utf-8')
    return manifest['release_id']


def _child(db_path, root, month, plan_path, refresh, strategy_id, out_dir, passive=False):
    from .demoras_prueba import wait
    wait('reentrenamiento')   # etapa 24: solo en pruebas; en producción no hace nada
    if passive:
        # Etapa 22: si otro proceso usa la máquina a la vez, los hilos de LightGBM esperan
        # durmiendo y no girando. No cambia el modelo, solo cómo esperan los hilos.
        os.environ['OMP_WAIT_POLICY'] = 'PASSIVE'
    train_package(db_path, root, month, plan_path, refresh, strategy_id, out_dir)


def latest_refresh(root, strategy, month, plan_path):
    """El paquete refrescado instalado más reciente para puntuar antes de `month`."""
    best = None
    for manifest in (Path(root) / 'artifacts/models/releases').glob('refresco-*/manifest.json'):
        try:
            m = verify(manifest.parent, plan_path)
        except ValueError:
            continue
        r = m.get('refresh') or {}
        if m['strategy'] == strategy['id'] and r.get('scores_month', month) < month:
            if best is None or r['scores_month'] > best[0]:
                best = (r['scores_month'], manifest.parent)
    return best


def fallback_release(root, strategy, month):
    """El respaldo del reentrenamiento: el reentrenado instalado más reciente o, si no hay, el fijo.

    Lo usan run_refresh (cuando el reentrenamiento falla) y el CSV provisorio (etapa 23): los dos
    eligen el mismo paquete. `strategy['release']` tiene que ser el fijo de la configuración."""
    fallback = latest_refresh(root, strategy, month, strategy['plan'])
    return (str(fallback[1]), 'PREVIOUS_REFRESH') if fallback else (strategy['release'], 'STATIC')


def refresh_limit(max_seconds, deadline, now=None):
    """Etapa 24: el tope del reentrenamiento es el menor entre `max_seconds` y lo que queda hasta
    `deadline` (el reloj del mes menos la reserva de cierre, en time.monotonic). Sin deadline,
    `max_seconds`. Devuelve (segundos, True si lo puso el reloj del mes)."""
    if deadline is None: return float(max_seconds), False
    left = deadline - (time.monotonic() if now is None else now)
    return (max(0.0, left), True) if left < max_seconds else (float(max_seconds), False)


def label_check(report, temp):
    """Etapa 30: suma al reporte el control de la clase y sus avisos: un mes sospechoso que se
    entrenó igual, y un mes que quedó afuera."""
    try:
        check = json.loads((Path(temp) / LABEL_CHECK_FILE).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return
    report['label_check'] = check
    excluded = [c['month'] for c in check['months'] if c['excluded']]
    kept = [c['month'] for c in check['months'] if c.get('suspect') and not c['excluded']]
    if kept:
        report['suspect_months'] = kept
        report.setdefault('issues', []).append(dict(code='REFRESH_MONTH_LABELS_SUSPECT', severity='WARNING',
                                                    count=len(kept)))
    if excluded:
        report['excluded_months'] = excluded
        report.setdefault('issues', []).append(dict(code='REFRESH_MONTH_LABELS_EXCLUDED', severity='WARNING',
                                                    count=len(excluded)))
    if kept or excluded:
        report['status'] = 'VALID_WITH_WARNINGS'


def run_refresh(db_path, root, month, cfg, *, passive=False, deadline=None):
    """Entrena e instala el paquete del mes, o elige el respaldo. Nunca lanza por el refresco.

    deadline (etapa 24): hasta cuándo puede correr, en time.monotonic; lo pone el reloj del mes."""
    refresh = cfg['refresh']
    strategy = next(s for s in cfg['strategies'] if s['id'] == refresh['strategy'])
    static = strategy['release']
    months = window(month, refresh['window_months'])
    report = dict(month=month, strategy=strategy['id'], window=months, seeds=refresh['seeds'],
                  max_seconds=refresh['max_seconds'], static_release=Path(static).name)
    started = time.monotonic()
    limit, by_month_clock = refresh_limit(refresh['max_seconds'], deadline, started)
    report.update(limit_seconds=round(limit, 3), limit_from_month_clock=by_month_clock)
    work = Path(root) / 'artifacts/models/refresh_work'; work.mkdir(parents=True, exist_ok=True)
    temp = Path(tempfile.mkdtemp(prefix=f'{month}-', dir=work))
    error = None; cut = False
    try:
        if limit <= 0:
            cut = True
            raise TimeoutError('No queda tiempo del mes para reentrenar')
        ctx = multiprocessing.get_context('spawn')
        child = ctx.Process(target=_child, args=(str(db_path), str(root), month, strategy['plan'],
                                                 refresh, strategy['id'], str(temp), passive))
        child.start(); child.join(limit)
        if child.is_alive():
            cut = True
            child.terminate(); child.join(10)
            if child.is_alive(): child.kill(); child.join()
            raise TimeoutError(f'El refresco superó el tope de {limit:.0f} s')
        if child.exitcode != 0:
            raise RuntimeError(f'El proceso del refresco terminó con código {child.exitcode}')
        installed = install(temp, root, strategy['plan'])
        m = verify(installed, strategy['plan'])
        if max(m['training_months']) > shift_month(month, -2) or m['refresh']['scores_month'] != month:
            raise ValueError('El paquete del refresco usa clase posterior a t-2')
        times = json.loads((temp / 'tiempos.json').read_text(encoding='utf-8'))
        report.update(status='VALID', passed=True, issues=[], release=str(installed),
                      release_id=m['release_id'], source='REFRESHED', training_months=m['training_months'],
                      training_rows=m['training_rows'], timings=times)
    except Exception as exc:   # el refresco nunca frena el mes: se usa el respaldo
        error = exc
        release, source = fallback_release(root, dict(strategy, release=static), month)
        report.update(status='VALID_WITH_WARNINGS', passed=True, release=release,
                      release_id=Path(release).name, source=source, error_type=type(exc).__name__,
                      error=str(exc)[:300],
                      issues=[dict(code='REFRESH_FAILED_FALLBACK_' + source, severity='WARNING', count=1)])
        if cut and by_month_clock:   # etapa 24: lo cortó el reloj del mes, no su tope propio
            report['issues'].append(dict(code='REFRESH_CUT_MONTH_TIME', severity='WARNING', count=1))
    finally:
        label_check(report, temp)   # etapa 30: antes de borrar la carpeta de trabajo
        shutil.rmtree(temp, ignore_errors=True)
    report['seconds'] = round(time.monotonic() - started, 3)
    contract = dict(window_months=refresh['window_months'], seeds=refresh['seeds'], label_rule=LABEL_RULE,
                    num_boost_round=refresh['num_boost_round'])
    for key in ('max_positive_rate', 'exclude_positive_rate'):   # etapa 30; sin control, el contrato de antes
        if refresh.get(key) is not None:
            contract[key] = refresh[key]
    report['contract_sha256'] = hashlib.sha256(canonical(contract).encode()).hexdigest()
    return report, error
