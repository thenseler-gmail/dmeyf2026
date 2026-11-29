"""Carga de SQL versionado y enlace de identificadores autorizados del plan."""

from importlib.resources import files
import math
import struct
from string import Template

from ..ingestion.sqlite import quoted
from .plan import previous_month


def float32(value):
    if value is None:
        return None
    try:
        result = struct.unpack("f", struct.pack("f", float(value)))[0]
    except (OverflowError, ValueError) as error:
        raise ValueError("Overflow float32 en features") from error
    if not math.isfinite(result):
        raise ValueError("Feature no finita")
    return result


def read_sql(name):
    return files("churn_pipeline").joinpath("sql", "sqlite", name).read_text(encoding="utf-8")


def fragment(name, **values):
    return Template(read_sql("templates/" + name + ".sql").strip()).substitute(values)


def render_query(plan):
    """Las fórmulas viven en .sql; Python solo expande el contrato variable."""
    def raw(source, lag):
        masks = [str(int(month)) for month, columns in plan.broken_masks.items() if source in columns]
        return fragment("raw", alias="c" if lag == 0 else f"h{lag}",
                        column=quoted(source), masked_months=", ".join(sorted(masks)) or "NULL")

    expressions = []
    for feature in plan.features():
        values = {"current": raw(feature.source, 0), "past": raw(feature.source, feature.lag)}
        if feature.operation == "range":
            values = {f"v{lag}": raw(feature.source, lag) for lag in range(6)}
        expression = fragment(feature.operation, **values)
        expressions.append(expression + " AS " + quoted(feature.name))
    joins = [fragment("join", alias=f"h{lag}", period=f"month_{lag}")
             for lag in range(1, plan.max_lag + 1)]
    body = fragment("features", projections=",\n    ".join(expressions), joins="\n".join(joins))
    return f"-- plan_sha256: {plan.sha256}\n-- Requires churn_f32 on this SQLite connection; bind :month (yyyymm).\n" + body + "\n"


def build_query(plan, month):
    previous_month(month, 0)
    concrete = read_sql("features_b0.sql")
    expected_header = f"-- plan_sha256: {plan.sha256}\n"
    # Para B0 se ejecuta el archivo concreto versionado, no una copia reconstruida.
    sql = concrete if concrete.startswith(expected_header) else render_query(plan)
    return sql, {"month": month}
