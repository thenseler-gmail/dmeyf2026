"""Conversión explícita a SQL; no imputa ni aplica reglas de negocio nuevas."""

import csv
import math
from pathlib import Path

from ..validation.schema import forbidden_target
from ..validation.validator import integer_key


def read_rows(path, month, schema):
    with Path(path).open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, strict=True)
        header = next(reader, [])
        required = {"numero_de_cliente", *schema.numeric_columns}
        if (len(set(header)) != len(header) or not required <= set(header)
                or any(forbidden_target(c) for c in header)):
            raise ValueError("Contrato de columnas inválido al cargar")
        positions = {name: index for index, name in enumerate(header)}
        missing = set(schema.missing_tokens)
        for row in reader:
            if not row:
                continue
            if len(row) != len(header):
                raise ValueError("Cantidad de campos inválida al cargar")
            client = integer_key(row[positions["numero_de_cliente"]], schema.max_client_id)
            if client is None:
                raise ValueError("Identificador inválido al cargar")
            if "foto_mes" in positions and integer_key(row[positions["foto_mes"]], 999912) != month:
                raise ValueError("Mes inválido al cargar")
            values = []
            for column in schema.numeric_columns:
                text = row[positions[column]]
                value = None if text in missing else float(text)
                if value is not None and not math.isfinite(value):
                    raise ValueError("Valor numérico no finito al cargar")
                values.append(value)
            yield (month, client, *values)
