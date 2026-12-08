"""Etapa 24: el mes nunca pasa los 900 s. Controles a partir de lo que deja `procesar`.

Subcomandos:
  identidad --base A --nuevo B --mes 202007
      Sin presión de tiempo: puntajes, campañas y CSV para marketing idénticos byte a byte, el mismo
      reentrenamiento (identidad() de 23_provisorio_cadena/01_comparar.py) y, además, que el código
      nuevo no cortó el reentrenamiento (REFRESHED, sin REFRESH_CUT_MONTH_TIME) y le dio un tope de
      700 s o más (corta menos que antes).
  forzado --root R --mes 202007 --espera CODIGO [CODIGO ...] [--publica ORIGEN]
      Un mes con una demora inyectada (CHURN_DEMORA_PRUEBA): publicado, en 900 s o menos (desde que
      arranca y desde la llegada del archivo), con lista, reporte y los avisos esperados. Con --publica,
      además, el origen de la lista publicada (por ejemplo REFRESHED: el reentrenado del mes).
  resumen --raiz NOMBRE=R [...] --mes 202007
      El peor mes: una fila por corrida con sus tiempos y lo que publicó.

Uso (desde la raíz del repo):
  PYTHONPATH=src .venv/bin/python experimentos/24_tope_900/01_controlar.py forzado --root runs/c24_reentrenamiento \\
      --espera REFRESH_CUT_MONTH_TIME --salida experimentos/24_tope_900/resultados/reentrenamiento_vm.json
"""
import argparse
import importlib.util
import json
from pathlib import Path

AQUI = Path(__file__).resolve().parent
EXP = AQUI.parent
TOPE_MES = 900
TOPE_ANTERIOR = 700   # el tope fijo del reentrenamiento antes de esta etapa (etapa 22, decisión 7)


def leer(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def escribir(path, data):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def modulo(path, nombre):
    spec = importlib.util.spec_from_file_location(nombre, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def mes(root, m):
    """El recibo del mes, los reportes por nodo y los avisos de todos los nodos de ese intento."""
    root = Path(root)
    s = leer(root / 'logs' / f'procesar_{m}.json')
    carpeta = root / 'reports/workflow' / s['attempt_id']
    reportes = {p.stem: leer(p) for p in sorted(carpeta.glob('*.json'))}
    avisos = sorted({i['code'] for r in reportes.values() for i in (r.get('issues') or [])})
    refresco = reportes.get('refresh') or {}
    respaldo = s.get('backup') or {}
    return dict(
        estado=s['status'], segundos=round(s['seconds'], 1),
        llegada_a_publicacion_s=round(s['arrival_to_artifacts_seconds'], 1), dentro_de_900=s['within_budget'],
        lista=(root / 'output' / f'churn_{m}.csv').is_file(),
        reporte=(root / 'output' / f'churn_{m}.ready.json').is_file() and (root / 'dashboards/warnings.html').is_file(),
        reentrenamiento=dict(origen=refresco.get('source'), segundos=refresco.get('seconds'),
                             tope_s=refresco.get('limit_seconds'), tope_del_reloj=refresco.get('limit_from_month_clock'),
                             termina_en_s=respaldo.get('refresh_finished_after_seconds'), error=refresco.get('error_type')),
        armado=respaldo.get('build'),
        provisorio_en_s=(respaldo.get('provisional') or {}).get('written_after_seconds'),
        comparacion=(respaldo.get('comparison') or {}).get('status'),
        presentacion=(s.get('presentation') or {}).get('status'),
        publicado=s.get('published'), estrategias=s.get('strategies'),
        cierre_s=None if respaldo.get('refresh_finished_after_seconds') is None
                 else round(s['seconds'] - respaldo['refresh_finished_after_seconds'], 1),
        avisos=avisos)


def identidad(base, nuevo, m):
    r = modulo(EXP / '23_provisorio_cadena' / '01_comparar.py', 'comparar_23').identidad(base, nuevo, [m])
    b = mes(nuevo, m)
    fila = r['meses'][str(m)]
    fila['controles'].update(
        reentrenado_del_mes=b['reentrenamiento']['origen'] == 'REFRESHED',
        sin_corte_del_reloj='REFRESH_CUT_MONTH_TIME' not in b['avisos'],
        tope_no_menor_que_antes=(b['reentrenamiento']['tope_s'] or 0) >= TOPE_ANTERIOR,
        mes_dentro_de_900=b['segundos'] <= TOPE_MES and b['dentro_de_900'])
    fila['nuevo_etapa24'] = b
    r['ok'] = all(fila['controles'].values())
    return r


def forzado(root, m, espera, publica=None):
    b = mes(root, m)
    controles = dict(
        publicado=b['estado'] == 'TRIAL_COMPLETED',
        mes_dentro_de_900=b['segundos'] <= TOPE_MES,
        llegada_dentro_de_900=b['llegada_a_publicacion_s'] <= TOPE_MES and b['dentro_de_900'],
        con_lista=b['lista'], con_reporte=b['reporte'],
        avisos_esperados=set(espera) <= set(b['avisos']))
    if publica: controles['publica_lo_esperado'] = (b['publicado'] or {}).get('source') == publica
    return dict(ok=all(controles.values()), root=str(root), mes=m, espera=list(espera), publica=publica,
                controles=controles, detalle=b)


def resumen(raices, m):
    filas = {}
    for par in raices:
        nombre, _, root = par.partition('=')
        try:
            filas[nombre] = mes(root, m)
        except FileNotFoundError as error:
            filas[nombre] = dict(estado='SIN_DATOS', error=str(error))
    con = {k: v for k, v in filas.items() if 'segundos' in v}
    peor = max(con, key=lambda k: con[k]['llegada_a_publicacion_s']) if con else None
    return dict(mes=m, tope=TOPE_MES, peor=peor, peor_segundos=con[peor]['llegada_a_publicacion_s'] if peor else None,
                corridas=filas)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='modo', required=True)
    i = sub.add_parser('identidad'); i.add_argument('--base', type=Path, required=True)
    i.add_argument('--nuevo', type=Path, required=True)
    f = sub.add_parser('forzado'); f.add_argument('--root', type=Path, required=True)
    f.add_argument('--espera', nargs='+', required=True); f.add_argument('--publica')
    r = sub.add_parser('resumen'); r.add_argument('--raiz', nargs='+', required=True)
    for p in (i, f, r):
        p.add_argument('--mes', type=int, default=202007); p.add_argument('--salida', type=Path)
    a = ap.parse_args()
    if a.modo == 'identidad':
        out = identidad(a.base, a.nuevo, a.mes)
        fila = out['meses'][str(a.mes)]
        malos = [k for k, v in fila['controles'].items() if not v]
        print(f"{a.mes}: {fila['base']['segundos']} s -> {fila['nuevo']['segundos']} s; "
              f"tope del reentrenamiento {fila['nuevo_etapa24']['reentrenamiento']['tope_s']} s; "
              + ('controles OK' if not malos else f'FALLAN: {malos}'))
    elif a.modo == 'forzado':
        out = forzado(a.root, a.mes, a.espera, a.publica)
        d = out['detalle']; malos = [k for k, v in out['controles'].items() if not v]
        print(f"{a.root}: mes {d['segundos']} s (llegada {d['llegada_a_publicacion_s']} s), publicó {d['publicado']}, "
              f"avisos {d['avisos']}; " + ('controles OK' if not malos else f'FALLAN: {malos}'))
    else:
        out = resumen(a.raiz, a.mes)
        for k, v in out['corridas'].items():
            print(f"{k}: {v.get('llegada_a_publicacion_s')} s, {v.get('estado')}, "
                  f"reentrenamiento {(v.get('reentrenamiento') or {}).get('origen')}")
        print(f"peor mes: {out['peor']} con {out['peor_segundos']} s")
        out['ok'] = all(v.get('llegada_a_publicacion_s', TOPE_MES + 1) <= TOPE_MES for v in out['corridas'].values())
    if a.salida: escribir(a.salida, out)
    print(f"ok: {str(out['ok']).lower()}")
    raise SystemExit(0 if out['ok'] else 1)


if __name__ == '__main__':
    main()
