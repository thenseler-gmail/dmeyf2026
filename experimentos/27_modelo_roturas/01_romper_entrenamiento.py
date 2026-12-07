"""Etapa 27, paso 1: los CSV de 2019 con los que se entrena el modelo de comparación, rotos a propósito.

Para cada juego de entrenamiento.json (banco_sin_solapamiento, banco_libre, produccion) escribe
una copia de cada mes cargado (de 201901 en adelante) con 5 roturas, una de cada tipo de la
clase (cero, media columna, mezcla, ruido, escala):
  - columnas distintas dentro del mes, sorteadas entre las `top` variables que más pesan en MAIN
    (importancia del estático del banco, 201903-06: 04_meses_rotos/resultados/importancia_variables.csv);
  - en cada mes no se rompen las columnas que el plan de MAIN ya tapa en ese mes (máscaras);
  - con excluir_roturas_del_banco, tampoco las 25 que rompe el escenario oficial del banco;
  - la fuerza de cada rotura se sortea dentro de su rango (la escala, sin el tramo cercano a 1).
Las roturas las hace `romper()` de la etapa 04, sin cambios: solo cambian los campos de las
columnas rotas, nunca numero_de_cliente, foto_mes ni la cantidad de filas.

Después de escribir cada mes lo vuelve a leer y controla: mismas filas, clientes y meses; las
columnas sanas iguales campo por campo; y la definición de cada rotura (todo en 0; al menos k
vacíos y el resto igual; los mismos valores en otro orden; vacíos en el mismo lugar en ruido y
escala). Si un control falla, corta.

Escribe <trabajo>/<juego>/csv/<mes>.csv, <trabajo>/<juego>/manifiesto_roturas.json (todo el
detalle, con sha256) y resultados/roturas_<juego>.csv (una fila por rotura, versionable).
El juego `control` no rompe nada: usa los CSV limpios tal cual.

Uso (desde la raíz del repo):
  PYTHONPATH=src .venv/bin/python experimentos/27_modelo_roturas/01_romper_entrenamiento.py --juego banco_sin_solapamiento
  ... --juego produccion --solo-sorteo        # muestra el sorteo y no escribe CSV
"""
import argparse
import json
import math
import time
from pathlib import Path

import numpy as np

from comun27 import (AQUI, CLAVE_FUERZA, CSV_LIMPIO, DISENO, PLAN_MAIN, TRABAJO, carpeta_juego,
                     columnas_del_banco, escribir_json, leer_diseno, sha256)
from roturas import columna, leer_importancia, leer_lineas, romper  # etapa 04


def sortear(diseno, juego, pool, rango, mascaras, del_banco):
    """Las roturas de cada mes del juego: columna, tipo y fuerza."""
    j = diseno['juegos'][juego]
    if j.get('sin_roturas'):
        return []
    lista = []
    for mes in j['meses']:
        rng = np.random.default_rng([diseno['semilla'], j['n'], int(mes)])
        excluidas = set(mascaras.get(str(mes), []))
        if j.get('excluir_roturas_del_banco'):
            excluidas |= set(del_banco)
        elegibles = [c for c in pool if c not in excluidas]
        if len(elegibles) < len(diseno['tipos']):
            raise ValueError(f'{juego} {mes}: solo {len(elegibles)} columnas elegibles')
        elegidas = [str(c) for c in rng.choice(elegibles, len(diseno['tipos']), replace=False)]
        for orden, (tipo, col) in enumerate(zip(diseno['tipos'], elegidas)):
            fuerza = None
            if tipo == 'escala':
                lo, hi = diseno['rangos']['escala_factor']
                sin_lo, sin_hi = diseno['escala_sin_tramo']
                tramo = (lo, sin_lo) if rng.random() < 0.5 else (sin_hi, hi)
                fuerza = round(math.exp(rng.uniform(math.log(tramo[0]), math.log(tramo[1]))), 4)
            elif tipo != 'cero':
                lo, hi = diseno['rangos'][CLAVE_FUERZA[tipo]]
                fuerza = round(float(rng.uniform(lo, hi)), 4)
            lista.append(dict(mes=int(mes), orden=orden, tipo=tipo, columna=col, fuerza=fuerza,
                              rango_importancia=rango[col]['rango'], importancia_pct=rango[col]['importancia_pct']))
    return lista


def intensidad(r):
    """La intensidad que espera romper(): un diccionario con la fuerza de esta rotura."""
    base = dict(media_columna_fraccion=0.5, mezcla_fraccion=1.0, ruido_sigma_desvios=0.5, escala_factor=1.5)
    if r['tipo'] != 'cero':
        base[CLAVE_FUERZA[r['tipo']]] = r['fuerza']
    return base


def escribir_mes(origen, destino, roturas, semilla, n):
    """Escribe `destino` con las roturas del mes; devuelve su información (como romper_mes de la etapa 04)."""
    encabezado, lineas = leer_lineas(origen)
    pos = {c: i for i, c in enumerate(encabezado)}
    reemplazos, salida = {}, []
    for r in roturas:
        if r['columna'] in ('numero_de_cliente', 'foto_mes') or r['columna'] not in pos:
            raise ValueError(f'{origen.name}: columna inválida para romper: {r["columna"]}')
        k = pos[r['columna']]
        if k in reemplazos:
            raise ValueError(f'{r["mes"]}: {r["columna"]} se rompe dos veces')
        rng = np.random.default_rng([semilla, n, r['mes'], r['orden'] + 1])
        nuevos, info = romper(columna(lineas, k), r['tipo'], intensidad(r), rng)
        reemplazos[k] = nuevos
        salida.append({**r, **info})
    tmp = destino.with_name('.' + destino.name + '.tmp')
    with tmp.open('w', encoding='utf-8', newline='') as f:
        f.write(','.join(encabezado) + '\n')
        for i, linea in enumerate(lineas):
            campos = linea.split(',')
            if len(campos) != len(encabezado):
                raise ValueError(f'{origen.name}, línea {i + 2}: {len(campos)} campos')
            for k, nuevos in reemplazos.items():
                campos[k] = nuevos[i]
            f.write(','.join(campos) + '\n')
    tmp.replace(destino)
    return salida


def verificar_mes(origen, destino, roturas):
    """Controles del mes escrito contra el original. Devuelve la lista de problemas."""
    enc_a, a = leer_lineas(origen)
    enc_b, b = leer_lineas(destino)
    problemas = []
    if enc_a != enc_b or len(a) != len(b):
        return [f'{destino.name}: encabezado o cantidad de filas distintos']
    pos = {c: i for i, c in enumerate(enc_a)}
    rotas = {pos[r['columna']] for r in roturas}
    sanas = [i for i in range(len(enc_a)) if i not in rotas]
    cols_a, cols_b = {}, {}
    for la, lb in zip(a, b):
        fa, fb = la.split(','), lb.split(',')
        if any(fa[i] != fb[i] for i in sanas):
            problemas.append(f'{destino.name}: cambió una columna que no se rompía')
            break
        for i in rotas:
            cols_a.setdefault(i, []).append(fa[i]); cols_b.setdefault(i, []).append(fb[i])
    for r in roturas:
        i = pos[r['columna']]
        va, vb = cols_a[i], cols_b[i]
        vacios_a = [x == '' for x in va]
        if r['tipo'] == 'cero':
            ok = all(x == '0' for x in vb)
        elif r['tipo'] == 'media_columna':
            k = int(round(r['fuerza'] * len(va)))
            ok = sum(x == '' for x in vb) >= k and all(y == '' or y == x for x, y in zip(va, vb))
        elif r['tipo'] == 'mezcla':
            ok = sorted(va) == sorted(vb)
        else:   # ruido y escala: los vacíos quedan en su lugar
            ok = vacios_a == [x == '' for x in vb]
        if not ok:
            problemas.append(f'{r["mes"]} {r["columna"]}: no cumple la definición de {r["tipo"]}')
    return problemas


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--juego', required=True)
    ap.add_argument('--diseno', type=Path, default=DISENO)
    ap.add_argument('--trabajo', type=Path, default=TRABAJO)
    ap.add_argument('--csv-limpio', type=Path, default=CSV_LIMPIO)
    ap.add_argument('--meses', type=int, nargs='+', help='Solo estos meses (para probar)')
    ap.add_argument('--solo-sorteo', action='store_true')
    a = ap.parse_args()
    t0 = time.monotonic()
    diseno = leer_diseno(a.diseno)
    if a.juego not in diseno['juegos']:
        raise SystemExit(f'Juego desconocido: {a.juego} (hay {sorted(diseno["juegos"])})')
    j = diseno['juegos'][a.juego]
    plan = json.loads(PLAN_MAIN.read_text(encoding='utf-8'))
    filas = leer_importancia()
    if sorted(r['variable'] for r in filas) != sorted(plan['raw_columns']):
        raise SystemExit('La importancia guardada no tiene las variables del plan de MAIN')
    pool = [r['variable'] for r in filas[:diseno['top']]]
    rango = {r['variable']: r for r in filas}
    del_banco = columnas_del_banco(diseno['roturas_del_banco'])
    if len(del_banco) != 25 or not set(del_banco) <= set(pool):
        raise SystemExit('Se esperaban las 25 columnas del banco dentro del top')
    lista = sortear(diseno, a.juego, pool, rango, plan['broken_masks'], del_banco)

    print(f'{a.juego}: semilla {diseno["semilla"]}, juego {j["n"]}, top {diseno["top"]}, '
          f'{len(lista)} roturas en {len(j["meses"])} meses')
    for r in lista:
        print(f'  {r["mes"]} {r["tipo"]:<13} {r["columna"]:<32} rango {r["rango_importancia"]:>3} '
              f'fuerza {r["fuerza"] if r["fuerza"] is not None else "-"}')
    solapadas = sorted({r['columna'] for r in lista} & set(del_banco))
    print(f'  columnas distintas: {len({r["columna"] for r in lista})}; del banco: {len(solapadas)}')
    if j.get('excluir_roturas_del_banco') and solapadas:
        raise SystemExit('El juego sin solapamiento rompe columnas del banco')
    if a.solo_sorteo or j.get('sin_roturas'):
        return

    destino = carpeta_juego(a.trabajo, a.juego) / 'csv'
    destino.mkdir(parents=True, exist_ok=True)
    meses = [m for m in j['meses'] if not a.meses or m in a.meses]
    detalle, problemas = [], []
    for mes in meses:
        t = time.monotonic()
        origen, salida = a.csv_limpio / f'{mes}.csv', destino / f'{mes}.csv'
        del_mes = [r for r in lista if r['mes'] == mes]
        info = escribir_mes(origen, salida, del_mes, diseno['semilla'], j['n'])
        p = verificar_mes(origen, salida, del_mes)
        problemas += p
        detalle.append(dict(mes=mes, origen=str(origen), sha256_origen=sha256(origen), sha256_roto=sha256(salida),
                            roturas=info))
        print(f'  {mes}: {len(del_mes)} roturas en {time.monotonic() - t:.1f} s' + (f' PROBLEMAS: {p}' if p else ' (controles OK)'))
    manifiesto = dict(etapa=27, juego=a.juego, diseno=json.loads(a.diseno.read_text(encoding='utf-8')),
                      sha256_diseno=sha256(a.diseno), top=pool, columnas_del_banco=del_banco,
                      columnas_solapadas_con_el_banco=solapadas, meses=detalle, problemas=problemas,
                      segundos=round(time.monotonic() - t0, 1))
    escribir_json(carpeta_juego(a.trabajo, a.juego) / 'manifiesto_roturas.json', manifiesto)
    if not a.meses and a.csv_limpio.resolve() == CSV_LIMPIO.resolve():   # solo con los CSV del banco, no con muestras
        tabla = AQUI / 'resultados' / f'roturas_{a.juego}.csv'
        with tabla.open('w', encoding='utf-8', newline='\n') as f:
            f.write('mes,orden,tipo,columna,rango,importancia_pct,fuerza,filas_cambiadas,vacios_antes,vacios_despues,'
                    'ceros_antes,ceros_despues,media_antes,media_despues\n')
            for m in detalle:
                for r in m['roturas']:
                    f.write(','.join(str(x) for x in (r['mes'], r['orden'], r['tipo'], r['columna'], r['rango_importancia'],
                            r['importancia_pct'], '' if r['fuerza'] is None else r['fuerza'], r['filas_cambiadas'],
                            r['antes']['fraccion_vacios'], r['despues']['fraccion_vacios'], r['antes']['fraccion_ceros'],
                            r['despues']['fraccion_ceros'], r['antes']['media'], r['despues']['media'])) + '\n')
        print(f'-> {tabla}')
    if problemas:
        raise SystemExit(f'Controles con problemas: {problemas}')
    print(f'Listo en {time.monotonic() - t0:.0f} s -> {destino}')


if __name__ == '__main__':
    main()
