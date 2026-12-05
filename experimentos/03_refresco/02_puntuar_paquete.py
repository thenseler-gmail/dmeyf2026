"""Paso 3 de la etapa 03: los dos controles, puntuados fuera del pipeline.

Calcula las columnas de cada mes nuevo desde la base de la corrida del banco (el
mismo lector y la misma adaptación del borde que evaluar_banco.py) y puntúa
paquetes con la política del pipeline: los 4.500 de mayor probabilidad (promedio
de las semillas); si empatan, el número de cliente menor.

  1. Verificación del camino: el paquete estático puntuado acá tiene que dar
     exactamente lo que publicó el pipeline en la misma corrida (estrategia de
     comparación). Si no, los controles no valen y el script corta.
  2. Control de las 90 columnas: refresco sin90 − estático sin90 por mes
     (en 201908 son el mismo paquete), al lado de la diferencia principal
     publicada (refresco − estático). No decide el merge.
  3. Control de los 268,95 M: el ensamble 201903-07 en 201909, contra el ensayo
     de imputación (docs/RESULTADO_RIDGE_2019.md:7).

Ejemplo (desde dmeyf2026/):
  .venv/bin/python experimentos/03_refresco/02_puntuar_paquete.py
"""
import argparse
import json

import numpy as np

from comun_refresco import AQUI, cargar, escribir_json, modulo, paquetes

ENVIOS = 4500


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--parametros')
    ap.add_argument('--prueba', action='store_true', help='Usa los paquetes de prueba')
    a = ap.parse_args()
    p = cargar(a.parametros)
    ev = modulo('evaluar_banco', 'evaluar_banco.py')
    modulo('banco', '03_banco.py').parche_borde()
    import lightgbm as lgb
    acierto, otro = ev.cargar_economia()
    runtime, meses = p['runtime'], p['meses_nuevos']
    lista = {q['id']: q for q in paquetes(p, prueba=a.prueba)}
    pre = 'prueba-' if a.prueba else ''
    instalado = runtime / 'artifacts' / 'models' / 'releases'

    def carpeta(rid):
        return instalado / rid if (instalado / rid).exists() else p['releases'] / rid

    def predecir(rid, X):
        m = json.loads((carpeta(rid) / 'manifest.json').read_text())
        return np.mean([lgb.Booster(model_file=str(carpeta(rid) / e['file'])).predict(X, num_threads=p['hilos'])
                        for e in m['models']], axis=0), m

    pub, _, release = ev.publicado(runtime)
    y_mes = ev.clase(p, meses)
    filas, verif = [], []
    for mes in meses:
        ids, X = ev.columnas_mes(runtime, p, mes)
        orden = np.argsort(ids, kind='stable'); ids, X = ids[orden], X[orden]
        y = np.array([y_mes[mes][i] for i in ids], dtype=np.int8)

        def medir(nombre, rid):
            prob, m = predecir(rid, X)
            enviar = np.zeros(len(prob), dtype=np.int8)
            enviar[np.lexsort((np.arange(len(prob)), -prob))[:ENVIOS]] = 1
            r = ev.metricas(y, prob, enviar, acierto, otro)
            r.update(mes=mes, que=nombre, paquete=rid, semillas=len(m['models']), meses_entrenamiento=m['training_months'])
            filas.append(r)
            return r, prob

        # 1. El camino fuera del pipeline reproduce lo publicado.
        est = p['estrategia_estatico']
        r, prob = medir('estatico_20', release[(mes, est)])
        ids_pub, prob_pub, _ = pub[(mes, est)]
        dif = float(np.abs(prob - prob_pub).max()) if np.array_equal(ids_pub, ids) else float('inf')
        g_pub = ev.metricas(y, prob_pub, pub[(mes, est)][2], acierto, otro)['ganancia']
        verif.append(dict(mes=mes, max_dif_probabilidad=dif, ganancia_fuera=r['ganancia'], ganancia_publicada=g_pub))
        if dif > 1e-9 or r['ganancia'] != g_pub:
            raise SystemExit(f'{mes}: puntuar fuera del pipeline no reproduce lo publicado (dif. {dif:.3g}); los controles no valen')

        # 2. Control de las 90 columnas.
        medir('estatico_sin90', f'{pre}sin90-estatico')
        if mes != meses[0]:
            medir('refresco_sin90', f'{pre}sin90-refresco-{mes}')

        # 3. Control de los 268,95 M.
        c = p['control_268']
        if mes == c['mes']:
            medir('control_268', f'{pre}control-268-201903-07')

    g = {(f['mes'], f['que']): f['ganancia'] / 1e6 for f in filas}
    principal = {}
    for mes in meses:
        ref = pub.get((mes, p['estrategia_refresco']))
        if ref is not None:
            principal[mes] = (ev.metricas(np.array([y_mes[mes][i] for i in ref[0]], dtype=np.int8), ref[1], ref[2],
                                          acierto, otro)['ganancia'] / 1e6 - g[(mes, 'estatico_20')])
    control90 = {mes: g.get((mes, 'refresco_sin90'), g[(mes, 'estatico_sin90')]) - g[(mes, 'estatico_sin90')] for mes in meses}
    c = p['control_268']
    f268 = next((f for f in filas if f['que'] == 'control_268'), None)
    res = dict(
        verificacion_camino=verif,
        control_90=dict(diferencia_por_mes_M=control90, promedio_M=float(np.mean(list(control90.values()))),
                        principal_publicada_por_mes_M=principal,
                        principal_promedio_M=float(np.mean(list(principal.values()))) if principal else None,
                        nota='Refresco sin90 − estático sin90 (las dos puntas con las 90 columnas vacías). No decide el merge.'),
        control_268=None if f268 is None else dict(
            ganancia=f268['ganancia'], esperada=c['ganancia'], diferencia=f268['ganancia'] - c['ganancia'],
            auc=f268['auc'], auc_esperada=c['auc'], semillas=f268['semillas'],
            ok=abs(f268['ganancia'] - c['ganancia']) <= c['tolerancia']),
        filas=filas)
    escribir_json(AQUI / 'resultados' / ('controles_prueba.json' if a.prueba else 'controles.json'), res)
    print(json.dumps({k: v for k, v in res.items() if k != 'filas'}, ensure_ascii=False, indent=2))
    if f268 is not None and not res['control_268']['ok'] and not a.prueba:
        raise SystemExit('El control de los 268,95 M no da: no hay veredicto hasta explicarlo')


if __name__ == '__main__':
    main()
