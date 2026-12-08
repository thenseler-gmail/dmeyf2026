"""Parámetros del ensayo 202001-06 (etapa 15), compartidos por los scripts y por correr_vm.sh.

  python comun_ensayo.py [--parametros P] --bash            variables para correr_vm.sh
  python comun_ensayo.py [--parametros P] --verificar       CSV iguales al manifiesto y releases presentes
  python comun_ensayo.py --huella <runtime>                 tamaño y fecha de cada archivo, sha256 de la base
"""
import argparse
import hashlib
import json
import shlex
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
REPO = AQUI.parents[1]
CAMBIOS_PERMITIDOS = {'timeout_seconds'}


def parametros(path=None):
    path = Path(path).resolve() if path else AQUI / 'parametros.json'
    p = json.loads(path.read_text(encoding='utf-8'))
    for clave in ('dataset', 'csv', 'runtime', 'runtime_sintetico', 'control', 'config', 'releases_dir', 'fuente_main'):
        p[clave] = (path.parent / p[clave]).resolve()
    # Un release por estrategia de la configuración, con el nombre que ella le da, dentro de releases_dir
    # (donde los deja experimentos/16_modelos_repo/rearmar_modelos.sh).
    cfg = json.loads(p['config'].read_text(encoding='utf-8'))
    p['releases'] = [dict(estrategia=s['id'], release=p['releases_dir'] / Path(s['release']).name,
                          plan=(p['config'].parent / s['plan']).resolve()) for s in cfg['strategies']]
    p['sintetico']['escenario'] = (path.parent / p['sintetico']['escenario']).resolve()
    meses = p['meses_historia'] + p['meses_ensayo']
    if meses != sorted(set(meses)) or max(p['meses_historia']) >= 202001 or min(p['meses_ensayo']) < 202001:
        raise ValueError('La historia es de 2019 y el ensayo de 2020, sin repetir meses')
    if not set(p['meses_columnas_historia']) <= set(p['meses_historia']):
        raise ValueError('Las columnas del reentrenamiento se guardan solo para meses de historia')
    if p['sintetico']['desde'] not in p['meses_ensayo'] or p['sintetico']['mes'] <= max(p['meses_ensayo']):
        raise ValueError('El mes sintético sale de un mes del ensayo y va después del último')
    # Disco que tiene que haber libre al arrancar: la base, sus dos copias (sintético y mes forzado) y margen.
    p['disco_necesario_gb'] = p.get('disco_necesario_gb', 0)
    if not isinstance(p['disco_necesario_gb'], (int, float)) or p['disco_necesario_gb'] < 0:
        raise ValueError('disco_necesario_gb tiene que ser un número de GB, 0 o más')
    # Cambios sobre la configuración de origen, solo para pruebas (la corrida con muestra baja el tope del mes).
    p['cambios_config'] = p.get('cambios_config', {})
    if set(p['cambios_config']) - CAMBIOS_PERMITIDOS:
        raise ValueError(f'cambios_config solo acepta {sorted(CAMBIOS_PERMITIDOS)}')
    return p


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for parte in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(parte)
    return h.hexdigest()


def escribir_json(path, valor):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(valor, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    tmp.replace(path)


def variables_bash(p):
    rel = lambda x: str(Path(x).relative_to(REPO)) if Path(x).is_relative_to(REPO) else str(x)
    v = dict(CSV=rel(p['csv']), RT=rel(p['runtime']), RTS=rel(p['runtime_sintetico']), CTRL=rel(p['control']),
             RELEASES=' '.join(f'{rel(r["release"])}:{rel(r["plan"])}' for r in p['releases']),
             RELDIR=rel(p['releases_dir']), FUENTE=rel(p['fuente_main']),
             HISTORIA=' '.join(map(str, p['meses_historia'])), ENSAYO=' '.join(map(str, p['meses_ensayo'])),
             COLUMNAS=' '.join(map(str, p['meses_columnas_historia'])), SINT=str(p['sintetico']['mes']),
             DISCO_GB=str(p['disco_necesario_gb']))
    return '\n'.join(f'{k}={shlex.quote(x)}' for k, x in v.items())


def verificar(p):
    """Antes de tocar nada: cada CSV es el del manifiesto de 00_preparar_csv.py y los releases están."""
    manifiesto = json.loads((p['csv'] / 'manifiesto.json').read_text(encoding='utf-8'))
    for m in p['meses_historia'] + p['meses_ensayo']:
        esperado = manifiesto['meses'][str(m)]['sha256']
        if sha256(p['csv'] / f'{m}.csv') != esperado:
            raise SystemExit(f'{m}.csv no coincide con el manifiesto')
    s = manifiesto['sintetico']
    if sha256(p['csv'] / 'sintetico' / f'{s["mes"]}.csv') != s['sha256']:
        raise SystemExit(f'El sintético {s["mes"]}.csv no coincide con el manifiesto')
    faltan = [str(r['release']) for r in p['releases'] if not (r['release'] / 'manifest.json').is_file()]
    if faltan:
        raise SystemExit(f'Faltan releases: {faltan}')
    print(f'CSV OK ({len(manifiesto["meses"])} meses y el sintético {s["mes"]}); releases OK ({len(p["releases"])})')


def huella(root):
    """Tamaño y fecha de modificación de cada archivo del runtime y sha256 de la base:
    si procesar el sintético en la copia tocara el original, cambia."""
    root = Path(root).resolve()
    archivos = {}
    for f in sorted(x for x in root.rglob('*') if x.is_file()):
        st = f.stat()
        archivos[str(f.relative_to(root))] = [st.st_size, st.st_mtime_ns]
    base = {str(f.relative_to(root)): sha256(f) for f in sorted((root / 'state').glob('*.duckdb*'))}
    return dict(runtime=str(root), archivos=archivos, sha256_base=base)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--parametros', type=Path)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--bash', action='store_true')
    g.add_argument('--verificar', action='store_true')
    g.add_argument('--huella', type=Path)
    a = ap.parse_args()
    if a.huella:
        print(json.dumps(huella(a.huella), indent=1, sort_keys=True))
    elif a.bash:
        print(variables_bash(parametros(a.parametros)))
    else:
        verificar(parametros(a.parametros))
