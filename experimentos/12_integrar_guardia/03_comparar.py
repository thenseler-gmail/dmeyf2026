"""Etapa 12, paso 3: el banco con la guardia integrada da lo mismo que la etapa 09.

Para cada escenario (rota, limpia) compara la corrida con la guardia (CSV sin reparar)
contra la corrida de la etapa 09 (CSV reparados por su script), con el evaluador del
banco (01_banco_2019/evaluar_banco.py), para las dos estrategias.

Corta con error si, en algún escenario:
  1. las reparaciones de la guardia (201907 al preparar, 201908-10 en el nodo) no son
     las de la etapa 09 (mes, columna, mes de referencia);
  2. la base no es la esperada (la oficial tiene que publicar lo de esperado.json);
  3. alguna estrategia difiere de la base en algún mes: ganancia, envíos, bajas
     estimuladas o AUC;
  4. algún mes no se publicó o tardó más de 900 s.
Informa los segundos de la guardia por mes y si los CSV para marketing son idénticos.

Escribe resultados/comparacion_<escenario>_<estrategia>.json y resultados/verificacion_vm.json.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/12_integrar_guardia/03_comparar.py
"""
import json
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
BANCO = AQUI.parent / '01_banco_2019'
REPO = AQUI.parents[1]
sys.path.insert(0, str(BANCO))
from comun import escribir_json, parametros, sha256  # noqa: E402

CAMPOS = ('ganancia', 'envios', 'baja2_estimulados', 'auc', 'clientes')


def evaluar(escenario, est, p_path, base, candidata):
    salida = AQUI / 'resultados' / f'comparacion_{escenario}_{est}.json'
    salida.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, str(BANCO / 'evaluar_banco.py'), '--parametros', str(p_path),
                    '--base', str(base), '--candidata', str(candidata),
                    '--estrategia-base', est, '--estrategia-candidata', est, '--salida', str(salida)],
                   cwd=REPO, check=True, capture_output=True, text=True)
    return json.loads(salida.read_text(encoding='utf-8'))


def escenario(nombre, esc, e):
    problemas = []
    p_path = AQUI / esc['parametros']
    p = parametros(p_path)
    base, rt = (AQUI / esc['base']).resolve(), p['runtime']
    preparado = json.loads((rt / 'banco' / 'preparado.json').read_text(encoding='utf-8'))
    procesados = {m: json.loads((rt / 'banco' / f'procesado_{m}.json').read_text(encoding='utf-8'))
                  for m in p['meses_nuevos'] if (rt / 'banco' / f'procesado_{m}.json').exists()}

    gh = preparado.get('guardia_historia') or {}
    if gh.get('rangos_sha256') != e['rangos_201907_sha256'] or (preparado.get('guardia') or {}).get('ranges_sha256') != e['guard_ranges_sha256']:
        problemas.append('Rangos de la guardia distintos de los fijados')
    lista = [f'{gh.get("mes")} {c} {r}' for c, r in sorted((gh.get('reparadas') or {}).items())]
    guardia_mes = {}
    for m, x in procesados.items():
        g = x.get('guardia') or {}
        guardia_mes[str(m)] = dict(estado=g.get('status'), error=g.get('error_type'),
                                   reparadas=len(g.get('repaired') or {}), segundos=g.get('seconds'))
        lista += [f'{m} {c} {r["reference"]}' for c, r in sorted((g.get('repaired') or {}).items())]
    if lista != esc['reparaciones']:
        problemas.append(f'Reparaciones distintas de las de la etapa 09: solo guardia {sorted(set(lista) - set(esc["reparaciones"]))}, '
                         f'solo 09 {sorted(set(esc["reparaciones"]) - set(lista))}')

    faltan = [m for m in p['meses_nuevos'] if m not in procesados]
    lentos = [m for m, x in procesados.items() if not x['dentro_de_900']]
    if faltan or lentos:
        problemas.append(f'Meses sin publicar {faltan} o de más de 900 s {lentos}')

    estrategias = {}
    for est in e['estrategias'].values():
        r = evaluar(nombre, est, p_path, base, rt)
        fila = lambda ev, mes: next((x for x in ev['por_mes'] if x['mes'] == mes and x['estrategia'] == est), None)
        meses = {}
        for mes in p['meses_nuevos']:
            fb, fc = fila(r['base'], mes), fila(r['candidata'], mes)
            iguales = fb is not None and fc is not None and all(fb[k] == fc[k] for k in CAMPOS)
            meses[str(mes)] = dict(iguales=iguales, ganancia_base_M=fb and round(fb['ganancia'] / 1e6, 2),
                                   ganancia_guardia_M=fc and round(fc['ganancia'] / 1e6, 2))
            if not iguales:
                problemas.append(f'{est} {mes}: distinto de la etapa 09 ({fb and {k: fb[k] for k in CAMPOS}} contra {fc and {k: fc[k] for k in CAMPOS}})')
            if est == e['estrategias']['oficial'] and (fb is None or fb['ganancia'] != esc['ganancia_oficial'][str(mes)]):
                problemas.append(f'La base no publica lo esperado en {mes}')
        estrategias[est] = meses

    marketing = {}
    for m, x in procesados.items():
        a, b = Path(x['csv_marketing']), base / 'output' / f'churn_{m}.csv'
        marketing[str(m)] = a.exists() and b.exists() and sha256(a) == sha256(b)
    salida = dict(ok=not problemas, problemas=problemas, reparaciones=len(lista), estrategias=estrategias,
                  guardia_201907=dict(reparadas=len(gh.get('reparadas') or {}), marcadas=len(gh.get('marcadas') or [])),
                  guardia_por_mes=guardia_mes, csv_marketing_identicos=marketing,
                  segundos_por_mes={str(m): x['segundos_copia_a_salida'] for m, x in procesados.items()})
    return salida


def main():
    e = json.loads((AQUI / 'esperado.json').read_text(encoding='utf-8'))
    salida = {n: escenario(n, esc, e) for n, esc in e['escenarios'].items()}
    salida = dict(ok=all(x['ok'] for x in salida.values()), escenarios=salida)
    escribir_json(AQUI / 'resultados' / 'verificacion_vm.json', salida)
    print(json.dumps(salida, indent=2, ensure_ascii=False))
    return 0 if salida['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
