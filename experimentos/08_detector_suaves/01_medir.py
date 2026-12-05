"""Etapa 08, paso 1: márgenes según la estabilidad contra el detector de la etapa 07.

Corre las dos versiones (etapa 07: rangos por distancia con márgenes parejos; nueva:
márgenes según la estabilidad) sobre las pruebas de siempre y el escenario nuevo E:
  A. escenario de la clase; B. confirmación (ya mirado: no cuenta para el criterio);
  C. meses sanos 201908-10; D. ceros reales de 201910; E. escenario nuevo, suave.

Criterio, fijado antes de medir (fichas/etapa_08_detector_suaves.md, en el laboratorio),
con el peso de cada celda = importancia en MAIN de su columna (%):
  G = peso de las roturas de E que la nueva encuentra y la 07 no, menos las que la 07
      encontraba y la nueva no (simuladas y reales);
  L = peso de las falsas alarmas de C que la nueva da y la 07 no, menos las que la 07
      daba y la nueva no.
  Se adopta la nueva si G > L.

Controles: lectura de los CSV; la regla nueva no marca nada fuera de `broken_masks` en
los meses de los rangos (201902-07 limpios).

Escribe resultados/medicion_suaves.json y resultados/marcas_<prueba>.csv.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/08_detector_suaves/01_medir.py
"""
import argparse
from pathlib import Path

from suaves import (AQUI, RANGOS_07, REPO, Meses, columnas_csv, detectar_por_distancia, detectar_suaves, escribir_json,
                    leer, leer_importancia, modulo_06, plan_main)

m06 = modulo_06('medir_06', '02_medir_detector.py')
RUNS = REPO / 'runs'
MESES, MESES_RANGO = m06.MESES, m06.MESES_RANGO
SANOS = [201908, 201909, 201910]
PRUEBAS = ('A_escenario_clase', 'B_confirmacion', 'C_meses_sanos', 'D_reales_201910', 'E_nuevo')


def marcadas(res, meses):
    return {(m, c) for m in meses for c in res[m]['marcas']}


def peso(celdas, importancia):
    return round(sum(importancia.get(c, {}).get('importancia_pct', 0.0) for _, c in celdas), 4)


def resumen(p):
    s = p['sinteticas']
    return dict(simuladas=s['encontradas'], de_simuladas=s['roturas'], reales=p['reales']['encontradas'],
                de_reales=p['reales']['roturas'], falsas_alarmas=p['falsas_alarmas']['cantidad'],
                celdas_sanas=p['falsas_alarmas']['celdas_sanas'],
                por_tipo={t: f'{x["encontradas"]}/{x["roturas"]}' for t, x in s['por_tipo'].items()})


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--limpio', type=Path, default=RUNS / 'banco_2019_csv')
    ap.add_argument('--clase', type=Path, default=RUNS / 'banco_2019_csv_roto')
    ap.add_argument('--confirmacion', type=Path, default=RUNS / 'banco_2019_csv_roto_confirmacion')
    ap.add_argument('--e', type=Path, default=RUNS / 'banco_2019_csv_roto_e')
    ap.add_argument('--rangos', type=Path, default=RANGOS_07, help='Rangos por distancia de la etapa 07')
    ap.add_argument('--base-limpia', type=Path, default=RUNS / 'vm_c2-refresco-b/runs/refresco_2019_b/state/churn.duckdb')
    ap.add_argument('--salida', type=Path, default=AQUI / 'resultados')
    a = ap.parse_args()
    _, mascaras = plan_main()
    importancia = leer_importancia()
    rangos = leer(a.rangos)
    cols = columnas_csv(a.limpio / '201908.csv')
    meses = Meses(cols)
    previas = {k for k in mascaras if k[0] < MESES[0]}

    print('Controles (lectura y regla)', flush=True)
    controles = dict(lectura=m06.control_lectura(meses, a.limpio, a.base_limpia))
    dentro = detectar_suaves(meses, 'limpio', a.limpio, MESES_RANGO, 201901, mascaras, rangos)
    controles['regla_fuera_de_broken_masks'] = sorted(f'{m} {c}' for m in MESES_RANGO for c in dentro[m]['marcas']
                                                      if (m, c) not in mascaras)

    version = {'etapa_07': {}, 'nueva': {}}
    crudo = {}
    fuentes = [('limpio', a.limpio, None), ('clase', a.clase, a.clase / 'manifiesto_roturas.json'),
               ('confirmacion', a.confirmacion, a.confirmacion / 'manifiesto_roturas.json'),
               ('e', a.e, a.e / 'manifiesto_roturas.json')]
    clave_de = dict(clase='A_escenario_clase', confirmacion='B_confirmacion', e='E_nuevo')
    for nombre, carpeta, manifiesto in fuentes:
        if manifiesto and not manifiesto.exists():
            raise SystemExit(f'Falta {manifiesto}: correr antes 00_escenario_e.py (y las etapas 04 y 06)')
        res = {'etapa_07': detectar_por_distancia(meses, nombre, carpeta, MESES, 201901, previas, rangos),
               'nueva': detectar_suaves(meses, nombre, carpeta, MESES, 201901, previas, rangos)}
        sint, reales = m06.verdad(manifiesto, mascaras, MESES)
        crudo[nombre] = dict(res=res, sint=sint, reales=reales)
        for v, r in res.items():
            if nombre == 'limpio':
                version[v]['C_meses_sanos'] = m06.medir(r, {}, reales, SANOS, len(cols), importancia)
                version[v]['D_reales_201910'] = m06.medir(r, {}, {k: x for k, x in reales.items() if k[0] == 201910},
                                                          [201910], len(cols), importancia)
            else:
                version[v][clave_de[nombre]] = m06.medir(r, sint, reales, MESES, len(cols), importancia)
        m06.guardar_marcas(a.salida / f'marcas_{nombre}.csv', res['nueva'], sint, reales, importancia)
        meses.soltar(nombre)

    e = crudo['e']
    verdad_e = set(e['sint']) | set(e['reales'])
    enc_07, enc_n = marcadas(e['res']['etapa_07'], MESES) & verdad_e, marcadas(e['res']['nueva'], MESES) & verdad_e
    g_mas, g_menos = sorted(enc_n - enc_07), sorted(enc_07 - enc_n)
    lim = crudo['limpio']
    reales_c = {k for k in lim['reales'] if k[0] in SANOS}
    fa_07 = marcadas(lim['res']['etapa_07'], SANOS) - reales_c
    fa_n = marcadas(lim['res']['nueva'], SANOS) - reales_c
    l_mas, l_menos = sorted(fa_n - fa_07), sorted(fa_07 - fa_n)
    G = round(peso(g_mas, importancia) - peso(g_menos, importancia), 4)
    L = round(peso(l_mas, importancia) - peso(l_menos, importancia), 4)
    detalle = lambda celdas: [dict(mes=m, columna=c, importancia_pct=importancia.get(c, {}).get('importancia_pct', 0.0))
                              for m, c in celdas]
    criterio = dict(G=G, L=L, adopta_nueva=G > L,
                    E_encuentra_ademas=detalle(g_mas), E_deja_de_encontrar=detalle(g_menos),
                    C_falsas_nuevas=detalle(l_mas), C_falsas_que_desaparecen=detalle(l_menos),
                    regla='Se adopta la versión nueva si G > L (pesos = importancia en MAIN, %). Fijado antes de medir.')
    ok = controles['lectura'].get('ok', True) and not controles['regla_fuera_de_broken_masks']
    salida = dict(criterio=criterio, controles=controles, controles_ok=ok,
                  por_prueba={k: dict(etapa_07=resumen(version['etapa_07'][k]), nueva=resumen(version['nueva'][k]))
                              for k in PRUEBAS},
                  detalle_nueva=version['nueva'])
    escribir_json(a.salida / 'medicion_suaves.json', salida)

    print(f'\nControles: {"OK" if ok else "FALLAN"} (regla fuera de broken_masks: '
          f'{controles["regla_fuera_de_broken_masks"] or "ninguna"}; lectura: {controles["lectura"].get("ok")})')
    print(f'\n{"prueba":<20} {"versión":<9} {"simuladas":>10} {"reales":>7} {"falsas":>7}  por tipo')
    for k in PRUEBAS:
        for v in ('etapa_07', 'nueva'):
            r = salida['por_prueba'][k][v]
            print(f'{k:<20} {v:<9} {str(r["simuladas"]) + "/" + str(r["de_simuladas"]):>10} '
                  f'{str(r["reales"]) + "/" + str(r["de_reales"]):>7} {r["falsas_alarmas"]:>7}  {r["por_tipo"]}')
    print(f'\nE, encuentra además: {[(x["mes"], x["columna"], x["importancia_pct"]) for x in criterio["E_encuentra_ademas"]]}')
    print(f'E, deja de encontrar: {[(x["mes"], x["columna"], x["importancia_pct"]) for x in criterio["E_deja_de_encontrar"]]}')
    print(f'C, falsas nuevas: {[(x["mes"], x["columna"], x["importancia_pct"]) for x in criterio["C_falsas_nuevas"]]}')
    print(f'C, falsas que desaparecen: {[(x["mes"], x["columna"], x["importancia_pct"]) for x in criterio["C_falsas_que_desaparecen"]]}')
    print(f'\nG = {G:.4f} %   L = {L:.4f} %   ->  '
          f'{"se adopta la versión nueva" if G > L else "queda la versión de la etapa 07"}')
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
