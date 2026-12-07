"""Utilidades de la etapa 27: rutas, diseño de las roturas de entrenamiento y la base del banco.

Reusa sin tocarlas las piezas de las etapas 01 (03_banco.py: CLI del pipeline y adaptación del
borde del dataset) y 04 (roturas.py: los cinco tipos de rotura).
"""
import importlib.util
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
REPO = AQUI.parents[1]
BANCO = AQUI.parent / '01_banco_2019'
ROTOS = AQUI.parent / '04_meses_rotos'
for carpeta in (BANCO, ROTOS):
    if str(carpeta) not in sys.path:
        sys.path.insert(0, str(carpeta))
from comun import PLAN_MAIN, escribir_json, sha256  # noqa: E402,F401

DISENO = AQUI / 'entrenamiento.json'
TRABAJO = REPO / 'runs' / '27_roturas'          # CSV rotos, bases y columnas de entrenamiento (no va a git)
CSV_LIMPIO = REPO / 'runs' / 'banco_2019_csv'   # los CSV de 2019 del banco (01_preparar_csv.py)
FUENTE = REPO / 'runs' / 'fuente_main'          # base_2019.parquet y los bloques de MAIN
ESTRATEGIA = 'modelo_roturas'
TIPOS = ('cero', 'media_columna', 'mezcla', 'ruido', 'escala')
CLAVE_FUERZA = dict(media_columna='media_columna_fraccion', mezcla='mezcla_fraccion',
                    ruido='ruido_sigma_desvios', escala='escala_factor')


def leer_diseno(path=DISENO):
    """Lee y controla entrenamiento.json."""
    d = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(d.get('semilla'), int) or not isinstance(d.get('top'), int) or d['top'] < 5:
        raise ValueError('Se esperan una semilla y un top enteros')
    if tuple(d['tipos']) != TIPOS:
        raise ValueError(f'Tipos distintos de los de la clase: {d["tipos"]}')
    for clave, (lo, hi) in d['rangos'].items():
        if clave not in CLAVE_FUERZA.values() or not 0 < lo < hi:
            raise ValueError(f'Rango inválido: {clave}')
    lo, hi = d['escala_sin_tramo']
    elo, ehi = d['rangos']['escala_factor']
    if not elo < lo < 1 < hi < ehi:
        raise ValueError('El tramo sin escala tiene que estar dentro del rango y contener al 1')
    vistos = set()
    for nombre, j in d['juegos'].items():
        if j['n'] in vistos:
            raise ValueError(f'{nombre}: número de juego repetido')
        vistos.add(j['n'])
        meses = [int(m) for m in j['meses']]
        if meses != sorted(set(meses)) or meses[0] != 201901 or max(meses) > 201910:
            raise ValueError(f'{nombre}: meses desde 201901, ordenados y hasta 201910')
        if not set(j['meses_entrenamiento']) <= set(meses) or min(j['meses_entrenamiento']) < 201903:
            raise ValueError(f'{nombre}: los meses de entrenamiento tienen que estar cargados (desde 201903, como MAIN)')
    d['roturas_del_banco'] = (Path(path).resolve().parent / d['roturas_del_banco']).resolve()
    return d


def columnas_del_banco(path):
    """Las columnas que rompe el escenario oficial del banco (etapa 04)."""
    import csv
    with Path(path).open(encoding='utf-8') as f:
        return sorted({r['columna'] for r in csv.DictReader(f)})


def carpeta_juego(trabajo, juego):
    return Path(trabajo) / juego


def banco():
    """03_banco.py como módulo (su nombre empieza con un número)."""
    spec = importlib.util.spec_from_file_location('banco_03', BANCO / '03_banco.py')
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def evaluador():
    """evaluar_banco.py como módulo."""
    spec = importlib.util.spec_from_file_location('evaluar_banco', BANCO / 'evaluar_banco.py')
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo
