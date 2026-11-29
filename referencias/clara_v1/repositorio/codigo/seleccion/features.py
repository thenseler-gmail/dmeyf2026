"""Transformaciones causales compartidas por investigación y producción."""
from types import SimpleNamespace
import warnings
import numpy as np
import pandas as pd
from . import historicas_equipo as he
from . import parametros_equipo as pe


def previous(month, n=1):
    y, m = divmod(int(month), 100)
    y, m = divmod(y * 12 + m - 1 - n, 12)
    return y * 100 + m + 1


def clean(frame, spec, month):
    if any(c.startswith('clase') or c == 'target' for c in frame):
        raise ValueError('Las features no reciben targets')
    if frame.foto_mes.max() > month or frame.duplicated(['numero_de_cliente', 'foto_mes']).any():
        raise ValueError('Historia futura o claves duplicadas')
    f = frame.sort_values(['foto_mes', 'numero_de_cliente']).copy()
    for c in spec['raw_columns']:
        f[c] = pd.to_numeric(f[c], errors='raise').astype('float32')
    if np.isinf(f[spec['raw_columns']].to_numpy()).any():
        raise ValueError('Datos infinitos')
    for m, cols in spec['broken_masks'].items():
        f.loc[f.foto_mes.eq(int(m)), cols] = np.nan
    return f


def calendar(f, month, columns, depth):
    current = f[f.foto_mes.eq(month)].sort_values('numero_de_cliente')
    ids = current.numero_de_cliente.to_numpy(np.int64)
    h = [current[columns].to_numpy(np.float32)]
    for k in range(1, depth + 1):
        p = f[f.foto_mes.eq(previous(month, k))].set_index('numero_de_cliente')
        h.append(p.reindex(ids)[columns].to_numpy(np.float32))
    return ids, h


def safe_ratio(a, b):
    out = np.full(np.broadcast_shapes(np.shape(a), np.shape(b)), np.nan, dtype=np.float64)
    np.divide(a, b, out=out, where=np.isfinite(b) & (np.abs(b) > 1e-12))
    out[~np.isfinite(out)] = np.nan
    return out


def intramonth(f):
    """Agregaciones comerciales inspiradas en Carolina, definidas explícitamente."""
    g = f.copy()
    for stem in ['mconsumototal', 'cconsumos', 'msaldototal', 'mlimitecompra', 'mpagominimo', 'mpagado']:
        # Conserva ausencia conjunta; no inventa actividad cuando faltan ambos datos.
        g['cv_' + stem] = g[['Visa_' + stem, 'Master_' + stem]].sum(axis=1, min_count=1)
    for name, cols in {
        'cv_liquidez': ['mcuenta_corriente', 'mcaja_ahorro', 'mplazo_fijo_pesos'],
        'cv_deuda': ['mprestamos_personales', 'mprestamos_prendarios', 'mprestamos_hipotecarios'],
        'cv_digital': ['chomebanking_transacciones', 'cmobile_app_trx'],
        'cv_fisica': ['ccajas_transacciones', 'catm_trx'],
    }.items():
        g[name] = g[cols].sum(axis=1, min_count=1)
    for name, a, b in [
        ('cv_utilizacion','cv_msaldototal','cv_mlimitecompra'),
        ('cv_pago_saldo','cv_mpagado','cv_msaldototal'),
        ('cv_pago_minimo','cv_mpagado','cv_mpagominimo'),
        ('cv_liquidez_deuda','cv_liquidez','cv_deuda'),
        ('cv_ticket','cv_mconsumototal','cv_cconsumos'),
        ('cv_ticket_debito','mautoservicio','ctarjeta_debito_transacciones'),
    ]:
        g[name] = safe_ratio(g[a].to_numpy(), g[b].to_numpy())
    g['cv_fraccion_digital'] = safe_ratio(g.cv_digital.to_numpy(), (g.cv_digital + g.cv_fisica).to_numpy())
    g['cv_sin_actividad'] = np.where(g.ctrx_quarter.notna(), g.ctrx_quarter.eq(0).astype(float), np.nan)
    # Normalización independiente por mes; usa el archivo mensual completo, sin target.
    for col in [c for c in g if c.startswith('m') or c.startswith('cv_m') or c in ('cv_liquidez','cv_deuda')]:
        scale = g[col].abs().groupby(g.foto_mes).transform('max')
        g[col] = np.where(scale.eq(0), g[col], safe_ratio(g[col].to_numpy(), scale.to_numpy()))
    return g


def build(frame, month, spec, family):
    if family == 'B0':
        # Control idéntico al motor anterior, incluido el orden del redondeo.
        from preparacion_catalogo import matrix
        ids,x=matrix(frame,month,spec,spec['b0_columns'])
        return ids,x,list(spec['b0_columns'])
    f = clean(frame, spec, month)
    raw = spec['raw_columns']
    if family == 'B0':
        ids, h = calendar(f, month, raw, 2)
        cols = spec['b0_columns']
        j = {c:i for i,c in enumerate(raw)}
        out = []
        for c in cols:
            if c in j:
                out.append(h[0][:, j[c]])
            else:
                base, op = c.rsplit('__',1); k = int(op[-1])
                a = h[k][:,j[base]]
                out.append(a if op.startswith('lag') else h[0][:,j[base]] - a)
        x = np.column_stack(out)
    elif family == 'PAQ':
        period = f.foto_mes.to_numpy(np.int64) // 100 * 12 + f.foto_mes.to_numpy(np.int64) % 100
        keys = f.numero_de_cliente.to_numpy(np.int64) * 100_000 + period
        magnitudes = [v for v in raw if v not in he.BANDERAS + he.ESTADOS + he.FECHAS + he.EDADES]
        d = he.Datos(np.asfortranarray(f[raw].to_numpy(np.float32)), f.foto_mes.to_numpy(),
                     keys, pd.Index(keys), np.zeros(len(f),dtype=np.int8), raw,
                     magnitudes, spec['curated'], [(v,int(m)) for m, cs in spec['broken_masks'].items() for v in cs])
        p = SimpleNamespace(**{k:getattr(pe,k) for k in ['BLOQUE_FILAS','EPSILON','MINIMO_PREVIOS','FOTOS','LAGS_MV','LAGS_R']})
        # El saneamiento de Visa específico del original no se importa a ciegas.
        p.ROTO_NUEVO = ('__no_extra_mask__', 0)
        rows = np.flatnonzero(d.foto_mes == month)
        ids = f.iloc[rows].numero_de_cliente.to_numpy(np.int64)
        blocks = {}
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', RuntimeWarning)
            for maker in (he.bloque_ac, he.bloque_curada, he.bloques_ach4, he.bloque_mvh, he.bloque_r):
                blocks.update(maker(d, rows, p))
        order = pe.BLOQUES_PAQ_P3
        cols = [n for b in order for n in blocks[b][1]]
        x = np.hstack([blocks[b][0] for b in order])
    elif family == 'EMMANUEL':
        ids, h = calendar(f, month, raw, 2)
        arrays, cols = [h[0]], list(raw)
        # Se conserva historia de agregados; los resúmenes de tarjeta entran actuales.
        for j,c in enumerate(raw):
            if c.startswith(('Visa_', 'Master_')):
                continue
            a,b,d = [q[:,j].astype(np.float64) for q in h]
            vals = [b,a-b,d,a-d]
            names = [c+'_lag1',c+'_delta1',c+'_lag2',c+'_delta2']
            if c[0] in 'mc' and c not in ('cliente_edad','cliente_antiguedad','cliente_vip','cdescubierto_preacordado','ccajas_transacciones','cmobile_app_trx'):
                stack=np.stack([a,b,d]); n=np.isfinite(stack).sum(axis=0)
                avg=safe_ratio(np.nansum(stack,axis=0),n)
                mini=np.fmin.reduce(stack); maxi=np.fmax.reduce(stack)
                vals += [safe_ratio(a,b),safe_ratio(a,avg),avg,mini,maxi,safe_ratio(a,maxi)]
                names += [c+'_'+s for s in ('ratiolag1','ratioavg3','avg3','min3','max3','ratiomax3')]
            y=np.stack([d,b,a]);ok=np.isfinite(y); xx=np.array([0.,1.,2.])[:,None]
            n=ok.sum(0);sx=(ok*xx).sum(0);sy=np.where(ok,y,0).sum(0)
            slope=safe_ratio(n*(np.where(ok,y,0)*xx).sum(0)-sx*sy,n*(ok*xx*xx).sum(0)-sx*sx)
            vals += [slope]; names += [c+'_tend3']
            arrays.append(np.column_stack(vals)); cols += names
        x=np.hstack(arrays)
    elif family.startswith('CAROLINA'):
        g=intramonth(f)
        base=raw+[c for c in g if c.startswith('cv_')]
        ids,h=calendar(g,month,base,2)
        depth=int(family[-1])
        if depth==0:
            x=h[0];cols=base
        else:
            x=np.hstack([h[depth],h[0]-h[depth]])
            cols=[c+'_lag'+str(depth) for c in base]+[c+'_delta'+str(depth) for c in base]
    else:
        raise ValueError('Familia desconocida: '+family)
    with np.errstate(over='ignore'):
        x=np.asarray(x,dtype=np.float32)
    # Ratios extremos fuera de float32 pasan a faltante con regla común explícita.
    x[~np.isfinite(x)] = np.nan
    if len(cols)!=len(set(cols)) or x.shape!=(len(ids),len(cols)):
        raise ValueError('Esquema de features inválido')
    return ids,x,cols


def segment(frame, month):
    f=frame[frame.foto_mes.eq(month)].sort_values('numero_de_cliente')
    return ((f.Master_Finiciomora.gt(0)) | (f.Visa_Finiciomora.gt(0)) |
            f.Master_status.isin([6,7,9]) | f.Visa_status.isin([6,7,9])).to_numpy(dtype=bool,na_value=False)
