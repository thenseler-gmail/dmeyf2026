"""Bloqueo de proceso liberado por el SO, incluso al morir el ejecutor."""

from contextlib import contextmanager
import os
from pathlib import Path

from .domain import Busy


class FileLock:
    """Para una sola VM con disco local persistente; no es un lock distribuido."""

    def __init__(self, path: Path):
        self.path = Path(path)

    @contextmanager
    def hold(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a+b") as handle:
            if os.name == "nt":
                import msvcrt
                # Windows bloquea un byte existente; nunca truncar el archivo.
                if self.path.stat().st_size == 0:
                    handle.write(b"\0")
                    handle.flush()
                handle.seek(0)
                try:
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                except OSError as error:
                    raise Busy("Otra ejecución está activa") from error
            else:
                import fcntl
                try:
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError as error:
                    raise Busy("Otra ejecución está activa") from error
            try:
                yield
            finally:
                if os.name == "nt":
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(handle, fcntl.LOCK_UN)
