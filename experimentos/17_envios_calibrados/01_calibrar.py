"""Etapa 17: enviar si la probabilidad calibrada de BAJA+2 pasa el 2,5 %.

Hoy la oficial (tp_main_optuna27, reentrenada cada mes) envía a los 4.500
clientes de mayor puntaje. El puntaje no es una probabilidad: el modelo entrena
BAJA+1 y BAJA+2 como positivos, con peso 3 para BAJA+2. Este script, sin
entrenar nada, lee de la base de cada corrida de la etapa 12 los puntajes
publicados por cliente y (todo fijado antes de medir):
  1. calibra con Platt: regresión logística de BAJA+2 (1) contra el resto (0)
     sobre el logit del puntaje, dos números, sin regularización;
  2. envía si la probabilidad calibrada es mayor que 0,025 (punto de equilibrio:
     27.500 / 1.100.000);
  3. calibración cruzada: cada mes se calibra con cada uno de los otros dos meses
     del mismo escenario (6 pares por escenario); la diferencia de ganancia por
     cliente se promedia entre los dos pares de cada mes;
  4. compara contra los 4.500 publicados: ganancia por mes, bootstrap pareado de
     clientes, y la ganancia esperada 75 % escenario roto y 25 % limpio (el peso
     de las etapas 09 a 13).
Informa además, sin que decida: el par fiel al pipeline (201908 -> 201910, el
mes t calibrado con t-2), las BAJA+2 que la calibración espera entre los
enviados contra las observadas, y el techo (mejor cantidad de envíos de cada mes
mirando el resultado).

Controles: la oficial recalculada da lo publicado en la etapa 12; la clase de
201908 que guardó el pipeline (core.feedback_labels) coincide con la del banco;
con el umbral forzado a la probabilidad del envío 4.501, la regla vuelve a dar
los 4.500 envíos publicados.

Uso (desde la raíz del repo; segundos). --runs es la carpeta runs/ del clon que
tiene las corridas de la etapa 12 y runs/fuente_main (no está en git):
  <python> experimentos/17_envios_calibrados/01_calibrar.py --runs /ruta/a/dmeyf2026/runs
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
from comun import escribir_json, parametros  # noqa: E402

spec = importlib.util.spec_from_file_location('evaluar_banco', BANCO / 'evaluar_banco.py')
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)

OFICIAL = 'tp_main_optuna27'
PESOS = dict(rota=0.75, limpia=0.25)
CARPETAS = dict(rota='banco_2019_roto_guardia', limpia='banco_2019_limpio_guardia')
PAR_FIEL = (201908, 201910)   # (mes de calibración, mes que se envía): t-2 -> t


def logit(s):
    import numpy as np
    s = np.clip(s.astype(np.float64), 1e-12, 1 - 1e-12)
    return np.log(s / (1 - s))


def platt(score, y, iteraciones=100, tolerancia=1e-10):
    """(a, b) de P(BAJA+2) = 1 / (1 + exp(-(a * logit(score) + b))), por Newton."""
    import numpy as np
    x = logit(score)
    X = np.column_stack([x, np.ones_like(x)])
    w = np.array([0.0, float(np.log(y.mean() / (1 - y.mean())))])
    for _ in range(iteraciones):
        p = 1 / (1 + np.exp(-(X @ w)))
        grad = X.T @ (y - p)
        hess = (X * (p * (1 - p))[:, None]).T @ X
        paso = np.linalg.solve(hess, grad)
        w += paso
        if np.max(np.abs(paso)) < tolerancia:
            return float(w[0]), float(w[1])
    raise RuntimeError('Platt no converge')


def probabilidad(score, a, b):
    import numpy as np
    return 1 / (1 + np.exp(-(a * logit(score) + b)))


def ganancia_cliente(y, enviar, acierto, otro):
    import numpy as np
    return np.where(enviar.astype(bool), np.where(y == 1, acierto, otro), 0.0)


def ic95(reps_por_mes):
    import numpy as np
    media = np.mean([reps_por_mes[m] for m in sorted(reps_por_mes)], axis=0) / 1e6
    return media, [round(float(np.percentile(media, 2.5)), 2), round(float(np.percentile(media, 97.5)), 2)]


def control_feedback(runtime, y_mes, mes):
    """La clase de `mes` que armó el pipeline coincide con la del banco."""
    import duckdb
    db = duckdb.connect(str(runtime / 'state' / 'churn.duckdb'), read_only=True)
    try:
        df = db.execute('''SELECT l.numero_de_cliente, l.clase_ternaria FROM core.feedback_labels l
            JOIN core.feedback_batches b USING (feedback_id) WHERE b.month = ?''', [mes]).fetchdf()
    finally:
        db.close()
    if df.empty:
        return [f'{mes}: el pipeline no guardó su clase']
    distintos = sum(int(c == 'BAJA+2') != y_mes[mes].get(int(k), -1)
                    for k, c in zip(df.numero_de_cliente, df.clase_ternaria))
    return [f'{mes}: {distintos} clientes con otra clase en core.feedback_labels'] if distintos else []


def escenario(runtime, p, acierto, otro, publicado):
    import numpy as np
    umbral = otro * -1 / (acierto - otro)   # 27.500 / 1.100.000 = 0,025
    pub, oficial, _ = ev.publicado(runtime)
    meses_n = list(p['meses_nuevos'])
    y_mes = ev.clase(p, meses_n)
    problemas = control_feedback(runtime, y_mes, PAR_FIEL[0])
    datos = {}
    for mes in meses_n:
        if oficial.get(mes) != OFICIAL:
            problemas.append(f'{mes}: la oficial publicada no es {OFICIAL}')
        ids, s, env = pub[(mes, OFICIAL)]
        faltan = sum(int(k) not in y_mes[mes] for k in ids)
        if faltan:
            problemas.append(f'{mes}: {faltan} clientes sin clase')
        y = np.array([y_mes[mes].get(int(k), 0) for k in ids], dtype=np.int8)
        m = ev.metricas(y, s, env, acierto, otro)
        if m['ganancia'] != publicado[str(mes)]:
            problemas.append(f'{mes}: oficial recalculada {m["ganancia"]} contra publicada {publicado[str(mes)]}')
        datos[mes] = (s, env, y, m)

    calibraciones = {}
    for mes in meses_n:
        t0 = time.perf_counter()
        a, b = platt(datos[mes][0], datos[mes][2].astype(np.float64))
        calibraciones[mes] = dict(a=a, b=b, segundos_ajuste=round(time.perf_counter() - t0, 3))
        if a <= 0:
            problemas.append(f'{mes}: la calibración invierte el orden (a = {a})')

    pares, dif_mes, dif_fiel, meses = {}, {}, None, {}
    for mes in meses_n:
        s, env, y, m = datos[mes]
        g_ofi = ganancia_cliente(y, env, acierto, otro)
        # Control del código: con el umbral en la probabilidad del envío 4.501, la regla da los 4.500.
        cal_propia = calibraciones[mes]
        pc = probabilidad(s, cal_propia['a'], cal_propia['b'])
        corte = np.sort(pc)[::-1][int(env.sum())]
        if not np.array_equal((pc > corte).astype(np.int8), env):
            problemas.append(f'{mes}: con el umbral forzado la regla no reproduce los envíos publicados')
        difs = []
        for cal_mes in meses_n:
            if cal_mes == mes:
                continue
            c = calibraciones[cal_mes]
            t0 = time.perf_counter()
            pr = probabilidad(s, c['a'], c['b'])
            env_c = (pr > umbral).astype(np.int8)
            seg = time.perf_counter() - t0
            mc = ev.metricas(y, s, env_c, acierto, otro)
            d = ganancia_cliente(y, env_c, acierto, otro) - g_ofi
            difs.append(d)
            esperadas = float(pr[env_c.astype(bool)].sum())
            pares[f'{cal_mes}->{mes}'] = dict(
                envios=mc['envios'], baja2_estimulados=mc['baja2_estimulados'],
                baja2_esperadas=round(esperadas, 1),
                error_calibracion=round((esperadas - mc['baja2_estimulados']) / mc['baja2_estimulados'], 4)
                if mc['baja2_estimulados'] else None,
                ganancia=mc['ganancia'], diferencia_M=round(float(d.sum()) / 1e6, 2),
                segundos_aplicar=round(seg, 3))
            if (cal_mes, mes) == PAR_FIEL:
                dif_fiel = d
        dif_mes[mes] = np.mean(difs, axis=0)
        meses[str(mes)] = dict(
            oficial={k: m[k] for k in ('ganancia', 'envios', 'baja2_estimulados', 'baja2', 'auc')},
            diferencia_M=round(float(dif_mes[mes].sum()) / 1e6, 2),
            techo=dict(envios=m['envios_max_curva'],
                       diferencia_M=round((m['ganancia_max_curva'] - m['ganancia']) / 1e6, 2)))

    _, ic = ic95(ev.bootstrap_pareado(dif_mes))
    reps_fiel = ev.bootstrap_pareado({PAR_FIEL[1]: dif_fiel})[PAR_FIEL[1]] / 1e6
    out = dict(
        problemas=problemas, calibraciones={str(k): v for k, v in calibraciones.items()},
        meses=meses, pares=pares,
        pares_a_favor=f'{sum(v["diferencia_M"] > 0 for v in pares.values())} de {len(pares)}',
        diferencia_media_M=round(float(np.mean([meses[str(m)]['diferencia_M'] for m in meses_n])), 2),
        ic95_M=ic,
        par_fiel=dict(par=f'{PAR_FIEL[0]}->{PAR_FIEL[1]}', diferencia_M=round(float(dif_fiel.sum()) / 1e6, 2),
                      ic95_M=[round(float(np.percentile(reps_fiel, 2.5)), 2),
                              round(float(np.percentile(reps_fiel, 97.5)), 2)]))
    return out, ev.bootstrap_pareado(dif_mes)


def main():
    import numpy as np
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--runs', type=Path, default=REPO / 'runs',
                    help='carpeta runs/ con vm_c2-integrar-guardia/ y fuente_main/ (por defecto, la de este repo)')
    ap.add_argument('--salida', type=Path, default=AQUI / 'resultados' / 'calibracion.json')
    a = ap.parse_args()
    runs = a.runs.resolve()
    acierto, otro = ev.cargar_economia()
    esp12 = json.loads((ETAPA_12 / 'esperado.json').read_text(encoding='utf-8'))
    vm12 = json.loads((ETAPA_12 / 'resultados' / 'verificacion_vm.json').read_text(encoding='utf-8'))
    salida = dict(pesos=PESOS, estrategia=OFICIAL, calibracion='Platt sobre el logit del puntaje, BAJA+2 contra el resto',
                  regla='enviar si la probabilidad calibrada > 0,025', pares='cada mes con cada uno de los otros dos',
                  base='los 4.500 envíos publicados', escenarios={})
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
        salida['escenarios'][nombre], r = escenario(runtime, p, acierto, otro, publicado)
        reps[nombre] = np.mean([r[m] for m in sorted(r)], axis=0) / 1e6
    esperada = sum(PESOS[n] * reps[n] for n in PESOS)
    salida['ganancia_esperada_M'] = round(sum(PESOS[n] * salida['escenarios'][n]['diferencia_media_M'] for n in PESOS), 2)
    salida['ganancia_esperada_ic95_M'] = [round(float(np.percentile(esperada, 2.5)), 2),
                                          round(float(np.percentile(esperada, 97.5)), 2)]
    salida['ok'] = not any(salida['escenarios'][n]['problemas'] for n in PESOS)
    escribir_json(a.salida, salida)
    print(json.dumps(salida, indent=2, ensure_ascii=False))
    return 0 if salida['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
