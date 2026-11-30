"""Linux supervisor: offline training, authorized GCS backup and final shutdown."""
import argparse
from pathlib import Path
import subprocess
import sys
import time


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,required=True)
    p.add_argument('--plan',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--release-id',required=True)
    p.add_argument('--backup-uri',required=True,help='Previously authorized private gs://bucket/prefix')
    a=p.parse_args()
    if not a.backup_uri.startswith('gs://') or len(a.backup_uri.split('/'))<5:
        p.error('Use a dedicated bucket prefix, never a bucket root')
    a.output.mkdir(parents=True,exist_ok=True)
    log_path=a.output.parent/'training.log'
    def backup():
        result=subprocess.run(['gcloud','storage','rsync',str(a.output),a.backup_uri,
            '--recursive','--exclude=.*\\.tmp$|.*training\\.lock$','--quiet'])
        print('BACKUP',result.returncode,flush=True)
        return result.returncode==0
    code=99
    try:
        with log_path.open('a',buffering=1) as log:
            child=subprocess.Popen([sys.executable,str(Path(__file__).with_name('train_main_2019.py')),
                '--source',str(a.source),'--plan',str(a.plan),'--output',str(a.output),
                '--release-id',a.release_id],stdout=log,stderr=subprocess.STDOUT)
            while child.poll() is None:
                time.sleep(30)
                backup()
            code=child.returncode
        subprocess.run(['gcloud','storage','cp',str(log_path),a.backup_uri.rstrip('/')+'/training.log','--quiet'])
        saved=backup()
        print('FINAL',code,'backup',saved,flush=True)
        if not saved: code=code or 1
    finally:
        # Retained persistent disk is the recovery source if final upload fails.
        subprocess.run(['sudo','-n','shutdown','-h','+3'])
    return code


if __name__=='__main__': sys.exit(main())
