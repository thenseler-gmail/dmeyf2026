"""Etapa 26, paso 3 (en la Mac, después de la VM): cuánto gana el límite de antigüedad de la referencia.

Para cada escenario (rota, limpia) compara la corrida de la VM (guardia con familias y límite,
k de config/e2e_trial.json) con la corrida de la etapa 21 (guardia con familias, lo que hace hoy
tp3-pipeline), con el evaluador del banco (01_banco_2019/evaluar_banco.py), para las dos
estrategias:
  - oficial (tp_main_optuna27: MAIN que se reentrena cada mes);
  - comparación (control_sin90: estático).

Ganancia esperada por mes = 0,75 x (rota) + 0,25 x (limpia), con el peso fijado antes de medir
(el de las etapas 09 a 21). La regla de merge mira la de la oficial, promedio de 201908-10.
Intervalo aproximado como en las etapas 09 y 21: combina los dos bootstrap pareados de clientes
como si fueran independientes, sin la variación entre meses.

Corta con error si, en algún escenario:
  1. la base no publica lo de la etapa 21;
  2. la corrida no tiene el límite en la guardia, o sus reparaciones (resumen del banco) y sus
     aceptadas (ops.guard_accepted de la base de la corrida) no son las de la lista de la Mac
     (resultados/lista_reparaciones_<escenario>.json);
  3. los meses de control de la lista (anteriores al primer cambio; 201908) no publican lo mismo
     que la etapa 21, byte a byte: el CSV para marketing y las campañas de las dos estrategias.
     Es el control de que el código de hoy (etapas 22 y 23) no cambia el banco;
  4. algún mes no se reentrenó (`REFRESHED`): con un corte, la diferencia mezclaría el respaldo;
  5. algún mes no se publicó, o el mes que corre en paralelo (como producción) tardó más de 900 s.
Los meses que el banco corre en serie (201908 y 201909) se informan, pero no cuentan para los
900 s: en producción las dos estrategias corren en paralelo.

Escribe resultados/comparacion_<escenario>_<estrategia>.json (salida del evaluador) y
resultados/ganancia_esperada.json (resumen).

Uso (desde la raíz del repo, con el tar de la VM extraído en <runs>/vm_c2-antiguedad-guardia/):
  PYTHONPATH=src <venv>/bin/python experimentos/26_antiguedad_guardia/02_comparar.py --runs <carpeta runs>
"""
import argparse
import hashlib
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
BANCO = AQUI.parent / '01_banco_2019'
REPO = AQUI.parents[1]
ETAPA_12 = AQUI.parent / '12_integrar_guardia'
sys.path.insert(0, str(BANCO))
from comun import escribir_json, parametros  # noqa: E402

PESO = dict(rota=0.75, limpia=0.25)
ESTRATEGIAS = dict(oficial='tp_main_optuna27', comparacion='control_sin90')
CARPETA = dict(rota='roto', limpia='limpio')
# Lo que publicó la oficial en la etapa 21 (21_familias_guardia/resultados/ganancia_esperada.json).
GANANCIA_21 = dict(rota={201908: 201850000, 201909: 254650000, 201910: 295350000},
                   limpia={201908: 211750000, 201909: 267850000, 201910: 304150000})


def parametros_absolutos(escenario, runs, candidata, carpeta_tmp):
    """Los parámetros de la etapa con runs/ en otra carpeta (el worktree no tiene runs/)."""
    crudo = json.loads((AQUI / f'parametros_{escenario}.json').read_text(encoding='utf-8'))
    for clave in ('fuente_bloques', 'csv', 'releases'):
        crudo[clave] = str(runs / Path(crudo[clave]).relative_to('../../runs'))
    crudo['dataset'] = str((AQUI / crudo['dataset']).resolve())
    crudo['runtime'] = str(candidata)
    path = Path(carpeta_tmp) / f'parametros_{escenario}.json'
    path.write_text(json.dumps(crudo, ensure_ascii=False), encoding='utf-8')
    return path


def comparar(escenario, est, p_path, base, candidata):
    salida = AQUI / 'resultados' / f'comparacion_{escenario}_{est}.json'
    salida.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, str(BANCO / 'evaluar_banco.py'), '--parametros', str(p_path),
                    '--base', str(base), '--candidata', str(candidata),
                    '--estrategia-base', est, '--estrategia-candidata', est, '--salida', str(salida)],
                   cwd=REPO, check=True, capture_output=True, text=True)
    r = json.loads(salida.read_text(encoding='utf-8'))
    c = r['comparacion']
    fila = lambda ev, mes: next((x for x in ev['por_mes'] if x['mes'] == mes and x['estrategia'] == est), None)
    dif = {int(k): v for k, v in c['diferencia_por_mes_M'].items()}
    ic = {int(k): v for k, v in c['bootstrap_clientes']['ic95_por_mes_M'].items()}
    meses = []
    for mes in parametros(p_path)['meses_nuevos']:
        fb, fc = fila(r['base'], mes), fila(r['candidata'], mes)
        meses.append(dict(mes=mes, base_M=round(fb['ganancia'] / 1e6, 2) if fb else 0.0,
                          limite_M=round(fc['ganancia'] / 1e6, 2) if fc else 0.0,
                          diferencia_M=round(dif[mes], 2), ic95_M=[round(x, 2) for x in ic.get(mes, [0.0, 0.0])],
                          ganancia_base=fb['ganancia'] if fb else None,
                          baja2_estimulados_base=fb['baja2_estimulados'] if fb else 0,
                          baja2_estimulados_limite=fc['baja2_estimulados'] if fc else 0))
    return dict(estrategia=est, base=str(base), candidata=str(candidata), meses=meses,
                diferencia_promedio_M=round(c['diferencia_promedio_M'], 2),
                ic95_promedio_M=[round(x, 2) for x in c['bootstrap_clientes']['ic95_promedio_M']],
                replicas_a_favor=c['bootstrap_clientes'].get('proporcion_replicas_a_favor'),
                meses_sin_publicar=c['meses_sin_publicacion_candidata'])


def combinar(rota, limpia):
    meses = [dict(mes=fr['mes'], esperada_M=round(PESO['rota'] * fr['diferencia_M'] + PESO['limpia'] * fl['diferencia_M'], 2))
             for fr, fl in zip(rota['meses'], limpia['meses'])]
    centro = PESO['rota'] * rota['diferencia_promedio_M'] + PESO['limpia'] * limpia['diferencia_promedio_M']
    de = lambda ic: (ic[1] - ic[0]) / 3.92
    sd = math.hypot(PESO['rota'] * de(rota['ic95_promedio_M']), PESO['limpia'] * de(limpia['ic95_promedio_M']))
    return dict(meses=meses, esperada_promedio_M=round(centro, 2),
                ic95_aproximado_M=[round(centro - 1.96 * sd, 2), round(centro + 1.96 * sd, 2)])


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def local(vm_path, runtime):
    """Ruta de la VM (…/runs/<corrida>/x/y) dentro de la corrida traída a la Mac."""
    partes = Path(vm_path).parts
    i = next(i for i, x in enumerate(partes) if x.startswith('banco_2019_'))
    return runtime.joinpath(*partes[i + 1:])


def procesados(runtime):
    return {int(f.stem.split('_')[1]): json.loads(f.read_text(encoding='utf-8'))
            for f in sorted((runtime / 'banco').glob('procesado_*.json'))}


def controles(escenario, base, candidata, esperado_12):
    problemas = []
    preparado = json.loads((candidata / 'banco' / 'preparado.json').read_text(encoding='utf-8'))
    proc, proc_base = procesados(candidata), procesados(base)
    gh = preparado.get('guardia_historia') or {}
    g = preparado.get('guardia') or {}
    k = json.loads((REPO / 'config' / 'e2e_trial.json').read_text(encoding='utf-8'))['guard']['max_reference_age']
    if gh.get('rangos_sha256') != esperado_12['rangos_201907_sha256'] or g.get('ranges_sha256') != esperado_12['guard_ranges_sha256']:
        problemas.append('Rangos de la guardia distintos de los fijados')
    if not g.get('families_sha256') or g.get('max_reference_age') != k:
        problemas.append(f'La corrida no tiene las familias y el límite k = {k} en la guardia')
    lista = json.loads((AQUI / 'resultados' / f'lista_reparaciones_{escenario}.json').read_text(encoding='utf-8'))
    corrida = sorted(f'{gh.get("mes")} {c}' for c in (gh.get('reparadas') or {}))
    for m, x in proc.items():
        corrida += sorted(f'{m} {c}' for c in ((x.get('guardia') or {}).get('repaired') or {}))
    # El resumen del banco guarda solo lo reparado: las aceptadas se leen de la base de la corrida.
    import duckdb
    with duckdb.connect(str(candidata / 'state' / 'churn.duckdb'), read_only=True) as db:
        aceptadas = [f'{m} {c}' for m, c in db.execute('SELECT month, column_name FROM ops.guard_accepted ORDER BY 1, 2').fetchall()]
    mac = sorted(f'{m} {c}' for m, v in lista['por_mes_con_limite'].items()
                 for c in [*v['reparadas_ceros'], *v['reparadas_familia']])
    if sorted(corrida) != mac:
        problemas.append(f'Reparaciones distintas de la lista de la Mac: solo VM {sorted(set(corrida) - set(mac))}, '
                         f'solo Mac {sorted(set(mac) - set(corrida))}')
    if sorted(aceptadas) != sorted(lista['aceptadas']):
        problemas.append(f'Aceptadas distintas de la lista de la Mac: VM {aceptadas}, Mac {lista["aceptadas"]}')
    identicos = {}
    for m in map(int, lista['meses_control']):
        if m not in proc or m not in proc_base:
            continue
        pares = [(proc_base[m]['csv_marketing'], proc[m]['csv_marketing'])]
        pares += [(proc_base[m]['campañas'][e]['output'], proc[m]['campañas'][e]['output']) for e in ESTRATEGIAS.values()]
        iguales = all(sha(local(b, base)) == sha(local(c, candidata)) for b, c in pares)
        identicos[str(m)] = iguales
        if not iguales:
            problemas.append(f'{m} (mes de control) no publica lo mismo que la etapa 21')
    sin_refresco = [m for m, x in proc.items() if (x.get('refresco') or {}).get('source') != 'REFRESHED']
    if sin_refresco:
        problemas.append(f'Meses sin reentrenamiento (cayeron al respaldo): {sin_refresco}')
    faltan = [m for m in (201908, 201909, 201910) if m not in proc]
    lentos = [m for m, x in proc.items() if x['paralelo'] and not x['dentro_de_900']]
    if faltan or lentos:
        problemas.append(f'Meses sin publicar {faltan} o, en paralelo, de más de 900 s {lentos}')
    tiempos = {str(m): dict(segundos=x['segundos_copia_a_salida'], paralelo=x['paralelo'],
                            segundos_etapa_21=proc_base.get(m, {}).get('segundos_copia_a_salida'),
                            guardia_s=(x.get('guardia') or {}).get('seconds'),
                            reentrenamiento_s=(x.get('refresco') or {}).get('seconds'))
               for m, x in proc.items()}
    return problemas, dict(reparaciones=len(corrida), aceptadas=aceptadas, meses_control_identicos=identicos,
                           tiempos_por_mes=tiempos)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--runs', type=Path, required=True, help='Carpeta runs/ con fuente_main y las corridas')
    ap.add_argument('--base', type=Path, help='Corridas de la etapa 21 (por defecto, <runs>/vm_c2-familias-guardia/runs)')
    ap.add_argument('--candidata', type=Path, help='Corridas de esta etapa (por defecto, <runs>/vm_c2-antiguedad-guardia/runs)')
    a = ap.parse_args()
    runs = a.runs.resolve()
    base_dir = (a.base or runs / 'vm_c2-familias-guardia' / 'runs').resolve()
    cand_dir = (a.candidata or runs / 'vm_c2-antiguedad-guardia' / 'runs').resolve()
    esperado_12 = json.loads((ETAPA_12 / 'esperado.json').read_text(encoding='utf-8'))
    problemas, resumen, revision = [], {}, {}
    with tempfile.TemporaryDirectory() as tmp:
        p_paths, bases, cands = {}, {}, {}
        for esc in ('rota', 'limpia'):
            bases[esc] = base_dir / f'banco_2019_{CARPETA[esc]}_familias'
            cands[esc] = cand_dir / f'banco_2019_{CARPETA[esc]}_antiguedad'
            p_paths[esc] = parametros_absolutos(esc, runs, cands[esc], tmp)
            pr, revision[esc] = controles(esc, bases[esc], cands[esc], esperado_12)
            problemas += [f'{esc}: {x}' for x in pr]
        for papel, est in ESTRATEGIAS.items():
            por_esc = {esc: comparar(esc, est, p_paths[esc], bases[esc], cands[esc]) for esc in ('rota', 'limpia')}
            if papel == 'oficial':
                for esc, x in por_esc.items():
                    for m in x['meses']:
                        if m['ganancia_base'] != GANANCIA_21[esc][m['mes']]:
                            problemas.append(f'{esc}: la base no publica lo de la etapa 21 en {m["mes"]}')
            resumen[papel] = dict(estrategia=est, **por_esc, esperada=combinar(por_esc['rota'], por_esc['limpia']))
    esperada = resumen['oficial']['esperada']['esperada_promedio_M']
    salida = dict(ok=not problemas, problemas=problemas, peso=PESO, estrategias=resumen, revision=revision,
                  regla='Se mergea si la ganancia esperada de la oficial es mayor que 0, cada mes en menos de 900 s '
                        'y las pruebas pasan.', gana=bool(not problemas and esperada > 0),
                  nota='Diferencia = con límite - etapa 21, en millones por mes. Intervalos: bootstrap pareado de clientes '
                       '(95 %), sin la variación de un mes a otro; el de la esperada combina los dos como independientes.')
    escribir_json(AQUI / 'resultados' / 'ganancia_esperada.json', salida)
    for papel, s in resumen.items():
        print(f'\n{papel} ({s["estrategia"]})')
        for esc in ('rota', 'limpia'):
            x = s[esc]
            print(f'  {esc}: {"mes":>7} {"base M":>8} {"límite M":>9} {"diferencia M":>13} {"IC 95 % M":>18}')
            for m in x['meses']:
                print(f'  {"":{len(esc)}}  {m["mes"]:>7} {m["base_M"]:>8.2f} {m["limite_M"]:>9.2f} {m["diferencia_M"]:>13.2f} '
                      f'{"[" + format(m["ic95_M"][0], ".2f") + " ; " + format(m["ic95_M"][1], ".2f") + "]":>18}')
            print(f'  {"":{len(esc)}}  promedio por mes: {x["diferencia_promedio_M"]:+.2f} M  IC 95 % {x["ic95_promedio_M"]}')
        g = s['esperada']
        print(f'  ganancia esperada (75 % rota, 25 % limpia): {g["esperada_promedio_M"]:+.2f} M por mes  '
              f'IC 95 % aprox. {g["ic95_aproximado_M"]}  por mes: ' + ', '.join(f'{m["mes"]} {m["esperada_M"]:+.2f}' for m in g['meses']))
    for esc, r in revision.items():
        print(f'\n{esc}: aceptadas {r["aceptadas"]}; control idéntico {r["meses_control_identicos"]}')
        for m, t in r['tiempos_por_mes'].items():
            print(f'  {m}: {t["segundos"]:.1f} s ({"paralelo" if t["paralelo"] else "serie"}; etapa 21 {t["segundos_etapa_21"]}); '
                  f'guardia {t["guardia_s"]} s; reentrenamiento {t["reentrenamiento_s"]} s')
    print(f'\nControles: {"OK" if not problemas else problemas}')
    print(f'VEREDICTO SEGÚN LA REGLA: {"GANA (esperada > 0)" if salida["gana"] else "NO GANA"}')
    return 0 if not problemas else 1


if __name__ == '__main__':
    raise SystemExit(main())
