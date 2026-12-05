"""Etapa 11, paso 2: controles de las corridas del banco con la media columna reparada.

Los mismos controles que 10_senal_no_ceros/02_verificar.py. Las bases son las corridas de
la etapa 10 de la misma VM: su ganancia la controla el 02_verificar.py de la etapa 10, así
que acá no se fija. En el limpio, además, comprueba que los CSV de esta etapa sean
idénticos byte a byte a los de la etapa 10: es lo que permite no repetir esa corrida.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/11_media_columna/02_verificar.py --escenario rota
  .venv/bin/python experimentos/11_media_columna/02_verificar.py --escenario limpia
"""
import argparse
import importlib.util
import json
from pathlib import Path

AQUI = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('verificar_10', AQUI.parent / '10_senal_no_ceros' / '02_verificar.py')
v10 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v10)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--escenario', choices=('rota', 'limpia'), required=True)
    ap.add_argument('--esperado', type=Path, default=AQUI / 'esperado.json')
    ap.add_argument('--base', type=Path, help='Otra corrida base (pruebas)')
    a = ap.parse_args()
    problemas = []
    if a.escenario == 'limpia':
        e = json.loads(a.esperado.read_text(encoding='utf-8'))
        v09 = v10.modulo_09('verificar_09', '02_verificar.py', AQUI)
        p11 = v09.cargar_05().parametros(AQUI / e['escenarios']['limpia']['parametros'])
        p10 = v09.cargar_05().parametros(AQUI.parent / '10_senal_no_ceros' / 'parametros_limpia.json')
        meses = p11['meses_historia'] + p11['meses_nuevos']
        distintos = [m for m in meses if v09.cargar_05().sha256(p11['csv'] / f'{m}.csv') != v09.cargar_05().sha256(p10['csv'] / f'{m}.csv')]
        if distintos:
            problemas.append(f'limpia: los CSV de la etapa 11 no son idénticos a los de la etapa 10 en {distintos}: '
                             'hay que correr la limpia de la etapa 11')
        print(f'[limpia] CSV de la etapa 11 idénticos a los de la etapa 10: {not distintos}', flush=True)
    _, p = v10.verificar(a.escenario, a.esperado, AQUI, a.base)
    problemas += p
    if problemas:
        raise SystemExit('FALLÓ:\n  ' + '\n  '.join(problemas))
    print(f'CORRIDA {a.escenario.upper()} VERIFICADA ({AQUI.name})')


if __name__ == '__main__':
    main()
