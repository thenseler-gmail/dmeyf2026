"""Regenera explícitamente SQL B0. Los tests detectan deriva con el plan."""

from pathlib import Path

from churn_pipeline.features import load_plan
from churn_pipeline.features.sql import render_query


root = Path(__file__).resolve().parents[1]
plan = load_plan(root / "config/features_b0.json")
target = root / "src/churn_pipeline/sql/sqlite/features_b0.sql"
target.write_text(render_query(plan), encoding="utf-8", newline="\n")
print(target)
