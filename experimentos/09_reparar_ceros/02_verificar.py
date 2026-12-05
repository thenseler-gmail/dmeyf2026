"""Etapa 09, paso 2: controles de las dos corridas del banco con los CSV reparados.

Corta con error (la comparación no vale) si, en algún escenario:
  1. los CSV reparados de la VM no son los de la Mac (sha256 de esperado.json), o las
     reparaciones (mes, columna, mes de referencia) no son las mismas;
  2. la base no es la esperada: la oficial tiene que publicar lo de esperado.json
     (rota: la de la etapa 05; limpia: la de la fase B);
  3. el refresco de 201908 no reproduce la fase A. Entrena con 201903-06, que no se
     reparan: sus modelos tienen que ser idénticos, semilla por semilla.

Informa, sin cortar (son resultados): meses sin publicar, de dónde salió el modelo de
cada mes y cuánto tardó, si el mes entró en 900 s, y las advertencias del nodo 02.

Escribe resultados/corrida_<escenario>.json.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/09_reparar_ceros/02_verificar.py --escenario rota
  .venv/bin/python experimentos/09_reparar_ceros/02_verificar.py --escenario limpia
"""
import argparse
import importlib.util
import json
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ETAPA_05 = AQUI.parent / '05_costo_meses_rotos' / '01_verificar_corrida.py'


def cargar_05():
    spec = importlib.util.spec_from_file_location('verificar_05', ETAPA_05)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def verificar(escenario, e, v, base=None):
    """Controles de un escenario. Devuelve (salida, problemas)."""
    esc = e['escenarios'][escenario]
    p = v.parametros(AQUI / esc['parametros'])
    base = (base or (AQUI / esc['base'])).resolve()
    candidata = p['runtime']
    oficial, comparacion = e['estrategias']['oficial'], e['estrategias']['comparacion']
    ev = v.modulo('evaluar_banco', 'evaluar_banco.py')
    v.modulo('banco', '03_banco.py').parche_borde()
    problemas = []

    print(f'[{escenario}] 1/4 CSV reparados', flush=True)
    csv = {m: v.sha256(p['csv'] / f'{m}.csv') for m in esc['csv_reparados_sha256']}
    distintos = sorted(m for m, h in csv.items() if h != esc['csv_reparados_sha256'][m])
    if distintos:
        problemas.append(f'{escenario}: CSV reparados distintos de los de la Mac: {distintos}')
    man = json.loads((p['csv'] / 'manifiesto_reparaciones.json').read_text(encoding='utf-8'))
    lista = [f"{r['mes']} {r['columna']} {r['referencia']}" for r in man['reparaciones']]
    if lista != esc['reparaciones']:
        problemas.append(f'{escenario}: reparaciones distintas de las de la Mac: '
                         f'{sorted(set(lista) ^ set(esc["reparaciones"]))}')
    print(f'    {len(csv) - len(distintos)} de {len(csv)} CSV iguales; {len(lista)} reparaciones '
          f'({"iguales" if lista == esc["reparaciones"] else "DISTINTAS"})', flush=True)

    print(f'[{escenario}] 2/4 Base ({base.name})', flush=True)
    g_base = v.ganancias(ev, base, p)
    for mes, esperada in esc['ganancia_base_oficial'].items():
        obtenida = g_base.get((int(mes), oficial), (None,))[0]
        if obtenida != esperada:
            problemas.append(f'{escenario}, base, {mes}: la oficial publicó {obtenida} y se esperaba {esperada}')
    print('    ' + ', '.join(f'{m}: {g_base.get((m, oficial), (0,))[0] / 1e6:.2f} M' for m in p['meses_nuevos']), flush=True)

    print(f'[{escenario}] 3/4 Corrida reparada', flush=True)
    g_cand = v.ganancias(ev, candidata, p)
    sin_publicar = [m for m in p['meses_nuevos'] for s in (oficial, comparacion) if (m, s) not in g_cand]
    filas = []
    for mes in p['meses_nuevos']:
        ruta = candidata / 'banco' / f'procesado_{mes}.json'
        proc = json.loads(ruta.read_text(encoding='utf-8')) if ruta.exists() else {}
        ref = proc.get('refresco') or {}
        fila = dict(mes=mes, publicado=ruta.exists(), refresco=ref.get('source'), paquete_refresco=ref.get('release_id'),
                    meses_entrenamiento=ref.get('training_months'), segundos_refresco=ref.get('seconds'),
                    error_refresco=ref.get('error_type'), segundos_mes=proc.get('segundos_llegada_a_artefactos'),
                    dentro_de_900=proc.get('dentro_de_900'), paralelo=proc.get('paralelo'))
        filas.append(fila)
        print('    ' + json.dumps(fila, ensure_ascii=False), flush=True)

    print(f'[{escenario}] 4/4 Refresco de 201908 contra la fase A', flush=True)
    primero, ref = p['meses_nuevos'][0], filas[0]
    fase_a = json.loads((p['releases'] / e['paquete_refresco_201908'] / 'manifest.json').read_text(encoding='utf-8'))
    iguales = {}
    if ref['refresco'] != 'REFRESHED' or not ref['paquete_refresco']:
        problemas.append(f'{escenario}, {primero}: el refresco no reentrenó ({ref["refresco"]})')
    else:
        nuevo = json.loads((candidata / 'artifacts/models/releases' / ref['paquete_refresco'] / 'manifest.json')
                           .read_text(encoding='utf-8'))
        hashes = {m['seed']: m['sha256'] for m in fase_a['models']}
        iguales = {str(m['seed']): m['sha256'] == hashes.get(m['seed']) for m in nuevo['models']}
        if nuevo['training_months'] != fase_a['training_months']:
            problemas.append(f'{escenario}, {primero}: el refresco usó {nuevo["training_months"]}, '
                             f'la fase A {fase_a["training_months"]}')
        if len(iguales) != len(hashes) or not all(iguales.values()):
            problemas.append(f'{escenario}, {primero}: modelos del refresco distintos de la fase A {iguales}')
    print(f'    modelos idénticos a {e["paquete_refresco_201908"]}: {iguales}', flush=True)

    avisos = v.avisos_nodo02(candidata)
    for m, x in sorted(avisos.items()):
        print(f'    nodo 02, {m}: ' + ', '.join(f'{a["codigo"]}{"(" + a["columna"] + ")" if a["columna"] else ""}' for a in x))
    if sin_publicar:
        print(f'    ATENCIÓN: sin publicar {sin_publicar} (cuenta como ganancia 0)')
    salida = dict(escenario=escenario, base=str(base), corrida_reparada=str(candidata),
                  csv_iguales_a_la_mac=not distintos, reparaciones_iguales_a_la_mac=lista == esc['reparaciones'],
                  meses_sin_publicar=sin_publicar, meses=filas, refresco_201908_identico_fase_a=iguales,
                  avisos_nodo02={str(m): x for m, x in avisos.items()},
                  ganancia_base={f'{m}_{s}': g[0] for (m, s), g in sorted(g_base.items())},
                  ganancia_reparada={f'{m}_{s}': g[0] for (m, s), g in sorted(g_cand.items())},
                  problemas=problemas, ok=not problemas)
    v.escribir_json(AQUI / 'resultados' / f'corrida_{escenario}.json', salida)
    return salida, problemas


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--escenario', choices=('rota', 'limpia'), required=True)
    ap.add_argument('--esperado', type=Path, default=AQUI / 'esperado.json')
    ap.add_argument('--base', type=Path, help='Otra corrida base (pruebas)')
    a = ap.parse_args()
    e = json.loads(a.esperado.read_text(encoding='utf-8'))
    _, problemas = verificar(a.escenario, e, cargar_05(), a.base)
    if problemas:
        raise SystemExit('FALLÓ:\n  ' + '\n  '.join(problemas))
    print(f'CORRIDA {a.escenario.upper()} VERIFICADA: CSV y reparaciones iguales a los de la Mac, base correcta '
          'y refresco de 201908 idéntico a la fase A')


if __name__ == '__main__':
    main()
