"""Utilidades de la etapa 02: parámetros, ventanas y acceso a lo que ya hay en el banco de 2019."""
import importlib.util
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
BANCO = AQUI.parent / '01_banco_2019'
RESULTADOS = AQUI / 'resultados'

# Las piezas del banco se reusan tal cual: receta, hiperparámetros y semillas de producción.
sys.path.insert(0, str(BANCO))
from comun import PLAN_MAIN, escribir_json, restar_meses  # noqa: E402


def entrenar_main():
    """El módulo 02_entrenar_main.py del banco (su nombre empieza con un número)."""
    spec = importlib.util.spec_from_file_location('entrenar_main', BANCO / '02_entrenar_main.py')
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def parametros(path=None):
    path = Path(path) if path else AQUI / 'parametros.json'
    p = json.loads(path.read_text(encoding='utf-8'))
    for clave in ('dataset', 'fuente_bloques'):
        p[clave] = (path.parent / p[clave]).resolve()
    return p


def meses_de_ventana(ultimo, n):
    """Los n meses que terminan en `ultimo`, en orden: (202007, 4) -> [202004, ..., 202007]."""
    return [restar_meses(ultimo, k) for k in range(n - 1, -1, -1)]


__all__ = ['AQUI', 'BANCO', 'RESULTADOS', 'PLAN_MAIN', 'escribir_json', 'restar_meses',
           'entrenar_main', 'parametros', 'meses_de_ventana']
