"""Reportes agregados: no contienen identificadores ni valores individuales."""

from dataclasses import asdict, dataclass, field
import json
import os
from pathlib import Path
import uuid


@dataclass(frozen=True)
class Issue:
    code: str
    severity: str
    column: str | None = None
    count: int = 1
    sample_lines: tuple[int, ...] = ()


@dataclass
class ValidationReport:
    month: int
    schema_version: str
    schema_sha256: str
    input_sha256: str = ""
    rows: int = 0
    unique_clients: int = 0
    issues: list[Issue] = field(default_factory=list)
    profiles: dict = field(default_factory=dict)
    metadata_sha256: str = ""

    @property
    def passed(self):
        return not any(i.severity == "ERROR" for i in self.issues)

    @property
    def status(self):
        if not self.passed:
            return "INVALID"
        return "VALID_WITH_WARNINGS" if self.issues else "VALID"

    def to_dict(self):
        return {**asdict(self), "status": self.status, "passed": self.passed}


class Issues:
    def __init__(self):
        self.entries = {}

    def add(self, code, severity="ERROR", column=None, line=None):
        key = code, severity, column
        count, samples = self.entries.get(key, (0, []))
        if line is not None and len(samples) < 5:
            samples = [*samples, line]
        self.entries[key] = count + 1, samples

    def result(self):
        return [Issue(*key, count, tuple(samples))
                for key, (count, samples) in self.entries.items()]


def write_report(path, report):
    """Renombre atómico para no dejar un JSON parcialmente escrito."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name("." + path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        with temporary.open("x", encoding="utf-8", newline="\n") as output:
            payload = report if isinstance(report, dict) else report.to_dict()
            json.dump(payload, output, ensure_ascii=False, allow_nan=False, indent=2)
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
