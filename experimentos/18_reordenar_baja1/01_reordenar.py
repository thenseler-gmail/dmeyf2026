"""Etapa 18: reordenar el puntaje oficial con un segundo modelo, BAJA+2 contra BAJA+1.

Entre los 4.500 clientes que hoy reciben el estímulo hay más BAJA+1 que BAJA+2:
el modelo oficial (tp_main_optuna27, reentrenado cada mes) entrena BAJA+1 y
BAJA+2 como positivos, con peso 1 y 3, y pone arriba a los que se van pronto sin
distinguir el mes. Este script, sin tocar el modelo oficial (todo fijado antes
de medir):
  1. para cada mes t, entrena un segundo modelo solo con los clientes que se
     fueron (BAJA+1 = 0, BAJA+2 = 1) de los mismos meses del refresco, t-5 a t-2,
     con las 152 columnas crudas del mes y su cambio contra el mes anterior;
     hiperparámetros fijos, tres semillas de producción promediadas;
  2. combina: s / (1 - s) * q / (1 + 2q), con s el puntaje oficial publicado y q
     la probabilidad de BAJA+2 entre los que se van; así ordena por BAJA+2
     contra el resto, sin ningún número para elegir;
  3. envía a los 4.500 de mayor puntaje combinado (empates: por el oficial);
  4. compara contra los 4.500 publicados: ganancia por mes, bootstrap pareado de
     clientes, y la ganancia esperada 75 % escenario roto y 25 % limpio.
Informa además, sin que decida: BAJA+1, BAJA+2 y CONTINUA entre los enviados,
antes y después; cuántos envíos cambian; el AUC del segundo modelo para separar
BAJA+2 de BAJA+1 entre los que se van en cada mes; el tiempo.

Controles: la oficial recalculada da lo publicado en la etapa 12; la clase que
arma el pipeline con la presencia en los dos meses siguientes coincide con la de
base_2019.parquet en los meses de entrenamiento; con q constante, los envíos son
los 4.500 publicados; ningún mes de entrenamiento pasa de t-2.

Uso (desde la raíz del repo; unos minutos en la Mac). --runs es la carpeta runs/
del clon que tiene las corridas de la etapa 12 y runs/fuente_main (no está en git):
  <python> experimentos/18_reordenar_baja1/01_reordenar.py --runs /ruta/a/dmeyf2026/runs
"""
import argparse
import importlib.util
import json
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
BANCO = AQUI.parent / '01_banco_2019'
ETAPA_12 = AQUI.parent / '12_integrar_guardia'
REPO = AQUI.parents[1]
sys.path.insert(0, str(BANCO))
sys.path.insert(0, str(REPO / 'src'))
from comun import escribir_json, parametros  # noqa: E402
from churn_pipeline.refresh import labels, production_seeds, shift_month, window  # noqa: E402

spec = importlib.util.spec_from_file_location('evaluar_banco', BANCO / 'evaluar_banco.py')
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)

OFICIAL = 'tp_main_optuna27'
PESOS = dict(rota=0.75, limpia=0.25)
CARPETAS = dict(rota='banco_2019_roto_guardia', limpia='banco_2019_limpio_guardia')
VENTANA = 4           # los meses del refresco: t-5 a t-2
SEMILLAS = 3          # las tres primeras de producción, como el refresco
RONDAS = 300
PARAMS = dict(objective='binary', num_leaves=15, min_data_in_leaf=50, learning_rate=0.05,
              feature_fraction=0.5, bagging_fraction=0.8, bagging_freq=1,
              deterministic=True, force_col_wise=True, num_threads=8, verbose=-1)


def columnas_crudas(db, meses):
    """{mes: (ids ordenados, matriz float32)} de core.clientes_mes y los nombres."""
    import numpy as np
    nombres = [c[0] for c in db.execute('DESCRIBE core.clientes_mes').fetchall()
               if c[0] not in ('foto_mes', 'numero_de_cliente')]
    out = {}
    for m in meses:
        df = db.execute(f'''SELECT numero_de_cliente, {", ".join(f'"{c}"' for c in nombres)}
            FROM core.clientes_mes WHERE foto_mes = ? ORDER BY numero_de_cliente''', [m]).fetchnumpy()
        ids = df['numero_de_cliente'].astype(np.int64)
        # fetchnumpy devuelve los NULL enmascarados: pasan a vacío (NaN), no al valor de relleno.
        X = np.column_stack([np.ma.asarray(df[c], dtype=np.float64).filled(np.nan).astype(np.float32)
                             for c in nombres])
        out[m] = (ids, X)
    return out, nombres


def con_cambio(crudas, mes):
    """Columnas del mes y su cambio contra el mes anterior (vacío si el cliente no estaba)."""
    import numpy as np
    ids, X = crudas[mes]
    ids_a, X_a = crudas[shift_month(mes, -1)]
    pos = np.searchsorted(ids_a, ids)
    pos = np.clip(pos, 0, len(ids_a) - 1)
    estaba = ids_a[pos] == ids
    anterior = np.full_like(X, np.nan)
    anterior[estaba] = X_a[pos[estaba]]
    return ids, np.hstack([X, X - anterior])


def segundo_modelo(db, crudas, mes, problemas):
    """Entrena con los BAJA+1 y BAJA+2 de t-5 a t-2 y devuelve q para los clientes de `mes`."""
    import lightgbm as lgb
    import numpy as np
    meses = window(mes, VENTANA)
    if max(meses) > shift_month(mes, -2):
        problemas.append(f'{mes}: entrena con un mes posterior a t-2')
    Xs, ys = [], []
    for m in meses:
        ids, X = con_cambio(crudas, m)
        clase = labels(db, m, ids)
        se_va = clase != 'CONTINUA'
        Xs.append(X[se_va])
        ys.append((clase[se_va] == 'BAJA+2').astype(np.int8))
    X, y = np.vstack(Xs), np.concatenate(ys)
    ids_t, X_t = con_cambio(crudas, mes)
    t0 = time.perf_counter()
    q = np.zeros(len(ids_t))
    for semilla in production_seeds()[:SEMILLAS]:
        booster = lgb.train(dict(PARAMS, seed=semilla), lgb.Dataset(X, label=y), num_boost_round=RONDAS)
        q += booster.predict(X_t) / SEMILLAS
    return ids_t, q, dict(meses=meses, filas=int(len(y)), baja2=int(y.sum()), baja1=int(len(y) - y.sum()),
                          segundos=round(time.perf_counter() - t0, 2))


def ternaria(p, meses):
    import duckdb
    parquet = p['fuente_bloques'] / 'data' / 'base_2019.parquet'
    df = duckdb.connect().execute(
        f"SELECT foto_mes, numero_de_cliente, clase_ternaria FROM read_parquet(?) "
        f"WHERE foto_mes IN ({','.join(str(int(m)) for m in meses)}) AND foto_mes <= {int(p['ultimo_mes_con_clase'])}",
        [str(parquet)]).fetchdf()
    return {int(m): dict(zip(g.numero_de_cliente.astype('int64'), g.clase_ternaria)) for m, g in df.groupby('foto_mes')}


def ganancia_cliente(y, enviar, acierto, otro):
    import numpy as np
    return np.where(enviar.astype(bool), np.where(y == 1, acierto, otro), 0.0)


def enviar_top(puntaje, desempate, n):
    import numpy as np
    orden = np.lexsort((np.arange(len(puntaje)), -desempate, -puntaje))[:n]
    env = np.zeros(len(puntaje), dtype=np.int8)
    env[orden] = 1
    return env


def mezcla(clase, enviar):
    import numpy as np
    c = clase[enviar.astype(bool)]
    return {k: int((c == k).sum()) for k in ('BAJA+2', 'BAJA+1', 'CONTINUA')}


def escenario(runtime, p, acierto, otro, publicado):
    import duckdb
    import numpy as np
    pub, oficial, _ = ev.publicado(runtime)
    meses_n = list(p['meses_nuevos'])
    entrenamiento = sorted({m for t in meses_n for m in window(t, VENTANA)})
    tern = ternaria(p, entrenamiento + meses_n)
    db = duckdb.connect(str(runtime / 'state' / 'churn.duckdb'), read_only=True)
    problemas, meses, dif = [], {}, {}
    try:
        crudas, nombres = columnas_crudas(db, [shift_month(min(entrenamiento), -1)] + entrenamiento
                                          + [m for m in meses_n if m not in entrenamiento])
        # Control: la clase del pipeline (presencia en los dos meses siguientes) es la del banco.
        for m in entrenamiento:
            ids = crudas[m][0]
            distintos = int(sum(c != tern[m].get(int(k)) for k, c in zip(ids, labels(db, m, ids))))
            if distintos:
                problemas.append(f'{m}: {distintos} clientes con otra clase que base_2019.parquet')
        for mes in meses_n:
            if oficial.get(mes) != OFICIAL:
                problemas.append(f'{mes}: la oficial publicada no es {OFICIAL}')
            ids, s, env_o = pub[(mes, OFICIAL)]
            ids_t, q, info = segundo_modelo(db, crudas, mes, problemas)
            if not np.array_equal(ids, ids_t):
                problemas.append(f'{mes}: los clientes publicados no son los de core.clientes_mes')
                continue
            clase = np.array([tern[mes].get(int(k), 'SIN_CLASE') for k in ids])
            if (clase == 'SIN_CLASE').any():
                problemas.append(f'{mes}: {int((clase == "SIN_CLASE").sum())} clientes sin clase')
            y = (clase == 'BAJA+2').astype(np.int8)
            n = int(env_o.sum())
            odds = s / (1 - s)
            if not np.array_equal(enviar_top(odds * 0.5 / 2.0, s, n), env_o):
                problemas.append(f'{mes}: con q constante los envíos no son los publicados')
            combinado = odds * q / (1 + 2 * q)
            env_c = enviar_top(combinado, s, n)
            m_o, m_c = ev.metricas(y, s, env_o, acierto, otro), ev.metricas(y, combinado, env_c, acierto, otro)
            if m_o['ganancia'] != publicado[str(mes)]:
                problemas.append(f'{mes}: oficial recalculada {m_o["ganancia"]} contra publicada {publicado[str(mes)]}')
            se_va = clase != 'CONTINUA'
            dif[mes] = ganancia_cliente(y, env_c, acierto, otro) - ganancia_cliente(y, env_o, acierto, otro)
            meses[str(mes)] = dict(
                oficial={k: m_o[k] for k in ('ganancia', 'envios', 'baja2_estimulados', 'auc')},
                reordenado={k: m_c[k] for k in ('ganancia', 'envios', 'baja2_estimulados', 'auc')},
                diferencia_M=round((m_c['ganancia'] - m_o['ganancia']) / 1e6, 2),
                enviados_oficial=mezcla(clase, env_o), enviados_reordenado=mezcla(clase, env_c),
                envios_que_cambian=int(n - (env_c.astype(bool) & env_o.astype(bool)).sum()),
                auc_segundo_modelo_entre_los_que_se_van=round(ev.auc(y[se_va], q[se_va]), 4),
                segundo_modelo=info)
    finally:
        db.close()
    reps = ev.bootstrap_pareado(dif)
    media = np.mean([reps[m] for m in sorted(reps)], axis=0) / 1e6
    out = dict(problemas=problemas, columnas=len(nombres) * 2, meses=meses,
               diferencia_media_M=round(float(np.mean([meses[str(m)]['diferencia_M'] for m in meses_n])), 2)
               if len(meses) == len(meses_n) else None,
               ic95_M=[round(float(np.percentile(media, 2.5)), 2), round(float(np.percentile(media, 97.5)), 2)])
    return out, media


def main():
    import numpy as np
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--runs', type=Path, default=REPO / 'runs',
                    help='carpeta runs/ con vm_c2-integrar-guardia/ y fuente_main/ (por defecto, la de este repo)')
    ap.add_argument('--salida', type=Path, default=AQUI / 'resultados' / 'reordenar.json')
    a = ap.parse_args()
    runs = a.runs.resolve()
    acierto, otro = ev.cargar_economia()
    esp12 = json.loads((ETAPA_12 / 'esperado.json').read_text(encoding='utf-8'))
    vm12 = json.loads((ETAPA_12 / 'resultados' / 'verificacion_vm.json').read_text(encoding='utf-8'))
    salida = dict(pesos=PESOS, estrategia=OFICIAL,
                  segundo_modelo=dict(objetivo='BAJA+2 (1) contra BAJA+1 (0), solo los que se van',
                                      meses='t-5 a t-2', columnas='152 crudas del mes y su cambio contra el anterior',
                                      params=PARAMS, rondas=RONDAS, semillas=production_seeds()[:SEMILLAS]),
                  combinacion='s / (1 - s) * q / (1 + 2q)', envios='los mismos 4.500', escenarios={})
    reps = {}
    for nombre, carpeta in CARPETAS.items():
        runtime = runs / 'vm_c2-integrar-guardia' / 'runs' / carpeta
        if not (runtime / 'state' / 'churn.duckdb').is_file():
            raise SystemExit(f'No está la corrida de la etapa 12: {runtime}')
        p = parametros(ETAPA_12 / f'parametros_{nombre}.json')
        p['fuente_bloques'] = runs / 'fuente_main'
        publicado = {m: round(x['ganancia_guardia_M'] * 1e6)
                     for m, x in vm12['escenarios'][nombre]['estrategias'][OFICIAL].items()}
        assert publicado == esp12['escenarios'][nombre]['ganancia_oficial']
        t0 = time.perf_counter()
        salida['escenarios'][nombre], reps[nombre] = escenario(runtime, p, acierto, otro, publicado)
        salida['escenarios'][nombre]['segundos'] = round(time.perf_counter() - t0, 1)
    esperada = sum(PESOS[n] * reps[n] for n in PESOS)
    salida['ok'] = not any(salida['escenarios'][n]['problemas'] for n in PESOS)
    if salida['ok']:
        salida['ganancia_esperada_M'] = round(sum(PESOS[n] * salida['escenarios'][n]['diferencia_media_M'] for n in PESOS), 2)
        salida['ganancia_esperada_ic95_M'] = [round(float(np.percentile(esperada, 2.5)), 2),
                                              round(float(np.percentile(esperada, 97.5)), 2)]
    escribir_json(a.salida, salida)
    print(json.dumps(salida, indent=2, ensure_ascii=False))
    return 0 if salida['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
