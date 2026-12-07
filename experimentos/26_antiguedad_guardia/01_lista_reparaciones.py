"""Etapa 26, paso 1: qué cambia el límite de antigüedad de la referencia en el banco de 2019, antes de la VM.

Para un escenario (rota o limpia), con los CSV sin reparar:
  1. carga 201901-10 en una base con `churn_pipeline cargar` y la copia: base A y base B;
  2. corre la guardia mes por mes en las dos, con las familias (201907 con los rangos sin 201907,
     como el banco; 201908-10 con config/guard_ranges.csv):
       A sin límite: lo que hace hoy tp3-pipeline (etapa 21);
       B con el límite de config/e2e_trial.json (`max_reference_age`, k = 2): la regla de la etapa 26;
  3. controla que A repare y deje movidas las mismas columnas que la lista de la etapa 21
     (21_familias_guardia/resultados/lista_reparaciones_<escenario>.json);
  4. informa, mes por mes, qué repara B, qué acepta (no repara y toma como nuevo punto de partida),
     qué cambia contra A, las filas de core.clientes_mes que cambian entre A y B y, con el
     manifiesto de la etapa 04 (solo en la rota), el estado de cada rotura del escenario y las
     reparaciones falsas (columnas que no se rompieron ese mes).

Los meses anteriores al primero con filas distintas entre A y B (`meses_control`) tienen que
publicar en la VM lo mismo que la etapa 21: es el control de que el código de hoy (etapas 22 y
23) no cambia el banco. Un mes sin filas distintas pero posterior a un cambio puede publicar
otra cosa, porque sus columnas de historia leen el mes que cambió.

El código que corre es el de este checkout (PYTHONPATH=src), no el que tenga instalado el venv.
Las bases van a una carpeta de trabajo que se borra al terminar (unos 6 GB por escenario).
Escribe resultados/lista_reparaciones_<escenario>.json.

Uso (desde la raíz del repo; unos 3 minutos por escenario en la Mac):
  PYTHONPATH=src <venv>/bin/python experimentos/26_antiguedad_guardia/01_lista_reparaciones.py --escenario rota --runs <carpeta runs>
  PYTHONPATH=src <venv>/bin/python experimentos/26_antiguedad_guardia/01_lista_reparaciones.py --escenario limpia --runs <carpeta runs>
`--muestra K` usa solo los clientes con numero_de_cliente múltiplo de K (prueba rápida; no
compara con la etapa 21 ni escribe en resultados/).
"""
import argparse
import importlib.util
import json
import shutil
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
REPO = AQUI.parents[1]
CONFIG = REPO / 'config'
ETAPA_21 = AQUI.parent / '21_familias_guardia'
RANGOS_201907 = AQUI.parent / '12_integrar_guardia' / 'rangos_sin_201907.csv'
HISTORIA_GUARDADA = 201907
NUEVOS = [201908, 201909, 201910]
CARPETAS = dict(rota='banco_2019_csv_roto', limpia='banco_2019_csv')

sys.path.insert(0, str(REPO / 'src'))
from churn_pipeline import guard as G  # noqa: E402  (el de este checkout)

# Carga, muestra y filas distintas: las mismas funciones de la lista de la etapa 21.
_spec = importlib.util.spec_from_file_location('lista_21', ETAPA_21 / '01_lista_reparaciones.py')
L21 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(L21)


def correr_guardia(db, con_limite):
    g = json.loads((CONFIG / 'e2e_trial.json').read_text(encoding='utf-8'))['guard']
    k = g['max_reference_age'] if con_limite else None
    extra = dict(families_path=CONFIG / g['families'], families_sha=g['families_sha256'], max_reference_age=k)
    mascaras = G.plan_masks(CONFIG / 'features_paq_main.json')
    reportes = {HISTORIA_GUARDADA: G.run_guard(db, HISTORIA_GUARDADA, RANGOS_201907, mascaras, **extra)}
    for m in NUEVOS:
        reportes[m] = G.run_guard(db, m, CONFIG / g['ranges'], mascaras, expected_sha=g['ranges_sha256'], **extra)
    return reportes, k


def resumen_mes(r, familia_de, roturas, m):
    familia = {c: v for c, v in r['repaired'].items() if v.get('rule') == 'familia'}
    aceptadas = r.get('accepted', {})
    return dict(
        marcadas=len(r['marks']),
        reparadas_ceros=sorted(c for c, v in r['repaired'].items() if v.get('rule') != 'familia'),
        reparadas_familia={c: dict(familia=familia_de[c], tipos=r['marks'][c]['types'], referencia=v['reference'],
                                   distancia=G.distance(m, v['reference']), rota_a_proposito=(m, c) in roturas)
                           for c, v in sorted(familia.items())},
        aceptadas={c: dict(familia=familia_de[c], tipos=r['marks'][c]['types'], referencia=v['reference'],
                           antiguedad=v['age'], rota_a_proposito=(m, c) in roturas)
                   for c, v in sorted(aceptadas.items())},
        movidas_con_su_familia={c: dict(familia=familia_de[c], tipos=r['marks'][c]['types'],
                                        referencia=r['marks'][c]['reference'], rota_a_proposito=(m, c) in roturas)
                                for c in r['family_moved_not_repaired']},
        marcadas_sin_reparar={c: r['marks'][c]['types'] for c in sorted(r['marks'])
                              if c not in r['repaired'] and c not in r['family_moved_not_repaired'] and c not in aceptadas},
        referencias={c: r['marks'][c]['reference'] for c in sorted(r['marks'])},
        segundos=r['seconds'])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--escenario', choices=('rota', 'limpia'), required=True)
    ap.add_argument('--runs', type=Path, default=REPO / 'runs', help='Carpeta runs/ con los CSV del banco')
    ap.add_argument('--trabajo', type=Path, help='Carpeta de trabajo (por defecto, runs/etapa_26_lista/<escenario> de este checkout)')
    ap.add_argument('--muestra', type=int, help='Prueba rápida con los clientes múltiplos de K')
    ap.add_argument('--conservar', action='store_true', help='No borrar las bases al terminar')
    a = ap.parse_args()
    t0 = time.monotonic()
    runs = a.runs.resolve()
    carpeta = runs / CARPETAS[a.escenario]
    trabajo = (a.trabajo or REPO / 'runs' / 'etapa_26_lista' / a.escenario).resolve()
    if trabajo.exists():
        raise SystemExit(f'Ya existe {trabajo}: borrarla para empezar de cero')
    problemas = []

    if a.muestra:
        print(f'0/4 Muestra: clientes múltiplos de {a.muestra}', flush=True)
        L21.muestrear(carpeta, trabajo / 'csv_muestra', a.muestra)
        carpeta = trabajo / 'csv_muestra'

    print('1/4 Carga de 201901-10 y copia de la base', flush=True)
    base_a, base_b = trabajo / 'sin_limite', trabajo / 'con_limite'
    L21.cargar(base_a, carpeta)
    shutil.copytree(base_a, base_b)
    db_a, db_b = base_a / 'state' / 'churn.duckdb', base_b / 'state' / 'churn.duckdb'

    print('2/4 Guardia con familias, sin límite (hoy) y con límite (etapa 26)', flush=True)
    rep_a, _ = correr_guardia(db_a, False)
    rep_b, k = correr_guardia(db_b, True)
    print(f'    k = {k}', flush=True)

    familia_de, _ = G.load_families(CONFIG / 'guard_families.json')
    roturas = {}
    if a.escenario == 'rota':
        manifiesto = json.loads((runs / CARPETAS['rota'] / 'manifiesto_roturas.json').read_text(encoding='utf-8'))
        roturas = {(r['mes'], r['columna']): r for r in manifiesto['roturas']}
    por_mes_a = {str(m): resumen_mes(r, familia_de, roturas, m) for m, r in rep_a.items()}
    por_mes_b = {str(m): resumen_mes(r, familia_de, roturas, m) for m, r in rep_b.items()}

    print('3/4 Controles', flush=True)
    if not a.muestra:
        e21 = json.loads((ETAPA_21 / 'resultados' / f'lista_reparaciones_{a.escenario}.json').read_text(encoding='utf-8'))
        hoy = dict(reparaciones_familia=[f'{m} {c}' for m, v in por_mes_a.items() for c in v['reparadas_familia']],
                   movidas_con_su_familia=[f'{m} {c}' for m, v in por_mes_a.items() for c in v['movidas_con_su_familia']])
        for clave, valor in hoy.items():
            if valor != e21[clave]:
                problemas.append(f'Sin límite, {clave} no es lo de la etapa 21: solo ahora {sorted(set(valor) - set(e21[clave]))}, '
                                 f'solo antes {sorted(set(e21[clave]) - set(valor))}')
        for m, v in por_mes_a.items():
            if v['reparadas_ceros'] != e21['por_mes'][m]['reparadas_ceros']:
                problemas.append(f'{m}: sin límite, la reparación de ceros no es la de la etapa 21')
    for m in rep_a:
        if por_mes_a[str(m)]['reparadas_ceros'] != por_mes_b[str(m)]['reparadas_ceros']:
            problemas.append(f'{m}: el límite cambió la reparación de ceros')
    if any('accepted' in r for r in rep_a.values()):
        problemas.append('La base sin límite corrió con límite')

    print('4/4 Qué cambia y contra qué roturas', flush=True)
    cambios = {}
    for m in por_mes_b:
        a_, b_ = por_mes_a[m], por_mes_b[m]
        cambios[m] = dict(
            deja_de_reparar=sorted(set(a_['reparadas_familia']) - set(b_['reparadas_familia'])),
            pasa_a_reparar=sorted(set(b_['reparadas_familia']) - set(a_['reparadas_familia'])),
            aceptadas=sorted(b_['aceptadas']),
            marcas_solo_hoy=sorted(set(a_['referencias']) - set(b_['referencias'])),
            marcas_solo_con_limite=sorted(set(b_['referencias']) - set(a_['referencias'])),
            referencia_distinta={c: [a_['referencias'][c], b_['referencias'][c]] for c in sorted(set(a_['referencias']) & set(b_['referencias']))
                                 if a_['referencias'][c] != b_['referencias'][c]})
    resumen_roturas = {}
    for (m, c), x in sorted(roturas.items()):
        if m not in rep_b:
            continue
        estado = {}
        for nombre, rep in (('hoy', rep_a[m]), ('con_limite', rep_b[m])):
            marca = rep['marks'].get(c)
            estado[nombre] = ('sin marcar' if marca is None else
                              'reparada (ceros)' if c in rep['repaired'] and rep['repaired'][c].get('rule') != 'familia' else
                              'reparada (familia)' if c in rep['repaired'] else
                              'aceptada' if c in rep.get('accepted', {}) else
                              'movida con su familia' if c in rep['family_moved_not_repaired'] else 'marcada sin reparar')
        resumen_roturas[f'{m} {c}'] = dict(tipo=x['tipo'], importancia_pct=x.get('importancia_pct'), familia=familia_de.get(c), **estado)
    falsas = lambda pm: [f'{m} {c}' for m, v in pm.items() for c, d in v['reparadas_familia'].items() if not d['rota_a_proposito']]
    distintas = L21.filas_distintas(db_a, db_b)
    salida = dict(
        escenario=a.escenario, muestra=a.muestra, k=k, ok=not problemas, problemas=problemas,
        reparaciones_familia_hoy=[f'{m} {c}' for m, v in por_mes_a.items() for c in v['reparadas_familia']],
        reparaciones_familia_con_limite=[f'{m} {c}' for m, v in por_mes_b.items() for c in v['reparadas_familia']],
        falsas_hoy=falsas(por_mes_a), falsas_con_limite=falsas(por_mes_b),
        aceptadas=[f'{m} {c}' for m, v in por_mes_b.items() for c in v['aceptadas']],
        cambios=cambios, filas_distintas_por_mes=distintas,
        meses_tabla_sin_cambio=[m for m in map(str, NUEVOS) if m not in distintas],
        # Publican lo mismo solo los meses anteriores al primer cambio: después, las columnas de historia
        # (mes anterior, diferencias) leen el mes que cambió.
        meses_control=[m for m in map(str, NUEVOS) if not distintas or int(m) < min(map(int, distintas))],
        roturas_del_escenario=resumen_roturas, por_mes_hoy=por_mes_a, por_mes_con_limite=por_mes_b,
        segundos=round(time.monotonic() - t0, 1))
    if not a.muestra:
        destino = AQUI / 'resultados' / f'lista_reparaciones_{a.escenario}.json'
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(json.dumps(salida, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    if not a.conservar:
        shutil.rmtree(trabajo)
    print(json.dumps({k_: salida[k_] for k_ in ('escenario', 'k', 'ok', 'problemas', 'falsas_hoy', 'falsas_con_limite',
                                                'aceptadas', 'cambios', 'filas_distintas_por_mes', 'meses_tabla_sin_cambio', 'meses_control', 'segundos')},
                     indent=2, ensure_ascii=False))
    for k_, v in resumen_roturas.items():
        if v['hoy'] != v['con_limite']:
            print(f'  rotura {k_}: {v["tipo"]}, {v["hoy"]} → {v["con_limite"]}')
    return 0 if not problemas else 1


if __name__ == '__main__':
    raise SystemExit(main())
