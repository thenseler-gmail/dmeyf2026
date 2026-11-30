"""Reproducible local installed-package rehearsal. Uses synthetic data only."""

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import duckdb
import churn_pipeline


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True, help='New operation directory; existing paths are rejected')
    args = parser.parse_args()
    root = args.root.resolve()
    if root.exists():
        parser.error('Usar un root nuevo; no se reemplazan ensayos anteriores')
    package = Path(churn_pipeline.__file__).resolve()
    if not package.is_relative_to(Path(sys.prefix).resolve()):
        parser.error('Instalar el paquete en el entorno y ejecutar sin PYTHONPATH apuntando a src')
    project = Path(__file__).resolve().parents[1]
    fixture_path = project / 'tests/fixtures/features_b0_golden.json'
    fixture = json.loads(fixture_path.read_text(encoding='utf-8'))
    schema = project / 'config/validation.json'
    plan = project / 'config/features_b0.json'
    root.mkdir(parents=True)
    (root / 'inbox').mkdir()
    environment = dict(os.environ)
    environment.pop('PYTHONPATH', None)
    environment['PYTHONUTF8'] = '1'

    def command(arguments):
        result = subprocess.run([sys.executable, '-B', '-m', 'churn_pipeline', *arguments,
                                 '--root', str(root)], capture_output=True, text=True,
                                encoding='utf-8', env=environment)
        if result.returncode:
            raise RuntimeError(f'CLI exit {result.returncode}: {result.stderr}')
        return json.loads(result.stdout)

    initialized = command(['inicializar-bd'])
    months = []
    for month in (201911, 201912, 202001, 202002, 202003, 202004, 202005, 202006):
        started = time.perf_counter()
        source_month = month if month <= 202001 else 202001
        rows = [dict(row, foto_mes=month) for row in fixture['input_rows'] if row['foto_mes'] == source_month]
        path = root / 'inbox' / f'{month}.csv'
        with path.open('x', encoding='utf-8', newline='') as source:
            writer = csv.DictWriter(source, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        ingested = command(['cargar', str(path), '--schema', str(schema), '--engine', 'duckdb'])
        if month < 202001:
            continue
        features = command(['features', str(month), '--plan', str(plan), '--engine', 'duckdb', '--export-csv'])
        assert features['validation']['passed']
        assert features['validation']['eligible_for_model_validation']
        if month == 202001:
            with Path(features['output']).open(encoding='utf-8', newline='') as source:
                matrix = list(csv.reader(source))
            assert matrix[0] == ['numero_de_cliente', *fixture['columns']]
            assert [int(row[0]) for row in matrix[1:]] == fixture['ids']
            assert [[None if value == '' else float(value) for value in row[1:]] for row in matrix[1:]] == fixture['expected']
        months.append({'month': month, 'rows': features['rows'], 'features': features['feature_count'],
                       'seconds': round(time.perf_counter() - started, 3),
                       'matrix_validation': features['validation']['status'],
                       'status': ingested['ingestion']['status'], 'code_version': features['code_version']})
    replay = command(['cargar', str(root / 'inbox/202006.csv'), '--schema', str(schema), '--engine', 'duckdb'])
    assert replay['ingestion']['status'] == 'ALREADY_INGESTED'
    with duckdb.connect(initialized['database'], read_only=True) as db:
        ingestions = db.execute('SELECT COUNT(*) FROM ops.ingestions').fetchone()[0]
        publications = db.execute('SELECT COUNT(*) FROM ops.publications').fetchone()[0]
        total_rows = db.execute('SELECT COUNT(*) FROM core.clientes_mes').fetchone()[0]
        quality_runs = db.execute('SELECT COUNT(*) FROM ops.validation_runs').fetchone()[0]
        assert quality_runs == 15  # 8 bootstrap/month raw reports + 6 matrices + raw replay
        latest_runs = db.execute('SELECT COUNT(*) FROM marts.validation_runs_latest').fetchone()[0]
        assert latest_runs == 14
    assert ingestions == 8 and publications == 0
    evidence = {'dataset': 'SYNTHETIC; no quality or production SLA assessment',
                'fixture_sha256': hashlib.sha256(fixture_path.read_bytes()).hexdigest(),
                'python': sys.version, 'duckdb': duckdb.__version__, 'package': str(package),
                'quality_runs': quality_runs, 'latest_validation_runs': latest_runs,
                'database': initialized['database'], 'ingestions': ingestions, 'total_rows': total_rows,
                'months': months, 'january_exact_golden_match': True,
                'replay': replay['ingestion']['status'], 'campaign_generated': False}
    report = root / 'reports/smoke_duckdb.json'
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'report': str(report), **evidence}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
