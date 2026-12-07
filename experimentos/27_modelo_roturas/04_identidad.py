"""Etapa 27, paso 4: la oficial no cambia y el mes sigue dentro de los 900 s.

Modos:
  --preparar RT --comparacion sin90|roturas
      Instala en el runtime RT los dos modelos y escribe su workflow.json desde config/e2e_trial.json
      (con 15_ensayo_2020/01_configurar.py). Con `sin90`, la comparación vuelve a ser control_sin90:
      es exactamente lo que corre tp3-pipeline (src/ no cambia en esta etapa); con `roturas`, la
      configuración de la etapa (modelo_roturas).
  --base A --nuevo B --meses ...
      Lee lo que dejó `procesar` en cada runtime (con mes() de 23_provisorio_cadena/01_comparar.py)
      y controla, mes por mes:
        - los dos publicaron (TRIAL_COMPLETED) y B dentro de los 900 s;
        - la oficial idéntica byte a byte: puntajes, campaña y CSV para marketing;
        - el mismo reentrenamiento (origen y release) y el provisorio escrito, sin avisos de respaldo;
        - en B, la comparación es modelo_roturas y puntuó.
      Informa los segundos de cada mes y la diferencia.

Uso (desde la raíz del repo):
  PYTHONPATH=src .venv/bin/python experimentos/27_modelo_roturas/04_identidad.py --preparar runs/c27_hoy --comparacion sin90
  PYTHONPATH=src .venv/bin/python experimentos/27_modelo_roturas/04_identidad.py --base runs/c27_hoy --nuevo runs/c27_nuevo \\
      --meses 202007 --salida experimentos/27_modelo_roturas/resultados/sintetico_vm.json
"""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

from comun27 import AQUI, ESTRATEGIA, PLAN_MAIN, REPO, escribir_json

RELEASES = REPO / 'artifacts' / 'models' / 'releases'
SIN90 = dict(id='control_sin90', release='sin90-estatico-201903-10-v1')
TOPE_MES = 900


def modulo(path, nombre):
    if str(path.parent) not in sys.path:
        sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(nombre, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def preparar(root, comparacion):
    from churn_pipeline.releases import install
    from churn_pipeline.workflow import load_workflow
    root = Path(root).resolve()
    cfg_origen = json.loads((REPO / 'config' / 'e2e_trial.json').read_text(encoding='utf-8'))
    nombres = [Path(s['release']).name for s in cfg_origen['strategies']]
    if comparacion == 'sin90':
        nombres = [SIN90['release'] if Path(s['release']).name.startswith('roturas-') else Path(s['release']).name
                   for s in cfg_origen['strategies']]
    for n in nombres:
        install(RELEASES / n, root, PLAN_MAIN)
    configurar = modulo(AQUI.parent / '15_ensayo_2020' / '01_configurar.py', 'configurar_15').configurar
    destino, cfg = configurar(root, REPO / 'config' / 'e2e_trial.json')
    if comparacion == 'sin90':
        for s in cfg['strategies']:
            if s['id'] == ESTRATEGIA:
                s.update(id=SIN90['id'], release=str(root / 'artifacts/models/releases' / SIN90['release']))
        escribir_json(destino, cfg)
    efectiva = load_workflow(destino)
    print(f'{destino}: ' + ', '.join(f'{s["id"]} ({Path(s["release"]).name})' for s in efectiva['strategies']))


def comparar(base, nuevo, meses):
    mes = modulo(AQUI.parent / '23_provisorio_cadena' / '01_comparar.py', 'comparar_23').mes
    oficial = json.loads((Path(nuevo) / 'workflow.json').read_text(encoding='utf-8'))['official_strategy']
    filas, ok = {}, True
    for m in meses:
        a, b = mes(base, m), mes(nuevo, m)
        controles = dict(
            publicados=a['estado'] == b['estado'] == 'TRIAL_COMPLETED',
            dentro_de_900=bool(b['dentro_de_900']) and b['segundos'] <= TOPE_MES,
            puntajes_oficial_identicos=a['puntajes'][oficial]['sha256'] == b['puntajes'][oficial]['sha256'],
            campana_oficial_identica=a['campanas'][oficial] == b['campanas'][oficial],
            marketing_identico=a['marketing'] == b['marketing'],
            mismo_reentrenamiento=(a['reentrenamiento']['origen'], a['reentrenamiento']['release'])
                                  == (b['reentrenamiento']['origen'], b['reentrenamiento']['release']),
            provisorio_escrito=b['provisorio']['estado'] == 'WRITTEN',
            sin_avisos_de_respaldo=b['avisos'] == [],
            comparacion_nueva_puntuada=ESTRATEGIA in b['puntajes'] and ESTRATEGIA in b['campanas'])
        ok &= all(controles.values())
        filas[str(m)] = dict(controles=controles, base=a, nuevo=b, segundos_de_diferencia=round(b['segundos'] - a['segundos'], 1))
    return dict(ok=ok, base=str(base), nuevo=str(nuevo), oficial=oficial, tope_mes=TOPE_MES, meses=filas)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--preparar', type=Path)
    ap.add_argument('--comparacion', choices=['sin90', 'roturas'])
    ap.add_argument('--base', type=Path)
    ap.add_argument('--nuevo', type=Path)
    ap.add_argument('--meses', nargs='+', type=int)
    ap.add_argument('--salida', type=Path)
    a = ap.parse_args()
    if a.preparar:
        if not a.comparacion:
            ap.error('--preparar va con --comparacion')
        return preparar(a.preparar, a.comparacion)
    if not (a.base and a.nuevo and a.meses):
        ap.error('Faltan --base, --nuevo y --meses')
    r = comparar(a.base, a.nuevo, a.meses)
    if a.salida:
        escribir_json(a.salida, r)
    for m, f in r['meses'].items():
        malos = [k for k, v in f['controles'].items() if not v]
        print(f"{m}: mes {f['base']['segundos']} s -> {f['nuevo']['segundos']} s ({f['segundos_de_diferencia']:+} s); "
              f"reentrenamiento {f['nuevo']['reentrenamiento']['origen']} {f['nuevo']['reentrenamiento']['segundos']} s; "
              + ('controles OK' if not malos else f'FALLAN: {malos}'))
    print(f"ok: {str(r['ok']).lower()}")
    raise SystemExit(0 if r['ok'] else 1)


if __name__ == '__main__':
    main()
