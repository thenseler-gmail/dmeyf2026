"""Smoke de instalación: debe correr sin PYTHONPATH apuntando a src."""

from pathlib import Path
import sys

import churn_pipeline
from churn_pipeline.features.sql import read_sql

if not Path(churn_pipeline.__file__).resolve().is_relative_to(Path(sys.prefix).resolve()):
    raise SystemExit("Se importó el checkout, no el paquete instalado")
for name in ("features_b0.sql", "schema.sql", "history.sql", "count.sql",
             "templates/features.sql", "templates/raw.sql", "templates/current.sql",
             "templates/lag.sql", "templates/delta.sql", "templates/range.sql", "templates/join.sql"):
    if not read_sql(name).strip():
        raise SystemExit("SQL instalado vacío: " + name)
print("Los 11 archivos SQL están disponibles en el paquete instalado")
