"""Preparación offline verificable. No entrena ni cambia el catálogo operativo."""
import numpy as np
import pandas as pd


def matrix(data, month, spec, columns):
    if 'clase_ternaria' in data:
        raise ValueError('Las features no reciben clase')
    if data.foto_mes.max() > month:
        raise ValueError('Historia futura')
    keys = ['numero_de_cliente', 'foto_mes']
    if data[keys].isna().any().any() or data.duplicated(keys).any():
        raise ValueError('Claves inválidas')
    if not data.foto_mes.mod(100).between(1, 12).all():
        raise ValueError('Mes inválido')
    frame = data.sort_values(keys).copy()
    raw = spec['raw_columns']
    for name in raw:
        frame[name] = pd.to_numeric(frame[name], errors='raise').replace([np.inf, -np.inf], np.nan)
    for m, names in spec['broken_masks'].items():
        frame.loc[frame.foto_mes == int(m), names] = np.nan
    index = pd.MultiIndex.from_arrays([frame.numero_de_cliente, frame.foto_mes // 100 * 12 + frame.foto_mes % 100])
    selected = frame[frame.foto_mes == month]
    if selected.empty or len(set(columns)) != len(columns):
        raise ValueError('Mes vacío o esquema duplicado')
    ids = selected.numero_de_cliente.to_numpy()
    calendar = month // 100 * 12 + month % 100
    values = {}
    def lag(name, k):
        key = (name, k)
        if key not in values:
            series = pd.Series(frame[name].to_numpy(), index=index)
            values[key] = series.reindex(pd.MultiIndex.from_arrays([ids, np.full(len(ids), calendar-k)])).to_numpy(dtype=float)
        return values[key]
    arrays = []
    for name in columns:
        if name in raw:
            a = lag(name, 0)
        elif '__f1_range_W6' in name and name.endswith('__f1_range_W6'):
            source = name.removesuffix('__f1_range_W6')
            if source not in spec['history_sources']: raise ValueError('Fuente no autorizada')
            window = np.stack([lag(source, k) for k in range(6)])
            a = np.max(window, axis=0) - np.min(window, axis=0)
        else:
            source, sep, op = name.rpartition('__')
            if not sep or source not in spec['history_sources'] or op not in ('lag1','lag2','delta1','delta2'):
                raise ValueError('Transformación no implementada: '+name)
            previous = lag(source, int(op[-1]))
            a = previous if op.startswith('lag') else lag(source, 0)-previous
        arrays.append(a)
    result = np.column_stack(arrays).astype(np.float32)
    if np.isinf(result).any(): raise ValueError('Overflow de features')
    return ids, result

