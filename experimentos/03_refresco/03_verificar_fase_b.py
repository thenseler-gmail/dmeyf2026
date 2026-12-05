"""Paso 3 de la etapa 03 (fase B): el refresco dentro del pipeline reproduce la fase A.

Lee la corrida del banco con el pipeline integrado (preparar --refresco) y controla,
mes por mes (los scripts cortan con error si algo falla):
  1. el refresco entrenó dentro del pipeline (no usó el respaldo);
  2. sus modelos son archivos idénticos (mismo hash, semilla por semilla) a los
     paquetes de la fase A (refresco-4m-<mes>), entrenados fuera del pipeline;
  3. la oficial publicó la misma ganancia que el refresco de la fase A
     (215,05 / 268,95 / 300,85 M; resultados/comparacion.json de la fase A);
  4. el mes entero, desde la llegada del CSV, tardó menos de 900 s.
Informa además el tiempo del refresco por pieza y si el mes corrió en paralelo.

Ejemplos (desde dmeyf2026/):
  .venv/bin/python experimentos/03_refresco/03_verificar_fase_b.py
  # prueba con 5 árboles: compara contra los paquetes "prueba-" y otra corrida de referencia
  .venv/bin/python experimentos/03_refresco/03_verificar_fase_b.py --parametros P --prueba \\
      --referencia RUNTIME_FASE_A_PRUEBA
"""
import argparse
import json
from pathlib import Path

from comun_refresco import AQUI, cargar, escribir_json, modulo

# Fijado antes de la fase B: lo que publicó el refresco en la fase A (vm_c2-refresco).
ESPERADO_FASE_A = {201908: 215050000, 201909: 268950000, 201910: 300850000}


def ganancias(ev, runtime, p, estrategia=None):
    import numpy as np
    publicado, oficial, release = ev.publicado(runtime)
    y = ev.clase(p, p['meses_nuevos'])
    acierto, otro = ev.cargar_economia()
    out = {}
    for mes in p['meses_nuevos']:
        est = estrategia or oficial[mes]
        ids, _, enviar = publicado[(mes, est)]
        clase = np.array([y[mes].get(int(i), 0) for i in ids], dtype=np.int8)
        hits, n = int((clase[enviar == 1]).sum()), int(enviar.sum())
        out[mes] = dict(ganancia=round(hits * acierto + (n - hits) * otro), envios=n, release=release[(mes, est)])
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--parametros')
    ap.add_argument('--prueba', action='store_true', help='Compara contra los paquetes "prueba-" de la fase A')
    ap.add_argument('--referencia', help='Corrida de la fase A para la ganancia esperada (por defecto, la fijada)')
    a = ap.parse_args()
    p = cargar(a.parametros or AQUI / 'parametros_fase_b.json')
    ev = modulo('evaluar_banco', 'evaluar_banco.py')
    root = p['runtime']
    esperado = ({m: v['ganancia'] for m, v in ganancias(ev, Path(a.referencia), p, p['estrategia_refresco']).items()}
                if a.referencia else ESPERADO_FASE_A)
    publicado = ganancias(ev, root, p)
    filas, problemas = [], []
    for mes in p['meses_nuevos']:
        proc = json.loads((root / 'banco' / f'procesado_{mes}.json').read_text(encoding='utf-8'))
        ref = proc.get('refresco') or {}
        rid = publicado[mes]['release']
        nuevo = json.loads((root / 'artifacts/models/releases' / rid / 'manifest.json').read_text(encoding='utf-8'))
        fase_a = json.loads((p['releases'] / f'{"prueba-" if a.prueba else ""}refresco-4m-{mes}' / 'manifest.json').read_text(encoding='utf-8'))
        hashes = {m['seed']: m['sha256'] for m in fase_a['models']}
        iguales = {str(m['seed']): m['sha256'] == hashes.get(m['seed']) for m in nuevo['models']}
        fila = dict(mes=mes, refresco=ref.get('source'), paquete=rid, meses_entrenamiento=nuevo['training_months'],
                    modelos_identicos_fase_a=iguales, ganancia=publicado[mes]['ganancia'], esperada=esperado[mes],
                    segundos_mes=proc['segundos_llegada_a_artefactos'], segundos_refresco=ref.get('seconds'),
                    paralelo=proc.get('paralelo'), dentro_de_900=proc['dentro_de_900'])
        filas.append(fila)
        print(json.dumps(fila, ensure_ascii=False), flush=True)
        if ref.get('source') != 'REFRESHED': problemas.append(f'{mes}: el refresco usó el respaldo ({ref})')
        if nuevo['training_months'] != fase_a['training_months']: problemas.append(f'{mes}: otros meses de entrenamiento')
        if len(iguales) != len(hashes) or not all(iguales.values()): problemas.append(f'{mes}: modelos distintos de la fase A {iguales}')
        if fila['ganancia'] != esperado[mes]: problemas.append(f'{mes}: ganancia {fila["ganancia"]} y se esperaba {esperado[mes]}')
        if not proc['dentro_de_900']: problemas.append(f'{mes}: {proc["segundos_llegada_a_artefactos"]} s, más de 900')
    salida = AQUI / 'resultados' / ('fase_b_prueba.json' if a.prueba else 'fase_b.json')
    escribir_json(salida, dict(meses=filas, problemas=problemas, ok=not problemas))
    if problemas:
        raise SystemExit('FALLÓ:\n  ' + '\n  '.join(problemas))
    print('FASE B VERIFICADA: el pipeline reproduce la fase A y cada mes entra en 900 s')


if __name__ == '__main__':
    main()
