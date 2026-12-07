"""Etapa 27, paso 3: cuánto gana el modelo entrenado con roturas contra control_sin90, sin volver a correr el banco.

La oficial no cambia, así que alcanza con puntuar la estrategia de comparación. Para cada escenario
(rota, limpia) usa la corrida del banco de la etapa 26 (lo que hace hoy tp3-pipeline: guardia con
familias y límite de antigüedad), y en cada mes nuevo (201908-10):
  1. rearma las 1.653 columnas del mes desde la base de la corrida, con el lector del pipeline y la
     adaptación del borde (evaluar_banco.columnas_mes). La base guarda el mes como quedó después de
     la guardia: son las mismas columnas que puntuó control_sin90;
  2. control: el promedio de las semillas de sin90-estatico (el paquete instalado en la corrida)
     tiene que reproducir lo que publicó control_sin90 (tolerancia de evaluar_banco.py, 1e-9).
     Si no, corta: la medición no compararía lo mismo;
  3. puntúa cada modelo nuevo (promedio de sus 3 semillas) y envía a los mismos N clientes que
     envió control_sin90 ese mes (los N de puntaje más alto; empate, orden estable);
  4. ganancia con la clase de 2019 (base_2019.parquet) y config/evaluation_main.json.
Por escenario y modelo: diferencia por mes y promedio (M), bootstrap pareado de clientes (el de
evaluar_banco.py), AUC, media de la banda 3.000-6.000 envíos y semillas a favor (cada semilla del
modelo nuevo contra la misma semilla de sin90-estatico: las dos usan las 3 primeras de producción).
Cada modelo tiene que estar entrenado con clase hasta 201906 (t-2 de 201908).

Con --combinar junta los dos escenarios con el peso fijado antes de medir (75 % rota, 25 % limpia)
e intervalo aproximado como en las etapas 09 a 26 (los dos bootstrap como independientes).

Uso (desde la raíz del repo):
  PYTHONPATH=src .venv/bin/python experimentos/27_modelo_roturas/03_medir.py --escenario rota \\
      --modelo sin_solapamiento=runs/27_roturas/releases/roturas-banco-sinsolap-201903-06-v1 \\
      --modelo libre=runs/27_roturas/releases/roturas-banco-libre-201903-06-v1
  ... --escenario limpia (los mismos --modelo)
  ... --combinar
  ... --escenario limpia --meses 201910 --solo-control   # prueba: tiempo, memoria y control de una tabla
"""
import argparse
import json
import math
import time
from pathlib import Path

from comun27 import AQUI, FUENTE, REPO, banco, escribir_json, evaluador

PESO = dict(rota=0.75, limpia=0.25)
CORRIDA = dict(rota='banco_2019_roto_antiguedad', limpia='banco_2019_limpio_antiguedad')
MESES = [201908, 201909, 201910]
CONTROL = 'control_sin90'
OFICIAL_DE_LA_MEDICION = 'sin_solapamiento'


def predecir(carpeta, X, hilos):
    import lightgbm as lgb
    m = json.loads((Path(carpeta) / 'manifest.json').read_text(encoding='utf-8'))
    preds = {e['seed']: lgb.Booster(model_file=str(Path(carpeta) / e['file'])).predict(X, num_threads=hilos)
             for e in m['models']}
    return m, preds


def enviar_top(score, n):
    import numpy as np
    mask = np.zeros(len(score), dtype=bool)
    mask[np.lexsort((np.arange(len(score)), -score))[:n]] = True
    return mask


def medir(a):
    import numpy as np
    ev, b = evaluador(), banco()
    b.parche_borde()
    acierto, otro = ev.cargar_economia()
    runtime = (a.bancos / CORRIDA[a.escenario]).resolve()
    p = dict(fuente_bloques=a.fuente.resolve(), ultimo_mes_con_clase=201910, hilos=a.hilos)
    pub, oficial, release = ev.publicado(runtime)
    meses = a.meses or MESES
    y_mes = ev.clase(p, meses)
    modelos = dict(x.split('=', 1) for x in a.modelo)
    filas, controles, dif, semillas = [], [], {k: {} for k in modelos}, {k: [] for k in modelos}
    for nombre, carpeta in modelos.items():
        m = json.loads((Path(carpeta) / 'manifest.json').read_text(encoding='utf-8'))
        if max(m['training_months']) > 201906:
            raise SystemExit(f'{nombre} ({m["release_id"]}) usa clase posterior a t-2 de 201908')
    for mes in meses:
        ids, prob, env = pub[(mes, CONTROL)]
        t = time.monotonic()
        ids_x, X = ev.columnas_mes(runtime, p, mes)
        t_columnas = time.monotonic() - t
        if not np.array_equal(ids_x, ids):
            raise SystemExit(f'{mes}: clientes distintos entre lo publicado y lo rearmado')
        ctrl = ev.puntuar_por_semilla(X, runtime, p, release[(mes, CONTROL)])
        prom = np.mean(np.vstack(list(ctrl.values())), axis=0)
        dmax = float(np.abs(prom - prob).max())
        controles.append(dict(mes=mes, release=release[(mes, CONTROL)], max_dif_promedio_vs_publicado=dmax,
                              segundos_columnas=round(t_columnas, 1), filas=int(len(ids))))
        print(f'{a.escenario} {mes}: columnas en {t_columnas:.0f} s; control {CONTROL} dif. máx. {dmax:.3g}', flush=True)
        if dmax > ev.TOLERANCIA_PROMEDIO:
            raise SystemExit(f'{mes}: sin90-estatico no reproduce lo publicado por {CONTROL}; la medición no sirve')
        mapa = y_mes[mes]
        y = np.array([mapa[i] for i in ids], dtype=np.int8)
        n = int(env.sum())
        g_ctrl = np.where(env.astype(bool), np.where(y == 1, acierto, otro), 0.0)
        base = ev.metricas(y, prob, env, acierto, otro)
        filas.append(dict(base, mes=mes, modelo=CONTROL, release=release[(mes, CONTROL)]))
        if a.solo_control:
            continue
        g_ctrl_semilla = {s: ev.ganancia_top(y, v, n, acierto, otro) for s, v in ctrl.items()}
        for nombre, carpeta in modelos.items():
            man, preds = predecir(carpeta, X, a.hilos)
            score = np.mean(np.vstack(list(preds.values())), axis=0)
            envio = enviar_top(score, n)
            r = ev.metricas(y, score, envio, acierto, otro)
            filas.append(dict(r, mes=mes, modelo=nombre, release=man['release_id'],
                              diferencia_M=round((r['ganancia'] - base['ganancia']) / 1e6, 4)))
            dif[nombre][mes] = np.where(envio, np.where(y == 1, acierto, otro), 0.0) - g_ctrl
            for s, v in preds.items():
                semillas[nombre].append(dict(mes=mes, semilla=int(s), ganancia=ev.ganancia_top(y, v, n, acierto, otro),
                                             ganancia_control=g_ctrl_semilla.get(s)))
            print(f'    {nombre}: {r["ganancia"] / 1e6:.2f} M contra {base["ganancia"] / 1e6:.2f} M '
                  f'({(r["ganancia"] - base["ganancia"]) / 1e6:+.2f}); AUC {r["auc"]:.4f} contra {base["auc"]:.4f}', flush=True)
        del X
    salida = dict(escenario=a.escenario, corrida=str(runtime), meses=meses, controles=controles, por_mes=filas,
                  modelos={k: str(Path(v).resolve()) for k, v in modelos.items()})
    if not a.solo_control:
        q = lambda x: [round(float(np.quantile(x, 0.025)), 3), round(float(np.quantile(x, 0.975)), 3)]
        resumen = {}
        for nombre in modelos:
            reps = ev.bootstrap_pareado(dif[nombre])
            total = sum(reps[m] for m in meses) / (len(meses) * 1e6)
            por_mes = {m: round(float(dif[nombre][m].sum()) / 1e6, 4) for m in meses}
            pares = {}
            for r in semillas[nombre]:
                if r['ganancia_control'] is not None:
                    pares.setdefault(r['semilla'], []).append((r['ganancia'] - r['ganancia_control']) / 1e6)
            medias = {s: float(np.mean(v)) for s, v in pares.items() if len(v) == len(meses)}
            resumen[nombre] = dict(diferencia_por_mes_M=por_mes, diferencia_promedio_M=round(float(np.mean(list(por_mes.values()))), 4),
                                   ic95_por_mes_M={m: q(reps[m] / 1e6) for m in meses}, ic95_promedio_M=q(total),
                                   replicas_a_favor=round(float((total > 0).mean()), 3),
                                   semillas=dict(pareadas=len(medias), a_favor=sum(v > 0 for v in medias.values()),
                                                 diferencia_por_semilla_M={str(s): round(v, 4) for s, v in medias.items()}))
        salida['resumen'] = resumen
        salida['nota'] = ('Diferencia = modelo nuevo - control_sin90, en M por mes, con los mismos envíos que publicó control_sin90. '
                          'Bootstrap pareado de clientes dentro de cada mes, sin la variación entre meses.')
    nombre_salida = f'medicion_{a.escenario}' + ('_control' if a.solo_control else '') + '.json'
    escribir_json(a.salida / nombre_salida, salida)
    print(f'-> {a.salida / nombre_salida}')


def combinar(a):
    rota = json.loads((a.salida / 'medicion_rota.json').read_text(encoding='utf-8'))
    limpia = json.loads((a.salida / 'medicion_limpia.json').read_text(encoding='utf-8'))
    if rota['modelos'].keys() != limpia['modelos'].keys():
        raise SystemExit('Los dos escenarios no midieron los mismos modelos')
    de = lambda ic: (ic[1] - ic[0]) / 3.92
    out = {}
    for nombre in rota['modelos']:
        r, l = rota['resumen'][nombre], limpia['resumen'][nombre]
        centro = PESO['rota'] * r['diferencia_promedio_M'] + PESO['limpia'] * l['diferencia_promedio_M']
        sd = math.hypot(PESO['rota'] * de(r['ic95_promedio_M']), PESO['limpia'] * de(l['ic95_promedio_M']))
        out[nombre] = dict(
            esperada_promedio_M=round(centro, 2), ic95_aproximado_M=[round(centro - 1.96 * sd, 2), round(centro + 1.96 * sd, 2)],
            por_mes_M={m: round(PESO['rota'] * r['diferencia_por_mes_M'][m] + PESO['limpia'] * l['diferencia_por_mes_M'][m], 2)
                       for m in r['diferencia_por_mes_M']},
            rota=dict(promedio_M=r['diferencia_promedio_M'], ic95_M=r['ic95_promedio_M'], por_mes_M=r['diferencia_por_mes_M'],
                      semillas_a_favor=f"{r['semillas']['a_favor']}/{r['semillas']['pareadas']}"),
            limpia=dict(promedio_M=l['diferencia_promedio_M'], ic95_M=l['ic95_promedio_M'], por_mes_M=l['diferencia_por_mes_M'],
                        semillas_a_favor=f"{l['semillas']['a_favor']}/{l['semillas']['pareadas']}"))
    salida = dict(peso=PESO, contra=CONTROL, numero_oficial=OFICIAL_DE_LA_MEDICION, modelos=out,
                  controles=dict(rota=rota['controles'], limpia=limpia['controles']),
                  nota='Esperada = 0,75 x rota + 0,25 x limpia, en M por mes, modelo nuevo - control_sin90. '
                       'El número oficial es el modelo que nunca vio romperse las columnas del banco (cota baja); '
                       'el libre es la cota alta. Intervalo aproximado: los dos bootstrap como independientes.')
    escribir_json(a.salida / 'ganancia_esperada.json', salida)
    for nombre, x in out.items():
        print(f'{nombre}: esperada {x["esperada_promedio_M"]:+.2f} M por mes {x["ic95_aproximado_M"]}; '
              f'rota {x["rota"]["promedio_M"]:+.2f}, limpia {x["limpia"]["promedio_M"]:+.2f}')
    print(f'-> {a.salida / "ganancia_esperada.json"}')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--escenario', choices=sorted(CORRIDA))
    ap.add_argument('--combinar', action='store_true')
    ap.add_argument('--modelo', action='append', default=[], metavar='NOMBRE=CARPETA')
    ap.add_argument('--bancos', type=Path, default=REPO / 'runs', help='Carpeta con las corridas de la etapa 26')
    ap.add_argument('--fuente', type=Path, default=FUENTE)
    ap.add_argument('--hilos', type=int, default=8)
    ap.add_argument('--meses', type=int, nargs='+')
    ap.add_argument('--solo-control', action='store_true', help='Solo rearmar y controlar control_sin90 (prueba)')
    ap.add_argument('--salida', type=Path, default=AQUI / 'resultados')
    a = ap.parse_args()
    if a.combinar:
        return combinar(a)
    if not a.escenario:
        ap.error('Falta --escenario (o --combinar)')
    if not a.solo_control and OFICIAL_DE_LA_MEDICION not in dict(x.split('=', 1) for x in a.modelo):
        ap.error(f'Falta --modelo {OFICIAL_DE_LA_MEDICION}=<carpeta>: es el número oficial de la medición')
    medir(a)


if __name__ == '__main__':
    main()
