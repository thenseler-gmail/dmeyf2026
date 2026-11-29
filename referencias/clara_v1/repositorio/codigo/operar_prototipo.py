"""Operación local con límite de tiempo externo; no selecciona modelos por ganancias."""
import argparse,json,subprocess,sys,time,uuid,os,signal
from pathlib import Path


def bounded(command,root,month,seconds=850):
    """El proceso padre puede matar al hijo aun si una librería queda bloqueada."""
    if seconds<=0 or seconds>850:raise ValueError('El límite debe estar entre 0 y 850 segundos')
    started=time.monotonic()
    try:
        with subprocess.Popen(command,start_new_session=True) as process:
            try:
                returncode=process.wait(timeout=seconds)
            except BaseException:
                try:os.killpg(process.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                process.wait()
                raise
        if returncode:raise RuntimeError('WORKER_FAILED:'+str(returncode))
        return {'status':'WORKER_COMPLETED','seconds':time.monotonic()-started}
    except subprocess.TimeoutExpired:
        root=Path(root);state=root/'current/state.json'
        published=False
        if state.exists():published=str(month) in json.loads(state.read_text()).get('months',{})
        record={'month':month,'status':'TIMEOUT','seconds':time.monotonic()-started,
                'month_already_committed':published,
                'action':'verify committed generation; retry is idempotent' if published else 'month pending; previous publication remains'}
        folder=root/'attempts';folder.mkdir(exist_ok=True,parents=True)
        (folder/('timeout-'+uuid.uuid4().hex+'.json')).write_text(json.dumps(record,indent=2))
        raise RuntimeError('MONTH_TIME_LIMIT; publication status recorded') from None


def main():
    parser=argparse.ArgumentParser(description='Procesar un CSV mensual con un catálogo de modelos ya preparado.')
    parser.add_argument('--instance',required=True);parser.add_argument('--input',required=True)
    parser.add_argument('--month',required=True,type=int);parser.add_argument('--metadata')
    parser.add_argument('--primary',choices=['PAQ','PAQ_Q'],default='PAQ')
    parser.add_argument('--policy',choices=['stress_v1','technical_only'],default='technical_only')
    parser.add_argument('--deadline',type=float,default=850)
    parser.add_argument('--worker',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args()
    if args.worker:
        from motor_resiliente import run_month
        meta=json.loads(Path(args.metadata).read_text()) if args.metadata else None
        print(json.dumps(run_month(args.instance,args.input,args.month,meta,args.primary,policy=args.policy),indent=2))
    else:
        print(json.dumps(bounded([sys.executable,str(Path(__file__).resolve()),*sys.argv[1:],'--worker'],args.instance,args.month,args.deadline),indent=2))


if __name__=='__main__':main()
