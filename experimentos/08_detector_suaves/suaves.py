"""Etapa 08: márgenes según la estabilidad de cada columna.

Único cambio contra el detector de la etapa 07 (rangos por distancia): cómo se estira el
rango sano [mín ; máx] de cada columna, señal y distancia. En vez de márgenes parejos
(+0,10; la mitad del mínimo; 20 % en el cociente), el margen es lo que varió esa columna
sana, con un piso chico:

    margen = max(máx - mín, piso)

  - ceros a la suba, vacíos:          > máx + margen               (piso 0,02)
  - correlación (si el mínimo > 0):    < mín - margen               (piso 0,02)
  - iguales, ceros a la baja
    (si el mínimo es al menos 0,02):   < mín - margen               (piso 0,02)
  - cociente:                         fuera de [mín - m ; máx + m]  (piso: 3 % del mayor
                                                                     valor absoluto)

Regla fijada antes de medir (fichas/etapa_08_detector_suaves.md, en el laboratorio).
Señales, rangos por distancia, referencia al último mes sano y columnas: los de las
etapas 06 y 07, importados de ahí.
"""
import importlib.util
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
CASCADA = AQUI.parent / '07_detector_cascada'
sys.path.insert(0, str(CASCADA))
from cascada import (DETECTOR, DISTANCIAS, RANGOS as RANGOS_07, REPO, TIPO_DE_ALARMA, Meses, columnas_csv,  # noqa: E402,F401
                     detectar_por_distancia, distancia, escribir_json, leer, leer_importancia, modulo_06, plan_main,
                     restar_meses)

PISO_FRACCION = 0.02
PISO_COCIENTE = 0.03
MINIMO_APLICABLE = 0.02


def margen(r, piso):
    return max(r['maximo'] - r['minimo'], piso)


def alarmas_estabilidad(s, rango):
    """Qué señales salen del rango sano estirado según la estabilidad de la columna."""
    out = []
    for senal, alarma in (('ceros', 'ceros_sube'), ('vacios', 'vacios_sube')):
        r = rango[senal]
        if s[senal] is not None and r['maximo'] is not None and s[senal] > r['maximo'] + margen(r, PISO_FRACCION):
            out.append(alarma)
    r = rango['corr']
    if s['corr'] is not None and r['minimo'] is not None and r['minimo'] > 0 and s['corr'] < r['minimo'] - margen(r, PISO_FRACCION):
        out.append('corr_baja')
    for senal, alarma in (('iguales', 'iguales_baja'), ('ceros', 'ceros_baja')):
        r = rango[senal]
        if (s[senal] is not None and r['minimo'] is not None and r['minimo'] >= MINIMO_APLICABLE
                and s[senal] < r['minimo'] - margen(r, PISO_FRACCION)):
            out.append(alarma)
    r = rango['cociente']
    if s['cociente'] is not None and r['minimo'] is not None:
        m = margen(r, PISO_COCIENTE * max(abs(r['minimo']), abs(r['maximo'])))
        if not r['minimo'] - m <= s['cociente'] <= r['maximo'] + m:
            out.append('cociente_fuera')
    return out


def detectar_suaves(meses, fuente, carpeta, a_revisar, primer_mes, rotas_previas, rangos):
    """Igual que detectar_por_distancia de la etapa 07, con alarmas_estabilidad."""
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
                a = alarmas_estabilidad(s, rangos[(c, d)])
                if a:
                    marcas[c] = dict(referencia=r, distancia=d, alarmas=a, tipos=sorted({TIPO_DE_ALARMA[x] for x in a}),
                                     senales={k: (None if v is None else round(v, 4)) for k, v in s.items()})
                    rotas.add((mes, c))
        out[mes] = dict(marcas=marcas, segundos=round(segundos, 2), referencias=referencias,
                        referencias_no_anteriores={c: r for c, r in referencias.items() if r != restar_meses(mes, 1)})
    return out
