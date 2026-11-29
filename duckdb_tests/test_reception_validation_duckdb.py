"""Reuse the real reception + validation integration contract with DuckDB."""

import importlib.util
from pathlib import Path

from churn_pipeline.database import install_catalog
from churn_pipeline.reception.duckdb import DuckDBRegistry


spec = importlib.util.spec_from_file_location(
    'reception_validation_contract',
    Path(__file__).resolve().parents[1] / 'integration_tests/test_nodes_01_02.py')
contract = importlib.util.module_from_spec(spec)
spec.loader.exec_module(contract)


class DuckDBReceptionValidationTests(contract.ReceptionValidationIntegrationTests):
    registry_filename = 'churn.duckdb'

    @staticmethod
    def registry_type(path):
        if not path.exists():
            install_catalog(path, code_revision='integration-test')
        return DuckDBRegistry(path)
