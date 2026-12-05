"""Lo compartido por los scripts de la etapa 03: parámetros y la lista de paquetes."""
import importlib.util
import json
from pathlib import Path
import sys

AQUI = Path(__file__).resolve().parent
BANCO = AQUI.parent / '01_banco_2019'
sys.path.insert(0, str(BANCO))
from comun import REPO, escribir_json, parametros, restar_meses  # noqa: E402


def cargar(path=None):
    p = parametros(path or AQUI / 'parametros.json')
    p['paquete_estatico'] = (AQUI / p['paquete_estatico']).resolve()
    return p


def modulo(nombre, archivo):
    spec = importlib.util.spec_from_file_location(nombre, BANCO / archivo)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def ventana(mes, n):
    """Los n meses con clase madura para puntuar `mes`: de t-n-1 a t-2."""
    return [restar_meses(mes, k) for k in range(n + 1, 1, -1)]


def paquetes(p, prueba=False):
    """Todos los paquetes de la etapa, con nombre fijo. En prueba, los ids dicen 'prueba'."""
    pre = 'prueba-' if prueba else ''
    n, s = p['ventana_meses'], p['semillas_refresco']
    out = []
    for mes in p['meses_nuevos']:
        out.append(dict(id=f'{pre}refresco-4m-{mes}', estrategia=p['estrategia_refresco'], meses=ventana(mes, n),
                        puntua=mes, semillas=s, vaciar=None, uso='refresco'))
    # Control de las 90 columnas: las dos puntas con el bloque vacío.
    out.append(dict(id=f'{pre}sin90-estatico', estrategia='control_sin90', meses=p['meses_entrenamiento_estatico'],
                    puntua=p['meses_nuevos'][0], semillas=s, vaciar=p['bloque_toda_la_historia'], uso='control_90'))
    for mes in p['meses_nuevos'][1:]:
        out.append(dict(id=f'{pre}sin90-refresco-{mes}', estrategia='control_sin90', meses=ventana(mes, n),
                        puntua=mes, semillas=s, vaciar=p['bloque_toda_la_historia'], uso='control_90'))
    c = p['control_268']
    out.append(dict(id=f'{pre}control-268-201903-07', estrategia='control_268', meses=c['meses'],
                    puntua=c['mes'], semillas=p['semillas'], vaciar=None, uso='control_268'))
    for q in out:
        if max(q['meses']) > restar_meses(q['puntua'], 2):
            raise ValueError(f'{q["id"]}: clase posterior a t-2')
    return out
