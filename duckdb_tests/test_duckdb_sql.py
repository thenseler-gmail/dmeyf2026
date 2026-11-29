"""Isolated DuckDB SQL provisioning tests; not a migrated runtime adapter."""

import json
from pathlib import Path
import tempfile
import unittest

import duckdb


class DuckDBSQLTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(__file__).resolve().parents[1]
        self.path = Path(self.temp.name) / 'churn.duckdb'
        self.db = duckdb.connect(str(self.path))
        self.addCleanup(self.db.close)
        self.db.execute('BEGIN TRANSACTION')
        for name in ('001_schemas.sql', '002_clientes_mes.sql', '003_helpers.sql', '004_features_b0_v1.sql'):
            sql = (self.root / 'src/churn_pipeline/sql/duckdb' / name).read_text(encoding='utf-8')
            self.db.execute(sql)
        self.db.execute('COMMIT')

    def fixture(self):
        return json.loads((self.root / 'tests/fixtures/features_b0_golden.json').read_text(encoding='utf-8'))

    def load_fixture(self):
        fixture = self.fixture()
        columns = list(fixture['input_rows'][0])
        quoted = lambda name: '"' + name.replace('"', '""') + '"'
        insert = 'INSERT INTO core.clientes_mes (' + ','.join(map(quoted, columns)) + ') VALUES (' + ','.join('?' for _ in columns) + ')'
        self.db.executemany(insert, [tuple(row[column] for column in columns) for row in fixture['input_rows']])
        return fixture

    def test_native_sql_float32_rounding_and_nulls(self):
        self.assertEqual(self.db.execute('SELECT util.f32_v1(1000000001), util.f32_v1(NULL), util.f32_v1(0)').fetchone(),
                         (1000000000., None, 0.))
        with self.assertRaises(duckdb.Error):
            self.db.execute('SELECT util.f32_v1(1e39)').fetchall()

    def test_full_b0_macro_matches_clara_golden_exactly(self):
        fixture = self.load_fixture()
        result = self.db.execute('SELECT * FROM features.b0_v1(?) ORDER BY numero_de_cliente', [202001])
        self.assertEqual([column[0] for column in result.description], ['numero_de_cliente', *fixture['columns']])
        rows = result.fetchall()
        self.assertEqual([row[0] for row in rows], fixture['ids'])
        self.assertEqual([list(row[1:]) for row in rows], fixture['expected'])

    def test_macro_persists_after_reopening_without_python_udf(self):
        self.db.close()
        reopened = duckdb.connect(str(self.path), read_only=True)
        try:
            self.assertEqual(reopened.execute('SELECT util.f32_v1(1)').fetchone()[0], 1.)
            self.assertEqual(reopened.execute('SELECT COUNT(*) FROM features.b0_v1(202001)').fetchone()[0], 0)
        finally:
            reopened.close()

    def test_future_month_cannot_change_historical_features(self):
        self.load_fixture()
        before = self.db.execute('SELECT * FROM features.b0_v1(202001) ORDER BY numero_de_cliente').fetchall()
        self.db.execute('INSERT INTO core.clientes_mes(foto_mes,numero_de_cliente,mcomisiones) VALUES(202002,1,999999)')
        self.assertEqual(self.db.execute('SELECT * FROM features.b0_v1(202001) ORDER BY numero_de_cliente').fetchall(), before)

    def test_bigint_identifiers_and_unique_month_client(self):
        self.db.execute('INSERT INTO core.clientes_mes(foto_mes,numero_de_cliente) VALUES(202001,9000000000000)')
        self.assertEqual(self.db.execute('SELECT numero_de_cliente FROM core.clientes_mes').fetchone()[0], 9000000000000)
        with self.assertRaises(duckdb.Error):
            self.db.execute('INSERT INTO core.clientes_mes(foto_mes,numero_de_cliente) VALUES(202001,9000000000000)')
