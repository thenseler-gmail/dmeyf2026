"""Calidad causal antes de features. No modifica el original ni consulta targets."""
from dataclasses import dataclass
import numpy as np
import pandas as pd


def previous(month, n=1):
    y,m=divmod(int(month),100);y,m=divmod(y*12+m-1-n,12);return y*100+m+1


def source(column):
    if column.startswith('Visa_'):return 'Visa'
    if column.startswith('Master_'):return 'Master'
    if any(s in column for s in ('rentabilidad','comision','margen')):return 'rentabilidad_comisiones'
    if any(s in column for s in ('cuenta','ahorro','saldo','plazo','inversion')):return 'cuentas_inversiones'
    if any(s in column for s in ('trx','transaccion','cajas','atm','callcenter','homebanking','mobile')):return 'actividad'
    if column.startswith('cliente_'):return 'cliente'
    return 'otros'


def profiles(f, columns):
    result={}
    for col in columns:
        v=f[col].to_numpy(dtype=float);finite=v[np.isfinite(v)]
        nonzero=np.abs(finite[finite!=0])
        result[col]={'missing':float((~np.isfinite(v)).mean()),'zero':float((v==0).mean()),
                     'unique':int(len(np.unique(finite))),
                     'q_abs_nonzero':np.quantile(nonzero,[.25,.5,.75,.9]).tolist() if len(nonzero)>=30 else None}
    return result


@dataclass
class Checked:
    clean: pd.DataFrame
    rank_view: pd.DataFrame
    report: dict


def check(frame,month,spec,history=(),metadata=None):
    """history contiene solo Checked anteriores, con originales perfilados y limpios.

    NaN invalida el valor observado para todas las features e históricos posteriores.
    rank_view conserva solo orden de montos afectados por un factor positivo:
    se usa exclusivamente por el respaldo sin historia y nunca para alimentar lags.
    """
    metadata=metadata or {};cols=spec['raw_columns']
    if not isinstance(metadata,dict):raise ValueError('INVALID_METADATA')
    if set(metadata)-{'source_months','complete_population'}:raise ValueError('UNKNOWN_METADATA_FIELD')
    if 'complete_population' in metadata and type(metadata['complete_population']) is not bool:raise ValueError('INVALID_POPULATION_METADATA')
    f=frame.copy(deep=True);issues=[]
    if any(c.startswith('clase') or c=='target' for c in f):raise ValueError('TARGET_IN_INPUT')
    if f.empty:raise ValueError('EMPTY_INPUT')
    if 'numero_de_cliente' not in f:raise ValueError('NO_CLIENT_ID')
    if 'foto_mes' not in f:
        f['foto_mes']=month;issues.append({'type':'MONTH_FROM_FILENAME','action':'use_explicit_expected_month'})
    for col in ['numero_de_cliente','foto_mes']:
        n=pd.to_numeric(f[col],errors='coerce')
        if n.isna().any() or not np.isfinite(n).all() or (n%1!=0).any():raise ValueError('INVALID_KEY:'+col)
        if (n<0).any() or (n>9000000000000).any():raise ValueError('ID_OUT_OF_SAFE_RANGE')
        f[col]=n.astype('int64')
    if not f.foto_mes.eq(month).all() or month%100 not in range(1,13):raise ValueError('WRONG_MONTH')
    if f.duplicated('numero_de_cliente').any():
        dedup=f.drop_duplicates()
        if dedup.duplicated('numero_de_cliente').any():raise ValueError('CONFLICTING_DUPLICATE_ID')
        issues.append({'type':'EXACT_DUPLICATES','removed':len(f)-len(dedup),'action':'deduplicate_exact_rows'})
        f=dedup.copy()
    missing=[c for c in cols if c not in f]
    extra=[c for c in f if c not in cols+['numero_de_cliente','foto_mes']]
    f=f.reindex(columns=['numero_de_cliente','foto_mes']+cols).sort_values('numero_de_cliente').reset_index(drop=True)
    for col in cols:
        numeric=pd.to_numeric(f[col],errors='coerce')
        invalid=(f[col].notna()&numeric.isna())|np.isinf(numeric.astype(float))
        if invalid.any():issues.append({'type':'INVALID_VALUES','column':col,'count':int(invalid.sum()),'action':'mark_missing'})
        f[col]=numeric.replace([np.inf,-np.inf],np.nan).astype('float32')
    if missing:issues.append({'type':'MISSING_COLUMNS','columns':missing,'action':'mark_missing'})
    if extra:issues.append({'type':'EXTRA_COLUMNS','columns':extra,'action':'ignore_uncontracted_columns'})
    original_profile=profiles(f,cols)
    history=sorted(history,key=lambda h:h.report['month'])
    if any(h.report['month']>=month for h in history):raise ValueError('FUTURE_REFERENCE')
    recent=[h for h in history if h.report['month']>=previous(month,3)]
    marked={c:'MISSING_COLUMN' for c in missing};scaled={}
    known=spec.get('broken_masks',{}).get(str(month),[])
    for col in known:marked[col]='KNOWN_DEFECT_2019'
    for col,stats in original_profile.items():
        refs=[h.report['clean_profile'][col] for h in recent if col in h.report['clean_profile']]
        if not refs:continue
        ref_missing=float(np.median([r['missing'] for r in refs]));ref_zero=float(np.median([r['zero'] for r in refs]))
        reason=None
        if stats['missing']>=.95 and ref_missing<=.5:reason='MASS_MISSING'
        elif stats['zero']>=.95 and ref_zero<=.5:reason='MASS_ZERO'
        elif stats['unique']==1 and stats['zero']==0 and np.median([r['unique'] for r in refs])>=5:reason='NEW_CONSTANT'
        if reason is None and any(col in h.report['marked_columns'] for h in recent):
            if stats['missing']>=.95:reason='PERSISTENT_MISSING'
            elif stats['zero']>=.95:reason='PERSISTENT_ZERO'
        if reason:marked[col]=reason;continue
        # Sin prueba de factor positivo, no se modifica una distribución diferente.
        q=stats['q_abs_nonzero'];reference=[r['q_abs_nonzero'] for r in refs if r['q_abs_nonzero']]
        if col.startswith('m') and q and reference:
            ref=np.median(reference,axis=0);ratios=np.asarray(q)/ref
            for factor in (.001,.01,.1,10.,100.,1000.):
                if np.all((ratios/factor>=1/1.5)&(ratios/factor<=1.5)):
                    scaled[col]=factor;marked[col]='SCALE_SUSPECT';break
    dates=metadata.get('source_months',{})
    if not isinstance(dates,dict):raise ValueError('INVALID_SOURCE_METADATA')
    groups_expected={source(c) for c in cols}
    if set(dates)-groups_expected:raise ValueError('UNKNOWN_SOURCE_METADATA')
    for group,updated in dates.items():
        if type(updated) is not int or updated%100 not in range(1,13) or updated<190001:raise ValueError('INVALID_SOURCE_MONTH')
        if int(updated)<month:
            affected=[c for c in cols if source(c)==group]
            for col in affected:marked[col]='STALE_SOURCE'
            issues.append({'type':'STALE_SOURCE','source':group,'updated_month':int(updated),'columns':affected,'action':'mark_missing'})
        elif int(updated)>month:raise ValueError('FUTURE_SOURCE_METADATA')
    rank=f.copy()
    for col,reason in marked.items():
        f[col]=np.nan
        if reason!='SCALE_SUSPECT':rank[col]=np.nan
    groups={}
    for col,reason in marked.items():groups.setdefault((source(col),reason),[]).append(col)
    for (group,reason),columns in sorted(groups.items()):
        issues.append({'type':reason,'source':group,'columns':columns,'action':'mark_missing_before_history',
                       'scale_factors':{c:scaled[c] for c in columns if c in scaled}})
    previous_count=len(history[-1].clean) if history else None
    population_ratio=len(f)/previous_count if previous_count else None
    incomplete=metadata.get('complete_population') is False
    if population_ratio is not None and abs(population_ratio-1)>=.1:
        incomplete=True;issues.append({'type':'POPULATION_CHANGE','ratio':population_ratio,'action':'score_only_present_ids_and_flag_incomplete'})
    if incomplete:issues.append({'type':'INCOMPLETE_POPULATION','action':'do_not_infer_churn_from_absence'})
    if history and history[-1].report['month']!=previous(month):
        issues.append({'type':'HISTORY_GAP','previous_available':history[-1].report['month'],'action':'calendar_missing_not_previous_row'})
    segments=[]
    # Agregados de negocio; no inferir defectos a partir de un cambio de mezcla.
    labels=pd.Series('todos',index=f.index)
    if 'cliente_antiguedad' in f:
        labels=pd.cut(f.cliente_antiguedad,[-np.inf,6,24,np.inf],labels=['hasta6','7a24','mas24']).astype('object').fillna('sin_antiguedad')
    for label in sorted(labels.unique()):
        idx=labels.eq(label)
        for group in sorted({source(c) for c in cols}):
            group_cols=[c for c in cols if source(c)==group]
            vals=f.loc[idx,group_cols].to_numpy(float)
            segments.append({'segment':str(label),'source':group,'clients':int(idx.sum()),'missing_fraction':float(np.isnan(vals).mean()),'zero_fraction':float((vals==0).mean())})
    report={'month':month,'rows':len(f),'issues':issues,'marked_columns':marked,'scale_factors':scaled,
            'original_profile':original_profile,'clean_profile':profiles(f,cols),'segments':segments,
            'population_ratio':population_ratio,'population_complete_verified':metadata.get('complete_population') is True and not incomplete,
            'population_suspect':incomplete,'source_freshness':('all_sources_current_metadata' if set(dates)==groups_expected and all(v==month for v in dates.values()) else 'partial_or_stale_metadata') if dates else 'unknown_no_metadata',
            'original_preserved':True,'imputation':'none','status':'DEGRADED' if marked or incomplete else 'NORMAL'}
    return Checked(f,rank,report)


def sequence(frame,spec,metadata=None):
    checked=[]
    for month in sorted(frame.foto_mes.unique()):
        checked.append(check(frame.loc[frame.foto_mes.eq(month)],int(month),spec,checked,(metadata or {}).get(int(month))))
    return checked


def quality_features(history,month,spec):
    current=next(h for h in history if h.report['month']==month)
    ids=current.clean.numero_de_cliente.to_numpy(np.int64);cols=spec['curated']
    by_month={h.report['month']:h.clean.set_index('numero_de_cliente') for h in history if h.report['month']<=month}
    values=[]
    for k in range(6):
        past=by_month.get(previous(month,k))
        values.append(np.full((len(ids),len(cols)),np.nan) if past is None else past.reindex(ids)[cols].to_numpy(float))
    valid=np.isfinite(np.stack(values));count=valid.sum(0)
    age=np.where(valid,np.arange(6)[:,None,None],99).min(0).astype(float);age[age==99]=np.nan
    current_valid=valid[0].astype(float)
    out=np.column_stack([count,age,current_valid]).astype('float32')
    names=[f'Q_{stat}_{c}' for stat in ('valid_count6','age_last_valid','current_valid') for c in cols]
    return ids,out,names


def limited_fill(history,month,columns,max_age=2):
    """Alternativa explícita, no activada por defecto; la edad acompaña cada relleno."""
    if max_age not in (0,1,2):raise ValueError('MAX_AGE_NOT_VALIDATED')
    current=next(h for h in history if h.report['month']==month).clean.copy()
    ids=current.numero_de_cliente.to_numpy();ages=np.zeros((len(ids),len(columns)),dtype='int8')
    for age in range(1,max_age+1):
        old=next((h for h in history if h.report['month']==previous(month,age)),None)
        if old is None:continue
        source_values=old.clean.set_index('numero_de_cliente').reindex(ids)[columns].to_numpy(float)
        values=current[columns].to_numpy(float,copy=True);mask=np.isnan(values)&np.isfinite(source_values)
        values[mask]=source_values[mask];ages[mask]=age;current[columns]=values
    return current,ages
