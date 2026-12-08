"""Etapa 30, paso 2: cuánto dinero se pierde reentrenando con bajas falsas, y cuánto recupera el control.

Escenario de 2019, como el mes de la clase en que se puntúa 201910: la ventana de 4 meses es
201905–201908. A 201909 le falta una parte de sus clientes (por defecto, un 5 %), como si su
archivo hubiera llegado incompleto. Por la regla de presencia, esos clientes pasan a BAJA+2 en
201907 y a BAJA+1 en 201908: los dos meses de la ventana que dependen de 201909. Es lo mismo que
le pasaría a la clase de 202005 y 202006 si a 202007 le faltaran clientes.

Tres modelos, con la receta de producción (hiperparámetros, peso 3 de BAJA+2, 451 árboles) y la
primera semilla de producción:
  - limpio:  la ventana con la clase verdadera;
  - roto:    la ventana con las bajas falsas (lo que hace hoy el reentrenamiento);
  - control: con las bajas falsas, sin los meses que superan el umbral (`refresh.check_labels`,
             el código del pipeline).
Los tres puntúan 201910 con sus columnas verdaderas, y la ganancia se calcula con 4.500 envíos y la
clase de 201910. Solo se rompe la clase: las columnas de 201910 no cambian, aunque en producción
a sus clientes faltantes les faltaría un mes de historia.

Desde el worktree, con el .venv del repo y el código del branch (unos 10–15 min en la Mac):
  PYTHONPATH=src <.venv>/bin/python experimentos/30_clientes_faltantes/02_escenario_2019.py \
      --fuente <dmeyf2026>/runs/fuente_main
"""
import argparse
import importlib.util
import json
from pathlib import Path
import platform
import sys
import time

AQUI = Path(__file__).resolve().parent
BANCO = AQUI.parent / '01_banco_2019'
sys.path.insert(0, str(BANCO))
from comun import escribir_json, parametros   # noqa: E402

VENTANA = [201905, 201906, 201907, 201908]
MES_ROTO = 201909
PUNTUA = 201910
ENVIOS = 4500
ACIERTO, ESTIMULO = 1_072_500, -27_500
UMBRAL = 0.0176


def entrenador():
    spec = importlib.util.spec_from_file_location('entrenar_main', BANCO / '02_entrenar_main.py')
    modulo = importlib.util.module_from_spec(spec); spec.loader.exec_module(modulo)
    return modulo


def clase_por_presencia(np, ids, presentes, mes):
    """La regla de refresh.labels: falta en m+1 → BAJA+1; falta en m+2 → BAJA+2."""
    m1, m2 = mes + 1, mes + 2   # 201905..201908: no cambia de año
    en1, en2 = np.isin(ids, presentes[m1]), np.isin(ids, presentes[m2])
    return np.where(~en1, 'BAJA+1', np.where(~en2, 'BAJA+2', 'CONTINUA'))


def ganancia(np, puntajes, clases, clientes):
    orden = np.lexsort((clientes, -puntajes))[:ENVIOS]   # puntaje descendente, cliente ascendente
    aciertos = int((clases[orden] == 'BAJA+2').sum())
    return dict(ganancia_m=round((ACIERTO * aciertos + ESTIMULO * (len(orden) - aciertos)) / 1e6, 2),
                baja2_estimulados=aciertos, envios=len(orden))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--fuente', help='carpeta runs/fuente_main (por defecto, la de parametros.json del banco)')
    ap.add_argument('--fraccion', type=float, default=0.05, help='parte de los clientes de 201909 que falta')
    ap.add_argument('--sorteo', type=int, default=30, help='semilla del sorteo de los clientes que faltan')
    ap.add_argument('--hilos', type=int, default=8)
    ap.add_argument('--arboles', type=int, default=None, help='solo para probar el guion; por defecto, 451')
    ap.add_argument('--salida', default=str(AQUI / 'resultados' / 'escenario_2019.json'))
    a = ap.parse_args()
    import duckdb
    import lightgbm as lgb
    import numpy as np
    from churn_pipeline.refresh import check_labels
    em = entrenador()
    if lgb.__version__ != '4.7.0': raise ValueError('Se espera LightGBM 4.7.0')
    fuente = Path(a.fuente).resolve() if a.fuente else parametros()['fuente_bloques']
    bloques, parquet = fuente / 'exp/pipeline/bloques', fuente / 'data/base_2019.parquet'
    arboles = a.arboles or em.ARBOLES
    inicio = time.monotonic()

    con = duckdb.connect()
    frame = con.execute('''SELECT foto_mes, numero_de_cliente, clase_ternaria FROM read_parquet(?)
        WHERE foto_mes BETWEEN 201903 AND 201910 ORDER BY foto_mes, numero_de_cliente''', [str(parquet)]).fetchnumpy()
    con.close()
    meses, clientes, clases = frame['foto_mes'], frame['numero_de_cliente'], np.asarray(frame['clase_ternaria'], dtype=object)
    with np.load(bloques / 'filas.npz', allow_pickle=False) as info:
        if not (np.array_equal(info['mes_fila'], meses) and np.array_equal(info['cliente'], clientes)):
            raise ValueError('Las filas de los bloques difieren de la fuente')
    presentes = {m: np.sort(clientes[meses == m]) for m in range(201905, 201911)}

    # Los clientes que faltan en 201909 (sorteo fijo) y la clase con y sin ellos.
    azar = np.random.default_rng(a.sorteo)
    faltan = azar.choice(presentes[MES_ROTO], size=round(a.fraccion * len(presentes[MES_ROTO])), replace=False)
    rotos = {**presentes, MES_ROTO: np.setdiff1d(presentes[MES_ROTO], faltan)}
    filas = {m: np.flatnonzero(meses == m) for m in VENTANA + [PUNTUA]}
    limpia, rota = {}, {}
    for m in VENTANA:
        ids = clientes[filas[m]]
        limpia[m] = clase_por_presencia(np, ids, presentes, m)
        if not np.array_equal(limpia[m], clases[filas[m]].astype(str)):
            raise ValueError(f'La regla de presencia no reproduce la clase guardada de {m}')
        rota[m] = clase_por_presencia(np, ids, rotos, m)
    quedan, control = check_labels([(m, None, None, rota[m], None) for m in VENTANA], UMBRAL)
    meses_control = [p[0] for p in quedan]
    tasas_limpias = check_labels([(m, None, None, limpia[m], None) for m in VENTANA], UMBRAL)[1]

    arrays, columnas = [], []
    for nombre in em.BLOCKS:
        arr = np.load(bloques / (nombre + '.npy'), mmap_mode='r', allow_pickle=False)
        arrays.append(arr); columnas.extend(json.loads((bloques / (nombre + '.json')).read_text()))

    def matriz(indices):
        X = np.empty((len(indices), len(columnas)), dtype=np.float32); desde = 0
        for arr in arrays:
            X[:, desde:desde + arr.shape[1]] = arr[indices]; desde += arr.shape[1]
        return X

    semilla = em.semillas_produccion(np)[0]
    params = dict(em.PARAMS, num_threads=a.hilos, seed=semilla)
    X_puntua = matriz(filas[PUNTUA])
    clase_puntua = clases[filas[PUNTUA]].astype(str)
    variantes = dict(limpio=(VENTANA, limpia), roto=(VENTANA, rota), control=(meses_control, rota))
    resultado = {}
    for nombre, (usados, clase) in variantes.items():
        t = time.monotonic()
        if not usados:
            resultado[nombre] = dict(meses=[], nota='ningún mes de la ventana pasa el control: el pipeline usa el respaldo')
            continue
        indices = np.concatenate([filas[m] for m in usados])
        y_clase = np.concatenate([clase[m] for m in usados])
        X = matriz(indices)
        datos = lgb.Dataset(X, label=np.isin(y_clase, ['BAJA+1', 'BAJA+2']).astype(np.int8),
                            weight=np.where(y_clase == 'BAJA+2', 3, 1).astype(np.float32), feature_name=columnas,
                            params={k: params[k] for k in ('max_bin', 'feature_pre_filter', 'data_random_seed', 'num_threads')},
                            free_raw_data=True).construct()
        del X
        modelo = lgb.train(params, datos, num_boost_round=arboles)
        puntajes = modelo.predict(X_puntua, num_threads=a.hilos)
        resultado[nombre] = dict(meses=usados, filas=int(len(indices)),
                                 positivos=int(np.isin(y_clase, ['BAJA+1', 'BAJA+2']).sum()),
                                 **ganancia(np, puntajes, clase_puntua, clientes[filas[PUNTUA]]),
                                 segundos=round(time.monotonic() - t, 1))
        print(nombre, resultado[nombre], flush=True)

    salida = dict(
        escenario=dict(ventana=VENTANA, mes_roto=MES_ROTO, fraccion=a.fraccion, clientes_que_faltan=int(len(faltan)),
                       sorteo=a.sorteo, puntua=PUNTUA, envios=ENVIOS, umbral=UMBRAL, semilla=semilla, arboles=arboles),
        control_clase_rota=control, control_clase_limpia=tasas_limpias,
        variantes=resultado,
        diferencias_m=dict(
            roto_menos_limpio=round(resultado['roto']['ganancia_m'] - resultado['limpio']['ganancia_m'], 2),
            control_menos_roto=(round(resultado['control']['ganancia_m'] - resultado['roto']['ganancia_m'], 2)
                                if 'ganancia_m' in resultado['control'] else None)),
        maquina=dict(sistema=platform.system(), procesador=platform.machine(), hilos=a.hilos),
        segundos=round(time.monotonic() - inicio, 1))
    escribir_json(a.salida, salida)
    print(json.dumps(salida['diferencias_m']), flush=True)


if __name__ == '__main__':
    main()
