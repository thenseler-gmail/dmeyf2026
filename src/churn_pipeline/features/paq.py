"""Frozen MAIN PAQ recipe. Formula implementation lives in installed DuckDB SQL."""

from dataclasses import asdict, dataclass
import hashlib
import json

from ..validation import SchemaError
from ..validation.schema import forbidden_target


@dataclass(frozen=True)
class PaqPlan:
    recipe: str
    version: str
    raw_columns: tuple
    curated: tuple
    broken_masks: dict
    extra_mv_mask: tuple
    epsilon: float
    minimum_previous: int
    history_lags: int
    source_commit: str
    columns: tuple

    def __post_init__(self):
        for names, size in ((self.raw_columns, 152), (self.curated, 30), (self.columns, 1653)):
            if (len(names) != size
                    or any(not isinstance(name, str) or not name or name.strip()!=name
                           or name in ('foto_mes','numero_de_cliente') or forbidden_target(name) for name in names)
                    or len({name.casefold() for name in names}) != size):
                raise SchemaError('Columnas PAQ inválidas')
        if (self.recipe != 'PAQ_MAIN' or self.minimum_previous != 2 or self.history_lags != 9
                or self.epsilon != 1e-12 or not set(self.curated) <= set(self.raw_columns)
                or self.extra_mv_mask != ('Visa_mfinanciacion_limite', 201904)):
            raise SchemaError('Receta PAQ no soportada')
        for month, columns in self.broken_masks.items():
            if not 201901 <= int(month) <= 201912 or set(columns) - set(self.raw_columns):
                raise SchemaError('Máscaras PAQ fuera del contrato de 2019')

    @property
    def max_lag(self):
        return self.history_lags

    @property
    def sha256(self):
        return hashlib.sha256(json.dumps(asdict(self), sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def paq_plan(data):
    data = dict(data)
    for field in ('raw_columns', 'curated', 'extra_mv_mask', 'columns'):
        data[field] = tuple(data[field])
    return PaqPlan(**data)
