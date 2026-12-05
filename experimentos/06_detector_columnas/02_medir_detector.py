"""Etapa 06, paso 2: cuántas roturas encuentra el detector y cuántas falsas alarmas da.

Respuesta correcta: el manifiesto de la herramienta de la etapa 04 (qué columna, qué
mes, qué tipo) más las roturas reales que el plan de MAIN marca en esos meses
(`broken_masks`: 201907, 2 columnas; 201910, las 14 en cero).

Pruebas (el detector corre en orden de 201907 a 201910; la historia anterior a 201907
se toma como sana salvo las celdas de `broken_masks`):
  A. escenario de la clase (CSV de la etapa 04): roturas encontradas en 201907-10;
  B. escenario de confirmación (00_escenario_confirmacion.py): lo mismo. Es la que vale:
     nadie lo miró al elegir las señales;
  C. meses sanos (CSV limpios): falsas alarmas en 201908-10;
  D. roturas reales de 201910 (CSV limpio): cuántas de las 14 marca.
Control de la regla: en los meses de los rangos (201902-07 limpios), con las celdas de
`broken_masks` conocidas, no puede marcar nada fuera de ellas.
Control de lectura: filas y clientes de cada CSV limpio iguales a core.clientes_mes de
la corrida limpia de la fase B, si está en runs/.

Escribe resultados/medicion_detector.json y resultados/marcas_<prueba>.csv.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/06_detector_columnas/02_medir_detector.py
"""
import argparse
import csv
import json
from pathlib import Path

import duckdb

from detector import (AQUI, RANGOS, REPO, TIPO_DE_ALARMA, Meses, columnas_csv, detectar, escribir_json,
                      leer_importancia, leer_rangos, plan_main, restar_meses)

RUNS = REPO / 'runs'
MESES = [201907, 201908, 201909, 201910]
MESES_RANGO = [201902, 201903, 201904, 201905, 201906, 201907]
TIPOS = ('cero', 'media_columna', 'mezcla', 'ruido', 'escala')


def verdad(manifiesto, mascaras, meses):
    sinteticas = {}
    if manifiesto:
        m = json.loads(Path(manifiesto).read_text(encoding='utf-8'))
        sinteticas = {(r['mes'], r['columna']): r['tipo'] for r in m['roturas'] if r['mes'] in meses}
    reales = {(mes, c): 'real' for mes, c in mascaras if mes in meses and (mes, c) not in sinteticas}
    return sinteticas, reales


def medir(resultado, sinteticas, reales, meses, n_columnas, importancia):
    sinteticas = {k: v for k, v in sinteticas.items() if k[0] in meses}
    reales = {k: v for k, v in reales.items() if k[0] in meses}
    marcadas = {(mes, c): x for mes in meses for c, x in resultado[mes]['marcas'].items()}
    por_tipo = {}
    for t in TIPOS:
        celdas = [k for k, v in sinteticas.items() if v == t]
        if celdas:
            encontradas = [k for k in celdas if k in marcadas]
            por_tipo[t] = dict(roturas=len(celdas), encontradas=len(encontradas),
                               tipo_bien=sum(t in marcadas[k]['tipos'] for k in encontradas),
                               no_encontradas=[f'{m} {c}' for m, c in celdas if (m, c) not in marcadas])
    falsas = sorted(k for k in marcadas if k not in sinteticas and k not in reales)
    celdas_sanas = len(meses) * n_columnas - len(sinteticas) - len(reales)
    lejanas = [k for k in falsas if marcadas[k]['referencia'] != restar_meses(k[0], 1)]
    return dict(
        meses=meses,
        sinteticas=dict(roturas=len(sinteticas), encontradas=sum(k in marcadas for k in sinteticas), por_tipo=por_tipo),
        reales=dict(roturas=len(reales), encontradas=sum(k in marcadas for k in reales),
                    no_encontradas=[f'{m} {c}' for m, c in sorted(reales) if (m, c) not in marcadas]),
        falsas_alarmas=dict(cantidad=len(falsas), celdas_sanas=celdas_sanas,
                            con_referencia_lejana=len(lejanas),
                            detalle=[dict(mes=m, columna=c, alarmas=marcadas[(m, c)]['alarmas'],
                                          referencia=marcadas[(m, c)]['referencia'],
                                          importancia_pct=importancia.get(c, {}).get('importancia_pct'),
                                          senales=marcadas[(m, c)]['senales']) for m, c in falsas]),
        segundos_por_mes={str(m): resultado[m]['segundos'] for m in meses})


def guardar_marcas(path, resultado, sinteticas, reales, importancia):
    with Path(path).open('w', encoding='utf-8', newline='\n') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['mes', 'columna', 'verdad', 'alarmas', 'tipos', 'referencia', 'rango_main', 'importancia_pct',
                    'ceros', 'vacios', 'corr', 'iguales', 'cociente'])
        for mes, r in resultado.items():
            for c, x in sorted(r['marcas'].items()):
                imp = importancia.get(c, {})
                w.writerow([mes, c, sinteticas.get((mes, c)) or reales.get((mes, c)) or 'sana', ' '.join(x['alarmas']),
                            ' '.join(x['tipos']), x['referencia'], imp.get('rango', ''), imp.get('importancia_pct', '')]
                           + [x['senales'][k] for k in ('ceros', 'vacios', 'corr', 'iguales', 'cociente')])


def control_lectura(meses_obj, carpeta, base):
    if not base.exists():
        return dict(hecho=False, motivo=f'no está {base}')
    db = duckdb.connect(str(base), read_only=True)
    try:
        esperado = {m: (n, d, s) for m, n, d, s in db.execute(
            'SELECT foto_mes, count(*), count(DISTINCT numero_de_cliente), sum(numero_de_cliente) '
            'FROM core.clientes_mes GROUP BY 1').fetchall()}
    finally:
        db.close()
    out = {}
    for mes in sorted(esperado):
        leido = meses_obj.filas(meses_obj.tabla('limpio', carpeta, mes))
        out[str(mes)] = dict(ok=tuple(int(x) for x in leido) == tuple(int(x) for x in esperado[mes]), filas=int(leido[0]))
    return dict(hecho=True, ok=all(v['ok'] for v in out.values()), meses=out)


def imprimir(nombre, m):
    s = m['sinteticas']
    print(f'\n{nombre}')
    if s['roturas']:
        print(f'  roturas simuladas encontradas: {s["encontradas"]} de {s["roturas"]}')
        for t, x in s['por_tipo'].items():
            falta = f'  (no: {", ".join(x["no_encontradas"])})' if x['no_encontradas'] else ''
            print(f'    {t:<14} {x["encontradas"]} de {x["roturas"]}, con el tipo bien {x["tipo_bien"]}{falta}')
    if m['reales']['roturas']:
        print(f'  roturas reales encontradas: {m["reales"]["encontradas"]} de {m["reales"]["roturas"]}')
    fa = m['falsas_alarmas']
    print(f'  falsas alarmas: {fa["cantidad"]} de {fa["celdas_sanas"]} celdas sanas '
          f'({fa["con_referencia_lejana"]} comparadas con un mes que no es el anterior)')
    for x in fa['detalle']:
        print(f'    {x["mes"]} {x["columna"]} ({x["importancia_pct"]} % en MAIN; referencia {x["referencia"]}): '
              f'{", ".join(x["alarmas"])}')
    print(f'  segundos por mes: {m["segundos_por_mes"]}')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--limpio', type=Path, default=RUNS / 'banco_2019_csv')
    ap.add_argument('--clase', type=Path, default=RUNS / 'banco_2019_csv_roto', help='Escenario de la clase (etapa 04)')
    ap.add_argument('--confirmacion', type=Path, default=RUNS / 'banco_2019_csv_roto_confirmacion')
    ap.add_argument('--rangos', type=Path, default=RANGOS)
    ap.add_argument('--base-limpia', type=Path, default=RUNS / 'vm_c2-refresco-b/runs/refresco_2019_b/state/churn.duckdb')
    ap.add_argument('--salida', type=Path, default=AQUI / 'resultados')
    a = ap.parse_args()
    _, mascaras = plan_main()
    rangos = leer_rangos(a.rangos)
    importancia = leer_importancia()
    cols = columnas_csv(a.limpio / '201908.csv')
    if sorted(rangos) != sorted(cols):
        raise SystemExit('Los rangos no tienen las mismas columnas que los CSV')
    meses = Meses(cols)
    previas = {k for k in mascaras if k[0] < MESES[0]}
    salida = dict(regla=dict(margen_fraccion=0.10, factor_minimo=0.5, minimo_aplicable=0.02, estirar_cociente=1.2,
                             tipo_de_alarma=TIPO_DE_ALARMA), columnas=len(cols))

    print('Control de lectura (CSV limpios contra la base de la fase B)', flush=True)
    salida['control_lectura'] = control_lectura(meses, a.limpio, a.base_limpia)
    print(f'  {salida["control_lectura"]}')

    print('Control de la regla (meses de los rangos)', flush=True)
    dentro = detectar(meses, 'limpio', a.limpio, MESES_RANGO, 201901, mascaras, rangos)
    fuera = sorted(f'{m} {c}' for m in MESES_RANGO for c in dentro[m]['marcas'] if (m, c) not in mascaras)
    salida['control_regla'] = dict(ok=not fuera, marcas_fuera_de_broken_masks=fuera)
    print(f'  marcas fuera de broken_masks: {fuera or "ninguna"}')

    pruebas = {}
    limpio = detectar(meses, 'limpio', a.limpio, MESES, 201901, previas, rangos)
    _, reales_limpio = verdad(None, mascaras, MESES)
    pruebas['C_meses_sanos'] = medir(limpio, {}, reales_limpio, [201908, 201909, 201910], len(cols), importancia)
    pruebas['D_reales_201910'] = medir(limpio, {}, {k: v for k, v in reales_limpio.items() if k[0] == 201910},
                                       [201910], len(cols), importancia)
    guardar_marcas(a.salida / 'marcas_limpio.csv', limpio, {}, reales_limpio, importancia)
    meses.soltar('limpio')
    for clave, nombre, carpeta in (('A_escenario_clase', 'clase', a.clase), ('B_confirmacion', 'confirmacion', a.confirmacion)):
        if not (carpeta / 'manifiesto_roturas.json').exists():
            print(f'\nFalta {carpeta}: para la prueba {clave}, correr antes 00_escenario_confirmacion.py')
            continue
        res = detectar(meses, nombre, carpeta, MESES, 201901, previas, rangos)
        sint, reales = verdad(carpeta / 'manifiesto_roturas.json', mascaras, MESES)
        pruebas[clave] = medir(res, sint, reales, MESES, len(cols), importancia)
        guardar_marcas(a.salida / f'marcas_{nombre}.csv', res, sint, reales, importancia)
        meses.soltar(nombre)
    salida['pruebas'] = pruebas
    escribir_json(a.salida / 'medicion_detector.json', salida)
    for clave in ('A_escenario_clase', 'B_confirmacion', 'C_meses_sanos', 'D_reales_201910'):
        if clave in pruebas:
            imprimir(clave, pruebas[clave])
    print(f'\n-> {a.salida / "medicion_detector.json"}')
    return 0 if salida['control_regla']['ok'] and salida['control_lectura'].get('ok', True) else 1


if __name__ == '__main__':
    raise SystemExit(main())
