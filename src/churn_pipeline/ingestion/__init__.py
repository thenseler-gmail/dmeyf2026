"""Nodo 03: carga mensual transaccional en una base persistente."""

from .sqlite import IngestionConflict, IngestionError, IngestionResult, SQLiteIngestor

__all__ = ["IngestionConflict", "IngestionError", "IngestionResult", "SQLiteIngestor"]
