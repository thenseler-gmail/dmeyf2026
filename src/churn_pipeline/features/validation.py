"""Streaming structural checks; model-specific missing-value policies come later."""

import hashlib
import math
from numbers import Real


FLOAT32_MAX = 3.4028234663852886e38


def client_digest(rows):
    digest = hashlib.sha256()
    for row in rows:
        digest.update(f'{row[0]}\n'.encode('ascii'))
    return digest.hexdigest()


class MatrixValidationError(ValueError):
    def __init__(self, report):
        self.report = report
        super().__init__('Matriz de features inválida: revisar el reporte de validación')


class MatrixValidator:
    def __init__(self, columns, expected_columns, expected_rows, expected_clients, *, missing_history=()):
        self.columns = tuple(expected_columns)
        self.expected_rows, self.expected_clients = expected_rows, expected_clients
        self.missing_history = list(missing_history)
        self.rows = 0
        self.previous = None
        self.clients = hashlib.sha256()
        self.all_missing_rows = 0
        self.errors = {}
        self.profiles = [dict(observed=0, missing=0, zero=0, minimum=None, maximum=None) for _ in self.columns]
        if tuple(columns) != ('numero_de_cliente', *self.columns):
            self.error('COLUMN_CONTRACT')

    def error(self, code, column=None):
        key = code, column
        self.errors[key] = self.errors.get(key, 0) + 1

    def add(self, row):
        self.rows += 1
        if len(row) != len(self.columns) + 1:
            self.error('ROW_WIDTH')
            return
        client = row[0]
        if type(client) is not int or not 0 <= client <= 2**63 - 1:
            self.error('CLIENT_ID')
        else:
            if self.previous is not None and client <= self.previous:
                self.error('CLIENT_ORDER_OR_DUPLICATE')
            self.previous = client
            self.clients.update(f'{client}\n'.encode('ascii'))
        all_missing = True
        for column, profile, value in zip(self.columns, self.profiles, row[1:]):
            if value is None:
                profile['missing'] += 1
                continue
            all_missing = False
            if isinstance(value, bool) or not isinstance(value, Real):
                self.error('NON_NUMERIC_VALUE', column)
                continue
            try:
                finite = math.isfinite(value)
            except OverflowError:
                finite = False
            if not finite or abs(value) > FLOAT32_MAX:
                self.error('NON_FINITE_OR_FLOAT32_OVERFLOW', column)
                continue
            profile['observed'] += 1
            profile['zero'] += int(value == 0)
            profile['minimum'] = value if profile['minimum'] is None else min(profile['minimum'], value)
            profile['maximum'] = value if profile['maximum'] is None else max(profile['maximum'], value)
        self.all_missing_rows += int(all_missing)

    def finish(self):
        errors = dict(self.errors)
        if self.rows != self.expected_rows or self.rows < 1:
            errors['ROW_COVERAGE', None] = 1
        actual_digest = self.clients.hexdigest()
        if actual_digest != self.expected_clients:
            errors['CLIENT_COVERAGE', None] = 1
        issues = [dict(code=code, severity='ERROR', column=column, count=count)
                  for (code, column), count in errors.items()]
        profiles = {}
        for column, profile in zip(self.columns, self.profiles):
            profiles[column] = {**profile, 'missing_fraction': profile['missing'] / self.rows if self.rows else None}
            if profile['observed'] == 0:
                issues.append(dict(code='ALL_MISSING_COLUMN', severity='WARNING', column=column, count=1))
            elif profile['minimum'] == profile['maximum']:
                issues.append(dict(code='CONSTANT_COLUMN', severity='WARNING', column=column, count=1))
        if self.all_missing_rows:
            issues.append(dict(code='ALL_MISSING_ROWS', severity='WARNING', column=None, count=self.all_missing_rows))
        if self.missing_history:
            issues.append(dict(code='INCOMPLETE_HISTORY_DIAGNOSTIC', severity='WARNING', column=None,
                               count=len(self.missing_history)))
        passed = not errors
        return dict(version='matrix-v1', passed=passed,
                    status='INVALID' if not passed else 'VALID_WITH_WARNINGS' if issues else 'VALID',
                    rows=self.rows, expected_rows=self.expected_rows,
                    client_sha256=actual_digest, expected_client_sha256=self.expected_clients,
                    history_complete=not self.missing_history,
                    eligible_for_model_validation=passed and not self.missing_history,
                    model_contract_status='PENDING',
                    issues=issues, profiles=profiles)
