"""Perfiles y advertencias adaptados de calidad.py de Clara, sin corregir datos."""

from dataclasses import dataclass, field
import math

from .schema import SchemaError
from ..reception.domain import InvalidInput, parse_month

# Etapa 25: un valor crudo más grande que esto en valor absoluto se rechaza (y el saneado lo vacía).
# El máximo de 2019 y 2020 es 5,4e8. Con 1e20, ninguna columna derivada de MAIN puede pasar el
# límite de float32 (3,4e38): los cocientes dividen por más de 1e-12 y no hay productos.
MAX_ABS_VALUE = 1e20


@dataclass
class NumericProfile:
    total: int = 0
    missing: int = 0
    invalid: int = 0
    observed: int = 0
    zeros: int = 0
    minimum: float | None = None
    maximum: float | None = None
    distinct: set = field(default_factory=set)

    def add(self, text, missing_tokens):
        self.total += 1
        if text in missing_tokens:
            self.missing += 1
            return "missing"
        try:
            value = float(text)
        except (ValueError, OverflowError):
            value = math.nan
        if not math.isfinite(value):
            self.invalid += 1
            return "invalid"
        if abs(value) > MAX_ABS_VALUE:
            self.invalid += 1
            return "out_of_range"
        self.observed += 1
        self.zeros += value == 0
        self.minimum = value if self.minimum is None else min(self.minimum, value)
        self.maximum = value if self.maximum is None else max(self.maximum, value)
        if len(self.distinct) < 5:
            self.distinct.add(value)
        return "observed"

    def summary(self):
        return {"rows": self.total, "observed": self.observed,
                "missing_fraction": self.missing / self.total if self.total else 0,
                "zero_fraction": self.zeros / self.total if self.total else 0,
                "invalid_count": self.invalid, "min": self.minimum, "max": self.maximum,
                "distinct_capped_at_5": len(self.distinct)}


def source(column):
    if column.startswith("Visa_"):
        return "Visa"
    if column.startswith("Master_"):
        return "Master"
    if any(s in column for s in ("rentabilidad", "comision", "margen")):
        return "rentabilidad_comisiones"
    if any(s in column for s in ("cuenta", "ahorro", "saldo", "plazo", "inversion")):
        return "cuentas_inversiones"
    if any(s in column for s in ("trx", "transaccion", "cajas", "atm", "callcenter", "homebanking", "mobile")):
        return "actividad"
    if column.startswith("cliente_"):
        return "cliente"
    return "otros"


def check_reference(previous, month, schema):
    if previous is None:
        return
    try:
        old_month = previous["month"]
        if type(old_month) is not int:
            raise ValueError("mes no entero")
        parse_month(f"{old_month}.csv")
        if old_month >= month:
            raise ValueError("referencia actual o futura")
        if previous["status"] not in ("VALID", "VALID_WITH_WARNINGS"):
            raise ValueError("referencia rechazada")
        if previous["schema_sha256"] != schema.sha256:
            raise ValueError("contrato de referencia diferente")
        if type(previous["rows"]) is not int or previous["rows"] < 1:
            raise ValueError("población de referencia inválida")
        for column in schema.numeric_columns:
            profile = previous["profiles"][column]
            for key in ("missing_fraction", "zero_fraction"):
                value = profile[key]
                if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
                    raise ValueError("fracción de referencia inválida")
            if type(profile["distinct_capped_at_5"]) is not int or not 0 <= profile["distinct_capped_at_5"] <= 5:
                raise ValueError("cardinalidad de referencia inválida")
    except (KeyError, TypeError, ValueError, InvalidInput) as error:
        raise SchemaError(f"Referencia inválida: {error}") from error


def compare_reference(report, previous, schema, issues):
    if previous is None:
        issues.add("NO_REFERENCE", "WARNING")
        return
    def ordinal(month):
        return month // 100 * 12 + month % 100
    distance = ordinal(report.month) - ordinal(previous["month"])
    if distance != 1:
        issues.add("REFERENCE_GAP", "WARNING")
    if distance > 3:
        return
    population_delta = abs(report.rows - previous["rows"])
    if distance == 1 and population_delta and population_delta >= schema.population_change * previous["rows"]:
        issues.add("POPULATION_CHANGE", "WARNING")
    for column, current in report.profiles.items():
        old = previous["profiles"][column]
        if current["missing_fraction"] >= schema.mass_fraction and old["missing_fraction"] <= schema.reference_max_fraction:
            issues.add("MASS_MISSING", "WARNING", column)
        if current["zero_fraction"] >= schema.mass_fraction and old["zero_fraction"] <= schema.reference_max_fraction:
            issues.add("MASS_ZERO", "WARNING", column)
        if current["distinct_capped_at_5"] == 1 and current["min"] != 0 and old["distinct_capped_at_5"] >= 5:
            issues.add("NEW_CONSTANT", "WARNING", column)
