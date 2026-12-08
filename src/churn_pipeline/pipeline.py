"""Composición de los nodos disponibles; no es aún el pipeline mensual completo."""

from dataclasses import dataclass
from pathlib import Path

from .reception.domain import InvalidInput, Receipt, SourceChanged, Status, metadata_hash
from .reception.files import sha256_file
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
class SanitizedSource:
    """La copia saneada que se carga en lugar del original (etapa 25)."""
    path: Path
    sha256: str
    absent_columns: tuple[str, ...]
    summary_path: Path


@dataclass(frozen=True)
class ValidationOutcome:
    receipt: Receipt
    report: ValidationReport | None
    report_path: Path | None
    source: SanitizedSource | None = None


@dataclass(frozen=True)
class IngestionOutcome:
    validation: ValidationOutcome
    ingestion: IngestionResult | None


def validate_received(receipt, schema, *, metadata=None, previous=None, quality_store=None, sanitize=False):
    """Invocar dentro de Reception.session para mantener lock y registrar errores.

    sanitize (etapa 25): si el original tiene algún ERROR, se intenta una copia saneada; si la
    copia pasa la validación, se registra su reporte (con los avisos del saneado) y se carga la
    copia. Si el saneado no puede o la copia no pasa, se rechaza el original, como sin sanitize."""
    if receipt.status != Status.RECEIVED:
        raise InvalidInput("Validar solo una recepción nueva; no una campaña ya publicada")
    if metadata_hash(metadata) != receipt.metadata_sha256:
        raise InvalidInput("Los metadatos cambiaron entre recepción y validación")
    report = validate_csv(receipt.original.path, receipt.month, schema,
                          metadata=metadata, previous=previous)
    if report.input_sha256 != receipt.original.sha256:
        raise SourceChanged("El original ya no coincide con el hash de recepción")
    report_path = receipt.original.path.parent / "validation.json"
    if not report.passed and sanitize:
        outcome = sanitized_outcome(receipt, schema, report, report_path, metadata, previous, quality_store)
        if outcome is not None:
            return outcome
    write_report(report_path, report)
    if quality_store is not None:
        quality_store.record_raw(receipt, report, report_path)
    if not report.passed:
        raise ValidationRejected(report, report_path)
    return ValidationOutcome(receipt, report, report_path)


def sanitized_outcome(receipt, schema, original_report, report_path, metadata, previous, quality_store):
    """La copia saneada validada, o None si no se pudo (y entonces se rechaza el original).

    Nunca lanza por el saneado: solo si el original cambió (SourceChanged)."""
    from .validation.sanitize import CannotSanitize, sanitize_csv, sanitize_issues
    folder = receipt.original.path.parent
    write_report(folder / "validation_original.json", original_report)
    copy, summary_path = folder / "saneado.csv", folder / "saneado.json"
    try:
        summary = sanitize_csv(receipt.original.path, copy, receipt.month, schema)
        report = validate_csv(copy, receipt.month, schema, metadata=metadata, previous=previous,
                              allow_empty_rows=True)
    except CannotSanitize as error:
        write_report(summary_path, dict(status="NOT_SANITIZED", reason=error.code))
        summary = None
    except Exception as error:   # solo el tipo: el texto puede traer datos de clientes
        write_report(summary_path, dict(status="NOT_SANITIZED", reason="ERROR", error_type=type(error).__name__))
        summary = None
    if sha256_file(receipt.original.path) != receipt.original.sha256:
        raise SourceChanged("El original cambió durante el saneado")
    if summary is None:
        return None
    if not report.passed:
        errors = sorted({i.code for i in report.issues if i.severity == "ERROR"})
        write_report(summary_path, dict(summary, status="NOT_SANITIZED", reason="COPY_REJECTED", copy_errors=errors))
        return None
    report.issues = [*report.issues, *sanitize_issues(summary)]
    write_report(summary_path, dict(summary, original_errors=sorted(
        {i.code for i in original_report.issues if i.severity == "ERROR"})))
    write_report(report_path, report)
    if quality_store is not None:
        quality_store.record_raw(receipt, report, report_path)
    source = SanitizedSource(copy, report.input_sha256, tuple(summary["absent_columns"]), summary_path)
    return ValidationOutcome(receipt, report, report_path, source)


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
