"""Plan reproducible de Compute Engine. Solo --apply crea recursos facturables."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import shlex
import subprocess


def plan(project, zone, image=None):
    if not re.fullmatch(r'[a-z][a-z0-9-]{4,28}[a-z0-9]', project):
        raise ValueError('Indicar un ID de proyecto real, no su nombre visible')
    if not re.fullmatch(r'[a-z]+-[a-z]+[0-9]-[a-z]', zone):
        raise ValueError('Zona inválida')
    base = ['gcloud', '--project=' + project]
    name = 'churn-pipeline-v1'
    image_flags = ['--image=' + image] if image else ['--image-family=ubuntu-2404-lts-amd64']
    return [
        base + ['services', 'enable', 'compute.googleapis.com', 'iap.googleapis.com', 'oslogin.googleapis.com'],
        base + ['compute', 'networks', 'create', 'churn-v1', '--subnet-mode=auto'],
        base + ['compute', 'firewall-rules', 'create', 'churn-v1-ssh-iap', '--network=churn-v1',
                '--direction=INGRESS', '--action=ALLOW', '--rules=tcp:22',
                '--source-ranges=35.235.240.0/20', '--target-tags=churn-v1'],
        base + ['compute', 'instances', 'create', name, '--zone=' + zone,
                '--machine-type=e2-standard-8', '--image-project=ubuntu-os-cloud', *image_flags,
                '--network=churn-v1', '--tags=churn-v1', '--boot-disk-size=80GB',
                '--boot-disk-type=pd-balanced', '--no-boot-disk-auto-delete', '--deletion-protection',
                '--no-service-account', '--no-scopes', '--metadata=enable-oslogin=TRUE',
                '--shielded-secure-boot', '--labels=application=churn,release=v1'],
    ]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project', required=True)
    p.add_argument('--zone', default='us-central1-a')
    p.add_argument('--apply', action='store_true')
    p.add_argument('--receipt', default='creacion_cloud.json')
    a = p.parse_args()
    commands = plan(a.project, a.zone)
    print('Propuesta: e2-standard-8 (8 vCPU, 32 GiB), disco persistente de 80 GB. Sin GPU.')
    print('Tiene IP de salida; el firewall propio admite SSH exclusivamente desde IAP.')
    print('Compute Engine, disco e IP pueden generar cargos. Revisar estimación del proyecto.')
    for command in commands:
        print(shlex.join(command))
    if not a.apply:
        print('PLAN SOLAMENTE. Agregar --apply para crear los recursos en el proyecto indicado.')
        return
    account = subprocess.check_output(['gcloud', 'auth', 'list', '--filter=status:ACTIVE', '--format=value(account)'], text=True).strip()
    if not account:
        raise RuntimeError('Primero autenticarse con gcloud auth login; no enviar contraseñas ni tokens')
    billing = json.loads(subprocess.check_output(['gcloud', 'billing', 'projects', 'describe', a.project, '--format=json'], text=True))
    if not billing.get('billingEnabled'):
        raise RuntimeError('El proyecto no tiene facturación habilitada')
    # Pin the resolved OS image in the creation receipt, never silently reuse an old VM.
    image = subprocess.check_output(['gcloud', 'compute', 'images', 'describe-from-family',
                                    'ubuntu-2404-lts-amd64', '--project=ubuntu-os-cloud', '--format=value(name)'], text=True).strip()
    commands = plan(a.project, a.zone, image)
    record = {'project': a.project, 'zone': a.zone, 'instance': 'churn-pipeline-v1',
              'os_image': image, 'started_utc': datetime.now(timezone.utc).isoformat(),
              'commands_completed': [], 'status': 'CREATING', 'cloud_acceptance': 'NOT_RUN'}
    receipt = Path(a.receipt)
    if receipt.exists():
        raise FileExistsError('Conservar el recibo existente; elegir una ruta nueva')
    try:
        for command in commands:
            subprocess.run(command, check=True)
            record['commands_completed'].append(command)
        record['instance_description'] = json.loads(subprocess.check_output(
            ['gcloud', '--project=' + a.project, 'compute', 'instances', 'describe', 'churn-pipeline-v1',
             '--zone=' + a.zone, '--format=json'], text=True))
        record['status'] = 'VM_CREATED_NOT_ACCEPTED'
    except BaseException as exc:
        record.update(status='INCOMPLETE', error=str(exc))
        raise
    finally:
        receipt.write_text(json.dumps(record, indent=2) + '\n')


if __name__ == '__main__':
    main()
