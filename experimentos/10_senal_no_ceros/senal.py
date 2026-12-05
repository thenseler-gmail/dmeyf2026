"""Etapa 10: el detector de la etapa 07 con una señal nueva, los valores distintos de cero.

Único cambio contra la etapa 09: además de las cinco señales de la etapa 07, cada mes se
mira la fracción de clientes con un valor que no es vacío ni cero. Una columna queda
marcada (`nocero_baja`) si esa fracción es menor que la mitad del mínimo de los meses
sanos, y solo si ese mínimo es de al menos 0,1 %. Ve las columnas que sanas ya son casi
todo ceros (por ejemplo `Visa_status`, 96 %), donde la regla de ceros no llega.

  - Mínimo sano: 201901-07 limpios, sin las celdas de `broken_masks`. Para revisar 201907,
    201901-06 (sin fuga, como la etapa 09).
  - Reparación: la de la etapa 09 (columna entera con el último valor sano del cliente)
    para las columnas con ceros que suben, o con la señal nueva sin vacíos que suben. La
    media columna (vacíos que suben) queda para la etapa 11.
  - Las marcas nuevas pasan a la historia del detector, como las demás.
"""
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / '09_reparar_ceros'))
from reparar import (MESES_DETECTOR, PRIMER_MES, RANGOS_07, Meses, columnas_csv,  # noqa: E402,F401
                     detectar_por_distancia, escribir_json, escribir_reparados, leer, parametros, plan_main,
                     rangos_sin, sha256)

FACTOR = 0.5            # menos de la mitad del mínimo sano, como los ceros a la baja de la etapa 06
PISO = 0.001            # el mínimo sano tiene que ser de al menos 0,1 %
MESES_SANOS = [201901, 201902, 201903, 201904, 201905, 201906, 201907]


def no_ceros(meses, fuente, carpeta, mes):
    """Fracción de clientes del mes con valor no vacío y distinto de cero, por columna."""
    t = meses.tabla(fuente, carpeta, mes)
    q = ', '.join(f'avg(CASE WHEN "{c}" IS NOT NULL AND "{c}" <> 0 THEN 1.0 ELSE 0.0 END)' for c in meses.columnas)
    return dict(zip(meses.columnas, meses.con.execute(f'SELECT {q} FROM {t}').fetchone()))


def minimos_sanos(carpeta_limpia, columnas):
    """{mes revisado: {columna: mínimo sano}}: 201907 con 201901-06; el resto con 201901-07."""
    _, mascaras = plan_main()
    meses = Meses(columnas)
    nz = {m: no_ceros(meses, 'limpio', carpeta_limpia, m) for m in MESES_SANOS}
    minimo = lambda sanos, c: min((nz[m][c] for m in sanos if (m, c) not in mascaras), default=None)
    out = {}
    for mes in MESES_DETECTOR:
        sanos = [m for m in MESES_SANOS if m < mes]
        out[mes] = {c: minimo(sanos, c) for c in columnas}
    return out


def detectar(carpeta, minimos, rangos, rangos_201907):
    """El detector de la etapa 09, mes por mes, con la señal nueva. Devuelve {mes: resultado}."""
    _, mascaras = plan_main()
    cols = columnas_csv(Path(carpeta) / f'{MESES_DETECTOR[0]}.csv')
    meses = Meses(cols)
    rotas = {k for k in mascaras if k[0] < MESES_DETECTOR[0]}
    out = {}
    for mes in MESES_DETECTOR:
        rg = rangos_201907 if mes == MESES_DETECTOR[0] else rangos
        res = detectar_por_distancia(meses, 'origen', carpeta, [mes], PRIMER_MES, rotas, rg)[mes]
        nz = no_ceros(meses, 'origen', carpeta, mes)
        nuevas = {}
        for c in cols:
            mn = minimos[mes][c]
            if mn is None or mn < PISO or not nz[c] < FACTOR * mn:
                continue
            nuevas[c] = dict(no_ceros=round(nz[c], 6), minimo_sano=round(mn, 6))
            if c in res['marcas']:
                res['marcas'][c]['alarmas'] = res['marcas'][c]['alarmas'] + ['nocero_baja']
            else:
                r = res['referencias'][c]
                res['marcas'][c] = dict(referencia=r, alarmas=['nocero_baja'], tipos=['cero'], senales={})
        res['nocero_baja'] = nuevas
        rotas |= {(mes, c) for c in res['marcas']}
        out[mes] = res
    return out


def a_reparar(res):
    """Columna entera con el último valor sano: ceros que suben, o la señal nueva sin vacíos que suben."""
    out = []
    for mes in MESES_DETECTOR:
        for c, x in sorted(res[mes]['marcas'].items()):
            a = x['alarmas']
            if 'ceros_sube' in a or ('nocero_baja' in a and 'vacios_sube' not in a):
                out.append(dict(mes=mes, columna=c, referencia=x['referencia'], alarmas=a))
    return out
