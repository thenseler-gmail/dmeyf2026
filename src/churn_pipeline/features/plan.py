"""Receta B0 versionada, derivada del contrato de features de Clara."""

from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
import re

from ..reception.domain import InvalidInput, parse_month
from ..validation.schema import SchemaError, forbidden_target


def previous_month(month, lag=1):
    parse_month(f"{month}.csv")
    if type(lag) is not int or lag < 0:
        raise ValueError("Lag inválido")
    year, offset = divmod((month // 100) * 12 + month % 100 - 1 - lag, 12)
    result = year * 100 + offset + 1
    parse_month(f"{result}.csv")
    return result


@dataclass(frozen=True)
class Feature:
    name: str
    source: str
    operation: str
    lag: int = 0


@dataclass(frozen=True)
class FeaturePlan:
    raw_columns: tuple[str, ...]
    history_sources: tuple[str, ...]
    columns: tuple[str, ...]
    broken_masks: dict
    version: str = "B0-sql-v1"
    raw_precision: str = "float32"

    def __post_init__(self):
        for names in (self.raw_columns, self.history_sources, self.columns):
            if (not isinstance(names, tuple) or not names
                    or any(not isinstance(n, str) or not n or n.strip() != n for n in names)
                    or len(set(n.casefold() for n in names)) != len(names)):
                raise SchemaError("Nombres de features inválidos o duplicados")
        if (set(self.history_sources) - set(self.raw_columns)
                or any(forbidden_target(n) or n in ("numero_de_cliente", "foto_mes") for n in self.raw_columns)
                or self.raw_precision != "float32" or not isinstance(self.version, str) or not self.version):
            raise SchemaError("Contrato de features inválido")
        if not isinstance(self.broken_masks, dict):
            raise SchemaError("Máscaras inválidas")
        for month, columns in self.broken_masks.items():
            if not isinstance(month, str):
                raise SchemaError("Los meses de máscaras deben ser cadenas yyyymm")
            try:
                parsed = parse_month(f"{month}.csv")
            except InvalidInput as error:
                raise SchemaError("Mes inválido en máscara") from error
            if not 201901 <= parsed <= 201912:
                raise SchemaError("Esta receta solo admite máscaras conocidas de 2019")
            if not isinstance(columns, (tuple, list)) or set(columns) - set(self.raw_columns):
                raise SchemaError("Columnas de máscara desconocidas")
        self.features()  # Rechazar transformaciones desconocidas al cargar el plan.

    def features(self):
        result = []
        for name in self.columns:
            if name in self.raw_columns:
                result.append(Feature(name, name, "current"))
                continue
            if name.endswith("__f1_range_W6"):
                source = name.removesuffix("__f1_range_W6")
                operation, lag = "range", 5
            else:
                source, sep, suffix = name.rpartition("__")
                match = re.fullmatch(r"(lag|delta)([12])", suffix)
                if not sep or match is None:
                    raise SchemaError("Transformación no implementada: " + name)
                operation, lag = match[1], int(match[2])
            if source not in self.history_sources:
                raise SchemaError("Fuente histórica no autorizada: " + source)
            result.append(Feature(name, source, operation, lag))
        return tuple(result)

    @property
    def max_lag(self):
        return max(f.lag for f in self.features())

    @property
    def sha256(self):
        return hashlib.sha256(json.dumps(asdict(self), sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def load_plan(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise SchemaError("El plan debe ser un objeto JSON")
        if data.get("recipe") == "PAQ_MAIN":
            from .paq import paq_plan
            return paq_plan(data)
        for key in ("raw_columns", "history_sources", "columns"):
            if not isinstance(data.get(key), list):
                raise SchemaError(key + " debe ser una lista")
            data[key] = tuple(data[key])
        return FeaturePlan(**data)
    except (KeyError, TypeError, ValueError, UnicodeError) as error:
        raise SchemaError(f"Plan inválido: {error}") from error
