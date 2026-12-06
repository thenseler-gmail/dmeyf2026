"""Etapa 13: recomendar con el promedio de los rankings de los dos puntajes.

Cada mes el pipeline puntúa a todos los clientes con dos modelos: la oficial
(tp_main_optuna27, reentrenada cada mes) y la de comparación (control_sin90,
estática y sin las 90 columnas de toda la historia). Este script, sin entrenar
nada, lee de la base de cada corrida los dos puntajes publicados por cliente y:
  1. pasa cada puntaje a su posición relativa dentro del mes (de 0 a 1);
  2. promedia las dos posiciones, 50/50 (fijado antes de medir);
  3. envía a los mismos 4.500 de hoy, los de mayor promedio (empates: por el
     puntaje de la oficial);
  4. compara contra la oficial: ganancia, envíos, bajas estimuladas y AUC por mes,
     con bootstrap pareado de clientes, y la ganancia esperada 75 % escenario roto
     y 25 % limpio (el peso fijado antes de medir en las etapas 09 a 11).

Control: la oficial y control_sin90 recalculadas desde la base tienen que dar lo
que publicó el banco (esperado de la etapa 12).

Uso (desde dmeyf2026/; segundos):
  .venv/bin/python experimentos/13_promedio_puntajes/01_promedio.py
"""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
BANCO = AQUI.parent / '01_banco_2019'
ETAPA_12 = AQUI.parent / '12_integrar_guardia'
REPO = AQUI.parents[1]
sys.path.insert(0, str(BANCO))
from comun import escribir_json, parametros  # noqa: E402

spec = importlib.util.spec_from_file_location('evaluar_banco', BANCO / 'evaluar_banco.py')
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)

OFICIAL, CONTROL, PROMEDIO = 'tp_main_optuna27', 'control_sin90', 'promedio_rankings'
PESOS = dict(rota=0.75, limpia=0.25)
CORRIDAS = dict(rota=REPO / 'runs/vm_c2-integrar-guardia/runs/banco_2019_roto_guardia',
                limpia=REPO / 'runs/vm_c2-integrar-guardia/runs/banco_2019_limpio_guardia')


def posicion(score):
    import pandas as pd
    s = pd.Series(score)
    return (s.rank(method='average') / len(s)).to_numpy()


def ganancia_cliente(y, enviar, acierto, otro):
    import numpy as np
    return np.where(enviar.astype(bool), np.where(y == 1, acierto, otro), 0.0)


def escenario(nombre, runtime, p, acierto, otro, esperado):
    import numpy as np
    pub, oficial, _ = ev.publicado(runtime)
    y_mes = ev.clase(p, p['meses_nuevos'])
    problemas, meses, dif = [], {}, {}
    for mes in p['meses_nuevos']:
        if oficial.get(mes) != OFICIAL:
            problemas.append(f'{mes}: la oficial publicada no es {OFICIAL}')
        ids_o, s_o, env_o = pub[(mes, OFICIAL)]
        ids_c, s_c, env_c = pub[(mes, CONTROL)]
        if not np.array_equal(ids_o, ids_c) or len(np.unique(ids_o)) != len(ids_o):
            problemas.append(f'{mes}: las dos estrategias no puntúan los mismos clientes')
            continue
        y = np.array([y_mes[mes].get(int(k), 0) for k in ids_o], dtype=np.int8)
        faltan = sum(int(k) not in y_mes[mes] for k in ids_o)
        if faltan:
            problemas.append(f'{mes}: {faltan} clientes sin clase')
        n = int(env_o.sum())
        prom = (posicion(s_o) + posicion(s_c)) / 2
        orden = np.lexsort((np.arange(len(prom)), -s_o, -prom))[:n]
        env_p = np.zeros(len(prom), dtype=np.int8)
        env_p[orden] = 1
        m = {OFICIAL: ev.metricas(y, s_o, env_o, acierto, otro),
             CONTROL: ev.metricas(y, s_c, env_c, acierto, otro),
             PROMEDIO: ev.metricas(y, prom, env_p, acierto, otro)}
        for est in (OFICIAL, CONTROL):
            if m[est]['ganancia'] != esperado[est][str(mes)]:
                problemas.append(f'{mes} {est}: recalculada {m[est]["ganancia"]} contra publicada {esperado[est][str(mes)]}')
        dif[mes] = ganancia_cliente(y, env_p, acierto, otro) - ganancia_cliente(y, env_o, acierto, otro)
        meses[str(mes)] = dict(
            {est: {k: m[est][k] for k in ('ganancia', 'envios', 'baja2_estimulados', 'auc')} for est in m},
            diferencia_M=round((m[PROMEDIO]['ganancia'] - m[OFICIAL]['ganancia']) / 1e6, 2),
            envios_en_comun=int((env_p.astype(bool) & env_o.astype(bool)).sum()))
    reps = ev.bootstrap_pareado(dif)
    media = np.mean([reps[m] for m in sorted(reps)], axis=0) / 1e6
    out = dict(problemas=problemas, meses=meses,
               diferencia_media_M=round(float(np.mean([meses[str(m)]['diferencia_M'] for m in p['meses_nuevos']])), 2),
               ic95_M=[round(float(np.percentile(media, 2.5)), 2), round(float(np.percentile(media, 97.5)), 2)])
    return out, media


def main():
    import numpy as np
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--salida', type=Path, default=AQUI / 'resultados' / 'promedio.json')
    a = ap.parse_args()
    acierto, otro = ev.cargar_economia()
    esp12 = json.loads((ETAPA_12 / 'esperado.json').read_text(encoding='utf-8'))
    vm12 = json.loads((ETAPA_12 / 'resultados' / 'verificacion_vm.json').read_text(encoding='utf-8'))
    salida, reps = dict(pesos=PESOS, estrategias=dict(oficial=OFICIAL, control=CONTROL, candidata=PROMEDIO),
                        envios='los mismos de la oficial (4.500)', escenarios={}), {}
    for nombre, runtime in CORRIDAS.items():
        p = parametros(ETAPA_12 / f'parametros_{nombre}.json')
        publicado = {est: {m: round(x['ganancia_guardia_M'] * 1e6) for m, x in vm12['escenarios'][nombre]['estrategias'][est].items()}
                     for est in (OFICIAL, CONTROL)}
        assert publicado[OFICIAL] == {m: v for m, v in esp12['escenarios'][nombre]['ganancia_oficial'].items()}
        salida['escenarios'][nombre], reps[nombre] = escenario(nombre, runtime, p, acierto, otro, publicado)
    esperada = sum(PESOS[n] * reps[n] for n in PESOS)
    salida['ganancia_esperada_M'] = round(sum(PESOS[n] * salida['escenarios'][n]['diferencia_media_M'] for n in PESOS), 2)
    salida['ganancia_esperada_ic95_M'] = [round(float(np.percentile(esperada, 2.5)), 2), round(float(np.percentile(esperada, 97.5)), 2)]
    salida['ok'] = not any(salida['escenarios'][n]['problemas'] for n in PESOS)
    escribir_json(a.salida, salida)
    print(json.dumps(salida, indent=2, ensure_ascii=False))
    return 0 if salida['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
