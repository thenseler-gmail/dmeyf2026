"""Nodo 04 inicial: features B0 causales desde SQLite."""

from .duckdb import DuckDBFeatureReader
from .plan import FeaturePlan, load_plan, previous_month
from .reader import FeatureReader, HistoryMissing

__all__ = ["FeaturePlan", "load_plan", "previous_month", "FeatureReader", "HistoryMissing", "DuckDBFeatureReader"]
