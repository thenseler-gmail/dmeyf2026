"""Etapa 10, paso 3: cuánto suma la señal nueva, contra la etapa 09.

Para cada escenario compara la corrida de esta etapa con la reparada de la etapa 09, con
el evaluador del banco, para la oficial (tp_main_optuna27) y la de comparación
(control_sin90). Ganancia esperada por mes = 0,75 x rota + 0,25 x limpia (el mismo peso
de la etapa 09). Intervalo aproximado como en la etapa 09.

Escribe resultados/comparacion_<escenario>_<estrategia>.json y resultados/ganancia_esperada.json.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/10_senal_no_ceros/03_comparar.py
"""
import argparse
import json
from pathlib import Path

AQUI = Path(__file__).resolve().parent
import importlib.util  # noqa: E402

spec = importlib.util.spec_from_file_location('verificar_10', AQUI / '02_verificar.py')
v10 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v10)


def correr(aqui, esperado, contra, bases=None):
    c09 = v10.modulo_09('comparar_09', '03_comparar.py', aqui)
    e = json.loads(Path(esperado).read_text(encoding='utf-8'))
    w_r, w_l = e['peso_rota'], e['peso_limpia']
    bases = bases or {}
    resumen = {}
    for papel, est in e['estrategias'].items():
        por_esc = {esc: c09.comparar(esc, est, e['escenarios'][esc], bases.get(esc)) for esc in ('rota', 'limpia')}
        resumen[papel] = dict(estrategia=est, **por_esc, esperada=c09.combinar(por_esc['rota'], por_esc['limpia'], w_r, w_l))
    esperada = resumen['oficial']['esperada']['esperada_promedio_M']
    c09.escribir_json(aqui / 'resultados' / 'ganancia_esperada.json', dict(
        contra=contra, peso_rota=w_r, peso_limpia=w_l, estrategias=resumen,
        regla='Se mergea si la ganancia esperada de la oficial es mayor que 0, cada mes en menos de 900 s '
              'y las pruebas pasan.', gana=esperada > 0,
        nota='Diferencia = esta etapa - ' + contra + ', en millones por mes. Intervalos: bootstrap pareado de clientes '
             '(95 %), sin la variación de un mes a otro; el de la esperada combina los dos como independientes.'))
    for papel, s in resumen.items():
        print(f'\n{papel} ({s["estrategia"]}), contra {contra}')
        for esc in ('rota', 'limpia'):
            x = s[esc]
            print(f'  {esc}: ' + ', '.join(f'{m["mes"]} {m["base_M"]:.2f} -> {m["reparada_M"]:.2f} ({m["diferencia_M"]:+.2f} '
                                           f'[{m["ic95_M"][0]:.2f} ; {m["ic95_M"][1]:.2f}])' for m in x['meses']))
            print(f'  {"":{len(esc)}}  promedio por mes: {x["diferencia_promedio_M"]:+.2f} M  IC 95 % {x["ic95_promedio_M"]}')
        g = s['esperada']
        print(f'  ganancia esperada ({w_r:.0%} rota, {w_l:.0%} limpia): {g["esperada_promedio_M"]:+.2f} M por mes  '
              f'IC 95 % aprox. {g["ic95_aproximado_M"]}  por mes: ' + ', '.join(f'{m["mes"]} {m["esperada_M"]:+.2f}' for m in g['meses']))
    print(f'\nVEREDICTO SEGÚN LA REGLA: {"GANA (esperada > 0)" if esperada > 0 else "NO GANA (esperada <= 0)"}')
    return resumen


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--esperado', type=Path, default=AQUI / 'esperado.json')
    ap.add_argument('--base-rota', type=Path, help='Otra base rota (pruebas)')
    ap.add_argument('--base-limpia', type=Path, help='Otra base limpia (pruebas)')
    a = ap.parse_args()
    correr(AQUI, a.esperado, 'la etapa 09', dict(rota=a.base_rota, limpia=a.base_limpia))


if __name__ == '__main__':
    main()
