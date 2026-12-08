"""Etapa 25: rompe el formato de un CSV real y mide el saneado.

Desde un mes real (por defecto runs/banco_2019_csv/201910.csv del clon), arma un CSV por cada
rotura de formato más uno con varias juntas, y para cada uno mide:
  - la validación estricta del original (la de hoy);
  - el saneado (copia arreglada) y la validación de la copia;
  - si el mes se habría cargado y con qué avisos.
También sanea el CSV válido, aunque el pipeline no lo haga, y compara fila por fila lo que
cargaría la base: tiene que ser idéntico.

Los CSV rotos se escriben en una carpeta temporal y se borran. En resultados/ solo quedan
conteos, códigos y segundos: ningún valor ni número de cliente.

Uso (desde la raíz del repo):
    PYTHONPATH=src python experimentos/25_sanear_entrada/01_romper_y_medir.py \\
        --csv /ruta/al/clon/runs/banco_2019_csv/201910.csv
"""
import argparse
import csv
import json
import platform
import tempfile
import time
from pathlib import Path

from churn_pipeline.ingestion.rows import read_rows
from churn_pipeline.validation import load_schema, validate_csv
from churn_pipeline.validation.sanitize import CannotSanitize, sanitize_csv, sanitize_issues

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def read(path):
    with path.open(newline='', encoding='utf-8-sig') as handle:
        rows = list(csv.reader(handle))
    return rows[0], rows[1:]


def write(path, header, body, *, delimiter=',', encoding='utf-8'):
    with path.open('w', newline='', encoding=encoding) as handle:
        writer = csv.writer(handle, delimiter=delimiter)
        writer.writerow(header)
        writer.writerows(body)


def breakages(header, body):
    """Cada rotura: (nombre, encabezado, filas, opciones de escritura). Toca pocas filas."""
    at = {name: i for i, name in enumerate(header)}
    numeric = [c for c in header if c not in ('numero_de_cliente', 'foto_mes')]
    def copy():
        return [list(r) for r in body]
    out = []
    # 1. columna que falta
    drop = at['mcuentas_saldo']
    out.append(('columna_faltante', [h for i, h in enumerate(header) if i != drop],
                [[v for i, v in enumerate(r) if i != drop] for r in body], {}))
    # 2. un valor que no entra en float32
    rows = copy(); rows[10][at['mcomisiones']] = '1e39'
    out.append(('valor_1e39', header, rows, {}))
    # 3. texto en una columna numérica (100 celdas)
    rows = copy()
    for r in rows[:100]: r[at['ctrx_quarter']] = 'sin_dato'
    out.append(('texto_en_numero', header, rows, {}))
    # 4. filas cortadas (10)
    rows = copy()
    for i in range(10): rows[i * 7] = rows[i * 7][:20]
    out.append(('filas_cortadas', header, rows, {}))
    # 5. clientes repetidos (50 filas exactas y 50 distintas)
    rows = copy(); extra = [list(r) for r in rows[:50]]
    for r in rows[50:100]:
        changed = list(r); changed[at['ctrx_quarter']] = '-1'; extra.append(changed)
    out.append(('clientes_repetidos', header, rows + extra, {}))
    # 6. una fila sin ningún valor numérico
    rows = copy()
    for c in numeric: rows[5][at[c]] = ''
    out.append(('fila_sin_datos', header, rows, {}))
    # 7. encabezado con espacios y en mayúsculas, más una columna de clase
    rows = [r + ['BAJA+2'] for r in copy()]
    head = [' ' + h + ' ' if h == 'mcomisiones' else h.upper() if h == 'foto_mes' else h for h in header]
    out.append(('encabezado_y_clase', head + ['clase_ternaria'], rows, {}))
    # 8. latin-1, punto y coma y coma decimal
    rows = [[v.replace('.', ',') for v in r] for r in body]
    out.append(('latin1_punto_y_coma', header, rows, dict(delimiter=';', encoding='latin-1')))
    # 9. filas de otro mes (20)
    rows = copy()
    for r in rows[:20]: r[at['foto_mes']] = str(int(r[at['foto_mes']]) - 1)
    out.append(('filas_de_otro_mes', header, rows, {}))
    # 10. todas juntas (columna que falta, 1e39, filas cortadas, repetidos, fila vacía)
    rows = copy(); rows[10][at['mcomisiones']] = '1e39'
    for c in numeric: rows[5][at[c]] = ''
    for i in range(10): rows[100 + i * 7] = rows[100 + i * 7][:20]
    rows += [list(r) for r in rows[200:250]]
    keep = [i for i, h in enumerate(header) if h != 'mcuentas_saldo']
    out.append(('todas_juntas', [header[i] for i in keep],
                [[r[i] for i in keep if i < len(r)] for r in rows], {}))
    # 11. el archivo de otro mes: se tiene que rechazar como hoy
    rows = copy()
    for r in rows: r[at['foto_mes']] = str(int(r[at['foto_mes']]) - 1)
    out.append(('archivo_de_otro_mes', header, rows, {}))
    return out


def errors(report):
    return sorted({i.code for i in report.issues if i.severity == 'ERROR'})


def measure(path, month, schema, folder):
    t = time.monotonic(); strict = validate_csv(path, month, schema); strict_s = time.monotonic() - t
    entry = dict(strict_seconds=round(strict_s, 2), strict_errors=errors(strict), strict_rows=strict.rows)
    if strict.passed:
        return dict(entry, outcome='VALIDO_SIN_SANEAR', added_seconds=0.0)
    copy = folder / 'saneado.csv'
    t = time.monotonic()
    try:
        summary = sanitize_csv(path, copy, month, schema)
    except CannotSanitize as error:
        return dict(entry, outcome='RECHAZADO_COMO_HOY', reason=error.code,
                    added_seconds=round(time.monotonic() - t, 2))
    sanitize_s = time.monotonic() - t
    t = time.monotonic(); report = validate_csv(copy, month, schema, allow_empty_rows=True)
    copy_s = time.monotonic() - t
    return dict(entry, outcome='SANEADO_SE_CARGA' if report.passed else 'RECHAZADO_COMO_HOY',
                copy_errors=errors(report), rows_loaded=report.rows,
                sanitize_seconds=round(sanitize_s, 2), copy_validation_seconds=round(copy_s, 2),
                added_seconds=round(sanitize_s + copy_s, 2),
                warnings=sorted({(i.code, i.column or '') for i in sanitize_issues(summary)}),
                summary={k: summary[k] for k in ('encoding', 'delimiter', 'decimal_comma_fixed', 'header_renamed',
                                                 'absent_columns', 'rows_read', 'rows_written', 'rows_dropped',
                                                 'duplicates_dropped', 'month_from_filename', 'empty_rows_kept')}
                | dict(values_blanked=summary['values_blanked'],
                       columns_dropped=[d['reason'] for d in summary['columns_dropped']]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--csv', required=True, type=Path)
    parser.add_argument('--out', type=Path, default=HERE / 'resultados' / 'saneado_201910.json')
    args = parser.parse_args()
    schema = load_schema(ROOT / 'config' / 'validation.json')
    month = int(args.csv.stem)
    header, body = read(args.csv)
    results = dict(source=args.csv.name, rows=len(body), machine=platform.machine(),
                   python=platform.python_version(), cases={})
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        # El CSV válido: el pipeline no lo sanea (0 s). Igual se sanea aparte para comprobar que
        # la copia cargaría exactamente las mismas filas que el original.
        results['cases']['valido'] = measure(args.csv, month, schema, folder)
        sanitize_csv(args.csv, folder / 'valido_saneado.csv', month, schema)
        same = all(a == b for a, b in zip(read_rows(args.csv, month, schema),
                                          read_rows(folder / 'valido_saneado.csv', month, schema), strict=True))
        results['valid_copy_loads_identical_rows'] = same
        for name, head, rows, options in breakages(header, body):
            path = folder / f'{month}.csv'
            write(path, head, rows, **options)
            results['cases'][name] = measure(path, month, schema, folder)
            print(name, results['cases'][name]['outcome'], results['cases'][name].get('added_seconds'))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('copia del válido idéntica:', same, '→', args.out)


if __name__ == '__main__':
    main()
