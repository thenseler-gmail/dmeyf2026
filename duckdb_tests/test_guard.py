"""Nodo 03A_GUARDIA: detección, reparación de columnas en cero y por familia, referencias y estado."""
import csv
import hashlib
import json
from pathlib import Path
import random
import tempfile
import unittest

import duckdb

from churn_pipeline.database import install_catalog
from churn_pipeline.guard import (GUARD_NODE, SIGNALS, alarms, contract_sha256, failure_report, family_choice,
                                  load_families, load_ranges, run_guard, validate_config)
from churn_pipeline.quality import QualityStore

COLUMNS = ('mcuentas_saldo', 'mcaja_ahorro', 'ctrx_quarter')
CLIENTS = list(range(1, 201))
REPO = Path(__file__).resolve().parents[1]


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


def write_families(path, families=None):
    families = families or dict(cuentas=['mcuentas_saldo', 'mcaja_ahorro'], canales=['ctrx_quarter'])
    path.write_text(json.dumps(dict(version=1, familias=families)), encoding='utf-8')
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
        self.families = self.folder / 'families.json'
        self.families_sha = write_families(self.families)

    def load(self, month, *, zero=(), clients=CLIENTS, drift=0.0, scale=None):
        rng = random.Random(month)
        scale = scale or {}
        rows = []
        for k in clients:
            values = [0.0 if c in zero else round(self.base[k] * (1 + drift) * scale.get(c, 1.0)
                                                  * (1 + rng.uniform(-0.01, 0.01)), 2)
                      for c in COLUMNS]
            rows.append([month, k, *values])
        with duckdb.connect(str(self.db)) as db:
            db.executemany(f'INSERT INTO core.clientes_mes (foto_mes, numero_de_cliente, {", ".join(COLUMNS)}) '
                           f'VALUES ({", ".join("?" * (len(COLUMNS) + 2))})', rows)

    def column(self, month, name):
        with duckdb.connect(str(self.db), read_only=True) as db:
            return dict(db.execute(f'SELECT numero_de_cliente, {name} FROM core.clientes_mes WHERE foto_mes = ? '
                                   'ORDER BY 1', [month]).fetchall())

    def guard(self, month, masks=frozenset(), *, families=False, k=None):
        extra = {} if k is None else dict(max_reference_age=k)
        if not families:
            return run_guard(self.db, month, self.ranges, set(masks), expected_sha=self.sha, **extra)
        return run_guard(self.db, month, self.ranges, set(masks), expected_sha=self.sha,
                         families_path=self.families, families_sha=self.families_sha, **extra)

    # ---------------------------------------------------------------- antigüedad de la referencia (etapa 26)
    def scaled_months(self, months, column='mcaja_ahorro'):
        """201901 sano; desde 201902, `column` llega multiplicada por 1,5 todos los meses (un nivel nuevo)."""
        self.load(201901)
        for m in months:
            self.load(m, scale={column: 1.5})

    def test_stale_reference_is_accepted_and_becomes_the_next_reference(self):
        self.scaled_months((201902, 201903, 201904, 201905))
        healthy = self.column(201901, 'mcaja_ahorro')
        for m in (201902, 201903):   # referencia a 1 y 2 meses: se repara con 201901
            report = self.guard(m, families=True, k=2)
            self.assertEqual(report['repaired']['mcaja_ahorro']['reference'], 201901)
            self.assertEqual(report['accepted'], {})
            self.assertEqual(self.column(m, 'mcaja_ahorro'), healthy)
        arrived = self.column(201904, 'mcaja_ahorro')
        report = self.guard(201904, families=True, k=2)   # referencia a 3 meses: se acepta
        self.assertEqual(report['marks']['mcaja_ahorro']['alarms'], ['cociente_fuera'])
        self.assertEqual((report['repaired'], report['family_moved_not_repaired']), ({}, []))
        self.assertEqual(report['accepted'], {'mcaja_ahorro': dict(reference=201901, age=3)})
        self.assertEqual(report['issues'], [dict(code='GUARD_STALE_REFERENCE_ACCEPTED', severity='WARNING',
                                                 column='mcaja_ahorro', count=3)])
        self.assertEqual((report['max_reference_age'], report['marks']['mcaja_ahorro']['repaired']), (2, False))
        self.assertEqual(self.column(201904, 'mcaja_ahorro'), arrived)
        with duckdb.connect(str(self.db), read_only=True) as db:
            self.assertEqual(db.execute('SELECT * FROM ops.guard_accepted').fetchall(), [(201904, 'mcaja_ahorro', 201901)])
            self.assertEqual(db.execute("SELECT repaired FROM ops.guard_marks WHERE month = 201904").fetchall(), [(False,)])
        report = self.guard(201905, families=True, k=2)   # se compara con 201904: mismo nivel, sin marca
        self.assertEqual((report['marks'], report['repaired'], report['accepted']), ({}, {}, {}))
        json.dumps(report, allow_nan=False)

    def test_without_age_limit_the_stale_reference_keeps_repairing(self):
        self.scaled_months((201902, 201903, 201904))
        healthy = self.column(201901, 'mcaja_ahorro')
        for m in (201902, 201903, 201904):
            report = self.guard(m, families=True)
            self.assertNotIn('accepted', report)
            self.assertNotIn('max_reference_age', report)
        self.assertEqual(report['repaired']['mcaja_ahorro']['reference'], 201901)
        self.assertEqual(self.column(201904, 'mcaja_ahorro'), healthy)

    def test_zero_marks_are_never_accepted(self):
        self.load(201901)
        for m in (201902, 201903, 201904, 201905):
            self.load(m, zero={'mcuentas_saldo'})
        healthy = self.column(201901, 'mcuentas_saldo')
        for m in (201902, 201903, 201904, 201905):
            report = self.guard(m, families=True, k=1)
            self.assertEqual(report['repaired']['mcuentas_saldo'], dict(reference=201901, with_value=200))
            self.assertEqual(report['accepted'], {})
        self.assertEqual(self.column(201905, 'mcuentas_saldo'), healthy)

    def test_accepted_mark_still_counts_as_a_family_companion_that_month(self):
        self.scaled_months((201902, 201903))
        self.load(201904, scale={'mcaja_ahorro': 1.5, 'mcuentas_saldo': 1.5})
        arrived = {c: self.column(201904, c) for c in ('mcaja_ahorro', 'mcuentas_saldo')}
        for m in (201902, 201903):
            self.guard(m, families=True, k=2)
        report = self.guard(201904, families=True, k=2)
        self.assertEqual(report['accepted'], {'mcaja_ahorro': dict(reference=201901, age=3)})
        self.assertEqual((report['repaired'], report['family_moved_not_repaired']), ({}, ['mcuentas_saldo']))
        self.assertEqual(sorted((i['code'], i['column']) for i in report['issues']),
                         [('GUARD_FAMILY_MOVED_NOT_REPAIRED', 'mcuentas_saldo'),
                          ('GUARD_STALE_REFERENCE_ACCEPTED', 'mcaja_ahorro')])
        self.assertEqual({c: self.column(201904, c) for c in arrived}, arrived)

    def test_age_limit_also_frees_a_column_that_is_only_flagged(self):
        self.scaled_months((201902, 201903, 201904, 201905))   # sin familias: marcada, nunca reparada
        for m in (201902, 201903):
            self.assertEqual(self.guard(m, k=2)['marks']['mcaja_ahorro']['reference'], 201901)
        report = self.guard(201904, k=2)
        self.assertEqual([i['code'] for i in report['issues']], ['GUARD_STALE_REFERENCE_ACCEPTED'])
        self.assertEqual(self.guard(201905, k=2)['marks'], {})

    def test_age_limit_config(self):
        for bad in (0, -1, True, 2.0, '2'):
            with self.assertRaises(ValueError):
                validate_config(dict(ranges='ranges.csv', ranges_sha256=self.sha, max_reference_age=bad), self.folder)
        self.load(201901)
        self.load(201902, scale={'mcaja_ahorro': 1.5})
        with self.assertRaises(ValueError):
            run_guard(self.db, 201902, self.ranges, set(), expected_sha=self.sha, max_reference_age=0)
        g = validate_config(dict(ranges='ranges.csv', ranges_sha256=self.sha, families='families.json',
                                 families_sha256=self.families_sha, max_reference_age=2), self.folder)
        self.assertEqual(g['max_reference_age'], 2)
        without_k = dict(ranges_sha256=self.sha, families_sha256=self.families_sha)
        self.assertEqual(contract_sha256(dict(without_k, max_reference_age=None)), contract_sha256(without_k))
        self.assertNotEqual(contract_sha256(g), contract_sha256(without_k))
        self.assertNotEqual(contract_sha256(dict(ranges_sha256=self.sha, max_reference_age=2)), self.sha)
        cfg = json.loads((REPO / 'config/e2e_trial.json').read_text(encoding='utf-8'))['guard']
        self.assertEqual(cfg['max_reference_age'], 2)   # fijado antes de medir (etapa 26)

    # ---------------------------------------------------------------- familias (etapa 21)
    def test_column_alone_in_its_family_takes_reference_and_absent_clients_keep_their_value(self):
        self.load(201901)
        self.load(201902, clients=CLIENTS[:150])
        self.load(201903, scale={'ctrx_quarter': 1.5})
        before = self.column(201902, 'ctrx_quarter')
        arrived = self.column(201903, 'ctrx_quarter')
        untouched = self.column(201903, 'mcuentas_saldo')
        report = self.guard(201903, families=True)
        self.assertEqual(report['marks']['ctrx_quarter']['alarms'], ['cociente_fuera'])
        self.assertEqual(report['repaired'], {'ctrx_quarter': dict(reference=201902, with_reference=150, rule='familia')})
        after = self.column(201903, 'ctrx_quarter')
        self.assertEqual({k: after[k] for k in CLIENTS[:150]}, before)
        self.assertEqual({k: after[k] for k in CLIENTS[150:]}, {k: arrived[k] for k in CLIENTS[150:]})
        self.assertEqual(self.column(201903, 'mcuentas_saldo'), untouched)
        self.assertEqual(report['issues'], [dict(code='GUARD_FAMILY_COLUMN_REPAIRED', severity='WARNING',
                                                 column='ctrx_quarter', count=150)])
        self.assertEqual((report['families_sha256'], report['family_moved_not_repaired']), (self.families_sha, []))
        self.assertTrue(report['marks']['ctrx_quarter']['repaired'])
        with duckdb.connect(str(self.db), read_only=True) as db:
            self.assertEqual(db.execute('SELECT marked, repaired FROM ops.guard_runs WHERE month = 201903').fetchone(), (1, 1))
            self.assertEqual(db.execute("SELECT repaired FROM ops.guard_marks WHERE column_name = 'ctrx_quarter'").fetchone(), (True,))
        json.dumps(report, allow_nan=False)

    def test_family_that_moved_together_is_flagged_and_not_touched(self):
        self.load(201901)
        self.load(201902, scale={'mcuentas_saldo': 1.5, 'mcaja_ahorro': 1.5})
        before = {c: self.column(201902, c) for c in COLUMNS}
        report = self.guard(201902, families=True)
        self.assertEqual(report['repaired'], {})
        self.assertEqual(report['family_moved_not_repaired'], ['mcaja_ahorro', 'mcuentas_saldo'])
        self.assertEqual([(i['code'], i['column']) for i in report['issues']],
                         [('GUARD_FAMILY_MOVED_NOT_REPAIRED', 'mcaja_ahorro'), ('GUARD_FAMILY_MOVED_NOT_REPAIRED', 'mcuentas_saldo')])
        self.assertEqual({c: self.column(201902, c) for c in COLUMNS}, before)

    def test_zero_mark_does_not_count_as_a_family_companion(self):
        self.load(201901)
        self.load(201902, zero={'mcuentas_saldo'}, scale={'mcaja_ahorro': 1.5})
        healthy = {c: self.column(201901, c) for c in ('mcuentas_saldo', 'mcaja_ahorro')}
        report = self.guard(201902, families=True)
        self.assertEqual(report['repaired']['mcuentas_saldo'], dict(reference=201901, with_value=200))
        self.assertEqual(report['repaired']['mcaja_ahorro'], dict(reference=201901, with_reference=200, rule='familia'))
        self.assertEqual({c: self.column(201902, c) for c in healthy}, healthy)
        self.assertEqual(sorted(i['code'] for i in report['issues']),
                         ['GUARD_FAMILY_COLUMN_REPAIRED', 'GUARD_ZERO_COLUMN_REPAIRED'])

    def test_without_families_the_guard_does_what_it_did(self):
        self.load(201901)
        self.load(201902, scale={'ctrx_quarter': 1.5})
        before = self.column(201902, 'ctrx_quarter')
        report = self.guard(201902)
        self.assertEqual(report['repaired'], {})
        self.assertNotIn('families_sha256', report)
        self.assertEqual([i['code'] for i in report['issues']], ['GUARD_COLUMN_FLAGGED'])
        self.assertEqual(self.column(201902, 'ctrx_quarter'), before)

    def test_family_choice_rule(self):
        family_of = dict(a='f1', b='f1', c='f2', d='f3', e='f3')
        marks = dict(a=dict(alarms=['corr_baja']), b=dict(alarms=['ceros_sube', 'iguales_baja']),
                     c=dict(alarms=['vacios_sube']), d=dict(alarms=['iguales_baja', 'cociente_fuera']),
                     e=dict(alarms=['ceros_baja']))
        self.assertEqual(family_choice(marks, family_of), (['a'], ['d', 'e']))

    def test_bad_families_are_rejected_before_touching_the_month(self):
        self.load(201901)
        self.load(201902, scale={'ctrx_quarter': 1.5})
        arrived = self.column(201902, 'ctrx_quarter')
        with self.assertRaises(ValueError):
            run_guard(self.db, 201902, self.ranges, set(), expected_sha=self.sha,
                      families_path=self.families, families_sha='0' * 64)
        missing = self.folder / 'missing.json'
        with self.assertRaises(ValueError):
            run_guard(self.db, 201902, self.ranges, set(), expected_sha=self.sha,
                      families_path=missing, families_sha=write_families(missing, dict(cuentas=['mcuentas_saldo', 'mcaja_ahorro'])))
        twice = self.folder / 'twice.json'
        write_families(twice, dict(a=['mcuentas_saldo', 'mcaja_ahorro'], b=['ctrx_quarter', 'mcaja_ahorro']))
        with self.assertRaises(ValueError):
            load_families(twice)
        self.assertEqual(self.column(201902, 'ctrx_quarter'), arrived)
        with duckdb.connect(str(self.db), read_only=True) as db:   # falló antes de abrir la base: ni siquiera creó su tabla
            self.assertEqual(db.execute("SELECT count(*) FROM information_schema.tables "
                                        "WHERE table_name = 'guard_runs'").fetchone()[0], 0)

    def test_families_config(self):
        with self.assertRaises(ValueError):
            validate_config(dict(ranges='ranges.csv', ranges_sha256=self.sha, families='families.json'), self.folder)
        g = validate_config(dict(ranges='ranges.csv', ranges_sha256=self.sha, families='families.json',
                                 families_sha256=self.families_sha), self.folder)
        self.assertEqual(g['families'], str(self.families.resolve()))
        self.assertEqual(contract_sha256(dict(ranges_sha256=self.sha)), self.sha)
        self.assertNotEqual(contract_sha256(g), self.sha)

    def test_production_families_cover_exactly_the_guarded_columns(self):
        cfg = json.loads((REPO / 'config/e2e_trial.json').read_text(encoding='utf-8'))['guard']
        family_of, sha = load_families(REPO / 'config' / cfg['families'], cfg['families_sha256'])
        # Sin el sha de los rangos: en Windows git cambia los finales de línea del CSV y el sha no
        # coincide; acá solo hacen falta las columnas (el sha lo controlan la guardia y otras pruebas).
        _, columns, _ = load_ranges(REPO / 'config' / cfg['ranges'])
        self.assertEqual(sorted(family_of), columns)
        self.assertEqual(len(set(family_of.values())), 19)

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
