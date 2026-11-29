"""Coordinación del nodo 01; dependencias inyectables para pruebas unitarias."""

from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
import uuid

from .domain import (Conflict, InvalidInput, OutOfOrder, Receipt,
                     ReconciliationRequired, Status, decide, metadata_hash, parse_month)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


class Reception:
    def __init__(self, files, registry, lock, *, code_version, config_version, clock=utc_now):
        if not code_version.strip() or not config_version.strip():
            raise ValueError("Identificar las versiones de código y configuración")
        self.files, self.registry, self.lock = files, registry, lock
        self.code_version, self.config_version, self.clock = code_version, config_version, clock

    @contextmanager
    def session(self, source, metadata=None):
        """El ejecutor debe mantener este contexto hasta finalizar el DAG.

        Al salir normalmente, RECEIVED no significa procesado/publicado. Una
        recepción interrumpida requiere reconciliación antes de otro intento.
        """
        with self.lock.hold():
            receipt = self._receive(Path(source), metadata)
            try:
                yield receipt
            except Exception as error:
                if receipt.status == Status.RECEIVED:
                    # No convertir una campaña publicada en un mes fallido.
                    if self.registry.publication(receipt.month) is None:
                        self.registry.finish(receipt.attempt_id, Status.FAILED, self.clock(),
                                             error=f"Downstream: {type(error).__name__}: {error}")
                raise

    def _receive(self, source, metadata):
        attempt_id = uuid.uuid4().hex
        started_at = self.clock()  # Antes de cualquier copia a input.
        try:
            month = parse_month(source.name)
        except InvalidInput:
            month = None
        previous = self.registry.latest_attempt(month) if month is not None else None
        self.registry.start(attempt_id, month, started_at, self.code_version,
                            self.config_version, previous["attempt_id"] if previous else None)
        try:
            if month is None:
                raise InvalidInput("Nombre requerido: yyyymm.csv con mes válido")
            metadata_sha256 = metadata_hash(metadata)
            stored = self.files.archive(source, attempt_id)
            self.registry.identify(attempt_id, stored, metadata_sha256, self.clock())
            publication = self.registry.publication(month)
            status = decide(month, stored.sha256, metadata_sha256, publication,
                            self.registry.last_published_month())
            first_arrival = (publication.first_arrival_at if publication else
                             self.registry.first_arrival(month))
            if status == Status.ALREADY_PUBLISHED:
                self.registry.finish(attempt_id, status, self.clock(), first_arrival_at=first_arrival)
                return Receipt(attempt_id, month, status, stored, metadata_sha256,
                               first_arrival, publication=publication)
            if self.registry.pending_attempt(month, attempt_id) is not None:
                raise ReconciliationRequired("Revisar intento inconcluso antes de reintentar")
            input_path = self.files.expose(stored, month)
            self.registry.finish(attempt_id, status, self.clock(),
                                 first_arrival_at=first_arrival, input_path=input_path)
            return Receipt(attempt_id, month, status, stored, metadata_sha256,
                           first_arrival, input_path=input_path)
        except Exception as error:
            if isinstance(error, Conflict):
                status = Status.CONFLICT
            elif isinstance(error, (InvalidInput, OutOfOrder)):
                status = Status.REJECTED
            elif isinstance(error, ReconciliationRequired):
                status = Status.RECONCILIATION_REQUIRED
            else:
                status = Status.FAILED
            self.registry.finish(attempt_id, status, self.clock(),
                                 error=f"{type(error).__name__}: {error}")
            raise
