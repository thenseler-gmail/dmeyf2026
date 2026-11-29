"""Contratos y decisiones de recepción, independientes del almacenamiento."""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum
import hashlib
import json
from pathlib import Path
import re
from typing import Mapping


class ReceptionError(Exception):
    """Error operativo esperado del nodo de recepción."""


class InvalidInput(ReceptionError):
    pass


class SourceChanged(ReceptionError):
    pass


class Busy(ReceptionError):
    pass


class Conflict(ReceptionError):
    pass


class OutOfOrder(ReceptionError):
    pass


class ReconciliationRequired(ReceptionError):
    pass


class Status(StrEnum):
    RECEIVING = "RECEIVING"
    RECEIVED = "RECEIVED"
    INGESTED = "INGESTED"
    ALREADY_PUBLISHED = "ALREADY_PUBLISHED"
    CONFLICT = "CONFLICT"
    REJECTED = "REJECTED"
    FAILED = "FAILED"
    RECONCILIATION_REQUIRED = "RECONCILIATION_REQUIRED"
    PUBLISHED = "PUBLISHED"


@dataclass(frozen=True)
class StoredFile:
    path: Path
    sha256: str
    size_bytes: int


@dataclass(frozen=True)
class Publication:
    month: int
    sha256: str
    metadata_sha256: str
    attempt_id: str
    first_arrival_at: str
    published_at: str
    reference: str


@dataclass(frozen=True)
class Receipt:
    attempt_id: str
    month: int
    status: Status
    original: StoredFile
    metadata_sha256: str
    first_arrival_at: str
    input_path: Path | None = None
    publication: Publication | None = None


def parse_month(name: str) -> int:
    match = re.fullmatch(r"([0-9]{4})(0[1-9]|1[0-2])\.csv", name)
    if not match:
        raise InvalidInput("Nombre requerido: yyyymm.csv")
    try:
        date(int(match[1]), int(match[2]), 1)
    except ValueError as error:
        raise InvalidInput("Año o mes inválido") from error
    return int(match[1] + match[2])


def metadata_hash(metadata: Mapping | None) -> str:
    if metadata is not None and not isinstance(metadata, Mapping):
        raise InvalidInput("Los metadatos deben ser un objeto")
    try:
        data = json.dumps(dict(metadata) if metadata is not None else {},
                          sort_keys=True, allow_nan=False, separators=(",", ":"))
    except (TypeError, ValueError) as error:
        raise InvalidInput("Metadatos JSON inválidos") from error
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def decide(month: int, sha256: str, metadata_sha256: str,
           publication: Publication | None, last_month: int | None) -> Status:
    if publication is not None:
        if publication.month != month:
            raise ValueError("Registro de publicación de otro mes")
        if (publication.sha256, publication.metadata_sha256) != (sha256, metadata_sha256):
            raise Conflict("Mes publicado con otro archivo o metadatos")
        return Status.ALREADY_PUBLISHED
    if last_month is not None and month <= last_month:
        raise OutOfOrder("El mes debe ser posterior al último publicado")
    # Se conserva la política de Clara: no se prohíben saltos de mes todavía.
    return Status.RECEIVED
