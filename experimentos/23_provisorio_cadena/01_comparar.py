"""Etapa 23: identidad, tiempos y cadena de respaldo, a partir de lo que deja `procesar`.

Para cada mes lee logs/procesar_<mes>.json (el recibo) y los reportes por nodo
(reports/workflow/<intento>/*.json):
  - identidad contra una base: sha256 de los puntajes de cada modelo, de cada campaña y del CSV
    para marketing (los sha256 salen de los recibos: no hacen falta los archivos de la base);
  - el reentrenamiento: origen (REFRESHED, PREVIOUS_REFRESH o STATIC), release y segundos;
  - el provisorio: estado, paquete y en qué segundo del mes quedó escrito, contra el segundo en
    que terminó el reentrenamiento;
  - la cadena: qué escalón publicó y con qué modo (PROVISIONAL, SHARED, OWN).

Modos:
  --base B --nuevo N --meses ...   identidad (criterio 1 de la ficha 23) y tiempos.
      Con --tope-mes y --tope-reentrenamiento, además el criterio de tiempo (criterio 3):
      REFRESHED, reentrenamiento <= tope, mes <= tope y provisorio antes del fin del reentrenamiento.
  --solo N --meses ... --espera-origen PREVIOUS_REFRESH   un mes con una falla forzada (tope corto):
      publicado, con el escalón esperado y el provisorio reusado.
  --ajustar workflow.json [--shared true|false] [--tope S]   fija shared_matrix y el tope del
      reentrenamiento en la configuración de una copia.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/23_provisorio_cadena/01_comparar.py --base runs/c22_hoy --nuevo runs/c23_nuevo \
      --meses 202007 --tope-mes 650 --tope-reentrenamiento 600 --salida experimentos/23_provisorio_cadena/resultados/sintetico_vm.json
"""
import argparse
import json
from pathlib import Path


def leer(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def mes(root, m):
    root = Path(root)
    s = leer(root / 'logs' / f'procesar_{m}.json')
    reportes = root / 'reports/workflow' / s['attempt_id']
    puntajes = {}
    for sid in s['strategies']:
        r = leer(reportes / f'{sid}_scores.json')
        puntajes[sid] = dict(sha256=r['output_sha256'], segundos=r['seconds'],
                             modo=(r.get('matrix_source') or {}).get('mode'))
    refresco = s.get('refresh') or {}
    respaldo = s.get('backup') or {}
    provisorio = respaldo.get('provisional') or {}
    return dict(
        estado=s['status'],
        segundos=round(s['seconds'], 1),
        llegada_a_publicacion_s=round(s['arrival_to_artifacts_seconds'], 1),
        dentro_de_900=s['within_budget'],
        reentrenamiento=dict(origen=refresco.get('source'), release=refresco.get('release_id'),
                             segundos=refresco.get('seconds'),
                             termina_en_s=respaldo.get('refresh_finished_after_seconds')),
        armado=respaldo.get('build'),
        provisorio=dict(estado=provisorio.get('status'), release=provisorio.get('release_id'),
                        origen=provisorio.get('source'), segundos=provisorio.get('seconds'),
                        escrito_en_s=provisorio.get('written_after_seconds')),
        publicado=s.get('published'),
        cadena=respaldo.get('chain'),
        avisos=[i['code'] for i in respaldo.get('issues') or []],
        puntajes=puntajes,
        campanas={c['strategy']: c['output_sha256'] for c in s['campaigns']},
        marketing=s['artifacts']['marketing']['sha256'])


def identidad(base, nuevo, meses, tope_mes=None, tope_reentrenamiento=None):
    filas, ok = {}, True
    for m in meses:
        a, b = mes(base, m), mes(nuevo, m)
        controles = dict(
            publicados=a['estado'] == b['estado'] == 'TRIAL_COMPLETED',
            puntajes_identicos=a['puntajes'].keys() == b['puntajes'].keys()
                               and all(a['puntajes'][k]['sha256'] == b['puntajes'][k]['sha256'] for k in a['puntajes']),
            campanas_identicas=a['campanas'] == b['campanas'],
            marketing_identico=a['marketing'] == b['marketing'],
            mismo_reentrenamiento=(a['reentrenamiento']['origen'], a['reentrenamiento']['release'])
                                  == (b['reentrenamiento']['origen'], b['reentrenamiento']['release']),
            provisorio_escrito=b['provisorio']['estado'] == 'WRITTEN',
            sin_avisos_de_respaldo=b['avisos'] == [])
        if tope_mes is not None:
            r = b['reentrenamiento']
            controles.update(
                reentrenado_del_mes=r['origen'] == 'REFRESHED',
                reentrenamiento_dentro_del_tope=r['segundos'] is not None and r['segundos'] <= tope_reentrenamiento,
                mes_dentro_del_tope=b['segundos'] <= tope_mes,
                provisorio_antes_del_fin_del_reentrenamiento=b['provisorio']['escrito_en_s'] is not None
                    and r['termina_en_s'] is not None and b['provisorio']['escrito_en_s'] < r['termina_en_s'])
        ok &= all(controles.values())
        filas[str(m)] = dict(controles=controles, base=a, nuevo=b, segundos_de_diferencia=round(b['segundos'] - a['segundos'], 1))
    return dict(ok=ok, base=str(base), nuevo=str(nuevo), tope_mes=tope_mes, tope_reentrenamiento=tope_reentrenamiento,
                meses=filas)


def solo(root, meses, origen):
    filas, ok = {}, True
    for m in meses:
        b = mes(root, m)
        controles = dict(publicado=b['estado'] == 'TRIAL_COMPLETED' and b['dentro_de_900'],
                         escalon_esperado=(b['publicado'] or {}).get('source') == origen,
                         provisorio_reusado=bool(b['cadena']) and b['cadena'][-1].get('mode') == 'PROVISIONAL')
        ok &= all(controles.values())
        filas[str(m)] = dict(controles=controles, mes=b)
    return dict(ok=ok, runtime=str(root), origen_esperado=origen, meses=filas)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--ajustar', type=Path)
    ap.add_argument('--shared', choices=['true', 'false'])
    ap.add_argument('--tope', type=int)
    ap.add_argument('--base', type=Path)
    ap.add_argument('--nuevo', type=Path)
    ap.add_argument('--solo', type=Path)
    ap.add_argument('--espera-origen', default='PREVIOUS_REFRESH')
    ap.add_argument('--meses', nargs='+', type=int)
    ap.add_argument('--tope-mes', type=float)
    ap.add_argument('--tope-reentrenamiento', type=float)
    ap.add_argument('--salida', type=Path)
    a = ap.parse_args()
    if a.ajustar:
        cfg = leer(a.ajustar)
        if a.shared: cfg['shared_matrix'] = a.shared == 'true'
        if a.tope: cfg['refresh']['max_seconds'] = a.tope
        a.ajustar.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        print(f"{a.ajustar}: shared_matrix={cfg.get('shared_matrix')}, tope del reentrenamiento {cfg['refresh']['max_seconds']} s")
        return
    if a.solo:
        r = solo(a.solo, a.meses, a.espera_origen)
    else:
        r = identidad(a.base, a.nuevo, a.meses, a.tope_mes, a.tope_reentrenamiento)
    if a.salida:
        a.salida.parent.mkdir(parents=True, exist_ok=True)
        a.salida.write_text(json.dumps(r, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    for m, f in r['meses'].items():
        b = f.get('nuevo') or f['mes']
        malos = [k for k, v in f['controles'].items() if not v]
        print(f"{m}: mes {b['segundos']} s; reentrenamiento {b['reentrenamiento']['origen']} {b['reentrenamiento']['segundos']} s "
              f"(termina en {b['reentrenamiento']['termina_en_s']} s); provisorio {b['provisorio']['estado']} en "
              f"{b['provisorio']['escrito_en_s']} s; publicó {(b['publicado'] or {}).get('source')} "
              + ('controles OK' if not malos else f'FALLAN: {malos}'))
    print(f"ok: {str(r['ok']).lower()}")
    raise SystemExit(0 if r['ok'] else 1)


if __name__ == '__main__':
    main()
