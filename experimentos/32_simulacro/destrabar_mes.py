"""Etapa 32 (simulacro, caso F4): destraba un mes cuyo proceso murió durante la carga.

Si `procesar` muere en los primeros segundos (copia, validación o carga del CSV), su intento queda
en RECEIVING o RECEIVED y todo relanzamiento responde ReconciliationRequired: el mes se queda sin
lista. Este guion pasa esos intentos colgados a FAILED, con la misma función que usa el pipeline
cuando falla un paso (registry.finish), y después el mismo comando de siempre vuelve a procesar el
mes. El reloj del mes sigue contando desde el primer intento.

Se cuida de no romper nada:
  - toma el mismo bloqueo que `procesar` (state/operation.lock): si hay un proceso corriendo, no toca nada;
  - si el mes ya publicó, no toca nada;
  - sin --si solo muestra los intentos colgados; con --si los pasa a FAILED. Nada más cambia.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/32_simulacro/destrabar_mes.py --root runs/simulacro --mes 202007
  .venv/bin/python experimentos/32_simulacro/destrabar_mes.py --root runs/simulacro --mes 202007 --si
"""
import argparse
import sys
from pathlib import Path

from churn_pipeline.reception.domain import Busy, Status
from churn_pipeline.reception.duckdb import DuckDBRegistry
from churn_pipeline.reception.locking import FileLock
from churn_pipeline.reception.service import utc_now

MOTIVO = 'Abandonado: proceso cortado; destrabado a mano (destrabar_mes.py)'
COLGADOS = (Status.RECEIVING.value, Status.RECEIVED.value)


def colgados(registro, mes):
    with registro._connect() as db:
        return db.execute('SELECT attempt_id,attempt_order,status,started_at FROM ops.attempts '
                          'WHERE month=? AND status IN (?,?) ORDER BY attempt_order',
                          [mes, *COLGADOS]).fetchall()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--root', type=Path, required=True)
    ap.add_argument('--mes', type=int, required=True)
    ap.add_argument('--si', action='store_true', help='aplicar: pasar los intentos colgados a FAILED')
    a = ap.parse_args()
    root, mes = a.root.resolve(), a.mes
    base = root / 'state' / 'churn.duckdb'
    if not base.exists():
        print(f'no está la base {base}')
        return 1
    try:
        with FileLock(root / 'state' / 'operation.lock').hold():
            registro = DuckDBRegistry(base)
            if registro.publication(mes) is not None:
                print(f'{mes} ya publicó: no hay nada que destrabar')
                return 1
            filas = colgados(registro, mes)
            if not filas:
                print(f'{mes}: no hay intentos colgados. Si el relanzamiento falla, mirar el registro del proceso')
                return 1
            for _, orden, estado, inicio in filas:
                print(f'{mes}: intento {orden} colgado en {estado} (empezó {inicio})')
            if not a.si:
                print('no se cambió nada. Para destrabar, repetir el comando con --si')
                return 0
            for intento, orden, _, _ in filas:
                registro.finish(intento, Status.FAILED, utc_now(), error=MOTIVO)
                print(f'{mes}: intento {orden} pasado a FAILED')
    except Busy:
        print('Otra ejecución está activa: el mes sigue corriendo. No destrabar; esperar y volver a controlar')
        return 1
    print('destrabado. Relanzar el mismo comando (mismo archivo); el reloj sigue desde el primer intento')
    return 0


if __name__ == '__main__':
    sys.exit(main())
