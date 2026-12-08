"""Etapa 25: identidad con CSV válidos y el mes con formato roto, a partir de lo que deja `procesar`.

Subcomandos:
  identidad --base A --nuevo B --meses ...
      Con CSV válidos, puntajes, campañas y CSV para marketing idénticos byte a byte (identidad()
      de 23_provisorio_cadena/01_comparar.py), el mismo reentrenamiento y el provisorio escrito.
  sintetico-formato --origen <202007.csv sin romper el formato> --destino <carpeta>
      Arma el 202007 sintético con las roturas de formato de escenario_202007.json (clave "formato"),
      con la misma función que usa 15_ensayo_2020/00_preparar_csv.py.
  formato --limpio A --roto B --mes 202007
      B procesó el mismo mes con el formato roto. Controla que publicó dentro de los 900 s, que se
      cargó una copia arreglada con lo esperado, que la guardia reparó la columna que faltaba, y
      cuántos segundos sumó contra A (validación y carga, y el mes entero).

Uso (desde la raíz del repo):
  PYTHONPATH=src .venv/bin/python experimentos/25_sanear_entrada/03_comparar.py identidad \\
      --base runs/c25_hoy --nuevo runs/c25_nuevo --meses 202007 --salida experimentos/25_sanear_entrada/resultados/sintetico_vm.json
"""
import argparse
import importlib.util
import json
import shutil
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
EXP = AQUI.parent
TOPE_MES = 900


def modulo(path, nombre):
    if str(path.parent) not in sys.path:
        sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(nombre, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def leer(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def escribir(path, data):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def identidad(base, nuevo, meses):
    return modulo(EXP / '23_provisorio_cadena' / '01_comparar.py', 'comparar_23').identidad(base, nuevo, meses)


def sintetico_formato(origen, destino):
    escenario = leer(EXP / '15_ensayo_2020' / 'escenario_202007.json')
    preparar = modulo(EXP / '15_ensayo_2020' / '00_preparar_csv.py', 'preparar_15')
    destino = Path(destino); destino.mkdir(parents=True, exist_ok=True)
    target = destino / Path(origen).name
    shutil.copyfile(origen, target)
    hecho = preparar.romper_formato(target, escenario['formato'], escenario['semilla'])
    return dict(origen=str(origen), destino=str(target), formato=hecho, sha256=preparar.sha256(target))


def formato(limpio, roto, m):
    a, b = leer(Path(limpio) / 'logs' / f'procesar_{m}.json'), leer(Path(roto) / 'logs' / f'procesar_{m}.json')
    esperado = leer(EXP / '15_ensayo_2020' / 'escenario_202007.json')['formato']
    s = b.get('sanitized') or {}
    guardia = leer(Path(roto) / 'reports/workflow' / b['attempt_id'] / 'guard.json')
    columna = esperado['columna_faltante']
    marca = guardia.get('marks', {}).get(columna, {})
    controles = dict(
        publicado=b['status'] == 'TRIAL_COMPLETED',
        dentro_de_900=bool(b['within_budget']) and b['seconds'] <= TOPE_MES,
        copia_arreglada=s.get('status') == 'SANITIZED',
        columna_completada=s.get('absent_columns') == [columna],
        repetidos_descartados=s.get('duplicates_dropped') == esperado['clientes_repetidos'],
        # Etapa 30: una fila cortada con el cliente y el mes legibles conserva al cliente, sin datos del mes.
        filas_cortadas_conservadas=(s.get('rows_kept_empty') == esperado['filas_cortadas']
                                    and (s.get('rows_dropped') or {}).get('cantidad_de_campos') == 0),
        valor_vaciado=(s.get('values_blanked') or {}).get(esperado['valor_fuera_de_float32']['columna'])
                      == esperado['valor_fuera_de_float32']['celdas'],
        guardia_reparo_la_columna='columna_ausente' in marca.get('alarms', []) and bool(marca.get('repaired')))
    return dict(ok=all(controles.values()), mes=m, controles=controles,
                segundos=dict(limpio=round(a['seconds'], 1), roto=round(b['seconds'], 1),
                              diferencia_mes=round(b['seconds'] - a['seconds'], 1),
                              validacion_y_carga_limpio=round(a['ingestion_seconds'], 1),
                              validacion_y_carga_roto=round(b['ingestion_seconds'], 1),
                              diferencia_validacion_y_carga=round(b['ingestion_seconds'] - a['ingestion_seconds'], 1),
                              saneado=s.get('seconds')),
                saneado={k: s.get(k) for k in ('absent_columns', 'rows_read', 'rows_written', 'rows_dropped',
                                               'rows_kept_empty', 'duplicates_dropped', 'values_blanked', 'empty_rows_kept', 'original_errors')},
                guardia=dict(columna=columna, marca=marca, reparadas=sorted(guardia.get('repaired', {}))),
                publicado=b.get('published'))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='modo', required=True)
    i = sub.add_parser('identidad'); i.add_argument('--base', type=Path, required=True)
    i.add_argument('--nuevo', type=Path, required=True); i.add_argument('--meses', nargs='+', type=int, required=True)
    i.add_argument('--salida', type=Path)
    s = sub.add_parser('sintetico-formato'); s.add_argument('--origen', type=Path, required=True)
    s.add_argument('--destino', type=Path, required=True)
    f = sub.add_parser('formato'); f.add_argument('--limpio', type=Path, required=True)
    f.add_argument('--roto', type=Path, required=True); f.add_argument('--mes', type=int, default=202007)
    f.add_argument('--salida', type=Path)
    a = ap.parse_args()
    if a.modo == 'sintetico-formato':
        r = sintetico_formato(a.origen, a.destino); print(json.dumps(r, ensure_ascii=False)); return
    if a.modo == 'identidad':
        r = identidad(a.base, a.nuevo, a.meses)
        for m, fila in r['meses'].items():
            malos = [k for k, v in fila['controles'].items() if not v]
            print(f"{m}: mes {fila['base']['segundos']} s -> {fila['nuevo']['segundos']} s "
                  f"({fila['segundos_de_diferencia']:+} s); " + ('controles OK' if not malos else f'FALLAN: {malos}'))
    else:
        r = formato(a.limpio, a.roto, a.mes)
        malos = [k for k, v in r['controles'].items() if not v]
        print(f"{a.mes} con formato roto: {r['segundos']}; " + ('controles OK' if not malos else f'FALLAN: {malos}'))
    if a.salida:
        escribir(a.salida, r)
    print(f"ok: {str(r['ok']).lower()}")
    raise SystemExit(0 if r['ok'] else 1)


if __name__ == '__main__':
    main()
