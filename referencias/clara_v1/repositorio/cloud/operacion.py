"""Interfaz de instalación destino y operación. El motor congelado queda intacto."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import time
import urllib.request
import uuid
from preparar import ROOT, REPO, sha, verify_code


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')
    tmp.replace(path)


def read(path):
    return json.loads(Path(path).read_text())


def identity():
    return {str(p.relative_to(REPO)): sha(p) for p in sorted(REPO.rglob('*'))
            if p.is_file() and (p.suffix in ('.py', '.sh', '.lock', '.json') or p.name == 'churn')
            and '__pycache__' not in p.parts}


def environment():
    freeze = subprocess.check_output([sys.executable, '-m', 'pip', 'freeze'], text=True)
    data = {'python': platform.python_version(), 'platform': platform.platform(),
            'machine': platform.machine(), 'dependencies': sorted(freeze.splitlines()),
            'cpu_count': os.cpu_count(), 'hostname': platform.node()}
    # Metadata is evidence of location, not a credential or authorization mechanism.
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for field in ('id', 'zone'):
            req = urllib.request.Request('http://169.254.169.254/computeMetadata/v1/instance/' + field,
                                         headers={'Metadata-Flavor': 'Google'})
            with opener.open(req, timeout=1) as response:
                data['gce_' + field] = response.read(512).decode()
    except OSError:
        pass
    return data


@contextmanager
def exclusive(root):
    root.mkdir(parents=True, exist_ok=True)
    with (root / 'operacion.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('Ya hay otra operación; no se ejecutan dos meses en paralelo') from None
        yield


def run(args, log=None):
    if log:
        with Path(log).open('w') as out:
            subprocess.run([sys.executable, *map(str, args)], check=True, stdout=out, stderr=subprocess.STDOUT)
    else:
        subprocess.run([sys.executable, *map(str, args)], check=True)


def accepted():
    record = read(ROOT / 'evidencia/aceptacion_destino.json')
    if record['status'] != 'PASS_DESTINATION_TECHNICAL' or record['code'] != identity():
        raise ValueError('Falta aceptación vigente de esta versión')
    now = environment()
    if record['environment'] != now:
        raise ValueError('El entorno cambió: repetir aceptación')
    return record


def accept():
    tag = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid.uuid4().hex[:8]
    evidence = ROOT / 'evidencia'
    evidence.mkdir(exist_ok=True)
    result = evidence / ('motor-' + tag + '.json')
    record = {'status': 'RUNNING', 'environment': environment(), 'code': identity(),
              'engine_result': str(result.relative_to(ROOT)), 'started_utc': tag,
              'profit_independently_validated': False}
    current = evidence / 'aceptacion_destino.json'
    save(current, record)
    try:
        run([REPO / 'codigo/aceptar_destino.py', '--snapshot', ROOT / 'runtime/paquete/snapshot_201912',
             '--inputs', ROOT / 'runtime/paquete/entradas', '--instance', ROOT / 'instancias' / ('ensayo-' + tag),
             '--expected', ROOT / 'runtime/paquete/aceptacion_local.json', '--result', result],
            evidence / ('aceptacion-' + tag + '.log'))
        engine = read(result)
        if engine['status'] != 'PASS_LOCAL_TECHNICAL' or len(engine['months']) != 6:
            raise ValueError('Aceptación del motor incompleta')
        record.update(status='PASS_DESTINATION_TECHNICAL', months=engine['months'],
                      integrity_and_idempotence=engine['integrity_and_idempotence'])
    except BaseException as exc:
        record.update(status='FAIL', error=str(exc))
        raise
    finally:
        save(current, record)
        save(evidence / ('resultado-' + tag + '.json'), record)
    print('Aceptación técnica completa. Entorno Google Cloud:', 'gce_id' in record['environment'])


def prepare_production():
    accepted()
    target = ROOT / 'instancias/produccion'
    run([REPO / 'codigo/operar.py', 'restaurar', '--snapshot', ROOT / 'runtime/paquete/snapshot_202006',
         '--instance', target])
    print('Instancia lista para 202007. No reemplaza una producción existente.')


def process(source, metadata=None):
    accepted()
    source = Path(source).resolve()
    if not re.fullmatch(r'\d{4}(0[1-9]|1[0-2])\.csv', source.name):
        raise ValueError('Nombre requerido: yyyymm.csv')
    instance = ROOT / 'instancias/produccion'
    if not (instance / 'init.json').exists():
        raise ValueError('Primero ejecutar: ./churn preparar')
    target = instance / 'input' / source.name
    if source == target.resolve():
        raise ValueError('Subir primero a inbox/: el cronómetro debe incluir la copia a input/')
    month = int(source.stem)
    tag = uuid.uuid4().hex
    receipt = {'month': month, 'status': 'RUNNING', 'includes_copy_to_input': True}
    started = time.monotonic()
    try:
        staging = target.with_name('.' + target.name + '.' + tag)
        try:
            shutil.copyfile(source, staging)
            staging.replace(target)
        finally:
            staging.unlink(missing_ok=True)
        args = [REPO / 'codigo/operar.py', 'procesar', '--instance', instance, '--input', target, '--month', month]
        if metadata:
            args += ['--metadata', Path(metadata).resolve()]
        run(args)
        receipt['seconds_copy_to_report'] = time.monotonic() - started
        state = read(instance / 'current/state.json')
        row = state['months'][str(month)]
        if not (instance / 'reporte.html').is_file() or not row['two_strategies_completed']:
            raise ValueError('Publicación incompleta')
        if receipt['seconds_copy_to_report'] >= 900:
            raise ValueError('Tiempo de consigna superado; verificar publicación antes de reintentar')
        receipt.update(status='PASS', strategy=row['strategy'], quality_status=row['status'],
                       campaign_sha256=sha(instance / 'output' / ('churn_' + str(month) + '.csv')))
    except BaseException as exc:
        receipt.update(status='FAIL', error=str(exc), elapsed_seconds=time.monotonic() - started)
        raise
    finally:
        save(ROOT / 'evidencia' / ('mes-' + str(month) + '-' + tag + '.json'), receipt)
    print(json.dumps(receipt, indent=2))


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description='Operación del pipeline de churn en el equipo destino')
    sub = p.add_subparsers(dest='command', required=True)
    for name in ('aceptar', 'preparar', 'verificar'):
        sub.add_parser(name)
    q = sub.add_parser('mes')
    q.add_argument('csv'); q.add_argument('--metadata')
    a = p.parse_args()
    verify_code()
    with exclusive(ROOT):
        (ROOT / 'instancias').mkdir(exist_ok=True)
        if a.command == 'aceptar': accept()
        elif a.command == 'preparar': prepare_production()
        elif a.command == 'mes': process(a.csv, a.metadata)
        else:
            accepted()
            run([REPO / 'codigo/operar.py', 'verificar', '--instance', ROOT / 'instancias/produccion'])


if __name__ == '__main__':
    main()
