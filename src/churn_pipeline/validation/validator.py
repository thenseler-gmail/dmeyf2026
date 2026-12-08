"""Validador streaming: no modifica archivos ni convierte anomalías a nulos."""

import csv
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path

from ..reception.domain import InvalidInput, SourceChanged, metadata_hash, parse_month
from ..reception.files import sha256_file
from .profiles import NumericProfile, check_reference, compare_reference, source
from .report import Issues, ValidationReport
from .schema import forbidden_target


def integer_key(text, maximum):
    try:
        number = Decimal(text)
        if (not number.is_finite() or number < 0 or number > maximum
                or number != number.to_integral_value()):
            return None
        return int(number)
    except (InvalidOperation, ValueError):
        return None


def inspect_metadata(metadata, month, schema, issues):
    if metadata is None:
        metadata = {}
    if not isinstance(metadata, dict):
        issues.add("INVALID_METADATA")
        return
    if set(metadata) - {"source_months", "complete_population"}:
        issues.add("UNKNOWN_METADATA_FIELD")
    if "complete_population" in metadata:
        if type(metadata["complete_population"]) is not bool:
            issues.add("INVALID_POPULATION_METADATA")
        elif metadata["complete_population"] is False:
            issues.add("INCOMPLETE_POPULATION", "WARNING")
    dates = metadata.get("source_months", {})
    if not isinstance(dates, dict):
        issues.add("INVALID_SOURCE_METADATA")
        return
    groups = {source(c) for c in schema.numeric_columns}
    for group, updated in dates.items():
        if group not in groups:
            issues.add("UNKNOWN_SOURCE", column=group)
            continue
        try:
            if type(updated) is not int:
                raise ValueError("mes no entero")
            parse_month(f"{updated}.csv")
        except (ValueError, InvalidInput):
            issues.add("INVALID_SOURCE_MONTH", column=group)
            continue
        if updated > month:
            issues.add("FUTURE_SOURCE", column=group)
        elif updated < month:
            issues.add("STALE_SOURCE", "WARNING", group)
    if set(dates) != groups:
        issues.add("SOURCE_FRESHNESS_UNKNOWN", "WARNING")


def validate_csv(path, month, schema, *, metadata=None, previous=None, allow_empty_rows=False):
    """allow_empty_rows (etapa 25, solo para la copia saneada): una fila sin ningún valor numérico
    es un aviso y no un error; el cliente igual tiene sus columnas de meses anteriores."""
    parse_month(f"{month}.csv")
    check_reference(previous, month, schema)
    path = Path(path)
    before = path.stat()
    report = ValidationReport(month, schema.version, schema.sha256)
    issues = Issues()
    inspect_metadata(metadata, month, schema, issues)
    try:
        report.metadata_sha256 = metadata_hash(metadata)
    except InvalidInput:
        issues.add("INVALID_METADATA")
    profiles = {column: NumericProfile() for column in schema.numeric_columns}
    clients = {}
    missing_tokens = set(schema.missing_tokens)
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as incoming:
            reader = csv.reader(incoming, delimiter=",", strict=True)
            header = next(reader, None)
            if not header:
                issues.add("EMPTY_INPUT")
            else:
                invalid_header = False
                if any(not c or c.strip() != c for c in header):
                    issues.add("INVALID_HEADER")
                    invalid_header = True
                if len(set(header)) != len(header):
                    issues.add("DUPLICATE_HEADER")
                    invalid_header = True
                for column in header:
                    if forbidden_target(column):
                        issues.add("TARGET_IN_INPUT", column=column)
                        invalid_header = True
                required = {"numero_de_cliente", *schema.numeric_columns}
                for column in sorted(required - set(header)):
                    issues.add("MISSING_COLUMN", column=column)
                    invalid_header = True
                for column in sorted(set(header) - required - {"foto_mes"}):
                    issues.add("EXTRA_COLUMN", "WARNING", column)
                if "foto_mes" not in header:
                    issues.add("MONTH_FROM_FILENAME", "WARNING")
                if not invalid_header:
                    positions = {name: index for index, name in enumerate(header)}
                    for values in reader:
                        line = reader.line_num
                        if not values:
                            issues.add("BLANK_LINE", "WARNING", line=line)
                            continue
                        report.rows += 1
                        if len(values) != len(header):
                            issues.add("WRONG_FIELD_COUNT", line=line)
                            continue
                        client = integer_key(values[positions["numero_de_cliente"]], schema.max_client_id)
                        if client is None:
                            issues.add("INVALID_CLIENT_ID", line=line)
                        else:
                            digest = hashlib.sha256(json.dumps(values, ensure_ascii=False).encode()).digest()
                            if client in clients:
                                code = "EXACT_DUPLICATE_CLIENT" if clients[client] == digest else "CONFLICTING_DUPLICATE_CLIENT"
                                issues.add(code, line=line)
                            else:
                                clients[client] = digest
                        if "foto_mes" in positions:
                            row_month = integer_key(values[positions["foto_mes"]], 999912)
                            if row_month != month:
                                issues.add("WRONG_MONTH", column="foto_mes", line=line)
                        observed = 0
                        for column, profile in profiles.items():
                            result = profile.add(values[positions[column]], missing_tokens)
                            observed += result == "observed"
                            if result == "invalid":
                                issues.add("INVALID_NUMERIC", column=column, line=line)
                            elif result == "out_of_range":
                                issues.add("VALUE_OUT_OF_RANGE", column=column, line=line)
                        if observed == 0:
                            issues.add("NO_OBSERVED_FEATURES", "WARNING" if allow_empty_rows else "ERROR", line=line)
                    if report.rows == 0:
                        issues.add("EMPTY_INPUT")
    except (csv.Error, UnicodeError):
        issues.add("MALFORMED_CSV")
    report.unique_clients = len(clients)
    report.profiles = {column: profile.summary() for column, profile in profiles.items()}
    # Un archivo rechazado no se usa para inferir cambios poblacionales.
    if not any(i.severity == "ERROR" for i in issues.result()):
        compare_reference(report, previous, schema, issues)
    report.issues = issues.result()
    report.input_sha256 = sha256_file(path)
    after = path.stat()
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
            after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
        raise SourceChanged("El archivo cambió durante la validación")
    return report
