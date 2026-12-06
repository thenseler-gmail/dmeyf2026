"""Nodo 03A_GUARDIA: detección, reparación de columnas en cero, referencias y estado."""
import csv
import hashlib
import json
from pathlib import Path
import random
import tempfile
import unittest

import duckdb

from churn_pipeline.database import install_catalog
from churn_pipeline.guard import GUARD_NODE, SIGNALS, alarms, failure_report, load_ranges, run_guard, validate_config
from churn_pipeline.quality import QualityStore

COLUMNS = ('mcuentas_saldo', 'mcaja_ahorro')
CLIENTS = list(range(1, 201))


def write_ranges(path):
    normal = dict(ceros=(0.0, 0.05), vacios=(0.0, 0.05), corr=(0.9, 1.0), iguales=(0.0, 0.01), cociente=(0.9, 1.1))
    with path.open('w', encoding='utf-8', newline='\n') as handle:
        writer = csv.writer(handle, lineterminator='\n')
        writer.writerow(['columna', 'distancia', 'senal', 'minimo', 'maximo', 'n'])
        for c in COLUMNS:
            for d in (1, 2, 3, 4):
                for s in SIGNALS:
                    writer.writerow([c, d, s, *map(repr, normal[s]), 6])
    return hashlib.sha256(path.read_bytes()).hexdigest()


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.db = self.folder / 'churn.duckdb'
        install_catalog(self.db, code_revision='test')
        self.ranges = self.folder / 'ranges.csv'
        self.sha = write_ranges(self.ranges)
        self.base = {k: 1000.0 + 10 * k for k in CLIENTS}

    def load(self, month, *, zero=(), clients=CLIENTS, drift=0.0):
        rng = random.Random(month)
        rows = []
        for k in clients:
            values = [0.0 if c in zero else round(self.base[k] * (1 + drift) * (1 + rng.uniform(-0.01, 0.01)), 2)
                      for c in COLUMNS]
            rows.append([month, k, *values])
        with duckdb.connect(str(self.db)) as db:
            db.executemany(f'INSERT INTO core.clientes_mes (foto_mes, numero_de_cliente, {", ".join(COLUMNS)}) '
                           f'VALUES (?, ?, ?, ?)', rows)

    def column(self, month, name):
        with duckdb.connect(str(self.db), read_only=True) as db:
            return dict(db.execute(f'SELECT numero_de_cliente, {name} FROM core.clientes_mes WHERE foto_mes = ? '
                                   'ORDER BY 1', [month]).fetchall())

    def guard(self, month, masks=frozenset()):
        return run_guard(self.db, month, self.ranges, set(masks), expected_sha=self.sha)

    def test_zero_column_takes_each_client_last_value_and_absent_clients_stay_empty(self):
        self.load(201901)
        self.load(201902, clients=CLIENTS[:150])
        self.load(201903, zero={'mcuentas_saldo'})
        before = self.column(201902, 'mcuentas_saldo')
        untouched = self.column(201903, 'mcaja_ahorro')
        report = self.guard(201903)
        self.assertEqual(report['status'], 'VALID_WITH_WARNINGS')
        self.assertEqual(sorted(report['repaired']), ['mcuentas_saldo'])
        self.assertEqual(report['repaired']['mcuentas_saldo'], dict(reference=201902, with_value=150))
        after = self.column(201903, 'mcuentas_saldo')
        self.assertEqual({k: after[k] for k in CLIENTS[:150]}, before)
        self.assertTrue(all(after[k] is None for k in CLIENTS[150:]))
        self.assertEqual(self.column(201903, 'mcaja_ahorro'), untouched)
        self.assertEqual([i['code'] for i in report['issues']], ['GUARD_ZERO_COLUMN_REPAIRED'])
        json.dumps(report, allow_nan=False)

    def test_month_is_guarded_once(self):
        self.load(201901)
        self.load(201902, zero={'mcuentas_saldo'})
        self.guard(201902)
        repaired = self.column(201902, 'mcuentas_saldo')
        again = self.guard(201902)
        self.assertTrue(again['already_guarded'])
        self.assertEqual(self.column(201902, 'mcuentas_saldo'), repaired)
        with duckdb.connect(str(self.db), read_only=True) as db:
            self.assertEqual(db.execute('SELECT month, marked, repaired FROM ops.guard_runs').fetchall(), [(201902, 1, 1)])

    def test_reference_skips_months_the_guard_marked(self):
        self.load(201901)
        self.load(201902, zero={'mcuentas_saldo'})
        self.load(201903, zero={'mcuentas_saldo'})
        healthy = self.column(201901, 'mcuentas_saldo')
        self.guard(201902)
        report = self.guard(201903)
        self.assertEqual(report['marks']['mcuentas_saldo']['reference'], 201901)
        self.assertEqual(report['marks']['mcuentas_saldo']['distance'], 2)
        self.assertEqual(self.column(201903, 'mcuentas_saldo'), healthy)
        self.assertNotIn('mcaja_ahorro', report['marks'])

    def test_plan_masks_count_only_where_the_guard_did_not_run(self):
        self.load(201901)
        self.load(201902)
        self.load(201903, zero={'mcuentas_saldo'})
        report = self.guard(201903, masks={(201902, 'mcuentas_saldo')})
        self.assertEqual(report['repaired']['mcuentas_saldo']['reference'], 201901)

    def test_healthy_month_changes_nothing(self):
        self.load(201901)
        self.load(201902)
        before = self.column(201902, 'mcuentas_saldo')
        report = self.guard(201902)
        self.assertEqual((report['status'], report['marks'], report['repaired']), ('VALID', {}, {}))
        self.assertEqual(self.column(201902, 'mcuentas_saldo'), before)

    def test_other_breaks_are_flagged_but_not_repaired(self):
        self.load(201901)
        self.load(201902, drift=0.5)   # escala: cociente 1,5
        before = self.column(201902, 'mcuentas_saldo')
        report = self.guard(201902)
        self.assertEqual(report['repaired'], {})
        self.assertEqual(report['marks']['mcuentas_saldo']['alarms'], ['cociente_fuera'])
        self.assertEqual({i['code'] for i in report['issues']}, {'GUARD_COLUMN_FLAGGED'})
        self.assertEqual(self.column(201902, 'mcuentas_saldo'), before)

    def test_first_month_without_reference_is_not_marked(self):
        self.load(201901, zero={'mcuentas_saldo'})
        self.assertEqual(self.guard(201901)['marks'], {})

    def test_changed_ranges_are_rejected_before_touching_the_month(self):
        self.load(201901)
        self.load(201902, zero={'mcuentas_saldo'})
        with self.assertRaises(ValueError):
            run_guard(self.db, 201902, self.ranges, set(), expected_sha='0' * 64)
        self.assertTrue(all(v == 0.0 for v in self.column(201902, 'mcuentas_saldo').values()))
        with self.assertRaises(ValueError):
            validate_config(dict(ranges='ranges.csv', ranges_sha256='no-es-un-sha'), self.folder)
        self.assertEqual(validate_config(dict(ranges='ranges.csv', ranges_sha256=self.sha), self.folder)['ranges'],
                         str(self.ranges.resolve()))

    def test_unloaded_month_fails_and_failure_report_is_a_warning(self):
        with self.assertRaises(ValueError):
            self.guard(201905)
        report = failure_report(201905, ValueError('detalle'), 0.1)
        self.assertTrue(report['passed'])
        self.assertNotIn('detalle', json.dumps(report))
        QualityStore(self.db, code_version='test').record(month=201905, node=GUARD_NODE, contract_sha256=self.sha,
                                                          report=report, run_id='guard')

    def test_incomplete_ranges_are_rejected(self):
        lines = self.ranges.read_text(encoding='utf-8').splitlines()
        self.ranges.write_text('\n'.join(lines[:-1]) + '\n', encoding='utf-8')
        with self.assertRaises(ValueError):
            load_ranges(self.ranges)

    def test_alarm_rule(self):
        r = {s: dict(minimo=lo, maximo=hi, n=6) for s, (lo, hi) in dict(
            ceros=(0.1, 0.2), vacios=(0.0, 0.05), corr=(0.8, 1.0), iguales=(0.3, 0.6), cociente=(0.9, 1.1)).items()}
        ok = dict(ceros=0.15, vacios=0.0, corr=0.95, iguales=0.5, cociente=1.0)
        self.assertEqual(alarms(ok, r), [])
        self.assertEqual(alarms(dict(ok, ceros=0.31), r), ['ceros_sube'])
        self.assertEqual(alarms(dict(ok, ceros=0.04), r), ['ceros_baja'])
        self.assertEqual(alarms(dict(ok, vacios=0.16), r), ['vacios_sube'])
        self.assertEqual(alarms(dict(ok, corr=0.39), r), ['corr_baja'])
        self.assertEqual(alarms(dict(ok, iguales=0.14), r), ['iguales_baja'])
        self.assertEqual(alarms(dict(ok, cociente=1.33), r), ['cociente_fuera'])
        self.assertEqual(alarms(dict(ok, cociente=1.31), r), [])
        self.assertEqual(alarms(dict(ok, corr=None, cociente=None), r), [])


if __name__ == '__main__':
    unittest.main()
