"""Etapa 07, paso 2: el detector con rangos por distancia contra el de la etapa 06.

Corre las dos versiones sobre las mismas pruebas de la etapa 06 (A: escenario de la
clase; B: confirmación; C: meses sanos 201908-10; D: las 14 columnas en cero reales de
201910), con la misma respuesta correcta y la misma forma de contar.

Criterio, fijado antes de medir (fichas/etapa_07_detector_cascada.md, en el laboratorio):
se adopta la versión por distancia si, sumando A, B y C, las falsas alarmas bajan, y si
las roturas encontradas (simuladas y reales, en A, B y D) no bajan.

Controles:
  - el rango a 1 mes es idéntico al de la etapa 06;
  - toda celda comparada con el mes anterior en las dos versiones da la misma marca
    (solo pueden cambiar las de referencia lejana);
  - los de la etapa 06: lectura de los CSV y regla en los meses de los rangos.

Escribe resultados/medicion_cascada.json y resultados/marcas_<prueba>.csv.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/07_detector_cascada/02_medir.py
"""
import argparse
from pathlib import Path

from cascada import (AQUI, RANGOS, RANGOS_06, REPO, Meses, columnas_csv, detectar, detectar_por_distancia,
                     escribir_json, leer, leer_importancia, leer_rangos, modulo_06, plan_main, restar_meses)

m06 = modulo_06('medir_06', '02_medir_detector.py')
RUNS = REPO / 'runs'
MESES = m06.MESES
MESES_RANGO = m06.MESES_RANGO
PRUEBAS = ('A_escenario_clase', 'B_confirmacion', 'C_meses_sanos', 'D_reales_201910')


def resumen(p):
    return dict(simuladas=p['sinteticas']['encontradas'], de_simuladas=p['sinteticas']['roturas'],
                reales=p['reales']['encontradas'], de_reales=p['reales']['roturas'],
                falsas_alarmas=p['falsas_alarmas']['cantidad'], celdas_sanas=p['falsas_alarmas']['celdas_sanas'],
                falsas_con_referencia_lejana=p['falsas_alarmas']['con_referencia_lejana'])


def totales(pruebas):
    r = {k: resumen(v) for k, v in pruebas.items()}
    falsas = sum(r[k]['falsas_alarmas'] for k in ('A_escenario_clase', 'B_confirmacion', 'C_meses_sanos'))
    encontradas = (r['A_escenario_clase']['simuladas'] + r['A_escenario_clase']['reales'] + r['B_confirmacion']['simuladas']
                   + r['B_confirmacion']['reales'] + r['D_reales_201910']['reales'])
    return dict(falsas_alarmas_ABC=falsas, encontradas_ABD=encontradas)


def comparar_celdas(antes, despues):
    """Celdas comparadas con el mes anterior en las dos versiones: tienen que dar la misma marca."""
    distintas, cambian_referencia = [], 0
    for mes in antes:
        lejos_a, lejos_d = antes[mes]['referencias_no_anteriores'], despues[mes]['referencias_no_anteriores']
        for c in set(lejos_a) | set(lejos_d):
            cambian_referencia += lejos_a.get(c) != lejos_d.get(c)
        for c in despues[mes]['referencias']:
            if c in lejos_a or c in lejos_d:
                continue
            if (c in antes[mes]['marcas']) != (c in despues[mes]['marcas']):
                distintas.append(f'{mes} {c}')
    return distintas, cambian_referencia


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--limpio', type=Path, default=RUNS / 'banco_2019_csv')
    ap.add_argument('--clase', type=Path, default=RUNS / 'banco_2019_csv_roto')
    ap.add_argument('--confirmacion', type=Path, default=RUNS / 'banco_2019_csv_roto_confirmacion')
    ap.add_argument('--rangos-06', type=Path, default=RANGOS_06)
    ap.add_argument('--rangos', type=Path, default=RANGOS)
    ap.add_argument('--base-limpia', type=Path, default=RUNS / 'vm_c2-refresco-b/runs/refresco_2019_b/state/churn.duckdb')
    ap.add_argument('--salida', type=Path, default=AQUI / 'resultados')
    a = ap.parse_args()
    _, mascaras = plan_main()
    importancia = leer_importancia()
    r06, rdist = leer_rangos(a.rangos_06), leer(a.rangos)
    cols = columnas_csv(a.limpio / '201908.csv')
    controles = dict(rango_1_mes_igual_06=all(rdist[(c, 1)] == r06[c] for c in cols))
    meses = Meses(cols)
    previas = {k for k in mascaras if k[0] < MESES[0]}

    print('Controles de la etapa 06 (lectura y regla)', flush=True)
    controles['lectura'] = m06.control_lectura(meses, a.limpio, a.base_limpia)
    dentro = detectar_por_distancia(meses, 'limpio', a.limpio, MESES_RANGO, 201901, mascaras, rdist)
    controles['regla_fuera_de_broken_masks'] = sorted(f'{m} {c}' for m in MESES_RANGO for c in dentro[m]['marcas']
                                                      if (m, c) not in mascaras)

    version = {'etapa_06': {}, 'por_distancia': {}}
    celdas = {}
    fuentes = [('limpio', a.limpio, None), ('clase', a.clase, a.clase / 'manifiesto_roturas.json'),
               ('confirmacion', a.confirmacion, a.confirmacion / 'manifiesto_roturas.json')]
    for nombre, carpeta, manifiesto in fuentes:
        if manifiesto and not manifiesto.exists():
            raise SystemExit(f'Falta {manifiesto}: correr antes la etapa 06 (00_escenario_confirmacion.py)')
        antes = detectar(meses, nombre, carpeta, MESES, 201901, previas, r06)
        despues = detectar_por_distancia(meses, nombre, carpeta, MESES, 201901, previas, rdist)
        celdas[nombre] = comparar_celdas(antes, despues)
        sint, reales = m06.verdad(manifiesto, mascaras, MESES)
        for v, res in (('etapa_06', antes), ('por_distancia', despues)):
            if nombre == 'limpio':
                version[v]['C_meses_sanos'] = m06.medir(res, {}, reales, [201908, 201909, 201910], len(cols), importancia)
                version[v]['D_reales_201910'] = m06.medir(res, {}, {k: x for k, x in reales.items() if k[0] == 201910},
                                                          [201910], len(cols), importancia)
            else:
                clave = 'A_escenario_clase' if nombre == 'clase' else 'B_confirmacion'
                version[v][clave] = m06.medir(res, sint, reales, MESES, len(cols), importancia)
        m06.guardar_marcas(a.salida / f'marcas_{nombre}.csv', despues, sint, reales, importancia)
        meses.soltar(nombre)

    controles['celdas_mes_anterior_distintas'] = {k: v[0] for k, v in celdas.items()}
    controles['celdas_que_cambian_de_referencia'] = {k: v[1] for k, v in celdas.items()}
    t06, tdist = totales(version['etapa_06']), totales(version['por_distancia'])
    adopta = tdist['falsas_alarmas_ABC'] < t06['falsas_alarmas_ABC'] and tdist['encontradas_ABD'] >= t06['encontradas_ABD']
    ok = (controles['rango_1_mes_igual_06'] and controles['lectura'].get('ok', True)
          and not controles['regla_fuera_de_broken_masks'] and not any(controles['celdas_mes_anterior_distintas'].values()))
    salida = dict(criterio='Se adopta la versión por distancia si las falsas alarmas de A+B+C bajan y las roturas '
                           'encontradas de A+B+D (simuladas y reales) no bajan. Fijado antes de medir.',
                  totales=dict(etapa_06=t06, por_distancia=tdist), adopta_por_distancia=adopta,
                  por_prueba={k: dict(etapa_06=resumen(version['etapa_06'][k]), por_distancia=resumen(version['por_distancia'][k]))
                              for k in PRUEBAS},
                  controles=controles, controles_ok=ok, detalle_por_distancia=version['por_distancia'])
    escribir_json(a.salida / 'medicion_cascada.json', salida)

    print(f'\nControles: {"OK" if ok else "FALLAN"} {controles}')
    print(f'\n{"prueba":<20} {"versión":<14} {"simuladas":>10} {"reales":>8} {"falsas":>8} {"lejanas":>8}')
    for k in PRUEBAS:
        for v in ('etapa_06', 'por_distancia'):
            r = salida['por_prueba'][k][v]
            print(f'{k:<20} {v:<14} {str(r["simuladas"]) + "/" + str(r["de_simuladas"]):>10} '
                  f'{str(r["reales"]) + "/" + str(r["de_reales"]):>8} {r["falsas_alarmas"]:>8} {r["falsas_con_referencia_lejana"]:>8}')
    print(f'\nFalsas alarmas A+B+C: {t06["falsas_alarmas_ABC"]} -> {tdist["falsas_alarmas_ABC"]}; '
          f'encontradas A+B+D: {t06["encontradas_ABD"]} -> {tdist["encontradas_ABD"]}')
    print(f'Veredicto según el criterio: {"se adopta la versión por distancia" if adopta else "queda la versión de la etapa 06"}')
    for k in PRUEBAS:
        m06.imprimir(f'{k} (por distancia)', version['por_distancia'][k])
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
