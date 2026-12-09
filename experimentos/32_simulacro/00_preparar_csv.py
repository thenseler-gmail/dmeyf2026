"""Etapa 32, paso 1 (en la Mac): los CSV del simulacro del examen, uno por mes y nivel.

1. Parte el dataset y se queda con 202007, 202008 y 202009 reales (líneas sin tocar).
2. Rompe cada mes según su nivel de escenarios.json:
   - roturas de datos con la herramienta de la etapa 04 (cero, media columna, mezcla, ruido,
     escala) y un tipo nuevo, el intercambio de dos columnas;
   - roturas de formato de la etapa 25 (columna que falta, filas cortadas, clientes repetidos,
     valor fuera de float32), y en el nivel alto además: columnas en otro orden, una columna
     extra y separador ';' con coma decimal.
3. Deja los tres CSV rotos en <salida>/bandeja/ (de ahí se copian a input/, como en clase) y
   escribe <salida>/manifiesto.json: filas, sha256, roturas y avisos esperados de cada mes, sin
   datos de clientes. El CSV limpio intermedio se borra.

Con --muestra, los CSV salen del dataset reducido de la corrida con muestra (un cliente de cada
20) con las mismas columnas rotas que el manifiesto completo, que tiene que existir antes.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/32_simulacro/00_preparar_csv.py
  .venv/bin/python experimentos/32_simulacro/00_preparar_csv.py --muestra
"""
import argparse
import csv
import importlib.util
import json
import random
import re
import shutil
import sys
import time
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
REPO = AQUI.parents[1]
ENSAYO = REPO / 'experimentos' / '15_ensayo_2020'
sys.path.insert(0, str(ENSAYO))
from comun_ensayo import escribir_json, parametros, sha256  # noqa: E402

_spec = importlib.util.spec_from_file_location('preparar_ensayo', ENSAYO / '00_preparar_csv.py')
_ensayo = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_ensayo)
partir, romper_formato = _ensayo.partir, _ensayo.romper_formato
from roturas import TIPOS, leer_importancia, leer_lineas, resumen, romper, rng_rotura  # noqa: E402

ESCENARIOS = AQUI / 'escenarios.json'
SALIDA = REPO / 'runs' / 'simulacro_csv'
SALIDA_MUESTRA = REPO / 'runs' / 'simulacro_csv_muestra'
DECIMAL = re.compile(r'^[+-]?\d+\.\d+(?:[eE][+-]?\d+)?$')


# ---------------------------------------------------------------- sorteo de columnas

def sortear_columnas(escenarios, ranking, sin_efecto):
    """Columna de cada rotura y de cada rotura de formato. Primero las fijas; después, mes por mes,
    las de formato y las de datos, sin repetir columnas entre meses ni elegir las que no cambiaron
    nada en un intento anterior (sin_efecto: {mes: [columnas]})."""
    por_puesto = {r['rango']: r['variable'] for r in ranking}
    usadas = {r['columna'] for n in escenarios['niveles'] for r in n['roturas'] if 'columna' in r}
    plan = {}
    for n in escenarios['niveles']:
        mes = n['mes']
        rng = np.random.default_rng([escenarios['semilla'], mes])
        excluir = set(sin_efecto.get(mes, []))

        def elegir(puestos, k=1):
            a, b = puestos
            libres = [por_puesto[i] for i in range(a, b + 1) if por_puesto[i] not in usadas | excluir]
            if len(libres) < k:
                raise ValueError(f'{mes}: no quedan {k} columnas libres entre los puestos {a} y {b}')
            elegidas = [str(c) for c in rng.choice(libres, k, replace=False)]
            usadas.update(elegidas)
            return elegidas

        formato = None
        if n['formato']:
            formato = {k: v for k, v in n['formato'].items() if not k.startswith('_')}
            if 'columna_faltante' in formato:
                formato['columna_faltante'] = elegir(formato['columna_faltante']['puestos'])[0]
            if 'valor_fuera_de_float32' in formato:
                v = dict(formato['valor_fuera_de_float32'])
                v['columna'] = elegir(v.pop('puestos'))[0]
                formato['valor_fuera_de_float32'] = v
        roturas = []
        for orden, r in enumerate(n['roturas']):
            k = 2 if r['tipo'] == 'intercambio' else 1
            columnas = [r['columna']] if 'columna' in r else elegir(r['puestos'], k)
            extra = {c: v for c, v in r.items() if c not in ('tipo', 'columna', 'puestos')}
            roturas.append(dict(orden=orden, tipo=r['tipo'], columnas=columnas, intensidad=extra))
        plan[mes] = dict(nivel=n['nivel'], roturas=roturas, formato=formato)
    return plan


# ---------------------------------------------------------------- roturas de datos

def romper_datos(origen, destino, mes, roturas, escenarios):
    """Aplica las roturas de datos del mes. Devuelve cada rotura con filas cambiadas y resumen."""
    encabezado, lineas = leer_lineas(origen)
    pos = {c: j for j, c in enumerate(encabezado)}
    filas = [l.split(',') for l in lineas]
    for i, campos in enumerate(filas):
        if len(campos) != len(encabezado):
            raise ValueError(f'{origen.name}, línea {i + 2}: {len(campos)} campos')
    col = lambda j: [f[j] for f in filas]
    tocadas, hechas = set(), []
    for r in roturas:
        for c in r['columnas']:
            if c in ('numero_de_cliente', 'foto_mes') or c not in pos or c in tocadas:
                raise ValueError(f'{mes}: la columna {c} no se puede romper (clave, inexistente o repetida)')
            tocadas.add(c)
        if r['tipo'] == 'intercambio':
            a, b = (pos[c] for c in r['columnas'])
            va, vb = col(a), col(b)
            for f, x, y in zip(filas, vb, va):
                f[a], f[b] = x, y
            hechas.append(dict(tipo='intercambio', columnas=r['columnas'],
                               filas_cambiadas=sum(x != y for x, y in zip(va, vb)),
                               antes=[resumen(va), resumen(vb)], despues=[resumen(vb), resumen(va)]))
            continue
        if r['tipo'] not in TIPOS:
            raise ValueError(f'Tipo de rotura desconocido: {r["tipo"]}')
        intensidad = {**escenarios['intensidad_por_defecto'], **r['intensidad']}
        j = pos[r['columnas'][0]]
        nuevos, info = romper(col(j), r['tipo'], intensidad, rng_rotura(escenarios['semilla'], mes, r['orden']))
        for f, v in zip(filas, nuevos):
            f[j] = v
        hechas.append(dict(tipo=r['tipo'], columnas=r['columnas'], **info))
    with destino.open('w', encoding='utf-8', newline='') as g:
        g.write(','.join(encabezado) + '\n')
        for f in filas:
            g.write(','.join(f) + '\n')
    return hechas


# ---------------------------------------------------------------- formato del nivel alto

def reordenar_y_extra(path, formato, semilla):
    """Columnas en otro orden (numero_de_cliente y foto_mes quedan primeras) y una columna extra."""
    with path.open(newline='', encoding='utf-8') as f:
        filas = list(csv.reader(f))
    encabezado, cuerpo = filas[0], filas[1:]
    azar = random.Random(semilla)
    resto = list(range(2, len(encabezado)))
    if formato.get('columnas_en_otro_orden'):
        azar.shuffle(resto)
    orden = [0, 1, *resto]
    extra = formato.get('columna_extra')
    encabezado = [encabezado[i] for i in orden] + ([extra] if extra else [])
    cuerpo = [[r[i] for i in orden] + ([str(azar.randint(0, 99))] if extra else []) for r in cuerpo]
    with path.open('w', newline='', encoding='utf-8') as f:
        csv.writer(f, lineterminator='\n').writerows([encabezado, *cuerpo])
    return dict(columnas_en_otro_orden=bool(formato.get('columnas_en_otro_orden')), columna_extra=extra)


def punto_y_coma(path):
    """Separador ';' y coma decimal en los números con decimales. Devuelve cuántos campos cambiaron."""
    with path.open(newline='', encoding='utf-8') as f:
        filas = list(csv.reader(f))
    cambiados = 0
    for r in filas[1:]:
        for i, v in enumerate(r):
            if DECIMAL.match(v):
                r[i] = v.replace('.', ',')
                cambiados += 1
    with path.open('w', newline='', encoding='utf-8') as f:
        csv.writer(f, delimiter=';', lineterminator='\n').writerows(filas)
    return cambiados


# ---------------------------------------------------------------- avisos esperados

def avisos_esperados(roturas, formato):
    """Lo que el pipeline tiene que mostrar (criterios 4 y 5 del README): códigos de aviso que
    tienen que aparecer, columnas que la guardia tiene que reparar y columnas que tiene que
    marcar o reparar."""
    reparar = [c for r in roturas if r['tipo'] == 'cero' for c in r['columnas']]
    codigos = set()
    if reparar:
        codigos.add('GUARD_ZERO_COLUMN_REPAIRED')
    if formato:
        codigos |= {'INPUT_SANITIZED'}
        if formato.get('columna_faltante'):
            codigos |= {'INPUT_COLUMN_COMPLETED', 'GUARD_MISSING_COLUMN_REPAIRED'}
            reparar.append(formato['columna_faltante'])
        if formato.get('filas_cortadas'):
            codigos.add('INPUT_ROWS_KEPT_EMPTY')
        if formato.get('clientes_repetidos'):
            codigos.add('INPUT_DUPLICATE_DROPPED')
        if formato.get('valor_fuera_de_float32'):
            codigos.add('INPUT_VALUE_BLANKED')
        if formato.get('columna_extra'):
            codigos.add('INPUT_COLUMN_DROPPED')
        if formato.get('punto_y_coma_con_coma_decimal'):
            codigos.add('INPUT_READ_FALLBACK')
    marcar = [c for r in roturas if r['tipo'] != 'cero' for c in r['columnas']]
    return dict(codigos=sorted(codigos), sin_avisos_de_entrada=not formato,
                guardia_repara=reparar, guardia_marca_o_repara=marcar)


# ---------------------------------------------------------------- un mes

def armar_mes(limpio, destino, mes, plan_mes, escenarios):
    hechas = romper_datos(limpio, destino, mes, plan_mes['roturas'], escenarios)
    formato, hecho_formato = plan_mes['formato'], None
    if formato:
        semilla = escenarios['semilla'] + mes
        hecho_formato = {}
        if formato.get('columnas_en_otro_orden') or formato.get('columna_extra'):
            hecho_formato.update(reordenar_y_extra(destino, formato, semilla))
        hecho_formato.update(romper_formato(destino, formato, semilla))
        if formato.get('punto_y_coma_con_coma_decimal'):
            hecho_formato['punto_y_coma_con_coma_decimal'] = punto_y_coma(destino)
    return hechas, hecho_formato


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--muestra', action='store_true', help='Del dataset reducido, con las columnas del manifiesto completo')
    ap.add_argument('--dataset', type=Path, help='Otro dataset (para probar)')
    ap.add_argument('--salida', type=Path, help='Otra carpeta de salida (para probar)')
    a = ap.parse_args()
    empezo = time.monotonic()
    escenarios = json.loads(ESCENARIOS.read_text(encoding='utf-8'))
    meses = [n['mes'] for n in escenarios['niveles']]
    p = parametros(ENSAYO / ('parametros_muestra.json' if a.muestra else 'parametros.json'))
    dataset = (a.dataset or p['dataset']).resolve()
    salida = (a.salida or (SALIDA_MUESTRA if a.muestra else SALIDA)).resolve()
    limpia, bandeja = salida / '.limpio', salida / 'bandeja'
    limpia.mkdir(parents=True, exist_ok=True)
    bandeja.mkdir(parents=True, exist_ok=True)
    ranking = leer_importancia()
    puesto = {r['variable']: r for r in ranking}

    cuentas = partir(dataset, limpia, meses, controlar_filas=False)
    if not a.muestra and not a.dataset:
        for n in escenarios['niveles']:
            if cuentas[n['mes']] != n['filas_esperadas']:
                raise ValueError(f'{n["mes"]}: {cuentas[n["mes"]]} filas, se esperaban {n["filas_esperadas"]}')

    try:
        if a.muestra:
            # Las mismas columnas que el simulacro completo: solo cambian las filas.
            completo = json.loads((SALIDA / 'manifiesto.json').read_text(encoding='utf-8'))
            plan = {int(m): dict(nivel=d['nivel'], roturas=d['plan_roturas'], formato=d['plan_formato'])
                    for m, d in completo['meses'].items()}
            sin_efecto = completo['sin_efecto_y_resorteadas']
            resultado = {m: armar_mes(limpia / f'{m}.csv', bandeja / f'{m}.csv', m, plan[m], escenarios) for m in meses}
        else:
            sin_efecto = {}
            while True:
                plan = sortear_columnas(escenarios, ranking, sin_efecto)
                resultado = {m: armar_mes(limpia / f'{m}.csv', bandeja / f'{m}.csv', m, plan[m], escenarios) for m in meses}
                nuevas = {m: [c for h in hechas for c in h['columnas'] if h['filas_cambiadas'] == 0]
                          for m, (hechas, _) in resultado.items()}
                if not any(nuevas.values()):
                    break
                for m, cols in nuevas.items():
                    sin_efecto.setdefault(m, []).extend(cols)
    finally:
        shutil.rmtree(limpia, ignore_errors=True)

    manifiesto = dict(que_es='Simulacro del examen (etapa 32): CSV rotos a propósito, uno por mes. Sin datos de clientes.',
                      dataset=dataset.name, muestra=a.muestra, semilla=escenarios['semilla'],
                      sin_efecto_y_resorteadas={str(k): v for k, v in sin_efecto.items()}, meses={})
    for n in escenarios['niveles']:
        m = n['mes']
        hechas, hecho_formato = resultado[m]
        archivo = bandeja / f'{m}.csv'
        manifiesto['meses'][str(m)] = dict(
            nivel=n['nivel'], filas_del_mes_real=cuentas[m], archivo=f'bandeja/{m}.csv', sha256=sha256(archivo),
            roturas=[dict(tipo=h['tipo'], columnas=h['columnas'],
                          puestos=[puesto[c]['rango'] for c in h['columnas']],
                          importancia_pct=[puesto[c]['importancia_pct'] for c in h['columnas']],
                          filas_cambiadas=h['filas_cambiadas'], antes=h['antes'], despues=h['despues']) for h in hechas],
            formato=hecho_formato,
            esperado=avisos_esperados(plan[m]['roturas'], plan[m]['formato']),
            plan_roturas=plan[m]['roturas'], plan_formato=plan[m]['formato'])
    escribir_json(salida / 'manifiesto.json', manifiesto)
    if not a.muestra and not a.dataset and not a.salida:
        escribir_json(AQUI / 'resultados' / 'csv.json', manifiesto)

    for n in escenarios['niveles']:
        d = manifiesto['meses'][str(n['mes'])]
        print(f'{n["mes"]} nivel {d["nivel"]}: {d["filas_del_mes_real"]} filas del mes real')
        for r in d['roturas']:
            print(f'  {r["tipo"]:<14} {", ".join(r["columnas"]):<48} puesto {r["puestos"]}  {r["filas_cambiadas"]} filas')
        if d['formato']:
            print(f'  formato: {d["formato"]}')
        print(f'  esperado: {d["esperado"]["codigos"]}')
    print(f'Resorteadas por no cambiar nada: {manifiesto["sin_efecto_y_resorteadas"] or "ninguna"}')
    print(f'Listo en {time.monotonic() - empezo:.0f} s -> {bandeja}')


if __name__ == '__main__':
    main()
