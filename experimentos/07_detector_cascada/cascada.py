"""Etapa 07: el detector de la etapa 06 con rangos normales por distancia.

Único cambio contra 06_detector_columnas/detector.py: cuando una columna se compara con
un mes que está a k meses (porque en los meses del medio estaba rota), se usa su rango
normal a k meses de distancia, y no el de un mes. Señales, márgenes, referencia al
último mes sano y columnas: iguales a la etapa 06 (se importan de ahí, sin copiarlos).

  - Rango a 1 mes: el de la etapa 06 (06_detector_columnas/resultados/rangos_normales.csv).
  - Rangos a 2, 3 y 4 meses: los pares de meses sanos a esa distancia exacta en 201901-07,
    sin las celdas de `broken_masks` (ni en el mes ni en la referencia).
  - Una distancia mayor a 4 usa el rango de 4.
"""
import csv
import importlib.util
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
DETECTOR = AQUI.parent / '06_detector_columnas'
sys.path.insert(0, str(DETECTOR))
from detector import (REPO, SENALES, TIPO_DE_ALARMA, Meses, alarmas, columnas_csv, detectar, escribir_json,  # noqa: E402,F401
                      leer_importancia, leer_rangos, plan_main, rango_normal, restar_meses)

RANGOS_06 = DETECTOR / 'resultados' / 'rangos_normales.csv'
RANGOS = AQUI / 'resultados' / 'rangos_por_distancia.csv'
DISTANCIAS = (1, 2, 3, 4)
MESES_SANOS = [201901, 201902, 201903, 201904, 201905, 201906, 201907]


def distancia(mes, ref):
    return (mes // 100 * 12 + mes % 100) - (ref // 100 * 12 + ref % 100)


def modulo_06(nombre, archivo):
    spec = importlib.util.spec_from_file_location(nombre, DETECTOR / archivo)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def guardar(rangos, path=RANGOS):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='\n') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['columna', 'distancia', 'senal', 'minimo', 'maximo', 'n'])
        for (c, d), por_senal in sorted(rangos.items()):
            for s in SENALES:
                r = por_senal[s]
                w.writerow([c, d, s, '' if r['minimo'] is None else repr(r['minimo']),
                            '' if r['maximo'] is None else repr(r['maximo']), r['n']])


def leer(path=RANGOS):
    rangos = {}
    with Path(path).open(encoding='utf-8') as f:
        for r in csv.DictReader(f):
            rangos.setdefault((r['columna'], int(r['distancia'])), {})[r['senal']] = dict(
                minimo=float(r['minimo']) if r['minimo'] else None,
                maximo=float(r['maximo']) if r['maximo'] else None, n=int(r['n']))
    return rangos


def detectar_por_distancia(meses, fuente, carpeta, a_revisar, primer_mes, rotas_previas, rangos):
    """Igual que detector.detectar de la etapa 06, con el rango de la distancia de cada referencia."""
    rotas = set(rotas_previas)
    out = {}
    for mes in a_revisar:
        segundos = 0.0
        por_ref = {}
        for c in meses.columnas:
            r = restar_meses(mes, 1)
            while (r, c) in rotas and r > primer_mes:
                r = restar_meses(r, 1)
            por_ref.setdefault(r, []).append(c)
        tabla_t = meses.tabla(fuente, carpeta, mes)
        marcas, referencias = {}, {}
        for r, cols in sorted(por_ref.items()):
            tabla_r = meses.tabla(fuente, carpeta, r)
            t0 = time.monotonic()
            sen = meses.senales(tabla_t, tabla_r, cols)
            segundos += time.monotonic() - t0
            d = min(distancia(mes, r), max(DISTANCIAS))
            for c, s in sen.items():
                referencias[c] = r
                a = alarmas(s, rangos[(c, d)])
                if a:
                    marcas[c] = dict(referencia=r, distancia=d, alarmas=a, tipos=sorted({TIPO_DE_ALARMA[x] for x in a}),
                                     senales={k: (None if v is None else round(v, 4)) for k, v in s.items()})
                    rotas.add((mes, c))
        out[mes] = dict(marcas=marcas, segundos=round(segundos, 2), referencias=referencias,
                        referencias_no_anteriores={c: r for c, r in referencias.items() if r != restar_meses(mes, 1)})
    return out
