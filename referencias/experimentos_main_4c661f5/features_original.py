"""Frozen feature-only reference; not used by production."""
from dataclasses import dataclass
import numpy as np
import pandas as pd

BANDERAS = ['active_quarter', 'cliente_vip', 'internet', 'cdescubierto_preacordado',
            'tcallcenter', 'thomebanking', 'tmobile_app', 'ccajas_transacciones']

ESTADOS = ['tcuentas', 'Visa_status', 'Master_status', 'Visa_delinquency', 'Master_delinquency']

FECHAS = [f'{t}_{c}' for t in ('Visa', 'Master') for c in ('Fvencimiento', 'Finiciomora', 'fultimo_cierre', 'fechaalta')]

EDADES = ['cliente_edad', 'cliente_antiguedad']

@dataclass
class Datos:
    """El dataset hasta MES_TOPE, con los meses rotos a NA. Una fila por cliente y mes."""
    X: np.ndarray            # float32, columnas en el orden de `variables`
    foto_mes: np.ndarray
    clave: np.ndarray        # cliente * 100_000 + período consecutivo: clave - k es la foto de k meses antes
    indice: pd.Index
    clase: np.ndarray
    variables: list
    montos: list
    curadas: list
    rotos: list              # [(variable, mes)], incluidos los extra

def _posiciones(d, filas, k_max):
    """pos[k]: la fila de la foto de k meses antes de cada fila (-1 si no existe)."""
    return {k: d.indice.get_indexer(d.clave[filas] - k) for k in range(k_max + 1)}

def _historia(d, pos, sl, j, k_max):
    """hk[k]: la variable j, k meses antes, para las filas `sl` (NA si la foto no existe)."""
    hk = {}
    for k in range(k_max + 1):
        q = pos[k][sl]
        col = d.X[q, j]
        col[q < 0] = np.nan
        hk[k] = col
    return hk

def bloque_ac(d, filas, p):
    """AC: las 152 variables del mes, más su lag y su delta de 1 y 2 meses (760 columnas)."""
    nombres = list(d.variables) + [f'{v}_{op}{k}' for k in (1, 2) for op in ('lag', 'delta') for v in d.variables]
    ubic = {n: i for i, n in enumerate(nombres)}
    F = np.empty((len(filas), len(nombres)), dtype=np.float32)
    pos = _posiciones(d, filas, 2)
    for inicio in range(0, len(filas), p.BLOQUE_FILAS):
        sl = slice(inicio, inicio + p.BLOQUE_FILAS)
        for j, v in enumerate(d.variables):
            F[sl, ubic[v]] = d.X[filas[sl], j]
            hk = _historia(d, pos, sl, j, 2)
            for k in (1, 2):
                F[sl, ubic[f'{v}_lag{k}']] = hk[k]
                F[sl, ubic[f'{v}_delta{k}']] = hk[0] - hk[k]
    return {'AC': (F, nombres)}

def bloque_curada(d, filas, p):
    """Historia curada: ratio3, z4, relmax4 y mes_ratio3 de las 30 variables curadas (120 columnas)."""
    nombres = [f'{v}_{op}' for op in ('ratio3', 'z4', 'relmax4', 'mes_ratio3') for v in d.curadas]
    ubic = {n: i for i, n in enumerate(nombres)}
    F = np.empty((len(filas), len(nombres)), dtype=np.float32)
    pos = _posiciones(d, filas, 4)
    with np.errstate(invalid='ignore', divide='ignore'):
        for inicio in range(0, len(filas), p.BLOQUE_FILAS):
            sl = slice(inicio, inicio + p.BLOQUE_FILAS)
            for v in d.curadas:
                hk = _historia(d, pos, sl, d.variables.index(v), 4)
                a, b, c = (hk[k].astype(np.float64) for k in range(3))
                media3 = (a + b + c) / 3                  # NA si falta alguna foto
                F[sl, ubic[f'{v}_ratio3']] = np.where(np.abs(media3) > p.EPSILON, a / media3, np.nan)
                x = a
                P = np.stack([hk[k] for k in range(1, 5)]).astype(np.float64)
                valido = ~np.isnan(P)
                cuantos = valido.sum(axis=0)
                alcanza = (cuantos >= p.MINIMO_PREVIOS) & ~np.isnan(x)
                media = np.where(valido, P, 0.0).sum(axis=0) / cuantos
                desvio = np.sqrt(np.where(valido, (P - media) ** 2, 0.0).sum(axis=0) / cuantos)
                maximo = np.where(valido, P, -np.inf).max(axis=0)
                F[sl, ubic[f'{v}_z4']] = np.where(alcanza & (desvio > p.EPSILON), (x - media) / desvio, np.nan)
                F[sl, ubic[f'{v}_relmax4']] = np.where(alcanza & (maximo > p.EPSILON), x / maximo, np.nan)
    mes = d.foto_mes[filas]
    for v in d.curadas:                                   # el percentil necesita el mes entero
        F[:, ubic[f'{v}_mes_ratio3']] = pd.Series(F[:, ubic[f'{v}_ratio3']]).groupby(mes).rank(pct=True).to_numpy(np.float32)
    return {'CURADA': (F, nombres)}

def cero_fijo(x, mes):
    """Percentil dentro del mes: positivos de 0 a 1, negativos de 0 a -1, y el cero en 0."""
    s = pd.Series(x)
    arriba = s.where(s > 0).groupby(mes).rank(pct=True).fillna(0)
    abajo = (-s).where(s < 0).groupby(mes).rank(pct=True).fillna(0)
    return (arriba - abajo).where(s.notna()).to_numpy()

def bloques_ach4(d, filas, p):
    """Los cuatro bloques del 13 sobre las 30 curadas: inestabilidad, quiebre, toda la historia y contra el resto del mes."""
    pos = [d.indice.get_indexer(d.clave[filas] - k) for k in range(p.FOTOS + 1)]
    mes = d.foto_mes[filas]
    salida = {b: {} for b in ('ACH_V', 'ACH_Q', 'ACH_T', 'ACH_Z')}
    with np.errstate(invalid='ignore', divide='ignore'):
        for v in d.curadas:
            j = d.variables.index(v)
            H = np.stack([np.where(q >= 0, d.X[q, j], np.nan) for q in pos]).astype(np.float64)
            a, b, c, e = H[:4]
            dif = np.stack([a - b, b - c, c - e])
            valido = ~np.isnan(dif)
            cuantos = valido.sum(axis=0)
            alcanza = cuantos >= p.MINIMO_PREVIOS
            media = np.where(valido, dif, 0.0).sum(axis=0) / cuantos
            desvio = np.sqrt(np.where(valido, (dif - media) ** 2, 0.0).sum(axis=0) / cuantos)
            salida['ACH_V'][f'{v}_std3'] = np.stack([a, b, c]).std(axis=0)
            salida['ACH_V'][f'{v}_dstd3'] = np.where(alcanza, desvio, np.nan)
            salida['ACH_Q'][f'{v}_q4'] = (a + b) / 2 - (c + e) / 2
            salida['ACH_Q'][f'{v}_peor3'] = np.where(alcanza, np.where(valido, dif, np.inf).min(axis=0), np.nan)
            salida['ACH_Q'][f'{v}_caidas3'] = np.where(alcanza, (dif < 0).sum(axis=0), np.nan)
            P = H[1:]
            valido = ~np.isnan(P)
            cuantos = valido.sum(axis=0)
            alcanza = (cuantos >= p.MINIMO_PREVIOS) & ~np.isnan(a)
            maximo = np.where(valido, P, -np.inf).max(axis=0)
            media = np.where(valido, P, 0.0).sum(axis=0) / cuantos
            salida['ACH_T'][f'{v}_relmaxT'] = np.where(alcanza & (maximo > p.EPSILON), a / maximo, np.nan)
            salida['ACH_T'][f'{v}_relmediaT'] = np.where(alcanza & (np.abs(media) > p.EPSILON), a / media, np.nan)
            salida['ACH_T'][f'{v}_desdemaxT'] = np.where(alcanza, np.where(np.isnan(H), -np.inf, H).argmax(axis=0), np.nan)
            salida['ACH_Z'][f'{v}_zc1'] = cero_fijo(a - b, mes)
            salida['ACH_Z'][f'{v}_zc2'] = cero_fijo(a - c, mes)
    return {b: (np.column_stack(list(c.values())).astype(np.float32), list(c)) for b, c in salida.items()}

MV_SUMAS = ['mfinanciacion_limite', 'msaldototal', 'msaldopesos', 'msaldodolares', 'mconsumospesos', 'mconsumosdolares',
            'mlimitecompra', 'madelantopesos', 'madelantodolares', 'mpagado', 'mpagospesos', 'mpagosdolares',
            'mconsumototal', 'cconsumos', 'cadelantosefectivo', 'mpagominimo']

MV_MINIMOS = ['Fvencimiento', 'Finiciomora']

MV_MAXIMOS = ['fultimo_cierre', 'fechaalta']

MV_COCIENTES = [('mvr_Master_mlimitecompra', 'Master_mlimitecompra', 'mv_mlimitecompra'),
                ('mvr_Visa_mlimitecompra', 'Visa_mlimitecompra', 'mv_mlimitecompra'),
                ('mvr_msaldototal', 'mv_msaldototal', 'mv_mlimitecompra'),
                ('mvr_msaldopesos', 'mv_msaldopesos', 'mv_mlimitecompra'),
                ('mvr_msaldopesos2', 'mv_msaldopesos', 'mv_msaldototal'),
                ('mvr_msaldodolares', 'mv_msaldodolares', 'mv_mlimitecompra'),
                ('mvr_msaldodolares2', 'mv_msaldodolares', 'mv_msaldototal'),
                ('mvr_mconsumospesos', 'mv_mconsumospesos', 'mv_mlimitecompra'),
                ('mvr_mconsumosdolares', 'mv_mconsumosdolares', 'mv_mlimitecompra'),
                ('mvr_madelantopesos', 'mv_madelantopesos', 'mv_mlimitecompra'),
                ('mvr_madelantodolares', 'mv_madelantodolares', 'mv_mlimitecompra'),
                ('mvr_mpagado', 'mv_mpagado', 'mv_mlimitecompra'),
                ('mvr_mpagospesos', 'mv_mpagospesos', 'mv_mlimitecompra'),
                ('mvr_mpagosdolares', 'mv_mpagosdolares', 'mv_mlimitecompra'),
                ('mvr_mconsumototal', 'mv_mconsumototal', 'mv_mlimitecompra'),
                ('mvr_mpagominimo', 'mv_mpagominimo', 'mv_mlimitecompra')]

def combinaciones(d, p):
    """Las 43 combinaciones de Visa y Master del mes (receta 951_dataset_epic.r). Solo usan la foto de cada fila."""
    rotos_mv = set(d.rotos) | {tuple(p.ROTO_NUEVO)}
    col = lambda v: d.X[:, d.variables.index(v)].astype(np.float64)
    roto = lambda v: np.isin(d.foto_mes, [m for w, m in rotos_mv if w == v])
    s = {}
    ms, vs = col('Master_status'), col('Visa_status')
    m10, v10 = np.where(np.isnan(ms), 10, ms), np.where(np.isnan(vs), 10, vs)
    s['mv_status01'] = np.fmax(ms, vs)
    s['mv_status02'] = ms + vs
    s['mv_status03'] = np.maximum(m10, v10)
    s['mv_status04'] = m10 + v10
    s['mv_status05'] = m10 + 100 * v10
    s['mv_status06'] = np.where(np.isnan(vs), m10, vs)
    s['mv_status07'] = np.where(np.isnan(ms), v10, ms)
    for c in MV_SUMAS:
        s[f'mv_{c}'] = np.nan_to_num(col(f'Master_{c}')) + np.nan_to_num(col(f'Visa_{c}'))
    for c in MV_MINIMOS:
        s[f'mv_{c}'] = np.fmin(col(f'Master_{c}'), col(f'Visa_{c}'))
    for c in MV_MAXIMOS:
        s[f'mv_{c}'] = np.fmax(col(f'Master_{c}'), col(f'Visa_{c}'))
    for c in MV_SUMAS + MV_MINIMOS + MV_MAXIMOS:
        s[f'mv_{c}'][roto(f'Master_{c}') | roto(f'Visa_{c}')] = np.nan
    with np.errstate(invalid='ignore', divide='ignore'):
        for nombre_c, num, den in MV_COCIENTES:
            n = s[num] if num in s else col(num)
            s[nombre_c] = np.where(np.abs(s[den]) > p.EPSILON, n / s[den], np.nan)
    return np.column_stack(list(s.values())).astype(np.float32), list(s)

def bloque_mvh(d, filas, p):
    """Las 43 combinaciones de Visa y Master, más su lag y su delta de 1 y 2 meses (215 columnas)."""
    C, nombres = combinaciones(d, p)
    H = {}
    for k in [0] + p.LAGS_MV:
        q = d.indice.get_indexer(d.clave[filas] - k)
        H[k] = np.where((q >= 0)[:, None], C[np.maximum(q, 0)], np.float32(np.nan))
    partes, columnas = [H[0]], list(nombres)
    for k in p.LAGS_MV:
        partes += [H[k], H[0] - H[k]]
        columnas += [f'{n}_lag{k}' for n in nombres] + [f'{n}_delta{k}' for n in nombres]
    return {'MVH': (np.hstack(partes).astype(np.float32), columnas)}

def relativo(a, b):
    """Cambio simétrico acotado en [-1, 1]; dos ceros observados dan cero; un faltante da NaN."""
    a, b = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
    den = np.abs(a) + np.abs(b)
    salida = np.full(a.shape, np.nan)
    valido = np.isfinite(a) & np.isfinite(b)
    salida[valido & (den == 0)] = 0.0
    np.divide(a - b, den, out=salida, where=valido & (den > 0))
    return salida

def bloque_r(d, filas, p):
    """Cambios relativos de Tomás: r1 y r2 de los 129 montos (258 columnas). En el 22 se comprobó que da
    lo mismo que calcularlos desde los lags de la tabla."""
    j = [d.variables.index(v) for v in d.montos]
    actual = d.X[filas][:, j]
    partes = []
    for k in p.LAGS_R:
        q = d.indice.get_indexer(d.clave[filas] - k)
        previo = np.where((q >= 0)[:, None], d.X[np.maximum(q, 0)][:, j], np.nan)
        partes.append(relativo(actual, previo).astype(np.float32))
    nombres = [f'{v}_rel_sim{k}' for k in p.LAGS_R for v in d.montos]
    return {'R': (np.hstack(partes), nombres)}
