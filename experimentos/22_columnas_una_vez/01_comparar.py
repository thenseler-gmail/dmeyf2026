"""Etapa 22: compara una base procesada con el camino de hoy y otra con el nuevo.

Para cada mes, a partir de lo que deja `procesar` (logs/procesar_<mes>.json) y de los reportes
por nodo (reports/workflow/<intento>/*.json):
  - identidad: sha256 de los puntajes de cada modelo, de cada campaña y del CSV para marketing;
  - reentrenamiento: de dónde salió el paquete (REFRESHED, PREVIOUS_REFRESH o STATIC) y su release;
  - tiempos: el mes completo, el reentrenamiento y la puntuación de cada modelo;
  - en el camino nuevo, que la oficial haya puntuado desde la tabla guardada (SHARED).
`ok` es verdadero si todo es idéntico, todos los meses se publicaron, el reentrenamiento salió
igual en los dos caminos y la oficial usó la tabla. El criterio de tiempo se lee aparte
(ficha 22): el mes nuevo tiene que tardar menos que el de hoy.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/22_columnas_una_vez/01_comparar.py --hoy <runtime> --nuevo <runtime> \
      --meses 202001 202002 202003 --salida experimentos/22_columnas_una_vez/resultados/identidad_mac.json
  .venv/bin/python experimentos/22_columnas_una_vez/01_comparar.py --ajustar <workflow.json> --shared true
"""
import argparse
import hashlib
import json
from pathlib import Path


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for parte in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(parte)
    return h.hexdigest()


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
                             tabla=(r.get('matrix_source') or {}).get('mode'))
    refresco = s.get('refresh') or {}
    return dict(
        estado=s['status'],
        segundos=round(s['seconds'], 1),
        llegada_a_publicacion_s=round(s['arrival_to_artifacts_seconds'], 1),
        dentro_de_900=s['within_budget'],
        reentrenamiento=dict(origen=refresco.get('source'), release=refresco.get('release_id'),
                             segundos=refresco.get('seconds')),
        puntajes=puntajes,
        campanas={c['strategy']: sha256(c['output']) for c in s['campaigns']},
        marketing=s['artifacts']['marketing']['sha256'],
        columnas_guardadas=s.get('matrix_cache'))


def comparar(hoy, nuevo, meses, oficial):
    filas, ok = {}, True
    for m in meses:
        a, b = mes(hoy, m), mes(nuevo, m)
        controles = dict(
            publicados=a['estado'] == b['estado'] == 'TRIAL_COMPLETED',
            puntajes_identicos=all(a['puntajes'][k]['sha256'] == b['puntajes'][k]['sha256'] for k in a['puntajes'])
                               and a['puntajes'].keys() == b['puntajes'].keys(),
            campanas_identicas=a['campanas'] == b['campanas'],
            marketing_identico=a['marketing'] == b['marketing'],
            mismo_reentrenamiento=a['reentrenamiento']['origen'] == b['reentrenamiento']['origen']
                                  and a['reentrenamiento']['release'] == b['reentrenamiento']['release'],
            oficial_desde_la_tabla=b['puntajes'][oficial]['tabla'] == 'SHARED')
        ok &= all(controles.values())
        filas[str(m)] = dict(controles=controles, hoy=a, nuevo=b,
                             segundos_ahorrados=round(a['segundos'] - b['segundos'], 1))
    return dict(ok=ok, hoy=str(hoy), nuevo=str(nuevo), oficial=oficial, meses=filas,
                mes_mas_lento_hoy_s=max(f['hoy']['segundos'] for f in filas.values()),
                mes_mas_lento_nuevo_s=max(f['nuevo']['segundos'] for f in filas.values()))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--ajustar', type=Path, help='workflow.json al que se le fija shared_matrix')
    ap.add_argument('--shared', choices=['true', 'false'])
    ap.add_argument('--hoy', type=Path)
    ap.add_argument('--nuevo', type=Path)
    ap.add_argument('--meses', nargs='+', type=int)
    ap.add_argument('--salida', type=Path)
    a = ap.parse_args()
    if a.ajustar:
        cfg = leer(a.ajustar); cfg['shared_matrix'] = a.shared == 'true'
        a.ajustar.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        print(f'{a.ajustar}: shared_matrix={cfg["shared_matrix"]}')
        return
    oficial = leer(a.nuevo / 'workflow.json')['official_strategy']
    r = comparar(a.hoy, a.nuevo, a.meses, oficial)
    if a.salida:
        a.salida.parent.mkdir(parents=True, exist_ok=True)
        a.salida.write_text(json.dumps(r, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    for m, f in r['meses'].items():
        malos = [k for k, v in f['controles'].items() if not v]
        print(f"{m}: hoy {f['hoy']['segundos']} s, nuevo {f['nuevo']['segundos']} s "
              f"(reentrenamiento {f['hoy']['reentrenamiento']['origen']} {f['hoy']['reentrenamiento']['segundos']} s / "
              f"{f['nuevo']['reentrenamiento']['origen']} {f['nuevo']['reentrenamiento']['segundos']} s) "
              + ('controles OK' if not malos else f'FALLAN: {malos}'))
    print(f"ok: {str(r['ok']).lower()}")
    raise SystemExit(0 if r['ok'] else 1)


if __name__ == '__main__':
    main()
