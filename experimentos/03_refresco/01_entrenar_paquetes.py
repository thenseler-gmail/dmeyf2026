"""Paso 1 de la etapa 03: entrena todos los paquetes con la receta de MAIN.

Usa 01_banco_2019/02_entrenar_main.py (misma receta, mismos hiperparámetros, mismas
semillas de producción). Paquetes, con nombre fijo (comun_refresco.paquetes):
  - refresco-4m-<mes>: 3 semillas con los 4 meses de t-5 a t-2 de cada mes nuevo;
  - sin90-estatico y sin90-refresco-<mes>: lo mismo con las 90 columnas de toda la
    historia vacías (las dos puntas del control);
  - control-268-201903-07: 20 semillas con 201903-07, para el control de los 268,95 M.
Al final verifica el determinismo: las semillas de refresco-4m-201908 (mismos meses
que el estático) tienen que ser archivos idénticos a las del paquete estático.

Ejemplos (desde dmeyf2026/):
  .venv/bin/python experimentos/03_refresco/01_entrenar_paquetes.py
  .venv/bin/python experimentos/03_refresco/01_entrenar_paquetes.py --prueba --arboles 5 --semillas-control 2
"""
import argparse
import json
import subprocess
import sys
import time

from comun_refresco import AQUI, BANCO, REPO, cargar, escribir_json, paquetes


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--parametros')
    ap.add_argument('--solo', nargs='+', help='Entrenar solo estos ids')
    ap.add_argument('--prueba', action='store_true', help='Ids con "prueba" (obligatorio con --arboles)')
    ap.add_argument('--arboles', type=int, help='Solo para pruebas')
    ap.add_argument('--semillas-control', type=int, help='Solo para pruebas: semillas del control de los 268,95 M')
    ap.add_argument('--sin-huellas', action='store_true', help='Solo para pruebas')
    a = ap.parse_args()
    ruta_p = a.parametros or str(AQUI / 'parametros.json')
    p = cargar(ruta_p)
    lista = paquetes(p, prueba=a.prueba)
    if a.solo:
        lista = [q for q in lista if q['id'] in a.solo]
    registro = []
    for q in lista:
        semillas = a.semillas_control if (a.semillas_control and q['uso'] == 'control_268') else q['semillas']
        cmd = [sys.executable, str(BANCO / '02_entrenar_main.py'), '--parametros', ruta_p,
               '--release-id', q['id'], '--estrategia', q['estrategia'], '--meses', *map(str, q['meses']),
               '--puntua-desde', str(q['puntua']), '--semillas', str(semillas)]
        if q['vaciar']:
            cmd += ['--vaciar-bloque', q['vaciar']]
        if a.arboles:
            cmd += ['--arboles', str(a.arboles)]
        if a.sin_huellas:
            cmd += ['--sin-huellas']
        print(f'== {q["id"]}: {q["meses"]}, {semillas} semillas' + (f', {q["vaciar"]} vacío' if q['vaciar'] else ''), flush=True)
        t = time.monotonic()
        subprocess.run(cmd, cwd=REPO, check=True)
        tiempos = json.loads((p['releases'] / q['id'] / 'tiempos.json').read_text())
        registro.append(dict(q, segundos=round(time.monotonic() - t, 1), filas=tiempos['filas'],
                             segundos_por_semilla=tiempos['segundos_por_semilla']))

    # Determinismo: mismos meses y semillas que el estático -> mismos archivos.
    verif = {}
    primero = next((q for q in paquetes(p, prueba=a.prueba) if q['uso'] == 'refresco'), None)
    carpeta = p['releases'] / primero['id']
    if not a.arboles and not (p['paquete_estatico'] / 'manifest.json').exists():
        raise SystemExit(f'Falta el paquete estático {p["paquete_estatico"]}: sin él no se verifica el determinismo')
    if (carpeta / 'manifest.json').exists() and not a.arboles:
        nuevo = {e['seed']: e['sha256'] for e in json.loads((carpeta / 'manifest.json').read_text())['models']}
        viejo = {e['seed']: e['sha256'] for e in json.loads((p['paquete_estatico'] / 'manifest.json').read_text())['models']}
        iguales = {str(s): nuevo[s] == viejo.get(s) for s in nuevo}
        verif = dict(paquete=primero['id'], contra=p['paquete_estatico'].name, semillas_identicas=iguales)
        print('Determinismo:', json.dumps(iguales), flush=True)
        if not all(iguales.values()):
            raise SystemExit('Las semillas no reproducen el estático: las comparaciones no son pareadas. Revisar antes de seguir')
    escribir_json(AQUI / 'resultados' / ('entrenamiento_prueba.json' if a.prueba else 'entrenamiento.json'),
                  dict(paquetes=registro, determinismo=verif))
    print('COMPLETO', len(registro), 'paquetes')


if __name__ == '__main__':
    main()
