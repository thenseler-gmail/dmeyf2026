"""Etapa 21, paso 7: qué habría reparado la regla de familias en el ensayo de 2020 (etapa 15).

Solo para el reporte: no ajusta nada. La regla ya está congelada (ficha de la etapa 21) y acá se
aplica tal cual, con `family_choice` y `config/guard_families.json` de este checkout, a las marcas
que la guardia sin familias dejó en experimentos/15_ensayo_2020/resultados/ensayo.json:
  - los meses reales 202001-06;
  - el mes sintético 202007 (copia de 202006 con las cinco roturas de la etapa 04), donde se sabe
    qué columnas se rompieron: ahí se cuentan aciertos y reparaciones falsas.

ensayo.json guarda los tipos de cada marca (cero, media_columna, mezcla, ruido, escala), no las
alarmas. La traducción es exacta para la regla: cada tipo sale de alarmas que están todas dentro
o todas fuera de FAMILY_ALARMS (guard.ALARM_TYPE), así que una marca es candidata si y solo si
todos sus tipos son mezcla, ruido o escala.

Límites, que el resultado también dice:
  - es una aproximación: las marcas salen de una guardia que no reparaba por familia; si hubiera
    reparado, la historia de los meses siguientes sería otra y alguna marca podría cambiar;
  - cuenta reparaciones, no ganancia (2020 no tiene clase en el ensayo);
  - en 202007 la referencia suele ser 202006, del que el mes sintético es copia: reparar ahí
    devuelve casi exactamente el valor sano, así que ese mes es optimista sobre la calidad de la
    reparación (no sobre qué columnas elige la regla).

El peso en MAIN es la importancia del estático del banco (04_meses_rotos), la misma que usa el
ensayo para `peso_main_*`.

Uso (desde la raíz del repo; segundos):
  PYTHONPATH=src <venv>/bin/python experimentos/21_familias_guardia/02_control_2020.py
Escribe resultados/control_2020.json (otra ruta con --salida).
"""
import argparse
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
REPO = AQUI.parents[1]
sys.path.insert(0, str(REPO / 'src'))
sys.path.insert(0, str(REPO / 'experimentos' / '04_meses_rotos'))

from churn_pipeline import guard  # noqa: E402
from roturas import leer_importancia  # noqa: E402

ENSAYO = REPO / 'experimentos' / '15_ensayo_2020' / 'resultados' / 'ensayo.json'
# Una alarma representativa por tipo (guard.ALARM_TYPE al revés). Para la regla solo importa si
# está en FAMILY_ALARMS, y eso lo decide el tipo.
TIPO_A_ALARMA = dict(cero='ceros_sube', media_columna='vacios_sube', mezcla='corr_baja',
                     ruido='iguales_baja', escala='cociente_fuera')


def controlar_traduccion():
    for alarma, tipo in guard.ALARM_TYPE.items():
        assert (alarma in guard.FAMILY_ALARMS) == (TIPO_A_ALARMA[tipo] in guard.FAMILY_ALARMS), \
            f'el tipo {tipo} mezcla alarmas de dentro y de fuera de FAMILY_ALARMS'


def marcas_del_mes(g):
    """{columna: dict(alarms, types)} a partir del bloque `guardia` de un mes del ensayo."""
    marcas = {c: dict(types=sorted(t), alarms=sorted(TIPO_A_ALARMA[x] for x in t))
              for c, t in g['marcadas_sin_reparar'].items()}
    for c in g['reparadas_detalle']:   # reparadas por cero: tienen ceros_sube, nunca son candidatas
        assert c not in marcas, c
        marcas[c] = dict(types=['cero'], alarms=['ceros_sube'])
    assert len(marcas) == g['marcadas'], (len(marcas), g['marcadas'])
    return marcas


def analizar(m, family_of, imp):
    g = m['guardia']
    marcas = marcas_del_mes(g)
    solas, movidas = guard.family_choice(marcas, family_of)
    por_familia = {}
    for c in movidas:
        por_familia.setdefault(family_of[c], []).append(c)
    fuera = sorted(c for c in g['marcadas_sin_reparar'] if c not in solas and c not in movidas)
    peso = lambda cols: round(sum(imp.get(c, 0) for c in cols), 2)
    r = dict(
        mes=m['mes'], marcadas=len(marcas), reparadas_por_cero=len(g['reparadas_detalle']),
        peso_main_reparadas_por_cero_pct=g['peso_main_reparadas_pct'],
        reparadas_por_familia={c: dict(familia=family_of[c], tipos=marcas[c]['types'],
                                       peso_main_pct=imp.get(c, 0)) for c in solas},
        peso_main_reparadas_por_familia_pct=peso(solas),
        movidas_con_su_familia={f: {c: marcas[c]['types'] for c in cols} for f, cols in sorted(por_familia.items())},
        peso_main_movidas_pct=peso(movidas),
        marcadas_fuera_de_la_regla={c: marcas[c]['types'] for c in fuera},
        peso_main_marcadas_sin_reparar_antes_pct=g['peso_main_marcadas_sin_reparar_pct'],
        peso_main_marcadas_sin_reparar_despues_pct=round(g['peso_main_marcadas_sin_reparar_pct'] - peso(solas), 2))
    if 'roturas' in m:
        r['roturas'] = {c: dict(tipo=t, marcada=c in marcas,
                                reparada_por_cero=c in g['reparadas_detalle'],
                                reparada_por_familia=c in solas,
                                movida_con_su_familia=c in movidas)
                        for c, t in m['roturas'].items()}
        r['reparaciones_por_familia_falsas'] = sorted(c for c in solas if c not in m['roturas'])
    return r


def imprimir(r):
    print(f'\n{r["mes"]}: {r["marcadas"]} marcadas, {r["reparadas_por_cero"]} reparadas por cero '
          f'({r["peso_main_reparadas_por_cero_pct"]} % de MAIN)')
    rf = r['reparadas_por_familia']
    print(f'  repara la regla de familias: {len(rf)} ({r["peso_main_reparadas_por_familia_pct"]} % de MAIN)')
    for c, v in rf.items():
        print(f'    {c:<34} {v["familia"]:<26} {",".join(v["tipos"]):<16} {v["peso_main_pct"]} %')
    print(f'  movidas con su familia, sin reparar: {sum(len(v) for v in r["movidas_con_su_familia"].values())} '
          f'({r["peso_main_movidas_pct"]} % de MAIN)')
    for f, cols in r['movidas_con_su_familia'].items():
        print(f'    {f}: ' + ', '.join(f'{c} ({",".join(t)})' for c, t in cols.items()))
    if r['marcadas_fuera_de_la_regla']:
        print('  marcadas fuera de la regla (tienen media_columna): '
              + ', '.join(f'{c} ({",".join(t)})' for c, t in r['marcadas_fuera_de_la_regla'].items()))
    print(f'  peso de MAIN marcado sin reparar: {r["peso_main_marcadas_sin_reparar_antes_pct"]} % -> '
          f'{r["peso_main_marcadas_sin_reparar_despues_pct"]} %')
    if 'roturas' in r:
        print('  roturas conocidas del mes sintético:')
        for c, v in r['roturas'].items():
            estado = ('reparada por cero' if v['reparada_por_cero'] else
                      'reparada por familia' if v['reparada_por_familia'] else
                      'movida con su familia: sin reparar' if v['movida_con_su_familia'] else
                      'marcada, fuera de la regla' if v['marcada'] else 'sin marcar')
            print(f'    {c:<34} {v["tipo"]:<14} {estado}')
        print(f'  reparaciones por familia falsas: {r["reparaciones_por_familia_falsas"] or "ninguna"}')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--salida', type=Path, default=AQUI / 'resultados' / 'control_2020.json')
    a = ap.parse_args()

    controlar_traduccion()
    g = json.loads((REPO / 'config' / 'e2e_trial.json').read_text(encoding='utf-8'))['guard']
    family_of, sha = guard.load_families(REPO / 'config' / g['families'], g['families_sha256'])
    imp = {f['variable']: f['importancia_pct'] for f in leer_importancia()}
    ensayo = json.loads(ENSAYO.read_text(encoding='utf-8'))

    meses = [analizar(m, family_of, imp) for m in ensayo['meses']]
    sintetico = analizar(ensayo['sintetico'], family_of, imp)
    for r in meses + [sintetico]:
        imprimir(r)

    resultado = dict(
        que_es='Etapa 21, paso 7: la regla de familias congelada, aplicada a las marcas del ensayo de 2020 '
               '(etapa 15). Solo reporte: no ajusta nada.',
        limites=['aproximación: marcas de una guardia sin reparación por familia; con ella, la historia de '
                 'los meses siguientes cambia y alguna marca podría ser otra',
                 'cuenta reparaciones, no ganancia',
                 '202007 es copia de 202006: reparar con 202006 devuelve casi el valor sano (optimista sobre '
                 'la calidad de la reparación, no sobre qué columnas elige la regla)'],
        familias_sha256=sha, ensayo=str(ENSAYO.relative_to(REPO)),
        importancia='experimentos/04_meses_rotos/resultados/importancia_variables.csv',
        meses=meses, sintetico=sintetico,
        total_2020=dict(reparadas_por_familia=sum(len(r['reparadas_por_familia']) for r in meses),
                        movidas_con_su_familia=sum(sum(len(v) for v in r['movidas_con_su_familia'].values())
                                                   for r in meses)))
    a.salida.parent.mkdir(parents=True, exist_ok=True)
    a.salida.write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'\n-> {a.salida}')


if __name__ == '__main__':
    main()
