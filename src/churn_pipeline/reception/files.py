"""Original por intento y copia atómica; adaptado de la entrega de Clara."""

import hashlib
import os
from pathlib import Path
import shutil
import uuid

from .domain import InvalidInput, SourceChanged, StoredFile, parse_month


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _identity(stat):
    # En Windows stat y fstat pueden informar ctime distinto después de rename.
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns


def stable_copy(source: Path, target: Path) -> StoredFile:
    """Copia a un destino nuevo; rechaza cambios observables de origen.

    El productor debe haber terminado el archivo de inbox. Comprobar stat no
    sustituye ese contrato frente a escrituras externas arbitrarias.
    """
    source, target = Path(source), Path(target)
    if target.exists():
        raise FileExistsError(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name("." + target.name + "." + uuid.uuid4().hex + ".partial")
    try:
        before = source.stat()
        if not source.is_file():
            raise InvalidInput("El origen no es un archivo regular")
        with source.open("rb") as incoming, temporary.open("xb") as outgoing:
            if _identity(os.fstat(incoming.fileno())) != _identity(before):
                raise SourceChanged("El origen cambió antes de copiar")
            shutil.copyfileobj(incoming, outgoing, length=1024 * 1024)
            outgoing.flush()
            os.fsync(outgoing.fileno())
            after = os.fstat(incoming.fileno())
        if (_identity(before) != _identity(after)
                or _identity(after) != _identity(source.stat())
                or temporary.stat().st_size != before.st_size):
            raise SourceChanged("El origen cambió durante la copia")
        digest = sha256_file(temporary)
        # El destino pertenece al intento, creado con ID único y bloqueo global.
        if target.exists():
            raise FileExistsError(target)
        os.replace(temporary, target)
        return StoredFile(target, digest, before.st_size)
    finally:
        temporary.unlink(missing_ok=True)


class FileStore:
    def __init__(self, root: Path):
        self.root = Path(root).resolve()
        self.input_dir = self.root / "input"

    def archive(self, source: Path, attempt_id: str) -> StoredFile:
        if not attempt_id or any(c not in "0123456789abcdef" for c in attempt_id):
            raise ValueError("Identificador de intento inválido")
        source = Path(source).resolve()
        if source.is_relative_to(self.input_dir):
            raise InvalidInput("Recibir desde inbox; no reiniciar el reloj desde input")
        return stable_copy(source, self.root / "raw" / attempt_id / "original.csv")

    def expose(self, stored: StoredFile, month: int) -> Path:
        """Publica el input completo; no equivale a publicar una campaña."""
        parse_month(f"{month}.csv")
        self.input_dir.mkdir(parents=True, exist_ok=True)
        target = self.input_dir / f"{month}.csv"
        staging = self.input_dir / ("." + target.name + "." + uuid.uuid4().hex)
        try:
            copied = stable_copy(stored.path, staging)
            if (copied.sha256, copied.size_bytes) != (stored.sha256, stored.size_bytes):
                raise SourceChanged("El original archivado cambió")
            os.replace(staging, target)
            return target
        finally:
            staging.unlink(missing_ok=True)
