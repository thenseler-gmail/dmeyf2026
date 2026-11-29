"""Nodo 02: inspección de datos sin saneamiento ni escritura de clientes."""

from .schema import Schema, SchemaError, load_schema
from .validator import validate_csv

__all__ = ["Schema", "SchemaError", "load_schema", "validate_csv"]
