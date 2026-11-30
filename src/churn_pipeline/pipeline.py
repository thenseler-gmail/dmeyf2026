"""Composición de los nodos disponibles; no es aún el pipeline mensual completo."""

from dataclasses import dataclass
from pathlib import Path

from .reception.domain import InvalidInput, Receipt, SourceChanged, Status, metadata_hash
from .validation import validate_csv
from .validation.report import ValidationReport, write_report
from .ingestion import IngestionResult


class ValidationRejected(ValueError):
    def __init__(self, report, report_path):
        self.report = report
        self.report_path = report_path
        errors = sorted({issue.code for issue in report.issues if issue.severity == "ERROR"})
        super().__init__(f"Validation rejected: {', '.join(errors)}; report={report_path}")


@dataclass(frozen=True)
class ValidationOutcome:
    receipt: Receipt
    report: ValidationReport | None
    report_path: Path | None


@dataclass(frozen=True)
class IngestionOutcome:
    validation: ValidationOutcome
    ingestion: IngestionResult | None


def validate_received(receipt, schema, *, metadata=None, previous=None, quality_store=None):
    """Invocar dentro de Reception.session para mantener lock y registrar errores."""
    if receipt.status != Status.RECEIVED:
        raise InvalidInput("Validar solo una recepción nueva; no una campaña ya publicada")
    if metadata_hash(metadata) != receipt.metadata_sha256:
        raise InvalidInput("Los metadatos cambiaron entre recepción y validación")
    report = validate_csv(receipt.original.path, receipt.month, schema,
                          metadata=metadata, previous=previous)
    if report.input_sha256 != receipt.original.sha256:
        raise SourceChanged("El original ya no coincide con el hash de recepción")
    report_path = receipt.original.path.parent / "validation.json"
    write_report(report_path, report)
    if quality_store is not None:
        quality_store.record_raw(receipt, report, report_path)
    if not report.passed:
        raise ValidationRejected(report, report_path)
    return ValidationOutcome(receipt, report, report_path)


def receive_and_validate(reception, source, schema, *, metadata=None, previous=None, quality_store=None):
    """Ejecuta nodos 01 y 02 bajo el mismo lock y conserva su evidencia.

    Una validación aprobada deja el intento RECEIVED, sin publicar el mes.
    El futuro ejecutor debe continuar los demás nodos dentro de session y usar
    validate_received allí. Esta función sirve para la composición parcial.
    """
    with reception.session(source, metadata) as receipt:
        if receipt.status == Status.ALREADY_PUBLISHED:
            return ValidationOutcome(receipt, None, None)
        return validate_received(receipt, schema, metadata=metadata, previous=previous, quality_store=quality_store)


def receive_validate_and_ingest(reception, ingestor, source, schema, *, metadata=None, previous=None, quality_store=None):
    """Composición parcial 01–03. No ejecuta features, modelos ni publicación."""
    with reception.session(source, metadata) as receipt:
        if receipt.status == Status.ALREADY_PUBLISHED:
            return IngestionOutcome(ValidationOutcome(receipt, None, None), None)
        validated = validate_received(receipt, schema, metadata=metadata, previous=previous, quality_store=quality_store)
        result = ingestor.load(receipt, validated.report)
        return IngestionOutcome(validated, result)
