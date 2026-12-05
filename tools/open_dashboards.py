"""Open a private SSH/IAP tunnel to the dashboard server; keep this process running."""
import argparse
import os
import re
import shutil
import subprocess


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for field in ('project','zone','instance'):p.add_argument('--'+field,required=True)
    p.add_argument('--local-port',type=int,default=8080)
    args=p.parse_args()
    if not 1024<=args.local_port<=65535:p.error('Invalid local port')
    if any(not re.fullmatch(r'[a-z0-9][a-z0-9-]*',getattr(args,k)) for k in ('project','zone','instance')):
        p.error('Invalid project, zone or instance')
    gcloud=shutil.which('gcloud.cmd' if os.name=='nt' else 'gcloud')
    if not gcloud:p.error('Install Google Cloud CLI first')
    print(f'Abrir http://127.0.0.1:{args.local_port}/negocio.html mientras esta ventana siga abierta.',flush=True)
    command=[gcloud,'compute','ssh',args.instance,'--project='+args.project,'--zone='+args.zone,
        '--tunnel-through-iap',f'--ssh-flag=-L{args.local_port}:127.0.0.1:8080','--ssh-flag=-N']
    try:return subprocess.call(command)
    except KeyboardInterrupt:return 0


if __name__=='__main__':raise SystemExit(main())
