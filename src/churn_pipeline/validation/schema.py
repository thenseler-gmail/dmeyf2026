"""Contrato explícito de columnas y umbrales de advertencia."""

from dataclasses import asdict, dataclass
import hashlib
import json
import math
from pathlib import Path


class SchemaError(ValueError):
    pass


def forbidden_target(name):
    return name.strip().casefold().startswith(("clase", "target"))


@dataclass(frozen=True)
class Schema:
    numeric_columns: tuple[str, ...]
    version: str = "raw-v1"
    missing_tokens: tuple[str, ...] = ("", "NA", "NaN", "nan", "NULL", "null")
    mass_fraction: float = 0.95
    reference_max_fraction: float = 0.5
    population_change: float = 0.1
    max_client_id: int = 9_000_000_000_000

    def __post_init__(self):
        if (not isinstance(self.numeric_columns, tuple) or not self.numeric_columns
                or any(not isinstance(c, str) or not c or c.strip() != c
                       for c in self.numeric_columns)
                or len(set(self.numeric_columns)) != len(self.numeric_columns)
                or any(c in ("numero_de_cliente", "foto_mes") or forbidden_target(c)
                       for c in self.numeric_columns)):
            raise SchemaError("Columnas numéricas inválidas, reservadas o duplicadas")
        if not isinstance(self.version, str) or not self.version.strip():
            raise SchemaError("Especificar versión del contrato")
        if (not isinstance(self.missing_tokens, tuple)
                or any(not isinstance(t, str) for t in self.missing_tokens)
                or "" not in self.missing_tokens):
            raise SchemaError("missing_tokens debe incluir la cadena vacía")
        for value in (self.mass_fraction, self.reference_max_fraction, self.population_change):
            if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
                raise SchemaError("Umbrales de advertencia fuera de [0,1]")
        if type(self.max_client_id) is not int or not 0 < self.max_client_id <= 2**63 - 1:
            raise SchemaError("Límite de identificador inválido")

    @property
    def sha256(self):
        encoded = json.dumps(asdict(self), sort_keys=True, separators=(",", ":"), allow_nan=False)
        return hashlib.sha256(encoded.encode()).hexdigest()


def load_schema(path: Path) -> Schema:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise SchemaError("El contrato debe ser un objeto JSON")
        if not isinstance(data.get("numeric_columns"), list):
            raise SchemaError("numeric_columns debe ser una lista")
        data["numeric_columns"] = tuple(data["numeric_columns"])
        if "missing_tokens" in data:
            if not isinstance(data["missing_tokens"], list):
                raise SchemaError("missing_tokens debe ser una lista")
            data["missing_tokens"] = tuple(data["missing_tokens"])
        return Schema(**data)
    except (KeyError, TypeError, ValueError, UnicodeError) as error:
        raise SchemaError(f"Contrato inválido: {error}") from error
