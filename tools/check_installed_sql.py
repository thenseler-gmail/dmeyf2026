"""Smoke de instalación: debe correr sin PYTHONPATH apuntando a src."""

from importlib.resources import files
from pathlib import Path
import sys

import churn_pipeline
from churn_pipeline.features.sql import read_sql

if not Path(churn_pipeline.__file__).resolve().is_relative_to(Path(sys.prefix).resolve()):
    raise SystemExit("Se importó el checkout, no el paquete instalado")
for name in ("client_ids.sql", "features_b0.sql", "schema.sql", "history.sql", "count.sql",
             "templates/features.sql", "templates/raw.sql", "templates/current.sql",
             "templates/lag.sql", "templates/delta.sql", "templates/range.sql", "templates/join.sql"):
    if not read_sql(name).strip():
        raise SystemExit("SQL instalado vacío: " + name)
for name in ("001_schemas.sql", "002_clientes_mes.sql", "003_helpers.sql", "004_features_b0_v1.sql", "005_reception.sql", "006_ingestion.sql", "007_quality.sql", "008_features_paq_main.sql", "009_scores.sql", "010_campaigns.sql", "011_materialized_paq.sql", "012_narrow_rank_paq.sql", "013_evaluation.sql", "014_adaptive_send.sql", "features_paq_main_imputed.sql", "apply_send_policy.sql", "features_paq_call.sql", "ingest_csv.sql",
             "raw_schema.sql", "feature_history.sql", "feature_count.sql", "features_b0_call.sql", "client_ids.sql"):
    if not files("churn_pipeline").joinpath("sql", "duckdb", name).read_text(encoding="utf-8").strip():
        raise SystemExit("SQL DuckDB instalado vacío: " + name)
print("Los 35 archivos SQL están disponibles en el paquete instalado")
