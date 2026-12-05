"""Funciones de la herramienta de meses rotos (etapa 04): escenario, sorteo y roturas.

Las usan 01_romper_meses.py y 02_verificar_roturas.py. No dependen del pipeline:
trabajan sobre el texto de los CSV, columna por columna.
"""
import importlib.util
import json
import re
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
BANCO = AQUI.parent / '01_banco_2019'
sys.path.insert(0, str(BANCO))
from comun import PLAN_MAIN, REPO, escribir_json, parametros, sha256  # noqa: E402,F401

TIPOS = ('cero', 'media_columna', 'mezcla', 'ruido', 'escala')
INTENSIDAD = ('media_columna_fraccion', 'mezcla_fraccion', 'ruido_sigma_desvios', 'escala_factor')
INTOCABLES = ('numero_de_cliente', 'foto_mes')
ENTERO = re.compile(r'-?\d+')
IMPORTANCIA_GUARDADA = AQUI / 'resultados' / 'importancia_variables.csv'


# ---------------------------------------------------------------- escenario

def leer_escenario(path, semilla=None):
    """Lee y controla escenario.json. `semilla` reemplaza la del archivo (solo para controles)."""
    e = json.loads(Path(path).read_text(encoding='utf-8'))
    if semilla is not None:
        e['semilla'] = int(semilla)
    if not isinstance(e.get('semilla'), int):
        raise ValueError('El escenario necesita una semilla entera')
    if not isinstance(e.get('top'), int) or e['top'] < 1:
        raise ValueError('top tiene que ser un entero positivo')
    faltan = [k for k in INTENSIDAD if k not in e.get('intensidad', {})]
    if faltan:
        raise ValueError(f'Faltan parámetros de intensidad: {faltan}')
    i = e['intensidad']
    if not (0 < i['media_columna_fraccion'] <= 1 and 0 < i['mezcla_fraccion'] <= 1):
        raise ValueError('Las fracciones tienen que estar en (0, 1]')
    if i['ruido_sigma_desvios'] <= 0 or i['escala_factor'] <= 0:
        raise ValueError('El ruido y la escala tienen que ser positivos')
    meses = {}
    for mes, tipos in e.get('meses', {}).items():
        malos = [t for t in tipos if t not in TIPOS]
        if malos or not tipos:
            raise ValueError(f'{mes}: tipos de rotura desconocidos o vacíos: {malos}')
        meses[int(mes)] = list(tipos)
    if not meses:
        raise ValueError('El escenario no rompe ningún mes')
    e['meses'] = dict(sorted(meses.items()))
    e.setdefault('excluir_mascaras_del_plan', True)
    return e


# ---------------------------------------------------------------- importancia

def _revision_202006():
    """Importa 06_revisar_202006.py (su nombre empieza con un número)."""
    spec = importlib.util.spec_from_file_location('revisar_202006', BANCO / '06_revisar_202006.py')
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def importancia_por_variable(paquete, plan):
    """Importancia de cada variable cruda: suma de la ganancia de los cortes de las
    columnas de MAIN que salen de ella (las de dos variables suman en las dos)."""
    rev = _revision_202006()
    imp, release_id, meses = rev.importancia(Path(paquete))
    desconocidas = sorted(set(imp) - set(plan['columns']))
    if desconocidas:
        raise ValueError(f'El paquete tiene columnas que no están en el plan de MAIN: {desconocidas[:5]}')
    mapa = rev.dependencias(plan['columns'], plan['raw_columns'])
    total = dict.fromkeys(plan['raw_columns'], 0.0)
    for columna, variables in mapa.items():
        for v in variables:
            total[v] += imp.get(columna, 0.0)
    orden = sorted(total.items(), key=lambda kv: (-kv[1], kv[0]))
    filas = [dict(rango=i + 1, variable=v, importancia_pct=round(100 * x, 4)) for i, (v, x) in enumerate(orden)]
    return filas, dict(release_id=release_id, meses_entrenamiento=meses)


def guardar_importancia(filas, origen, path=IMPORTANCIA_GUARDADA):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='\n') as f:
        f.write(f'# importancia de {origen["release_id"]}, entrenado con {origen["meses_entrenamiento"]}\n')
        f.write('rango,variable,importancia_pct\n')
        for r in filas:
            f.write(f'{r["rango"]},{r["variable"]},{r["importancia_pct"]}\n')


def leer_importancia(path=IMPORTANCIA_GUARDADA):
    if not path.exists():
        raise SystemExit(f'No está {path}: correr una vez con --paquete <carpeta del estático del banco>')
    lineas = [l for l in path.read_text(encoding='utf-8').splitlines() if l and not l.startswith('#')]
    filas = []
    for l in lineas[1:]:
        rango, variable, pct = l.split(',')
        filas.append(dict(rango=int(rango), variable=variable, importancia_pct=float(pct)))
    return filas


# ---------------------------------------------------------------- sorteo

def sortear(escenario, pool, mascaras):
    """Asigna una columna a cada rotura del escenario.

    En cada mes, columnas distintas; primero las que no se rompieron en meses
    anteriores y, si no alcanzan, se repiten (marcadas). Con excluir_mascaras_del_plan,
    en cada mes no se rompen las columnas que el plan de MAIN ya marca como rotas en
    ese mes (en la historia tienen máscara; en 201910 ya están en cero)."""
    rng = np.random.default_rng([escenario['semilla'], 0])
    usadas, asignacion = set(), []
    for mes, tipos in escenario['meses'].items():
        excluidas = set(mascaras.get(str(mes), [])) if escenario['excluir_mascaras_del_plan'] else set()
        elegibles = [c for c in pool if c not in excluidas]
        if len(tipos) > len(elegibles):
            raise ValueError(f'{mes}: {len(tipos)} roturas y solo {len(elegibles)} columnas elegibles')
        nuevas = [c for c in elegibles if c not in usadas]
        if len(nuevas) >= len(tipos):
            elegidas, repetidas = [str(c) for c in rng.choice(nuevas, len(tipos), replace=False)], set()
        else:
            viejas = [c for c in elegibles if c in usadas]
            extra = [str(c) for c in rng.choice(viejas, len(tipos) - len(nuevas), replace=False)]
            elegidas = [str(c) for c in rng.permutation(nuevas + extra)]
            repetidas = set(extra)
        for orden, (tipo, columna) in enumerate(zip(tipos, elegidas)):
            asignacion.append(dict(mes=mes, orden=orden, columna=columna, tipo=tipo,
                                   repetida=columna in repetidas, excluidas_del_mes=sorted(excluidas & set(pool))))
        usadas.update(elegidas)
    return asignacion


# ---------------------------------------------------------------- roturas

def es_entera(valores):
    """Una columna es entera en el mes si todos sus valores observados son enteros escritos sin decimales."""
    return all(ENTERO.fullmatch(v) for v in valores if v != '')


def redondear(y):
    """Redondeo al entero más cercano; las mitades se alejan del cero."""
    return np.sign(y) * np.floor(np.abs(y) + 0.5)


def formatear(y, entero):
    """Mismo estilo que el CSV crudo: enteros sin punto y como mucho 2 decimales."""
    if entero:
        return [str(int(v)) if v != 0 else '0' for v in redondear(y)]
    salida = []
    for v in y:
        t = f'{v:.2f}'.rstrip('0').rstrip('.')
        salida.append('0' if t in ('-0', '') else t)
    return salida


def romper(valores, tipo, intensidad, rng):
    """Rompe una columna de un mes. `valores` son los textos de la columna, en el orden
    del archivo. Devuelve los textos nuevos y la información para el manifiesto."""
    n = len(valores)
    nuevos = list(valores)
    obs = [i for i, v in enumerate(valores) if v != '']
    entero = es_entera(valores)
    x = np.array([float(valores[i]) for i in obs], dtype=float)
    parametros_usados = {}
    if tipo == 'cero':
        nuevos = ['0'] * n
    elif tipo == 'media_columna':
        k = int(round(intensidad['media_columna_fraccion'] * n))
        for i in rng.choice(n, k, replace=False):
            nuevos[i] = ''
        parametros_usados = dict(fraccion=intensidad['media_columna_fraccion'], filas_elegidas=k)
    elif tipo == 'mezcla':
        k = int(round(intensidad['mezcla_fraccion'] * n))
        idx = np.sort(rng.choice(n, k, replace=False))
        for a, b in zip(idx, rng.permutation(idx)):
            nuevos[a] = valores[b]
        parametros_usados = dict(fraccion=intensidad['mezcla_fraccion'], filas_elegidas=k)
    elif tipo == 'ruido':
        desvio = float(x.std()) if len(x) else 0.0
        sigma = intensidad['ruido_sigma_desvios'] * desvio
        y = x + rng.normal(0.0, sigma, len(x)) if sigma > 0 else x
        for i, t in zip(obs, formatear(y, entero)):
            nuevos[i] = t
        parametros_usados = dict(sigma_desvios=intensidad['ruido_sigma_desvios'], desvio_columna=desvio, sigma=sigma)
    elif tipo == 'escala':
        for i, t in zip(obs, formatear(x * intensidad['escala_factor'], entero)):
            nuevos[i] = t
        parametros_usados = dict(factor=intensidad['escala_factor'])
    else:
        raise ValueError(f'Tipo de rotura desconocido: {tipo}')
    info = dict(entera=entero, parametros=parametros_usados,
                filas_cambiadas=sum(a != b for a, b in zip(valores, nuevos)),
                antes=resumen(valores), despues=resumen(nuevos))
    return nuevos, info


def resumen(valores):
    """Resumen numérico de una columna: vacíos, ceros, media, desvío y mediana sin ceros."""
    n = len(valores)
    x = np.array([float(v) for v in valores if v != ''], dtype=float)
    sin_ceros = x[x != 0]
    return dict(filas=n, fraccion_vacios=round(1 - len(x) / n, 6) if n else 0.0,
                fraccion_ceros=round(float((x == 0).sum()) / n, 6) if n else 0.0,
                media=round(float(x.mean()), 4) if len(x) else None,
                desvio=round(float(x.std()), 4) if len(x) else None,
                mediana_sin_ceros=round(float(np.median(sin_ceros)), 4) if len(sin_ceros) else None)


def rng_rotura(semilla, mes, orden):
    """Azar propio de cada rotura: no depende de las otras roturas del mes."""
    return np.random.default_rng([semilla, int(mes), orden + 1])


# ---------------------------------------------------------------- archivos

def leer_lineas(path):
    """Encabezado y líneas de datos (sin el fin de línea). Exige \\n y que el archivo termine en \\n."""
    texto = Path(path).read_text(encoding='utf-8')
    if '\r' in texto:
        raise ValueError(f'{path}: tiene \\r; se esperaba fin de línea \\n')
    if not texto.endswith('\n'):
        raise ValueError(f'{path}: no termina en fin de línea')
    lineas = texto[:-1].split('\n')
    encabezado = lineas[0].split(',')
    if '"' in texto:
        raise ValueError(f'{path}: tiene comillas; la herramienta trabaja con campos sin comillas')
    return encabezado, lineas[1:]


def columna(lineas, j):
    return [l.split(',')[j] for l in lineas]


def romper_mes(origen, destino, roturas, escenario):
    """Escribe `destino` con las roturas del mes aplicadas sobre `origen`.

    Solo cambian los campos de las columnas rotas; el resto de cada línea queda igual.
    Devuelve las roturas con su información."""
    encabezado, lineas = leer_lineas(origen)
    posiciones = {c: j for j, c in enumerate(encabezado)}
    reemplazos, salida = {}, []
    for r in roturas:
        if r['columna'] in INTOCABLES:
            raise ValueError(f'No se rompe {r["columna"]}: la evaluación cruza la clase por cliente')
        if r['columna'] not in posiciones:
            raise ValueError(f'{origen.name}: no tiene la columna {r["columna"]}')
        j = posiciones[r['columna']]
        if j in reemplazos:
            raise ValueError(f'{r["mes"]}: la columna {r["columna"]} se rompe dos veces')
        nuevos, info = romper(columna(lineas, j), r['tipo'], escenario['intensidad'],
                              rng_rotura(escenario['semilla'], r['mes'], r['orden']))
        reemplazos[j] = nuevos
        salida.append({**r, **info})
    tmp = destino.with_name('.' + destino.name + '.tmp')
    with tmp.open('w', encoding='utf-8', newline='') as f:
        f.write(','.join(encabezado) + '\n')
        for i, linea in enumerate(lineas):
            campos = linea.split(',')
            if len(campos) != len(encabezado):
                raise ValueError(f'{origen.name}, línea {i + 2}: {len(campos)} campos, se esperaban {len(encabezado)}')
            for j, nuevos in reemplazos.items():
                campos[j] = nuevos[i]
            f.write(','.join(campos) + '\n')
    tmp.replace(destino)
    return salida
