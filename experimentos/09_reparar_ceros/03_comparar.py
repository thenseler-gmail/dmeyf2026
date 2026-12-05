"""Etapa 09, paso 3: cuánto dinero gana reparar los ceros, y la ganancia esperada.

Para cada escenario compara la corrida reparada con su base, con el evaluador del banco
(01_banco_2019/evaluar_banco.py), para las dos estrategias:
  - oficial (tp_main_optuna27: MAIN que se reentrena cada mes, el refresco);
  - comparación (control_sin90: un estático, que no se reentrena).
Rota: reparada contra la corrida rota de la etapa 05. Limpia: reparada contra la fase B.

Ganancia esperada por mes = 0,75 x (rota reparada - rota) + 0,25 x (limpia reparada - limpia),
con el peso fijado antes de medir. La regla de merge mira la de la oficial, promedio de
201908-10. Intervalo aproximado: combina los dos bootstrap pareados de clientes como si
fueran independientes (desvío = ancho del intervalo / 3,92), sin la variación entre meses.

Escribe resultados/comparacion_<escenario>_<estrategia>.json (salida del evaluador) y
resultados/ganancia_esperada.json (resumen).

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/09_reparar_ceros/03_comparar.py
"""
import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
BANCO = AQUI.parent / '01_banco_2019'
REPO = AQUI.parents[1]
sys.path.insert(0, str(BANCO))
from comun import escribir_json, parametros  # noqa: E402

COSTO_ETAPA_05_M = -34.83   # oficial, rota - limpia, promedio por mes (etapa 05)


def comparar(escenario, est, esc, base=None):
    p_path = AQUI / esc['parametros']
    p = parametros(p_path)
    base = (base or (AQUI / esc['base'])).resolve()
    salida = AQUI / 'resultados' / f'comparacion_{escenario}_{est}.json'
    salida.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, str(BANCO / 'evaluar_banco.py'), '--parametros', str(p_path),
                    '--base', str(base), '--candidata', str(p['runtime']),
                    '--estrategia-base', est, '--estrategia-candidata', est, '--salida', str(salida)],
                   cwd=REPO, check=True, capture_output=True, text=True)
    r = json.loads(salida.read_text(encoding='utf-8'))
    c = r['comparacion']
    fila = lambda ev, mes: next((x for x in ev['por_mes'] if x['mes'] == mes and x['estrategia'] == est), None)
    dif = {int(k): v for k, v in c['diferencia_por_mes_M'].items()}
    ic = {int(k): v for k, v in c['bootstrap_clientes']['ic95_por_mes_M'].items()}
    meses = []
    for mes in p['meses_nuevos']:
        fb, fc = fila(r['base'], mes), fila(r['candidata'], mes)
        meses.append(dict(mes=mes, base_M=round(fb['ganancia'] / 1e6, 2) if fb else 0.0,
                          reparada_M=round(fc['ganancia'] / 1e6, 2) if fc else 0.0,
                          diferencia_M=round(dif[mes], 2), ic95_M=[round(x, 2) for x in ic.get(mes, [0.0, 0.0])],
                          auc_base=round(fb['auc'], 4) if fb else None, auc_reparada=round(fc['auc'], 4) if fc else None,
                          baja2_estimulados_base=fb['baja2_estimulados'] if fb else 0,
                          baja2_estimulados_reparada=fc['baja2_estimulados'] if fc else 0))
    return dict(estrategia=est, base=str(base), corrida_reparada=str(p['runtime']), meses=meses,
                diferencia_promedio_M=round(c['diferencia_promedio_M'], 2),
                ic95_promedio_M=[round(x, 2) for x in c['bootstrap_clientes']['ic95_promedio_M']],
                meses_sin_publicar=c['meses_sin_publicacion_candidata'])


def combinar(rota, limpia, w_r, w_l):
    meses = []
    for fr, fl in zip(rota['meses'], limpia['meses']):
        meses.append(dict(mes=fr['mes'], esperada_M=round(w_r * fr['diferencia_M'] + w_l * fl['diferencia_M'], 2)))
    centro = w_r * rota['diferencia_promedio_M'] + w_l * limpia['diferencia_promedio_M']
    de = lambda ic: (ic[1] - ic[0]) / 3.92
    sd = math.hypot(w_r * de(rota['ic95_promedio_M']), w_l * de(limpia['ic95_promedio_M']))
    return dict(meses=meses, esperada_promedio_M=round(centro, 2),
                ic95_aproximado_M=[round(centro - 1.96 * sd, 2), round(centro + 1.96 * sd, 2)])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--esperado', type=Path, default=AQUI / 'esperado.json')
    ap.add_argument('--base-rota', type=Path, help='Otra base rota (pruebas)')
    ap.add_argument('--base-limpia', type=Path, help='Otra base limpia (pruebas)')
    a = ap.parse_args()
    e = json.loads(a.esperado.read_text(encoding='utf-8'))
    w_r, w_l = e['peso_rota'], e['peso_limpia']
    bases = dict(rota=a.base_rota, limpia=a.base_limpia)
    resumen = {}
    for papel, est in e['estrategias'].items():
        por_esc = {esc: comparar(esc, est, e['escenarios'][esc], bases[esc]) for esc in ('rota', 'limpia')}
        resumen[papel] = dict(estrategia=est, **por_esc, esperada=combinar(por_esc['rota'], por_esc['limpia'], w_r, w_l))
    of = resumen['oficial']
    recuperado = round(of['rota']['diferencia_promedio_M'] / -COSTO_ETAPA_05_M, 3)
    esperada = of['esperada']['esperada_promedio_M']
    escribir_json(AQUI / 'resultados' / 'ganancia_esperada.json', dict(
        peso_rota=w_r, peso_limpia=w_l, estrategias=resumen,
        costo_meses_rotos_etapa_05_M=COSTO_ETAPA_05_M, fraccion_recuperada_oficial=recuperado,
        regla='Se mergea si la ganancia esperada de la oficial es mayor que 0, cada mes en menos de 900 s '
              'y las pruebas pasan.', gana=esperada > 0,
        nota='Diferencia = reparada - base, en millones por mes. Intervalos: bootstrap pareado de clientes (95 %), '
             'sin la variación de un mes a otro; el de la esperada combina los dos como independientes.'))
    for papel, s in resumen.items():
        print(f'\n{papel} ({s["estrategia"]})')
        for esc in ('rota', 'limpia'):
            x = s[esc]
            print(f'  {esc}: {"mes":>7} {"base M":>8} {"reparada M":>11} {"diferencia M":>13} {"IC 95 % M":>18}')
            for m in x['meses']:
                print(f'  {"":{len(esc)}}  {m["mes"]:>7} {m["base_M"]:>8.2f} {m["reparada_M"]:>11.2f} {m["diferencia_M"]:>13.2f} '
                      f'{"[" + format(m["ic95_M"][0], ".2f") + " ; " + format(m["ic95_M"][1], ".2f") + "]":>18}')
            print(f'  {"":{len(esc)}}  promedio por mes: {x["diferencia_promedio_M"]:+.2f} M  IC 95 % {x["ic95_promedio_M"]}')
        g = s['esperada']
        print(f'  ganancia esperada ({w_r:.0%} rota, {w_l:.0%} limpia): {g["esperada_promedio_M"]:+.2f} M por mes  '
              f'IC 95 % aprox. {g["ic95_aproximado_M"]}  por mes: ' + ', '.join(f'{m["mes"]} {m["esperada_M"]:+.2f}' for m in g['meses']))
    print(f'\nDe los {-COSTO_ETAPA_05_M:.2f} M por mes que cuestan los meses rotos, la oficial recupera {recuperado:.0%}.')
    print(f'VEREDICTO SEGÚN LA REGLA: {"GANA (esperada > 0)" if esperada > 0 else "NO GANA (esperada <= 0)"}')


if __name__ == '__main__':
    main()
