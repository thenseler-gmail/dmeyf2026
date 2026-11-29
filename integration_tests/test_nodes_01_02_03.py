"""CLI y nodos 01–03 reales, con datos sintéticos y sin mocks."""

from contextlib import closing, redirect_stderr, redirect_stdout
import csv
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from churn_pipeline.cli import main
from churn_pipeline.validation import load_schema


class IngestionIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.schema_path = Path(__file__).resolve().parents[1] / "config" / "validation.json"
        self.schema = load_schema(self.schema_path)
        (self.root / "inbox").mkdir()

    def write_input(self, month=202001, *, value=10, target=False):
        path = self.root / "inbox" / f"{month}.csv"
        columns = ["numero_de_cliente", "foto_mes", *self.schema.numeric_columns]
        if target:
            columns.append("target")
        with path.open("w", newline="", encoding="utf-8") as output:
            writer = csv.DictWriter(output, fieldnames=columns)
            writer.writeheader()
            for client in (1, 2):
                row = {column: value for column in self.schema.numeric_columns}
                row.update(numero_de_cliente=client, foto_mes=month)
                if target:
                    row["target"] = 0
                writer.writerow(row)
        return path

    def run_cli(self, path):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(["cargar", str(path), "--root", str(self.root), "--schema", str(self.schema_path)])
        return code, json.loads(stdout.getvalue() or stderr.getvalue())

    def query(self, sql):
        with closing(sqlite3.connect(self.root / "state" / "registry.sqlite3")) as db:
            return db.execute(sql).fetchall()

    def test_two_months_load_separately_and_do_not_publish(self):
        for month in (202001, 202002):
            code, result = self.run_cli(self.write_input(month))
            self.assertEqual(code, 0)
            self.assertEqual(result["ingestion"]["status"], "INGESTED")
            self.assertFalse(result["campaign_generated"])
        self.assertEqual(self.query("SELECT foto_mes,COUNT(*) FROM clientes_mes GROUP BY foto_mes"),
                         [(202001, 2), (202002, 2)])
        self.assertEqual(self.query("SELECT DISTINCT status FROM attempts"), [("INGESTED",)])
        self.assertEqual(self.query("SELECT COUNT(*) FROM publications"), [(0,)])

    def test_identical_cli_retry_reuses_load_and_preserves_first_arrival(self):
        source = self.write_input()
        self.assertEqual(self.run_cli(source)[0], 0)
        first = self.query("SELECT first_arrival_at FROM attempts ORDER BY rowid")[0][0]
        code, result = self.run_cli(source)
        self.assertEqual(code, 0)
        self.assertEqual(result["ingestion"]["status"], "ALREADY_INGESTED")
        self.assertEqual(self.query("SELECT COUNT(*) FROM clientes_mes"), [(2,)])
        self.assertEqual(self.query("SELECT COUNT(*) FROM ingestions"), [(1,)])
        self.assertEqual(self.query("SELECT DISTINCT first_arrival_at FROM attempts"), [(first,)])

    def test_different_file_cannot_overwrite_loaded_month(self):
        self.assertEqual(self.run_cli(self.write_input())[0], 0)
        code, result = self.run_cli(self.write_input(value=20))
        self.assertEqual(code, 4)
        self.assertEqual(result["status"], "CONFLICT")
        self.assertEqual(self.query('SELECT "cliente_edad" FROM clientes_mes WHERE numero_de_cliente=1'), [(10.0,)])
        self.assertEqual(self.query("SELECT status FROM attempts ORDER BY rowid DESC LIMIT 1"), [("FAILED",)])
        self.assertEqual(self.query("SELECT COUNT(*) FROM ingestions"), [(1,)])

    def test_rejected_validation_never_loads_client_rows(self):
        code, result = self.run_cli(self.write_input(target=True))
        self.assertEqual(code, 6)
        self.assertEqual(result["status"], "INVALID")
        self.assertEqual(self.query("SELECT COUNT(*) FROM clientes_mes"), [(0,)])
        self.assertEqual(self.query("SELECT COUNT(*) FROM ingestions"), [(0,)])
        self.assertEqual(self.query("SELECT status FROM attempts"), [("FAILED",)])
