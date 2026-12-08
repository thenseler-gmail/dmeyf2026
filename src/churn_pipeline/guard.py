"""Nodo 03A_GUARDIA: detectar columnas rotas del mes y reparar las que llegan en cero.

Integra al pipeline lo medido en experimentos/06, 07 y 09 (banco de 2019: +6,33 M por
mes de ganancia esperada). Corre después de cargar el mes y antes de la imputación,
el refresco y el scoring, sobre `core.clientes_mes`.

Detector (etapas 06 y 07). Para cada columna se compara el mes t con su referencia r:
el mes anterior o, si ahí estaba rota, el último mes en que estaba sana. Cinco señales
sobre los clientes presentes en los dos meses:
  - ceros:    fracción de ceros en t;
  - vacios:   fracción de vacíos en t;
  - corr:     correlación entre t y r (clientes con los dos valores);
  - iguales:  fracción con el mismo valor exacto en t y en r;
  - cociente: mediana de t / r (clientes con los dos valores distintos de 0).
La columna se marca si alguna señal sale de su rango normal a esa distancia en meses
(archivo de rangos, con su sha256 fijado en la configuración):
  - ceros o vacíos: más que el máximo normal + 0,10;
  - corr: menos que la mitad del mínimo normal (si el mínimo es positivo);
  - iguales, o ceros a la baja: menos que la mitad del mínimo (si el mínimo es al menos 0,02);
  - cociente: fuera del rango normal estirado un 20 % para cada lado.

Reparación (etapa 09). Solo las columnas marcadas con ceros a la suba: cada cliente
recibe su valor en el mes de referencia; el que no estaba en ese mes queda vacío.

Reparación por familia (etapa 21; solo si la configuración trae el archivo de familias).
Una columna marcada se repara si todas sus alarmas son de mezcla, ruido o escala
(corr_baja, iguales_baja, ceros_baja, cociente_fuera) y ninguna otra columna de su
familia tiene ese mes una marca de ese tipo: se movió sola, como las roturas de columnas
sueltas que describió la cátedra. Si se movió con su familia, parece un cambio real y
queda marcada sin tocar. Las marcas de cero o de media columna no cuentan. Cada cliente
presente en la referencia recibe su valor de ese mes; el que no estaba conserva el valor
con que llegó (un vacío, en columnas que nunca tuvieron vacíos al entrenar, LightGBM lo
lee como cero). Sin el archivo de familias, la guardia hace lo de la etapa 12.

Qué mes cuenta como roto para elegir la referencia: las marcas que la guardia guardó
(todas, no solo las reparadas) y, para los meses donde no corrió, las máscaras del plan
(`broken_masks`). Por eso el estado tiene que armarse con la guardia activa desde el
primer mes procesado.

Límite de antigüedad de la referencia (etapa 26; solo si la configuración trae
`max_reference_age` = k). Una marca con alarmas solo de mezcla, ruido o escala cuya
referencia está a más de k meses (distancia real) no se repara y se acepta: la columna entra
como llegó y ese mes deja de contar como roto para elegir la referencia de los meses
siguientes (`ops.guard_accepted`). Así una columna marcada varios meses seguidos no queda
congelada en un valor cada vez más viejo (en 2019, `mpayroll` en el junio del aguinaldo).
Ese mes la marca sigue contando como compañera para la regla de familias. Las marcas de
cero y de media columna no se aceptan nunca: `ceros_sube` no depende de la referencia.

Columnas que faltaban en el CSV (etapa 25; solo si el saneado de la entrada las completó vacías y
las pasa en `absent_columns`). Llevan la alarma `columna_ausente` y se reparan como una columna en
cero: cada cliente recibe su valor en la referencia. No cuentan para la regla de familias ni para
el límite de antigüedad. En un mes sin saneado la lista está vacía y nada cambia.

Todo en una transacción, una sola vez por mes (`ops.guard_runs`). Si algo falla, el mes
queda como llegó y el workflow registra un aviso: la guardia nunca frena el pipeline.
"""
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import time

GUARD_NODE = '03A_GUARDIA'
SIGNALS = ('ceros', 'vacios', 'corr', 'iguales', 'cociente')
KEYS = ('foto_mes', 'numero_de_cliente')
MAX_DISTANCE = 4

# Regla de la etapa 06: fijada antes de medir; no se ajusta.
MARGIN_FRACTION = 0.10
MIN_FACTOR = 0.5
MIN_APPLICABLE = 0.02
STRETCH_RATIO = 1.2

ALARM_TYPE = dict(ceros_sube='cero', vacios_sube='media_columna', corr_baja='mezcla',
                  iguales_baja='ruido', ceros_baja='ruido', cociente_fuera='escala',
                  columna_ausente='columna_ausente')
REPAIR_ALARM = 'ceros_sube'
ABSENT_ALARM = 'columna_ausente'   # etapa 25: la columna faltaba en el CSV y el saneado la completó vacía
FAMILY_ALARMS = frozenset({'corr_baja', 'iguales_baja', 'ceros_baja', 'cociente_fuera'})

DDL = (
    'CREATE SCHEMA IF NOT EXISTS ops',
    '''CREATE TABLE IF NOT EXISTS ops.guard_runs (
        month INTEGER PRIMARY KEY, ranges_sha256 VARCHAR NOT NULL, first_month INTEGER NOT NULL,
        marked INTEGER NOT NULL, repaired INTEGER NOT NULL, detect_seconds DOUBLE NOT NULL,
        repair_seconds DOUBLE NOT NULL, recorded_at VARCHAR NOT NULL)''',
    '''CREATE TABLE IF NOT EXISTS ops.guard_marks (
        month INTEGER NOT NULL, column_name VARCHAR NOT NULL, reference_month INTEGER NOT NULL,
        distance INTEGER NOT NULL, alarms VARCHAR NOT NULL, repaired BOOLEAN NOT NULL,
        signals JSON NOT NULL, PRIMARY KEY(month, column_name))''',
    # Etapa 26: tabla aparte para no cambiar el esquema de guard_marks en bases ya creadas.
    '''CREATE TABLE IF NOT EXISTS ops.guard_accepted (
        month INTEGER NOT NULL, column_name VARCHAR NOT NULL, reference_month INTEGER NOT NULL,
        PRIMARY KEY(month, column_name))''',
)


def shift_month(month, delta):
    year, index = divmod(month // 100 * 12 + month % 100 - 1 + delta, 12)
    return year * 100 + index + 1


def distance(month, reference):
    return (month // 100 * 12 + month % 100) - (reference // 100 * 12 + reference % 100)


def file_sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_ranges(path, expected_sha=None):
    """{(columna, distancia): {señal: dict(minimo, maximo, n)}}, con distancias 1..4 completas."""
    path = Path(path)
    sha = file_sha256(path)
    if expected_sha is not None and sha != expected_sha:
        raise ValueError('Archivo de rangos de la guardia distinto del fijado en la configuración')
    ranges = {}
    with path.open(encoding='utf-8') as handle:
        for row in csv.DictReader(handle):
            ranges.setdefault((row['columna'], int(row['distancia'])), {})[row['senal']] = dict(
                minimo=float(row['minimo']) if row['minimo'] else None,
                maximo=float(row['maximo']) if row['maximo'] else None, n=int(row['n']))
    columns = sorted({c for c, _ in ranges})
    for c in columns:
        for d in range(1, MAX_DISTANCE + 1):
            if set(ranges.get((c, d), {})) != set(SIGNALS):
                raise ValueError(f'Rangos de la guardia incompletos: {c}, distancia {d}')
    return ranges, columns, sha


def load_families(path, expected_sha=None):
    """{columna: familia} del archivo de familias (etapa 21), con cada columna en una sola familia."""
    path = Path(path)
    sha = file_sha256(path)
    if expected_sha is not None and sha != expected_sha:
        raise ValueError('Archivo de familias de la guardia distinto del fijado en la configuración')
    data = json.loads(path.read_text(encoding='utf-8'))
    families = data.get('familias') if isinstance(data, dict) else None
    if not isinstance(families, dict) or not families:
        raise ValueError('Archivo de familias inválido')
    family_of = {}
    for name, cols in families.items():
        if not isinstance(cols, list) or not cols or not all(isinstance(c, str) for c in cols):
            raise ValueError(f'Familia inválida: {name}')
        for c in cols:
            if c in family_of:
                raise ValueError(f'Columna en dos familias: {c}')
            family_of[c] = name
    return family_of, sha


def validate_config(guard, base):
    """Sección `guard`: {"ranges": <csv>, "ranges_sha256": <sha256>} y, opcional, "families" + "families_sha256"."""
    if not isinstance(guard, dict) or not isinstance(guard.get('ranges'), str):
        raise ValueError('Configuración de la guardia inválida')
    if not re.fullmatch('[0-9a-f]{64}', guard.get('ranges_sha256', '')):
        raise ValueError('Fijar el sha256 de los rangos de la guardia')
    out = dict(guard, ranges=str((Path(base) / guard['ranges']).resolve()))
    if 'families' in guard or 'families_sha256' in guard:
        if not isinstance(guard.get('families'), str) or not re.fullmatch('[0-9a-f]{64}', guard.get('families_sha256', '')):
            raise ValueError('Familias de la guardia: fijar el archivo y su sha256')
        out['families'] = str((Path(base) / guard['families']).resolve())
    if 'max_reference_age' in guard:
        check_max_reference_age(guard['max_reference_age'])
    # Los archivos y sus sha256 se controlan al correr: si no coinciden, el nodo avisa y el mes sigue.
    return out


def check_max_reference_age(value):
    """k de la etapa 26: entero de al menos 1 (meses entre el mes y su referencia)."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError('Antigüedad máxima de la referencia de la guardia: un entero de al menos 1')
    return value


def contract_sha256(guard):
    """Contrato del nodo para el registro de calidad: los rangos y, si hay, las familias y el k."""
    k = guard.get('max_reference_age')
    if not guard.get('families_sha256') and k is None:
        return guard['ranges_sha256']
    text = guard['ranges_sha256'] + (guard.get('families_sha256') or '')
    if k is not None:
        text += f':max_reference_age={k}'
    return hashlib.sha256(text.encode()).hexdigest()


def plan_masks(plan_path):
    plan = json.loads(Path(plan_path).read_text(encoding='utf-8'))
    return {(int(m), c) for m, cols in plan.get('broken_masks', {}).items() for c in cols}


def alarms(s, r):
    """Señales fuera del rango normal. `s`: señales del mes; `r`: rangos de la columna a esa distancia."""
    out = []
    for signal, alarm in (('ceros', 'ceros_sube'), ('vacios', 'vacios_sube')):
        mx = r[signal]['maximo']
        if s[signal] is not None and mx is not None and s[signal] > mx + MARGIN_FRACTION:
            out.append(alarm)
    mn = r['corr']['minimo']
    if s['corr'] is not None and mn is not None and mn > 0 and s['corr'] < MIN_FACTOR * mn:
        out.append('corr_baja')
    for signal, alarm in (('iguales', 'iguales_baja'), ('ceros', 'ceros_baja')):
        mn = r[signal]['minimo']
        if s[signal] is not None and mn is not None and mn >= MIN_APPLICABLE and s[signal] < MIN_FACTOR * mn:
            out.append(alarm)
    mn, mx = r['cociente']['minimo'], r['cociente']['maximo']
    if s['cociente'] is not None and mn is not None:
        low = mn / STRETCH_RATIO if mn > 0 else mn * STRETCH_RATIO
        high = mx * STRETCH_RATIO if mx > 0 else mx / STRETCH_RATIO
        if not low <= s['cociente'] <= high:
            out.append('cociente_fuera')
    return out


def quote(column):
    return '"' + column.replace('"', '""') + '"'


def signals(db, month, reference, columns):
    """Las cinco señales de cada columna para el par (mes, referencia), en una consulta."""
    parts = []
    for c in columns:
        a, b = 'a.' + quote(c), 'b.' + quote(c)
        parts += [f'avg(CASE WHEN {a} = 0 THEN 1.0 ELSE 0.0 END)',
                  f'avg(CASE WHEN {a} IS NULL THEN 1.0 ELSE 0.0 END)',
                  f'corr({a}, {b})',
                  f'avg(CASE WHEN {a} IS NULL OR {b} IS NULL THEN NULL WHEN {a} = {b} THEN 1.0 ELSE 0.0 END)',
                  f'median(CASE WHEN {a} <> 0 AND {b} <> 0 THEN {a} / {b} END)']
    row = db.execute(f'SELECT {", ".join(parts)} FROM core.clientes_mes a JOIN core.clientes_mes b '
                     'USING (numero_de_cliente) WHERE a.foto_mes = ? AND b.foto_mes = ?',
                     [month, reference]).fetchone()
    return {c: dict(zip(SIGNALS, row[5 * i:5 * i + 5])) for i, c in enumerate(columns)}


def clean(value):
    return None if value is None or (isinstance(value, float) and not math.isfinite(value)) else round(value, 4)


def broken_cells(db, month, masks):
    """Celdas rotas anteriores a `month`: marcas de la guardia (menos las aceptadas por antigüedad,
    etapa 26) y máscaras de meses sin guardia."""
    guarded = {r[0] for r in db.execute('SELECT month FROM ops.guard_runs WHERE month < ?', [month]).fetchall()}
    marks = {(m, c) for m, c in db.execute('SELECT month, column_name FROM ops.guard_marks WHERE month < ?',
                                           [month]).fetchall()}
    accepted = {(m, c) for m, c in db.execute('SELECT month, column_name FROM ops.guard_accepted WHERE month < ?',
                                              [month]).fetchall()}
    return (marks - accepted) | {(m, c) for m, c in masks if m < month and m not in guarded}


def stale_marks(marks, month, max_reference_age):
    """Etapa 26: marcas de solo mezcla, ruido o escala con la referencia a más de k meses (distancia real)."""
    if max_reference_age is None:
        return []
    return sorted(c for c, m in marks.items() if m['alarms'] and set(m['alarms']) <= FAMILY_ALARMS
                  and distance(month, m['reference']) > max_reference_age)


def detect(db, month, ranges, columns, masks, absent=()):
    """Marcas del mes: {columna: dict(referencia, distancia, alarmas, señales)} y segundos.
    `absent`: columnas que faltaban en el CSV (etapa 25); siempre se marcan."""
    first = db.execute('SELECT min(foto_mes) FROM core.clientes_mes').fetchone()[0]
    broken = broken_cells(db, month, masks)
    by_reference = {}
    for c in columns:
        r = shift_month(month, -1)
        while (r, c) in broken and r > first:
            r = shift_month(r, -1)
        by_reference.setdefault(r, []).append(c)
    loaded = {r[0] for r in db.execute('SELECT DISTINCT foto_mes FROM core.clientes_mes').fetchall()}
    t = time.monotonic()
    marks = {}
    for r, cols in sorted(by_reference.items()):
        if r not in loaded:   # sin mes de referencia no hay contra qué comparar
            continue
        d = min(distance(month, r), MAX_DISTANCE)
        for c, s in signals(db, month, r, cols).items():
            found = alarms(s, ranges[(c, d)])
            if c in absent:
                found = [*found, ABSENT_ALARM]
            if found:
                marks[c] = dict(reference=r, distance=d, alarms=found,
                                types=sorted({ALARM_TYPE[x] for x in found}),
                                signals={k: clean(v) for k, v in s.items()})
    return marks, first, time.monotonic() - t


def repair(db, month, marks):
    """Columnas en cero: valor del cliente en la referencia; vacío si no estaba. Devuelve lo cambiado."""
    by_reference = {}
    for c, m in sorted(marks.items()):
        if REPAIR_ALARM in m['alarms'] or ABSENT_ALARM in m['alarms']:
            by_reference.setdefault(m['reference'], []).append(c)
    t = time.monotonic()
    repaired = {}
    for r, cols in sorted(by_reference.items()):
        db.execute(f'UPDATE core.clientes_mes SET {", ".join(quote(c) + " = NULL" for c in cols)} WHERE foto_mes = ?',
                   [month])
        db.execute(f'UPDATE core.clientes_mes AS t SET {", ".join(quote(c) + " = r." + quote(c) for c in cols)} '
                   'FROM core.clientes_mes AS r WHERE t.foto_mes = ? AND r.foto_mes = ? '
                   'AND r.numero_de_cliente = t.numero_de_cliente', [month, r])
        filled = db.execute(f'SELECT {", ".join("count(" + quote(c) + ")" for c in cols)} '
                            'FROM core.clientes_mes WHERE foto_mes = ?', [month]).fetchone()
        for c, n in zip(cols, filled):
            repaired[c] = dict(reference=r, with_value=n)
    return repaired, time.monotonic() - t


def family_choice(marks, family_of):
    """Columnas que se movieron solas en su familia (se reparan) y las que se movieron con ella."""
    candidates = sorted(c for c, m in marks.items() if m['alarms'] and set(m['alarms']) <= FAMILY_ALARMS)
    per_family = {}
    for c in candidates:
        per_family.setdefault(family_of[c], []).append(c)
    alone = sorted(cols[0] for cols in per_family.values() if len(cols) == 1)
    moved = sorted(c for cols in per_family.values() if len(cols) > 1 for c in cols)
    return alone, moved


def repair_alone(db, month, marks, columns):
    """Valor del cliente en la referencia; el que no estaba en ella conserva el suyo."""
    by_reference = {}
    for c in columns:
        by_reference.setdefault(marks[c]['reference'], []).append(c)
    t = time.monotonic()
    repaired = {}
    for r, cols in sorted(by_reference.items()):
        db.execute(f'UPDATE core.clientes_mes AS t SET {", ".join(quote(c) + " = r." + quote(c) for c in cols)} '
                   'FROM core.clientes_mes AS r WHERE t.foto_mes = ? AND r.foto_mes = ? '
                   'AND r.numero_de_cliente = t.numero_de_cliente', [month, r])
        n = db.execute('SELECT count(*) FROM core.clientes_mes t JOIN core.clientes_mes r USING (numero_de_cliente) '
                       'WHERE t.foto_mes = ? AND r.foto_mes = ?', [month, r]).fetchone()[0]
        for c in cols:
            repaired[c] = dict(reference=r, with_reference=n, rule='familia')
    return repaired, time.monotonic() - t


def run_guard(db_path, month, ranges_path, masks, *, expected_sha=None, families_path=None, families_sha=None,
              max_reference_age=None, absent_columns=()):
    """Corre la guardia sobre un mes ya cargado. Devuelve el reporte del nodo."""
    import duckdb

    started = time.monotonic()
    if max_reference_age is not None:
        check_max_reference_age(max_reference_age)
    ranges, range_columns, sha = load_ranges(ranges_path, expected_sha)
    family_of = None
    if families_path is not None:
        family_of, families_sha = load_families(families_path, families_sha)
        if set(family_of) != set(range_columns):
            raise ValueError('Las familias de la guardia no cubren exactamente las columnas de los rangos')
    db = duckdb.connect(str(db_path))
    try:
        for statement in DDL:
            db.execute(statement)
        db.execute('BEGIN TRANSACTION')
        try:
            previous = db.execute('SELECT * FROM ops.guard_runs WHERE month = ?', [month]).fetchone()
            if previous:
                db.execute('ROLLBACK')
                return dict(month=month, status='VALID', passed=True, issues=[], already_guarded=True,
                            ranges_sha256=sha, seconds=round(time.monotonic() - started, 3))
            rows = db.execute('SELECT count(*) FROM core.clientes_mes WHERE foto_mes = ?', [month]).fetchone()[0]
            if rows == 0:
                raise ValueError('Mes no cargado: la guardia corre después de la carga')
            present = [r[0] for r in db.execute(
                "SELECT column_name FROM information_schema.columns WHERE table_schema = 'core' "
                "AND table_name = 'clientes_mes' ORDER BY ordinal_position").fetchall() if r[0] not in KEYS]
            columns = [c for c in present if c in set(range_columns)]
            absent = set(absent_columns) & set(columns)
            marks, first, detect_seconds = detect(db, month, ranges, columns, masks, absent)
            repaired, repair_seconds = repair(db, month, marks)
            # Etapa 26: lo viejo no se repara y se acepta; sigue contando como compañera de familia este mes.
            accepted = stale_marks(marks, month, max_reference_age)
            moved = []
            if family_of is not None:
                alone, moved = family_choice(marks, family_of)
                alone = [c for c in alone if c not in accepted]
                moved = [c for c in moved if c not in accepted]
                by_family, family_seconds = repair_alone(db, month, marks, alone)
                repaired.update(by_family); repair_seconds += family_seconds
            now = datetime.now(timezone.utc).isoformat()
            if marks:
                db.executemany('INSERT INTO ops.guard_marks VALUES (?,?,?,?,?,?,?)', [
                    [month, c, m['reference'], m['distance'], ','.join(m['alarms']), c in repaired,
                     json.dumps(m['signals'], sort_keys=True)] for c, m in sorted(marks.items())])
            if accepted:
                db.executemany('INSERT INTO ops.guard_accepted VALUES (?,?,?)',
                               [[month, c, marks[c]['reference']] for c in accepted])
            db.execute('INSERT INTO ops.guard_runs VALUES (?,?,?,?,?,?,?,?)',
                       [month, sha, first, len(marks), len(repaired), detect_seconds, repair_seconds, now])
            db.execute('COMMIT')
        except BaseException:
            db.execute('ROLLBACK')
            raise
    finally:
        db.close()
    issues = [dict(code='GUARD_ZERO_COLUMN_REPAIRED', severity='WARNING', column=c, count=rows)
              for c in sorted(repaired) if repaired[c].get('rule') != 'familia' and c not in absent]
    issues += [dict(code='GUARD_MISSING_COLUMN_REPAIRED', severity='WARNING', column=c, count=repaired[c]['with_value'])
               for c in sorted(repaired) if c in absent]
    issues += [dict(code='GUARD_FAMILY_COLUMN_REPAIRED', severity='WARNING', column=c, count=repaired[c]['with_reference'])
               for c in sorted(repaired) if repaired[c].get('rule') == 'familia']
    issues += [dict(code='GUARD_FAMILY_MOVED_NOT_REPAIRED', severity='WARNING', column=c, count=1) for c in moved]
    issues += [dict(code='GUARD_STALE_REFERENCE_ACCEPTED', severity='WARNING', column=c,
                    count=distance(month, marks[c]['reference'])) for c in accepted]
    issues += [dict(code='GUARD_COLUMN_FLAGGED', severity='WARNING', column=c, count=1)
               for c in sorted(marks) if c not in repaired and c not in moved and c not in accepted]
    report = dict(month=month, status='VALID_WITH_WARNINGS' if issues else 'VALID', passed=True, issues=issues,
                  already_guarded=False, ranges_sha256=sha, first_month=first, rows=rows,
                  columns_checked=len(columns), columns_without_ranges=sorted(set(present) - set(range_columns)),
                  marks={c: dict(m, repaired=c in repaired) for c, m in sorted(marks.items())},
                  repaired=repaired, detect_seconds=round(detect_seconds, 3), repair_seconds=round(repair_seconds, 3),
                  seconds=round(time.monotonic() - started, 3))
    if family_of is not None:
        report.update(families_sha256=families_sha, family_moved_not_repaired=moved)
    if max_reference_age is not None:
        report.update(max_reference_age=max_reference_age,
                      accepted={c: dict(reference=marks[c]['reference'], age=distance(month, marks[c]['reference']))
                                for c in accepted})
    return report


def failure_report(month, error, seconds):
    """La guardia falló: el mes sigue como llegó. Solo el tipo de error (el texto puede tener datos)."""
    return dict(month=month, status='VALID_WITH_WARNINGS', passed=True, error_type=type(error).__name__,
                issues=[dict(code='GUARD_FAILED_NOT_REPAIRED', severity='WARNING', count=1)],
                marks={}, repaired={}, seconds=round(seconds, 3))
