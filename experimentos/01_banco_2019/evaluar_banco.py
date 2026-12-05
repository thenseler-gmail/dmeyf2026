"""Paso 4 del banco: ganancia de cada corrida y diferencia entre dos estrategias.

Lee lo que el pipeline publicó en cada mes nuevo (probabilidad y enviar por
cliente, de la base del banco) y lo evalúa con la clase de 2019
(base_2019.parquet, hasta 201910). Ganancia con config/evaluation_main.json:
+1.072.500 por BAJA+2 estimulado, -27.500 por cualquier otro estimulado.

Por mes y estrategia informa: clientes, BAJA+2, envíos, BAJA+2 estimulados,
ganancia de lo publicado, AUC, mejor ganancia de la curva (con su cantidad de
envíos, solo como referencia: se ve después) y la media de la banda
3.000–6.000 envíos. Con --por-semilla, además, puntúa cada semilla del paquete
por separado con la misma cantidad de envíos que la estrategia publicó ese mes.

Comparación B − A (lo que decide un merge): --base y --candidata son carpetas
de corridas (pueden ser la misma); --estrategia-base y --estrategia-candidata
eligen la estrategia (por defecto, la oficial de cada corrida).
  - Se exigen todos los meses_nuevos. Un mes sin publicación (el pipeline se
    frenó) cuenta como ganancia 0: sin envíos no hay dinero.
  - Diferencia del ensamble por mes en M y promedio por mes.
  - Precisión: bootstrap pareado de clientes dentro de cada mes sobre la
    diferencia del ensamble (los mismos clientes remuestreados para las dos
    estrategias; las decisiones de envío quedan fijas). No incluye la variación
    de un mes a otro: con 3 meses no se puede estimar.
  - Con --por-semilla, la variación por semilla: solo el azar de la semilla,
    con estos meses y estos clientes. No es la precisión de la diferencia.
  - Segundos agregados por mes (con las estrategias en serie, incluye la
    estrategia de comparación de cada corrida).

Ejemplos (desde dmeyf2026/):
  .venv/bin/python experimentos/01_banco_2019/evaluar_banco.py --runtime runs/vm_c2-banco/runs/banco_2019 --por-semilla
  .venv/bin/python experimentos/01_banco_2019/evaluar_banco.py --por-semilla \\
      --base runs/banco_2019 --estrategia-base tp_main_optuna27 \\
      --candidata runs/banco_2019 --estrategia-candidata banco_control
"""
import argparse
import importlib.util
import json
import math
from pathlib import Path

from comun import AQUI, PLAN_MAIN, REPO, escribir_json, parametros

BANDA = (3000, 6000)
REPLICAS_BOOTSTRAP = 1000
SEMILLA_BOOTSTRAP = 20191001
TOLERANCIA_PROMEDIO = 1e-9


def cargar_economia():
    e = json.loads((REPO / 'config' / 'evaluation_main.json').read_text(encoding='utf-8'))
    return float(e['profit_contact_baja2']), float(e['profit_other_contact'])


def auc(y, s):
    import pandas as pd
    import numpy as np
    r = pd.Series(s).rank(method='average').to_numpy()
    pos = y.astype(bool)
    n1, n0 = int(pos.sum()), int((~pos).sum())
    return float((r[pos].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)) if n1 and n0 else math.nan


def metricas(y, score, enviar, acierto, otro):
    """y: 1 si BAJA+2. Ganancia de lo enviado y curva ordenando por score."""
    import numpy as np
    enviar = enviar.astype(bool)
    hits = int(y[enviar].sum())
    sends = int(enviar.sum())
    orden = np.lexsort((np.arange(len(score)), -score))   # empate: orden estable
    g = np.cumsum(np.where(y[orden] == 1, acierto, otro))
    banda = g[BANDA[0] - 1:BANDA[1]]
    k = int(np.argmax(g))
    return dict(clientes=int(len(y)), baja2=int(y.sum()), envios=sends, baja2_estimulados=hits,
                ganancia=hits * acierto + (sends - hits) * otro, auc=auc(y, score),
                ganancia_max_curva=float(g[k]), envios_max_curva=k + 1,
                ganancia_media_banda=float(banda.mean()))


def ganancia_top(y, score, n, acierto, otro):
    import numpy as np
    orden = np.lexsort((np.arange(len(score)), -score))[:n]
    hits = int(y[orden].sum())
    return hits * acierto + (n - hits) * otro


def clase(p, meses):
    import duckdb
    parquet = p['fuente_bloques'] / 'data' / 'base_2019.parquet'
    q = ("SELECT foto_mes, numero_de_cliente, clase_ternaria FROM read_parquet(?) "
         f"WHERE foto_mes IN ({','.join(str(int(m)) for m in meses)}) AND foto_mes <= {int(p['ultimo_mes_con_clase'])}")
    df = duckdb.connect().execute(q, [str(parquet)]).fetchdf()
    return {int(m): dict(zip(g.numero_de_cliente.astype('int64'), (g.clase_ternaria == 'BAJA+2').astype('int8')))
            for m, g in df.groupby('foto_mes')}


def publicado(runtime):
    """{(mes, estrategia): (ids, probabilidad, enviar)} y la oficial por mes."""
    import duckdb
    import numpy as np
    db = duckdb.connect(str(runtime / 'state' / 'churn.duckdb'), read_only=True)
    try:
        filas = db.execute('''SELECT d.month, d.strategy, d.is_official, b.release_id
            FROM core.delivery_campaigns d JOIN core.campaign_batches c USING (campaign_id)
            JOIN core.score_batches b ON b.score_batch_id = c.score_batch_id ORDER BY 1, 2''').fetchall()
        out, oficial, release = {}, {}, {}
        for mes, est, ofi, rel in filas:
            df = db.execute('''SELECT x.numero_de_cliente, x.probabilidad, x.enviar
                FROM core.campaign_decisions x JOIN core.delivery_campaigns d USING (campaign_id)
                WHERE d.month = ? AND d.strategy = ? ORDER BY 1''', [mes, est]).fetchnumpy()
            out[(int(mes), est)] = (df['numero_de_cliente'].astype(np.int64),
                                    df['probabilidad'].astype(np.float64), df['enviar'].astype(np.int8))
            release[(int(mes), est)] = rel   # un paquete por mes: el refresco cambia de paquete
            if ofi: oficial[int(mes)] = est
        return out, oficial, release
    finally:
        db.close()


def columnas_mes(runtime, p, mes):
    """Las 1.653 columnas del mes con el lector del pipeline (con la adaptación del borde)."""
    import numpy as np
    from churn_pipeline.features import DuckDBFeatureReader, load_plan
    plan = load_plan(PLAN_MAIN)
    reader = DuckDBFeatureReader(runtime / 'state' / 'churn.duckdb', threads=min(p['hilos'], 8), memory_limit_gb=96)
    ids, bloques = [], []
    with reader.rows(mes, plan) as (cursor, summary):
        while True:
            lote = [next(cursor, None) for _ in range(4096)]
            lote = [r for r in lote if r is not None]
            if not lote: break
            ids.extend(r[0] for r in lote)
            bloques.append(np.array([[np.nan if v is None else v for v in r[1:]] for r in lote], dtype=np.float32))
    return np.array(ids, dtype=np.int64), np.vstack(bloques)


def puntuar_por_semilla(X, runtime, p, release_id):
    """Una predicción por semilla del paquete instalado en la corrida."""
    import lightgbm as lgb
    carpeta = runtime / 'artifacts' / 'models' / 'releases' / release_id
    manifest = json.loads((carpeta / 'manifest.json').read_text())
    preds = {}
    for e in manifest['models']:
        preds[e['seed']] = lgb.Booster(model_file=str(carpeta / e['file'])).predict(X, num_threads=min(p['hilos'], 8))
    return preds


def evaluar_corrida(runtime, p, por_semilla, acierto, otro, cache):
    import numpy as np
    pub, oficial, release = publicado(runtime)
    meses = sorted({m for m, _ in pub})
    y_mes = clase(p, meses)
    filas, semillas, controles, por_cliente = [], [], [], {}
    for (mes, est), (ids, prob, env) in sorted(pub.items()):
        if mes not in y_mes:
            continue
        mapa = y_mes[mes]
        faltan = [i for i in ids if i not in mapa]
        if faltan:
            raise ValueError(f'{mes}: {len(faltan)} clientes publicados sin clase en la base de 2019')
        y = np.array([mapa[i] for i in ids], dtype=np.int8)
        m = metricas(y, prob, env, acierto, otro)
        m.update(mes=mes, estrategia=est, oficial=oficial.get(mes) == est, release=release[(mes, est)])
        filas.append(m)
        # Ganancia de cada cliente con lo publicado: la base del bootstrap pareado.
        por_cliente[(mes, est)] = (ids, np.where(env.astype(bool), np.where(y == 1, acierto, otro), 0.0))
        if por_semilla:
            if (str(runtime), mes) not in cache:
                cache[(str(runtime), mes)] = columnas_mes(runtime, p, mes)
            ids_s, X = cache[(str(runtime), mes)]
            preds = puntuar_por_semilla(X, runtime, p, release[(mes, est)])
            if not np.array_equal(ids_s, ids):
                raise ValueError(f'{mes}: clientes distintos entre lo publicado y lo puntuado')
            prom = np.mean(np.vstack(list(preds.values())), axis=0)
            dif = float(np.abs(prom - prob).max())
            controles.append(dict(mes=mes, estrategia=est, max_dif_promedio_vs_publicado=dif))
            if dif > TOLERANCIA_PROMEDIO:
                raise ValueError(f'{mes} {est}: el promedio de las semillas no reproduce lo publicado (dif. {dif:.3g}). '
                                 'La estrategia no usa las columnas nativas de MAIN tal como quedan en la base; '
                                 'la puntuación por semilla no sirve para ella')
            for seed, s in preds.items():
                semillas.append(dict(mes=mes, estrategia=est, semilla=int(seed), envios=m['envios'],
                                     ganancia=ganancia_top(y, s, m['envios'], acierto, otro), auc=auc(y, s)))
    tiempos = {}
    for f in sorted((runtime / 'banco').glob('procesado_*.json')):
        d = json.loads(f.read_text())
        tiempos[int(d['mes'])] = d.get('segundos_copia_a_salida')
        for ev in d.get('evaluaciones_maduras') or []:
            controles.append(dict(mes=ev['month'], evaluacion_del_pipeline=[r['month_gain'] for r in ev['results']]))
    sin_publicacion = [m for m in p['meses_nuevos'] if m not in oficial]
    return dict(runtime=str(runtime), por_mes=filas, por_semilla=semillas, controles=controles,
                segundos_por_mes=tiempos, oficial=oficial, meses_sin_publicacion=sin_publicacion,
                _por_cliente=por_cliente)


def elegir(ruta):
    ruta = Path(ruta)
    ruta = (ruta if ruta.is_absolute() else Path.cwd() / ruta).resolve()
    if not (ruta / 'state' / 'churn.duckdb').exists():
        raise SystemExit(f'No hay una base del banco en {ruta}')
    return ruta


def bootstrap_pareado(dif_por_mes, replicas=REPLICAS_BOOTSTRAP, semilla=SEMILLA_BOOTSTRAP):
    """dif_por_mes: {mes: diferencia de ganancia por cliente (B − A)}.

    Remuestrea clientes con reposición dentro de cada mes, los mismos para las
    dos estrategias. Devuelve las réplicas de la diferencia total de cada mes.
    """
    import numpy as np
    rng = np.random.default_rng(semilla)
    out = {}
    for mes, d in sorted(dif_por_mes.items()):
        n = len(d)
        nz = np.flatnonzero(d)
        if not len(nz):
            out[mes] = np.zeros(replicas)
            continue
        # Equivale a sumar d sobre n clientes sorteados: solo cuentan los que tienen d != 0.
        reps = np.empty(replicas)
        for r in range(replicas):
            veces = np.bincount(rng.integers(0, n, size=n), minlength=n)
            reps[r] = float(veces[nz] @ d[nz])
        out[mes] = reps
    return out


def comparar(ev_a, est_a, ev_b, est_b, p):
    import numpy as np
    meses = list(p['meses_nuevos'])

    def tabla(ev, est):
        out = {}
        for r in ev['por_mes']:
            if (est and r['estrategia'] == est) or (not est and r['oficial']):
                out[r['mes']] = r
        return out

    a, b = tabla(ev_a, est_a), tabla(ev_b, est_b)
    faltan_a, faltan_b = [m for m in meses if m not in a], [m for m in meses if m not in b]
    gan = lambda t, m: t[m]['ganancia'] if m in t else 0.0   # mes sin publicación: ganancia 0
    por_mes = {m: (gan(b, m) - gan(a, m)) / 1e6 for m in meses}
    res = dict(meses=meses, estrategia_base=est_a or 'oficial', estrategia_candidata=est_b or 'oficial',
               meses_sin_publicacion_base=faltan_a, meses_sin_publicacion_candidata=faltan_b,
               diferencia_por_mes_M=por_mes, diferencia_promedio_M=float(np.mean(list(por_mes.values()))))

    # Bootstrap pareado de clientes sobre la diferencia del ensamble.
    dif = {}
    for m in meses:
        ca = ev_a['_por_cliente'].get((m, a[m]['estrategia'])) if m in a else None
        cb = ev_b['_por_cliente'].get((m, b[m]['estrategia'])) if m in b else None
        if ca is None and cb is None:
            continue    # sin publicación en las dos: diferencia 0 sin variación
        if ca is not None and cb is not None and not np.array_equal(ca[0], cb[0]):
            raise ValueError(f'{m}: las dos corridas publicaron clientes distintos; no se pueden parear')
        cero = np.zeros(len((ca or cb)[0]))
        dif[m] = (cb[1] if cb is not None else cero) - (ca[1] if ca is not None else cero)
    reps = bootstrap_pareado(dif)
    total = np.zeros(REPLICAS_BOOTSTRAP)
    for m in meses:
        total += reps.get(m, 0.0)
    total /= len(meses) * 1e6
    q = lambda x: [float(np.quantile(x, 0.025)), float(np.quantile(x, 0.975))]
    res['bootstrap_clientes'] = dict(
        replicas=REPLICAS_BOOTSTRAP, semilla=SEMILLA_BOOTSTRAP,
        ic95_por_mes_M={m: q(reps[m] / 1e6) for m in sorted(reps)},
        ic95_promedio_M=q(total),
        proporcion_replicas_a_favor=float((total > 0).mean()),
        nota='Clientes remuestreados dentro de cada mes, pareados entre estrategias, con las decisiones de envío fijas. '
             'No incluye la variación de un mes a otro.')

    # Variación por semilla: solo el azar de la semilla (no incluye meses ni clientes).
    sa = {(r['mes'], r['semilla']): r['ganancia'] for r in ev_a['por_semilla']
          if r['mes'] in a and r['estrategia'] == a[r['mes']]['estrategia']}
    sb = {(r['mes'], r['semilla']): r['ganancia'] for r in ev_b['por_semilla']
          if r['mes'] in b and r['estrategia'] == b[r['mes']]['estrategia']}
    comunes = sorted({s for (_, s) in sa} & {s for (_, s) in sb})
    if comunes:
        medias = np.array([np.mean([(sb.get((m, s), 0.0) - sa.get((m, s), 0.0)) / 1e6 for m in meses]) for s in comunes])
        sd = float(medias.std(ddof=1)) if len(medias) > 1 else math.nan
        res['variacion_por_semilla'] = dict(
            semillas_pareadas=len(comunes), semillas_a_favor=int((medias > 0).sum()),
            diferencia_media_semillas_M=float(medias.mean()),
            rango_95_M=[float(medias.mean() - 1.96 * sd / math.sqrt(len(medias))),
                        float(medias.mean() + 1.96 * sd / math.sqrt(len(medias)))] if len(medias) > 1 else None,
            nota='Solo el azar de la semilla, con estos meses y estos clientes. No es la precisión de la diferencia. '
                 'Emparejar por semilla reduce el ruido solo si las dos estrategias usan los mismos modelos.')
    ta, tb = ev_a['segundos_por_mes'], ev_b['segundos_por_mes']
    if ev_a['runtime'] != ev_b['runtime'] and all(m in ta and m in tb for m in meses):
        res['segundos_agregados_por_mes'] = float(np.mean([tb[m] - ta[m] for m in meses]))
        res['nota_segundos'] = 'Proceso completo del mes con las estrategias en serie: incluye la estrategia de comparación de cada corrida'
    return res


def sin_internos(ev):
    return {k: v for k, v in ev.items() if not k.startswith('_')}


def imprimir(ev):
    print(f"\nCorrida: {ev['runtime']}")
    print(f"{'mes':>7} {'estrategia':<20} {'ofi':>3} {'envíos':>6} {'B2 est.':>7} {'B2':>4} {'ganancia M':>11} {'AUC':>7} {'máx curva M':>12} {'en':>6} {'banda M':>8} {'seg':>6}")
    for r in ev['por_mes']:
        seg = ev['segundos_por_mes'].get(r['mes'])
        print(f"{r['mes']:>7} {r['estrategia']:<20} {'sí' if r['oficial'] else '':>3} {r['envios']:>6} {r['baja2_estimulados']:>7} {r['baja2']:>4} "
              f"{r['ganancia']/1e6:>11.2f} {r['auc']:>7.4f} {r['ganancia_max_curva']/1e6:>12.2f} {r['envios_max_curva']:>6} "
              f"{r['ganancia_media_banda']/1e6:>8.2f} {seg if seg is None else round(seg):>6}")
    if ev['por_semilla']:
        import numpy as np
        print('\nSemilla por semilla (misma cantidad de envíos que lo publicado):')
        for est in sorted({r['estrategia'] for r in ev['por_semilla']}):
            for mes in sorted({r['mes'] for r in ev['por_semilla']}):
                g = [r['ganancia'] / 1e6 for r in ev['por_semilla'] if r['estrategia'] == est and r['mes'] == mes]
                if g:
                    print(f"  {mes} {est:<20} {len(g):>2} semillas: media {np.mean(g):.2f} M, mín {min(g):.2f}, máx {max(g):.2f}")
    for c in ev['controles']:
        print('  control:', json.dumps(c, ensure_ascii=False))
    if ev['meses_sin_publicacion']:
        print('  ATENCIÓN, meses sin publicación (cuentan como ganancia 0):', ev['meses_sin_publicacion'])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--parametros')
    ap.add_argument('--runtime', help='Corrida a evaluar (por defecto, runtime de parametros.json)')
    ap.add_argument('--base', help='Carpeta de la corrida de referencia')
    ap.add_argument('--candidata', help='Carpeta de la corrida a comparar (puede ser la misma)')
    ap.add_argument('--estrategia-base', help='Por defecto, la oficial de la corrida base')
    ap.add_argument('--estrategia-candidata', help='Por defecto, la oficial de la corrida candidata')
    ap.add_argument('--por-semilla', action='store_true', help='Puntuar cada semilla por separado (recalcula las columnas)')
    ap.add_argument('--salida', help='JSON de resultados (por defecto <runtime>/banco/evaluacion.json)')
    a = ap.parse_args()
    p = parametros(a.parametros)
    spec = importlib.util.spec_from_file_location('banco', AQUI / '03_banco.py')
    banco = importlib.util.module_from_spec(spec); spec.loader.exec_module(banco)
    banco.parche_borde()
    acierto, otro = cargar_economia()
    cache = {}
    if a.base or a.candidata:
        if not (a.base and a.candidata):
            raise SystemExit('Para comparar hacen falta --base y --candidata')
        ra, rb = elegir(a.base), elegir(a.candidata)
        ea, eb = a.estrategia_base, a.estrategia_candidata
        ev_a = evaluar_corrida(ra, p, a.por_semilla, acierto, otro, cache)
        ev_b = ev_a if rb == ra else evaluar_corrida(rb, p, a.por_semilla, acierto, otro, cache)
        imprimir(ev_a)
        if ev_b is not ev_a: imprimir(ev_b)
        res = comparar(ev_a, ea, ev_b, eb, p)
        print('\nCandidata − base:')
        print(json.dumps(res, ensure_ascii=False, indent=2))
        salida = Path(a.salida) if a.salida else rb / 'banco' / 'comparacion.json'
        escribir_json(salida, dict(base=sin_internos(ev_a), candidata=sin_internos(ev_b), comparacion=res))
    else:
        runtime = Path(a.runtime).resolve() if a.runtime else p['runtime']
        ev = evaluar_corrida(runtime, p, a.por_semilla, acierto, otro, cache)
        imprimir(ev)
        salida = Path(a.salida) if a.salida else runtime / 'banco' / 'evaluacion.json'
        escribir_json(salida, sin_internos(ev))
    print(f'\nGuardado en {salida}')


if __name__ == '__main__':
    main()
