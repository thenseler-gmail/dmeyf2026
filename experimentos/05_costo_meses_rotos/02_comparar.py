"""Etapa 05, paso 2: cuánto dinero cuestan los meses rotos, estrategia por estrategia.

Compara la corrida rota (04_meses_rotos/parametros_roto.json) con la corrida limpia de
la fase B, con el evaluador del banco (01_banco_2019/evaluar_banco.py):
  - oficial (tp_main_optuna27: MAIN que se reentrena cada mes, el refresco);
  - comparación (control_sin90: un estático, que no se reentrena).
Por mes: ganancia limpia, ganancia rota, diferencia (rota - limpia) en M, intervalo
del bootstrap pareado de clientes y AUC. Un mes sin publicar cuenta como 0.

Es una medición, no un veredicto: es la línea de base de las estrategias de defensa.

Escribe resultados/comparacion_<estrategia>.json (salida completa del evaluador) y
resultados/costo_meses_rotos.json (resumen).

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/05_costo_meses_rotos/02_comparar.py
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
BANCO = AQUI.parent / '01_banco_2019'
REPO = AQUI.parents[1]
sys.path.insert(0, str(BANCO))
from comun import escribir_json, parametros  # noqa: E402

PARAMETROS_ROTO = AQUI.parent / '04_meses_rotos' / 'parametros_roto.json'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--parametros', type=Path, default=PARAMETROS_ROTO)
    ap.add_argument('--esperado', type=Path, default=AQUI / 'esperado.json')
    ap.add_argument('--base-limpia', type=Path, help='Corrida limpia de la fase B (por defecto, la de esperado.json)')
    a = ap.parse_args()
    p = parametros(a.parametros)
    e = json.loads(a.esperado.read_text(encoding='utf-8'))
    limpia = (a.base_limpia or (a.esperado.parent / e['base_limpia'])).resolve()
    resumen = {}
    for papel, est in e['estrategias'].items():
        salida = AQUI / 'resultados' / f'comparacion_{est}.json'
        subprocess.run([sys.executable, str(BANCO / 'evaluar_banco.py'), '--parametros', str(a.parametros.resolve()),
                        '--base', str(limpia), '--candidata', str(p['runtime']),
                        '--estrategia-base', est, '--estrategia-candidata', est, '--salida', str(salida)],
                       cwd=REPO, check=True, capture_output=True, text=True)
        r = json.loads(salida.read_text(encoding='utf-8'))
        fila = lambda ev, mes: next((x for x in ev['por_mes'] if x['mes'] == mes and x['estrategia'] == est), None)
        c = r['comparacion']
        meses = []
        for mes in p['meses_nuevos']:
            fl, fr = fila(r['base'], mes), fila(r['candidata'], mes)
            meses.append(dict(mes=mes, limpia_M=round(fl['ganancia'] / 1e6, 2) if fl else 0.0,
                              rota_M=round(fr['ganancia'] / 1e6, 2) if fr else 0.0,
                              diferencia_M=round(c['diferencia_por_mes_M'][str(mes)] if str(mes) in c['diferencia_por_mes_M']
                                                 else c['diferencia_por_mes_M'][mes], 2),
                              ic95_M=[round(x, 2) for x in c['bootstrap_clientes']['ic95_por_mes_M'].get(str(mes), [0.0, 0.0])],
                              auc_limpia=round(fl['auc'], 4) if fl else None, auc_rota=round(fr['auc'], 4) if fr else None,
                              baja2_estimulados_limpia=fl['baja2_estimulados'] if fl else 0,
                              baja2_estimulados_rota=fr['baja2_estimulados'] if fr else 0))
        resumen[papel] = dict(estrategia=est, meses=meses, diferencia_promedio_M=round(c['diferencia_promedio_M'], 2),
                              ic95_promedio_M=[round(x, 2) for x in c['bootstrap_clientes']['ic95_promedio_M']],
                              meses_sin_publicar=c['meses_sin_publicacion_candidata'])
    escribir_json(AQUI / 'resultados' / 'costo_meses_rotos.json', dict(
        base_limpia=str(limpia), corrida_rota=str(p['runtime']), estrategias=resumen,
        nota='Diferencia = rota - limpia, en millones. Intervalo: bootstrap pareado de clientes (95 %), '
             'sin la variación de un mes a otro. Un mes sin publicar cuenta como ganancia 0.'))
    for papel, s in resumen.items():
        print(f'\n{papel} ({s["estrategia"]})')
        print(f'{"mes":>7} {"limpia M":>9} {"rota M":>8} {"diferencia M":>13} {"IC 95 % M":>18} {"AUC limpia":>11} {"AUC rota":>9}')
        for m in s['meses']:
            print(f'{m["mes"]:>7} {m["limpia_M"]:>9.2f} {m["rota_M"]:>8.2f} {m["diferencia_M"]:>13.2f} '
                  f'{"[" + format(m["ic95_M"][0], ".2f") + " ; " + format(m["ic95_M"][1], ".2f") + "]":>18} '
                  f'{m["auc_limpia"] or 0:>11.4f} {m["auc_rota"] or 0:>9.4f}')
        print(f'promedio por mes: {s["diferencia_promedio_M"]:+.2f} M  IC 95 % {s["ic95_promedio_M"]}')


if __name__ == '__main__':
    main()
