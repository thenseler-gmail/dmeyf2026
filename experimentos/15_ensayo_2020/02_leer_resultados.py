"""Etapa 15, paso 4: qué pasó en cada mes del ensayo -> resultados/ensayo.json.

Lee lo que dejó correr_vm.sh en el runtime (y en la copia del sintético):
  - logs/procesar_<mes>.json   el resumen que imprime `procesar`;
  - logs/tiempo_<mes>.txt      GNU time: reloj y memoria máxima del proceso;
  - reports/workflow/<intento>/*.json   un reporte por nodo (guardia, reentrenamiento,
    columnas, puntajes, envíos), con sus segundos y sus avisos.
Por mes: tiempos por nodo contra los 900 s, la guardia (columnas marcadas y reparadas,
contra qué mes y cuánto pesan en MAIN), el reentrenamiento (si entrenó o usó el respaldo),
envíos, avisos y las evaluaciones de campañas maduras (enero a abril), junto a las del
ensayo del 1/12. La ganancia de 2020 es seguimiento: no decide estrategias.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/15_ensayo_2020/02_leer_resultados.py            todo -> resultados/ensayo.json
  .venv/bin/python experimentos/15_ensayo_2020/02_leer_resultados.py --mes 202003   una línea (correr_vm.sh)
  .venv/bin/python experimentos/15_ensayo_2020/02_leer_resultados.py --runtime <carpeta> --sintetico-runtime <carpeta>
"""
import argparse
import collections
import json
import re
import sys
from pathlib import Path

from comun_ensayo import AQUI, REPO, escribir_json, parametros

sys.path.insert(0, str(REPO / 'experimentos' / '04_meses_rotos'))
from roturas import leer_importancia  # noqa: E402

PRESUPUESTO = 900   # la consigna: el mes en 900 s o menos. El tope de una corrida (budget_seconds) puede ser menor, como en la muestra
# Ensayo del 1/12 (docs/RESULTADO_SEIS_MESES_20261201.md:24-33): pipeline sin reentrenamiento
# ni guardia, con el MAIN original (el rearmado tiene que ser idéntico) y la misma política de envíos. Ganancia en M.
# control_sin90 no corrió el 1/12 (la comparación de entonces era BASE_EQ, reemplazada en la etapa 16).
ENSAYO_0112 = {'tp_main_optuna27': {202001: 264.55, 202002: 34.65, 202003: 160.05, 202004: 191.95}}
ref = lambda x: 'sin ensayo del 1/12' if x is None else f'{x:.2f}'


def leer(path):
    try:
        texto = Path(path).read_text(encoding='utf-8')
        return json.loads(texto) if texto.strip() else None
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def tiempo_gnu(path):
    """Reloj (s) y memoria máxima (GB) de un archivo de GNU time -v."""
    try:
        texto = Path(path).read_text(encoding='utf-8')
    except FileNotFoundError:
        return None
    r = {}
    m = re.search(r'Elapsed \(wall clock\) time \(h:mm:ss or m:ss\): ([\d:.]+)', texto)
    if m:
        partes = [float(x) for x in m.group(1).split(':')]
        r['reloj_s'] = round(sum(x * 60 ** i for i, x in enumerate(reversed(partes))), 2)
    m = re.search(r'Maximum resident set size \(kbytes\): (\d+)', texto)
    if m:
        r['memoria_max_gb'] = round(int(m.group(1)) / 1024 ** 2, 2)
    m = re.search(r'Exit status: (\d+)', texto)
    if m:
        r['codigo_salida'] = int(m.group(1))
    return r


def fallo_del_mes(root, mes):
    """Si `procesar` falló, el workflow dejó failure.json en la carpeta del intento."""
    for f in sorted((root / 'reports/workflow').glob('*/failure.json')):
        r = leer(f)
        if r and r.get('month') == mes:
            return dict(intento=f.parent.name, error_type=r.get('error_type'))
    return None


def importancia_main():
    return {r['variable']: r['importancia_pct'] for r in leer_importancia()}


def control_clase(check):
    """Etapa 30: tasa de positivos de cada mes de la ventana y qué hizo el control (None si no corrió)."""
    if not check:
        return None
    pct = lambda x: None if x is None else round(100 * x, 2)
    return dict(aviso_desde_pct=pct(check.get('max_positive_rate')),
                afuera_desde_pct=pct(check.get('exclude_positive_rate')),
                meses=[dict(mes=c['month'], positivos_pct=pct(c['positive_rate']),
                            sospechoso=c.get('suspect', False), afuera=c.get('excluded', False))
                       for c in check.get('months', [])])


def mes(root, m, imp):
    root = Path(root)
    resumen = leer(root / 'logs' / f'procesar_{m}.json')
    tiempo = tiempo_gnu(root / 'logs' / f'tiempo_{m}.txt')
    if not resumen or resumen.get('status') != 'TRIAL_COMPLETED':
        return dict(mes=m, estado='FALLÓ' if (root / 'logs' / f'procesar_{m}.json').exists() else 'NO CORRIÓ',
                    fallo=fallo_del_mes(root, m), tiempo_proceso=tiempo)
    carpeta = root / 'reports/workflow' / resumen['attempt_id']
    reportes = {f.stem: leer(f) for f in sorted(carpeta.glob('*.json'))}

    avisos = collections.Counter()
    for r in reportes.values():
        for issue in (r or {}).get('issues', []):
            avisos[issue['code']] += 1
    # Etapa 25: los avisos del saneado van al reporte de validación, que no está en reports/workflow.
    # Se rearman con la misma función del pipeline, desde el resumen del saneado que trae `procesar`.
    saneado = resumen.get('sanitized')
    if saneado and saneado.get('status') == 'SANITIZED':
        from churn_pipeline.validation.sanitize import sanitize_issues
        for issue in sanitize_issues(saneado):
            avisos[issue.code] += 1

    guardia = reportes.get('guard') or {}
    marcas = guardia.get('marks', {})
    reparadas = guardia.get('repaired', {})
    g = dict(estado=guardia.get('status'), error_type=guardia.get('error_type'),
             columnas_revisadas=guardia.get('columns_checked'), primer_mes=guardia.get('first_month'),
             marcadas=len(marcas), reparadas=len(reparadas),
             referencias_de_lo_reparado=dict(collections.Counter(str(v['reference']) for v in reparadas.values())),
             peso_main_reparadas_pct=round(sum(imp.get(c, 0) for c in reparadas), 2),
             peso_main_marcadas_sin_reparar_pct=round(sum(imp.get(c, 0) for c in marcas if c not in reparadas), 2),
             marcadas_sin_reparar={c: v['types'] for c, v in marcas.items() if c not in reparadas},
             # Etapa 21: la reparación por familia anota `with_reference` y `rule`; la de ceros, `with_value`.
             reparadas_detalle={c: dict(referencia=v['reference'], regla=v.get('rule', 'ceros'),
                                        con_valor=v.get('with_value', v.get('with_reference')),
                                        peso_main_pct=imp.get(c, 0)) for c, v in reparadas.items()},
             segundos=guardia.get('seconds'))

    refresco = reportes.get('refresh') or {}
    t_ref = refresco.get('timings') or {}
    rf = dict(origen=refresco.get('source'), release=refresco.get('release_id'), ventana=refresco.get('window'),
              meses_entrenamiento=refresco.get('training_months'), filas=refresco.get('training_rows'),
              error_type=refresco.get('error_type'), error=refresco.get('error'),
              segundos=refresco.get('seconds'), segundos_por_semilla=t_ref.get('seconds_per_seed'),
              control_clase=control_clase(refresco.get('label_check')))

    nodos = dict(ingesta=resumen.get('ingestion_seconds'), guardia=guardia.get('seconds'),
                 faltantes=(reportes.get('missing') or {}).get('seconds'), reentrenamiento=refresco.get('seconds'))
    for s in resumen['strategies']:
        nodos[f'puntajes_{s}'] = (reportes.get(f'{s}_scores') or {}).get('seconds')
    columnas = [dict(estrategia=c['strategy'], guardadas=c.get('saved'), segundos=c.get('seconds'),
                     podadas=c.get('pruned')) for c in resumen.get('matrix_cache', [])]
    llegada = resumen.get('arrival_to_artifacts_seconds')
    tope = resumen.get('budget_seconds') or PRESUPUESTO
    return dict(
        mes=m, estado='PUBLICADO', intento=resumen['attempt_id'],
        segundos_llegada_a_publicacion=round(llegada, 1) if llegada is not None else None,
        segundos_procesar=round(resumen.get('seconds', 0), 1), tope_s=tope,
        dentro_del_tope=resumen.get('within_budget'),
        dentro_de_900=bool(resumen.get('within_budget')) and llegada is not None and llegada <= PRESUPUESTO,
        margen_s=round(tope - llegada, 1) if llegada is not None else None,
        saneado=None if not saneado else {k: saneado.get(k) for k in (
            'status', 'absent_columns', 'rows_read', 'rows_written', 'rows_dropped', 'rows_kept_empty',
            'duplicates_dropped', 'values_blanked', 'original_errors')},
        tiempo_proceso=tiempo, nodos_s={k: (round(v, 1) if isinstance(v, (int, float)) else v) for k, v in nodos.items()},
        guardia=g, reentrenamiento=rf, columnas_guardadas=columnas,
        envios={c['strategy']: dict(envios=c['sends'], clientes=c['rows'], release=c['release_id'])
                for c in resumen['campaigns']},
        campanias={c['campaign_id']: c['strategy'] for c in resumen['campaigns']},
        avisos=dict(sorted(avisos.items())),
        publicado=dict(csv=Path(resumen['artifacts']['marketing']['path']).name,
                       paginas=sorted(k for k in resumen['artifacts'] if k != 'marketing'),
                       quarto=bool(resumen.get('presentation'))),
        evaluaciones=resumen.get('matured_evaluations', []))


def evaluaciones(meses):
    """Campañas maduras: la última evaluación de cada mes y estrategia, junto a la del 1/12."""
    estrategia = {}
    for r in meses:
        estrategia.update(r.get('campanias', {}))
    ultimas = {}
    for r in meses:
        for ev in r.get('evaluaciones', []):
            for res in ev['results']:
                s = estrategia.get(res['campaign_id'])
                if s:
                    ultimas[(ev['month'], s)] = dict(mes=ev['month'], estrategia=s,
                        ganancia_m=round(res['month_gain'] / 1e6, 2), auc=round(res['auc'], 6),
                        baja2_contactadas=res['contacted_baja2'], evaluado_al_entrar=r['mes'],
                        ensayo_0112_m=ENSAYO_0112.get(s, {}).get(ev['month']))
    filas = sorted(ultimas.values(), key=lambda x: (x['mes'], x['estrategia']))
    totales = {}
    for s in sorted({f['estrategia'] for f in filas}):
        propias = [f for f in filas if f['estrategia'] == s]
        totales[s] = dict(meses=[f['mes'] for f in propias], ganancia_m=round(sum(f['ganancia_m'] for f in propias), 2),
                          ensayo_0112_m=round(sum(f['ensayo_0112_m'] for f in propias), 2)
                          if all(f['ensayo_0112_m'] is not None for f in propias) else None)
    return filas, totales


def linea(r):
    if r['estado'] != 'PUBLICADO':
        return f'{r["mes"]}: {r["estado"]} {r.get("fallo") or ""}'
    g, rf = r['guardia'], r['reentrenamiento']
    mem = (r.get('tiempo_proceso') or {}).get('memoria_max_gb')
    familia = sum(1 for v in g['reparadas_detalle'].values() if v['regla'] == 'familia')
    cc = rf.get('control_clase')
    clase = ''
    if cc and cc['meses']:
        clase = (f' | clase: positivos {", ".join(f"{c["mes"]} {c["positivos_pct"]} %" for c in cc["meses"])}'
                 f' (aviso desde {cc["aviso_desde_pct"]} %); sospechosos {sum(c["sospechoso"] for c in cc["meses"])},'
                 f' afuera {sum(c["afuera"] for c in cc["meses"])}')
    s = r.get('saneado')
    saneo = '' if not s else (f' | saneado: {s["rows_read"]} filas leídas, {s["rows_written"]} escritas,'
                              f' {s.get("rows_kept_empty") or 0} cortadas conservadas, {s["duplicates_dropped"]} repetidas,'
                              f' faltaba {", ".join(s["absent_columns"]) or "ninguna"}')
    return (f'{r["mes"]}: {r["segundos_llegada_a_publicacion"]:.0f} s de {r.get("tope_s", PRESUPUESTO)} (margen {r["margen_s"]:.0f} s'
            f'{f", memoria {mem} GB" if mem else ""}) | guardia {g["marcadas"]} marcadas, {g["reparadas"]} reparadas'
            f' ({familia} por familia; {g["peso_main_reparadas_pct"]} % de MAIN)'
            f' | reentrenamiento {rf["origen"]} {rf["segundos"]} s{clase}'
            f' | envíos {", ".join(f"{k} {v["envios"]}" for k, v in r["envios"].items())}'
            f'{saneo} | avisos {sum(r["avisos"].values())}')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--parametros', type=Path)
    ap.add_argument('--mes', type=int, help='Solo una línea con ese mes')
    ap.add_argument('--sintetico', action='store_true', help='Con --mes: el mes está en la copia del sintético')
    ap.add_argument('--runtime', type=Path, help='Otro runtime (por ejemplo, el traído de la VM)')
    ap.add_argument('--sintetico-runtime', type=Path)
    ap.add_argument('--control', type=Path)
    ap.add_argument('--salida', type=Path, help='Por omisión resultados/ensayo.json (con otro parametros.json, en su carpeta de control)')
    a = ap.parse_args()
    p = parametros(a.parametros)
    rt = (a.runtime or p['runtime']).resolve()
    rts = (a.sintetico_runtime or p['runtime_sintetico']).resolve()
    ctrl = (a.control or p['control']).resolve()
    imp = importancia_main()
    salida = a.salida or (ctrl / 'ensayo.json' if a.parametros else AQUI / 'resultados' / 'ensayo.json')

    if a.mes:
        print(linea(mes(rts if a.sintetico else rt, a.mes, imp)), flush=True)
        return

    meses = [mes(rt, m, imp) for m in p['meses_ensayo']]
    for r in meses:
        print(linea(r))
    filas, totales = evaluaciones(meses)
    print('\nCampañas maduras (seguimiento, no criterio), ganancia en M (ensayo del 1/12 entre paréntesis):')
    for f in filas:
        print(f'  {f["mes"]} {f["estrategia"]:<18} {f["ganancia_m"]:>8.2f} ({ref(f["ensayo_0112_m"])})  AUC {f["auc"]}')
    for s, t in totales.items():
        print(f'  total {s:<18} {t["ganancia_m"]:>8.2f} ({ref(t["ensayo_0112_m"])}) en {len(t["meses"])} meses')

    sint = None
    if (rts / 'logs' / f'procesar_{p["sintetico"]["mes"]}.json').exists():
        sint = mes(rts, p['sintetico']['mes'], imp)
        antes, despues = leer(ctrl / 'huella_antes.json'), leer(ctrl / 'huella_despues.json')
        sint['base_de_junio_intacta'] = (antes == despues) if antes and despues else None
        roto = (leer(p['csv'] / 'manifiesto.json') or {}).get('sintetico') or \
               (leer(AQUI / 'resultados' / 'csv.json') or {}).get('sintetico')
        if roto:
            sint['roturas'] = {r['columna']: r['tipo'] for r in roto['roturas']}
            marcas = set(sint['guardia'].get('marcadas_sin_reparar', {})) | set(sint['guardia'].get('reparadas_detalle', {}))
            sint['roturas_marcadas'] = {c: c in marcas for c in sint['roturas']}
        print(f'\nSintético (copia de la base): {linea(sint)}')
        if roto:
            print(f'  roturas marcadas por la guardia: {sint["roturas_marcadas"]}')
        print(f'  base de junio intacta: {sint["base_de_junio_intacta"]}')

    publicados = [r for r in meses if r['estado'] == 'PUBLICADO']
    resultado = dict(
        que_es='Etapa 15: primer ensayo de producción 202001-06 desde una base vacía (seguimiento, no criterio).',
        runtime=rt.name, meses=[{k: v for k, v in r.items() if k not in ('evaluaciones', 'campanias')} for r in meses],
        todos_publicados=len(publicados) == len(meses),
        todos_dentro_de_900=all(r.get('dentro_de_900') for r in publicados) and len(publicados) == len(meses),
        todos_dentro_del_tope=all(r.get('dentro_del_tope') for r in publicados) and len(publicados) == len(meses),
        mes_mas_lento_s=max((r['segundos_llegada_a_publicacion'] for r in publicados), default=None),
        evaluaciones=filas, totales_evaluados=totales,
        historia=dict(guardar_columnas=leer(rt / 'logs' / 'guardar_columnas.json'),
                      tiempo_guardar_columnas=tiempo_gnu(rt / 'logs' / 'tiempo_guardar_columnas.txt'),
                      tiempo_cargar={m: tiempo_gnu(rt / 'logs' / f'tiempo_cargar_{m}.txt') for m in p['meses_historia']}),
        sintetico=None if sint is None else {k: v for k, v in sint.items() if k not in ('evaluaciones', 'campanias')})
    escribir_json(salida, resultado)
    print(f'\n-> {salida}')


if __name__ == '__main__':
    main()
