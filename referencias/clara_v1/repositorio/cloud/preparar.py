"""Verifica y extrae los activos privados sin modificar el modelo congelado."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import tarfile

ARCHIVE_SHA = 'f60e8b2eb6d5c1561405eca9b17b1550c553b49d089800fd1dd0858f21d89aa7'
PYTHON_SHA = 'd923c51303e38e249136fc1bdf3568d56ecb03214efdef48516176d3d7faaef8'
REPO = Path(__file__).resolve().parents[1]
ROOT = REPO.parent


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda: f.read(1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()


def verify_code():
    expected = json.loads((REPO / 'cloud/modelo_manifest.json').read_text())
    actual = {str(p.relative_to(REPO)) for p in (REPO / 'codigo').rglob('*')
              if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc'}
    if actual != set(expected):
        raise ValueError('El conjunto de archivos del modelo cambió')
    for name, digest in expected.items():
        if sha(REPO / name) != digest:
            raise ValueError('Archivo del modelo modificado: ' + name)


def prepare():
    verify_code()
    archive = ROOT / 'privado/entrega_privada_v1.tar.gz'
    if sha(archive) != ARCHIVE_SHA:
        raise ValueError('Paquete privado distinto o incompleto')
    runtime = ROOT / 'runtime'
    runtime.mkdir(exist_ok=True, mode=0o700)
    target = runtime / 'paquete'
    if not target.exists():
        staging = runtime / ('extraccion-' + str(os.getpid()))
        staging.mkdir(mode=0o700)
        try:
            with tarfile.open(archive) as tar:
                tar.extractall(staging, filter='data')
            staging.rename(target)
        finally:
            if staging.exists():
                shutil.rmtree(staging)
    # The engine separately checks histories and model files before restoring.
    for name, digest in json.loads((REPO / 'cloud/modelo_manifest.json').read_text()).items():
        if sha(target / name) != digest:
            raise ValueError('Código del paquete no coincide: ' + name)
    print('Paquete verificado y disponible; ningún modelo fue entrenado.')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--python-source', action='store_true')
    args = p.parse_args()
    if args.python_source:
        source = ROOT / 'privado/Python-3.14.4.tar.xz'
        if sha(source) != PYTHON_SHA:
            raise ValueError('Fuente de Python distinta')
        target = ROOT / 'runtime/build'
        target.mkdir(parents=True, exist_ok=True)
        if not (target / 'Python-3.14.4').exists():
            with tarfile.open(source) as tar:
                tar.extractall(target, filter='data')
    else:
        prepare()
