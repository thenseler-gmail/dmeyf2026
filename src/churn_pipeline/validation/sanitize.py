"""Copia saneada del CSV del mes (etapa 25). Solo corre si el original tiene algún ERROR.

El original no se toca. Se escribe otra copia con un encabezado fijo (`numero_de_cliente`,
`foto_mes` y las columnas numéricas del contrato) y con lo que se pudo arreglar; después la copia
pasa por el mismo validador. Si algo no se puede arreglar, se lanza CannotSanitize y el mes se
rechaza como antes: nunca peor que hoy.

Qué se hace:
  - lectura: UTF-8 y, si no se puede, latin-1; separador `,` y, si el encabezado no tiene comas,
    `;` o tabulador (con `;`, la coma decimal pasa a punto); lector no estricto con las comillas;
  - encabezado: se quitan los espacios alrededor; mayúsculas o minúsculas distintas se aceptan;
    se descartan las columnas sin nombre, las repetidas (queda la primera), las de clase y las
    que no están en el contrato;
  - una columna numérica que falta va vacía (y la guardia la repara con el último valor sano);
  - una fila con otra cantidad de campos conserva al cliente sin datos del mes si el cliente y el
    mes se leen (etapa 30: un cliente que falta parece una baja); si no, se descarta;
  - se descarta la fila con el cliente inválido o con otro mes;
  - un `foto_mes` ilegible toma el mes del nombre del archivo;
  - de un cliente repetido queda la fila con más valores (si empatan, la primera);
  - una celda no numérica, infinita o más grande que MAX_ABS_VALUE queda vacía;
  - una fila sin ningún valor numérico se conserva: el cliente tiene historia.
Se rechaza si falta `numero_de_cliente`, si no hay filas, si no queda ninguna o si más de la
mitad de las filas trae otro mes (puede ser el archivo de otro mes).

El resumen tiene conteos y nombres de columnas, nunca valores ni identificadores de clientes."""

import csv
import math
import re
import tempfile
import time
from pathlib import Path

from .profiles import MAX_ABS_VALUE
from .report import Issue
from .schema import forbidden_target
from .validator import integer_key


class CannotSanitize(ValueError):
    """El CSV no se puede sanear; el código dice por qué (sin datos de clientes)."""
    def __init__(self, code):
        super().__init__(code)
        self.code = code


DECIMAL_COMMA = re.compile(r'^\s*[+-]?\d+,\d+(?:[eE][+-]?\d+)?\s*$')


def detect_encoding(path):
    """utf-8-sig si todo el archivo se decodifica; si no, latin-1 (que nunca falla)."""
    with Path(path).open('r', encoding='utf-8-sig', newline='') as handle:
        try:
            while handle.read(1 << 20):
                pass
            return 'utf-8-sig'
        except UnicodeDecodeError:
            return 'latin-1'


def detect_delimiter(path, encoding):
    with Path(path).open('r', encoding=encoding, newline='') as handle:
        first = handle.readline()
    if ',' in first:
        return ','
    for candidate in (';', '\t'):
        if candidate in first:
            return candidate
    return ','


def map_header(header, schema):
    """Posición de cada columna del contrato en el archivo y las columnas descartadas."""
    wanted = ['numero_de_cliente', 'foto_mes', *schema.numeric_columns]
    by_fold = {}
    for name in wanted:
        by_fold.setdefault(name.casefold(), name)
    positions, dropped, renamed = {}, [], 0
    for index, raw in enumerate(header):
        name = raw.strip()
        if not name:
            dropped.append(('sin_nombre', None)); continue
        if forbidden_target(name):
            dropped.append(('clase', name)); continue
        canonical = name if name in wanted else by_fold.get(name.casefold())
        if canonical is None:
            dropped.append(('fuera_del_contrato', name)); continue
        if canonical in positions:
            dropped.append(('repetida', name)); continue
        renamed += canonical != raw
        positions[canonical] = index
    return positions, dropped, renamed


def key_text(text, decimal_comma):
    """Cliente o mes: sin espacios y, con `;`, con la coma decimal pasada a punto (`123,0`)."""
    text = text.strip()
    return text.replace(',', '.') if decimal_comma and DECIMAL_COMMA.match(text) else text


def clean_value(text, missing, decimal_comma):
    """El texto a escribir y si es un valor observado. Devuelve (texto, observado, vaciado)."""
    if text in missing:
        return '', False, False
    if decimal_comma and DECIMAL_COMMA.match(text):
        text = text.replace(',', '.')
    try:
        value = float(text)
    except (ValueError, OverflowError):
        return '', False, True
    if not math.isfinite(value) or abs(value) > MAX_ABS_VALUE:
        return '', False, True
    return text, True, False


def kept_client(values, client_at, month_at, month, decimal_comma, schema):
    """Etapa 30: el cliente de una fila con otra cantidad de campos, o None si no se puede confiar.

    Se conserva solo si el cliente se lee y, cuando el archivo trae `foto_mes`, el mes se lee y es
    el del archivo: con los campos corridos, un mes correcto en su lugar indica que el principio de
    la fila está entero."""
    if client_at >= len(values):
        return None
    client = integer_key(key_text(values[client_at], decimal_comma), schema.max_client_id)
    if client is None:
        return None
    if month_at is not None:
        if month_at >= len(values):
            return None
        if integer_key(key_text(values[month_at], decimal_comma), 999912) != month:
            return None
    return client


def sanitize_csv(source, target, month, schema):
    """Escribe la copia saneada en `target` y devuelve el resumen. Lanza CannotSanitize."""
    started = time.monotonic()
    source, target = Path(source), Path(target)
    encoding = detect_encoding(source)
    delimiter = detect_delimiter(source, encoding)
    decimal_comma = delimiter == ';'
    missing = set(schema.missing_tokens)
    numeric = schema.numeric_columns
    dropped_rows = dict(cantidad_de_campos=0, cliente_invalido=0, otro_mes=0)
    blanked = {}
    month_from_name = comma_fixed = read = kept_empty = 0
    best = {}   # cliente -> (valores observados, -orden en la copia intermedia)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.saneado-', dir=target.parent) as directory:
        middle = Path(directory) / 'filas.csv'
        try:
            with source.open('r', encoding=encoding, newline='') as incoming, \
                    middle.open('x', encoding='utf-8', newline='') as staged:
                reader = csv.reader(incoming, delimiter=delimiter, strict=False)
                writer = csv.writer(staged)
                header = next(reader, None)
                if not header:
                    raise CannotSanitize('EMPTY_INPUT')
                positions, dropped_columns, renamed = map_header(header, schema)
                if 'numero_de_cliente' not in positions:
                    raise CannotSanitize('MISSING_CLIENT_COLUMN')
                absent = [c for c in numeric if c not in positions]
                client_at, month_at = positions['numero_de_cliente'], positions.get('foto_mes')
                order = 0
                for values in reader:
                    if not values:
                        continue
                    read += 1
                    if len(values) != len(header):
                        # Etapa 30: si el cliente y el mes se leen, el cliente queda sin datos del mes en
                        # lugar de desaparecer (un cliente que falta parece una baja en la clase).
                        client = kept_client(values, client_at, month_at, month, decimal_comma, schema)
                        if client is None:
                            dropped_rows['cantidad_de_campos'] += 1; continue
                        writer.writerow([str(client), str(month), *([''] * len(numeric))])
                        kept_empty += 1
                        if client not in best:
                            best[client] = (0, order)
                        order += 1
                        continue
                    client = integer_key(key_text(values[client_at], decimal_comma), schema.max_client_id)
                    if client is None:
                        dropped_rows['cliente_invalido'] += 1; continue
                    if month_at is not None:
                        row_month = integer_key(key_text(values[month_at], decimal_comma), 999912)
                        if row_month is None:
                            month_from_name += 1
                        elif row_month != month:
                            dropped_rows['otro_mes'] += 1; continue
                    out, observed = [str(client), str(month)], 0
                    for column in numeric:
                        at = positions.get(column)
                        if at is None:
                            out.append(''); continue
                        text = values[at]
                        cleaned, seen, blank = clean_value(text, missing, decimal_comma)
                        comma_fixed += seen and cleaned != text
                        observed += seen
                        if blank:
                            blanked[column] = blanked.get(column, 0) + 1
                        out.append(cleaned)
                    writer.writerow(out)
                    previous = best.get(client)
                    if previous is None or observed > previous[0]:
                        best[client] = (observed, order)
                    order += 1
        except (csv.Error, UnicodeError) as error:
            raise CannotSanitize('UNREADABLE_CSV') from error
        if read == 0:
            raise CannotSanitize('EMPTY_INPUT')
        if dropped_rows['otro_mes'] * 2 > read:
            raise CannotSanitize('OTHER_MONTH_FILE')
        if not best:
            raise CannotSanitize('NO_ROWS_LEFT')
        keep = {order for _, order in best.values()}
        duplicates = order - len(keep)
        written = empty_rows = 0
        temporary = target.with_name('.' + target.name + '.tmp')
        with middle.open('r', encoding='utf-8', newline='') as staged, \
                temporary.open('w', encoding='utf-8', newline='') as output:
            writer = csv.writer(output)
            writer.writerow(['numero_de_cliente', 'foto_mes', *numeric])
            for index, row in enumerate(csv.reader(staged, strict=True)):
                if index in keep:
                    writer.writerow(row)
                    written += 1
                    empty_rows += not any(row[2:])
        temporary.replace(target)
    return dict(
        status='SANITIZED', encoding=encoding, delimiter=delimiter, decimal_comma_fixed=comma_fixed,
        header_renamed=renamed, columns_dropped=[dict(reason=r, column=c) for r, c in dropped_columns],
        absent_columns=absent, rows_read=read, rows_written=written, rows_dropped=dropped_rows,
        rows_kept_empty=kept_empty,
        duplicates_dropped=duplicates, month_from_filename=month_from_name, values_blanked=blanked,
        empty_rows_kept=empty_rows, seconds=round(time.monotonic() - started, 3))


def sanitize_issues(summary):
    """Los avisos del saneado, para el reporte de validación de la copia (todos WARNING)."""
    issues = [Issue('INPUT_SANITIZED', 'WARNING', None, summary['rows_written'])]
    if summary['encoding'] != 'utf-8-sig':
        issues.append(Issue('INPUT_READ_FALLBACK', 'WARNING', 'codificacion_' + summary['encoding'], 1))
    if summary['delimiter'] != ',':
        name = 'punto_y_coma' if summary['delimiter'] == ';' else 'tabulador'
        issues.append(Issue('INPUT_READ_FALLBACK', 'WARNING', 'separador_' + name, 1))
    if summary['decimal_comma_fixed']:
        issues.append(Issue('INPUT_READ_FALLBACK', 'WARNING', 'coma_decimal', summary['decimal_comma_fixed']))
    if summary['header_renamed']:
        issues.append(Issue('INPUT_HEADER_FIXED', 'WARNING', None, summary['header_renamed']))
    for entry in summary['columns_dropped']:
        issues.append(Issue('INPUT_COLUMN_DROPPED', 'WARNING', entry['column'] or entry['reason'], 1))
    for column in summary['absent_columns']:
        issues.append(Issue('INPUT_COLUMN_COMPLETED', 'WARNING', column, summary['rows_written']))
    for reason, count in summary['rows_dropped'].items():
        if count:
            issues.append(Issue('INPUT_ROWS_DROPPED', 'WARNING', reason, count))
    if summary.get('rows_kept_empty'):
        issues.append(Issue('INPUT_ROWS_KEPT_EMPTY', 'WARNING', None, summary['rows_kept_empty']))
    if summary['duplicates_dropped']:
        issues.append(Issue('INPUT_DUPLICATE_DROPPED', 'WARNING', None, summary['duplicates_dropped']))
    if summary['month_from_filename']:
        issues.append(Issue('INPUT_MONTH_FROM_FILENAME', 'WARNING', 'foto_mes', summary['month_from_filename']))
    for column, count in sorted(summary['values_blanked'].items()):
        issues.append(Issue('INPUT_VALUE_BLANKED', 'WARNING', column, count))
    if summary['empty_rows_kept']:
        issues.append(Issue('INPUT_EMPTY_ROWS_KEPT', 'WARNING', None, summary['empty_rows_kept']))
    return issues
