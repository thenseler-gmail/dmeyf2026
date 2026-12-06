"""Etapa 10, paso 2: controles de las corridas del banco con los CSV de la señal nueva.

Los mismos controles que 09_reparar_ceros/02_verificar.py, con los valores de esta etapa
(esperado.json):
  1. CSV reparados y reparaciones iguales a los de la Mac;
  2. las bases (las corridas reparadas de la etapa 09) publican lo esperado;
  3. el refresco de 201908 es idéntico al de la fase A.
Informa meses sin publicar, tiempos y avisos del nodo 02. Escribe resultados/corrida_<escenario>.json.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/10_senal_no_ceros/02_verificar.py --escenario rota
  .venv/bin/python experimentos/10_senal_no_ceros/02_verificar.py --escenario limpia
"""
import argparse
import importlib.util
import json
from pathlib import Path

AQUI = Path(__file__).resolve().parent


def modulo_09(nombre, archivo, aqui):
    """Carga un script de la etapa 09 apuntado a la carpeta `aqui` (parámetros, bases y resultados)."""
    spec = importlib.util.spec_from_file_location(nombre, AQUI.parent / '09_reparar_ceros' / archivo)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.AQUI = aqui
    return m


def verificar(escenario, esperado, aqui, base=None):
    v09 = modulo_09('verificar_09', '02_verificar.py', aqui)
    e = json.loads(Path(esperado).read_text(encoding='utf-8'))
    return v09.verificar(escenario, e, v09.cargar_05(), base)


def main(aqui=AQUI, doc=__doc__):
    ap = argparse.ArgumentParser(description=doc, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--escenario', choices=('rota', 'limpia'), required=True)
    ap.add_argument('--esperado', type=Path, default=aqui / 'esperado.json')
    ap.add_argument('--base', type=Path, help='Otra corrida base (pruebas)')
    a = ap.parse_args()
    _, problemas = verificar(a.escenario, a.esperado, aqui, a.base)
    if problemas:
        raise SystemExit('FALLÓ:\n  ' + '\n  '.join(problemas))
    print(f'CORRIDA {a.escenario.upper()} VERIFICADA ({aqui.name})')


if __name__ == '__main__':
    main()
