"""Utilidades compartidas por los scripts del banco de 2019."""
import hashlib
import json
from pathlib import Path

AQUI = Path(__file__).resolve().parent
REPO = AQUI.parents[1]
PLAN_MAIN = REPO / 'config' / 'features_paq_main.json'


def restar_meses(yyyymm, k):
    """Resta k meses a un yyyymm (202001 - 2 = 201911, no 201999)."""
    n = (int(yyyymm) // 100) * 12 + int(yyyymm) % 100 - 1 - k
    return (n // 12) * 100 + n % 12 + 1


def ultimo_mes_entrenable(p):
    """Último mes con clase madura para un modelo que puntúa el primer mes nuevo: t-2."""
    return restar_meses(min(p['meses_nuevos']), 2)


def parametros(path=None):
    """Lee parametros.json y resuelve las rutas relativas a esta carpeta."""
    path = Path(path) if path else AQUI / 'parametros.json'
    p = json.loads(path.read_text(encoding='utf-8'))
    for clave in ('dataset', 'fuente_bloques', 'csv', 'releases', 'runtime'):
        p[clave] = (path.parent / p[clave]).resolve()
    for clave in ('meses_historia', 'meses_nuevos', 'meses_entrenamiento_estatico'):
        p[clave] = [int(m) for m in p[clave]]
    meses = p['meses_historia'] + p['meses_nuevos']
    if meses != sorted(set(meses)):
        raise ValueError('meses_historia y meses_nuevos tienen que ser consecutivos y sin repetir')
    if max(p['meses_entrenamiento_estatico']) > ultimo_mes_entrenable(p):
        raise ValueError('El estático solo puede usar clase madura: hasta dos meses antes del primer mes nuevo')
    if max(p['meses_nuevos']) > p['ultimo_mes_con_clase']:
        raise ValueError('No se evalúan meses sin clase dentro de 2019')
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
