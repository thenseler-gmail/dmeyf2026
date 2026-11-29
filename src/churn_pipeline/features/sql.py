"""Consulta causal B0. Las variables derivadas se calculan en SQLite."""

import math
import struct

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


def build_query(plan, month):
    def raw(source, lag):
        alias = "c" if lag == 0 else f"h{lag}"
        source_month = previous_month(month, lag)
        if source in plan.broken_masks.get(str(source_month), ()):
            return "NULL"
        # Clara convierte la historia saneada a float32 ANTES de los deltas.
        return f"churn_f32({alias}.{quoted(source)})"

    expressions = []
    for feature in plan.features():
        current = raw(feature.source, 0)
        past = raw(feature.source, feature.lag)
        if feature.operation == "current":
            expression = current
        elif feature.operation == "lag":
            expression = past
        elif feature.operation == "delta":
            expression = f"churn_f32({current} - {past})"
        else:
            window = [raw(feature.source, lag) for lag in range(6)]
            missing = " OR ".join(f"({value}) IS NULL" for value in window)
            values = ",".join(window)
            expression = f"CASE WHEN {missing} THEN NULL ELSE churn_f32(max({values}) - min({values})) END"
        expressions.append(expression + " AS " + quoted(feature.name))
    joins = []
    parameters = []
    for lag in range(1, plan.max_lag + 1):
        joins.append(f"LEFT JOIN clientes_mes h{lag} ON h{lag}.numero_de_cliente=c.numero_de_cliente AND h{lag}.foto_mes=?")
        parameters.append(previous_month(month, lag))
    sql = ("SELECT c.numero_de_cliente," + ",".join(expressions) + " FROM clientes_mes c "
           + " ".join(joins) + " WHERE c.foto_mes=? ORDER BY c.numero_de_cliente")
    return sql, (*parameters, month)
