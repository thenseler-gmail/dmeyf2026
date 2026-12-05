"""Etapa 04: controles de los CSV rotos que escribió 01_romper_meses.py.

  1. Sorteo: se reproduce con la semilla del escenario; todas las columnas están en el
     top; distintas dentro de cada mes; repetidas solo si no alcanzaban las nuevas;
     ninguna de las que el plan de MAIN ya marca como rotas en ese mes.
  2. Archivos: los meses sin romper son idénticos al limpio (sha256); en los rotos,
     mismas filas, mismo orden, mismos numero_de_cliente y foto_mes, y las columnas
     no rotas iguales campo por campo.
  3. Cada rotura cumple su definición (cero, media columna, mezcla, ruido, escala) y
     las columnas enteras siguen enteras.
  4. Nodo 02 (`churn_pipeline validar`, referencia: el mes anterior limpio): ningún
     mes roto queda INVALID; las advertencias nuevas caen solo en columnas rotas; la
     columna en cero da MASS_ZERO cuando la regla del nodo lo permite.
  5. Reproducibilidad: otra corrida con la misma semilla da los mismos archivos;
     con otra semilla, otro sorteo.

Escribe resultados/verificacion_roturas.json. Sale con código 1 si algo falla.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/04_meses_rotos/02_verificar_roturas.py
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from roturas import (AQUI, PLAN_MAIN, REPO, ENTERO, escribir_json, leer_escenario, leer_importancia,
                     leer_lineas, redondear, sha256, sortear)

TOL_RUIDO = 0.10        # desvío relativo admitido sobre el esperado
TOL_ESCALA = 0.005      # el CSV se escribe con 2 decimales
REGLA = dict(masiva=0.95, referencia=0.50)   # regla de MASS_ZERO del nodo 02 (profiles.py:111)


class Controles:
    def __init__(self):
        self.lista = []

    def __call__(self, nombre, ok, **detalle):
        self.lista.append(dict(control=nombre, ok=bool(ok), **detalle))
        print(f'  {"OK  " if ok else "FALLA"} {nombre}' + (f'  {detalle}' if detalle and not ok else ''), flush=True)

    @property
    def fallas(self):
        return [c for c in self.lista if not c['ok']]


def ruido_esperado(sigma, desvio, entera):
    """Desvío esperado de (roto - limpio) / desvío de la columna. En una columna entera
    la diferencia es el ruido redondeado: se estima por simulación."""
    if desvio == 0:
        return 0.0
    if not entera:
        return sigma / desvio
    e = redondear(np.random.default_rng(0).normal(0.0, sigma, 1_000_000))
    return float(e.std()) / desvio


def controlar_rotura(c, r, antes, despues, intensidad):
    nombre = f'{r["mes"]} {r["tipo"]} {r["columna"]}'
    vacios_igual = all((a == '') == (b == '') for a, b in zip(antes, despues))
    if r['entera']:
        c(f'{nombre}: sigue entera', all(ENTERO.fullmatch(v) for v in despues if v != ''))
    if r['tipo'] == 'cero':
        c(f'{nombre}: todo en 0', all(v == '0' for v in despues))
    elif r['tipo'] == 'media_columna':
        cambiadas = [b for a, b in zip(antes, despues) if a != b]
        n = len(antes)
        k = int(round(intensidad['media_columna_fraccion'] * n))
        vacios_antes = sum(a == '' for a in antes)
        vacios_despues = sum(b == '' for b in despues)
        c(f'{nombre}: solo se vacían filas', all(b == '' for b in cambiadas))
        c(f'{nombre}: fracción de filas vaciadas', k <= vacios_despues <= k + vacios_antes and r['parametros']['filas_elegidas'] == k,
          vacios_despues=vacios_despues, elegidas=k, vacios_antes=vacios_antes)
    elif r['tipo'] == 'mezcla':
        c(f'{nombre}: mismos valores en otro orden', sorted(antes) == sorted(despues) and r['filas_cambiadas'] > 0,
          filas_cambiadas=r['filas_cambiadas'])
    elif r['tipo'] == 'ruido':
        x = np.array([float(a) for a in antes if a != ''])
        y = np.array([float(b) for b, a in zip(despues, antes) if a != ''])
        desvio = float(x.std())
        obtenido = float((y - x).std()) / desvio if desvio else 0.0
        esperado = ruido_esperado(r['parametros']['sigma'], desvio, r['entera'])
        c(f'{nombre}: los vacíos siguen vacíos', vacios_igual)
        c(f'{nombre}: desvío del ruido', abs(obtenido - esperado) <= TOL_RUIDO * esperado,
          obtenido=round(obtenido, 4), esperado=round(esperado, 4))
        r['control_ruido'] = dict(desvio_relativo=round(obtenido, 4), esperado=round(esperado, 4),
                                  correlacion=round(float(np.corrcoef(x, y)[0, 1]), 4))
    elif r['tipo'] == 'escala':
        f = intensidad['escala_factor']
        pares = [(float(a), float(b)) for a, b in zip(antes, despues) if a != '']
        if r['entera']:
            ok = all(b == redondear(np.array([a * f]))[0] for a, b in pares)
        else:
            ok = all(abs(b - a * f) <= TOL_ESCALA + 1e-9 for a, b in pares)
        c(f'{nombre}: los vacíos siguen vacíos', vacios_igual)
        c(f'{nombre}: cada valor multiplicado por {f}', ok)


def validar(csv, reporte, referencia=None):
    args = [sys.executable, '-m', 'churn_pipeline', 'validar', str(csv), '--schema', str(REPO / 'config' / 'validation.json'),
            '--report', str(reporte)]
    if referencia:
        args += ['--reference', str(referencia)]
    r = subprocess.run(args, cwd=REPO, capture_output=True, text=True)
    if not Path(reporte).exists():
        raise RuntimeError(f'validar {csv} no dejó reporte:\n{r.stderr[-2000:]}')
    return json.loads(Path(reporte).read_text(encoding='utf-8'))


def avisos(reporte):
    return {(i['code'], i['column']) for i in reporte['issues'] if i['severity'] == 'WARNING' and i.get('column')}


def anterior(mes):
    return mes - 1 if mes % 100 != 1 else mes - 89


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--escenario', type=Path, default=AQUI / 'escenario_clase.json')
    ap.add_argument('--parametros', type=Path, default=AQUI / 'parametros_roto.json')
    ap.add_argument('--sin-validar', action='store_true', help='No corre el nodo 02')
    ap.add_argument('--sin-reproducir', action='store_true', help='No repite la corrida con la misma semilla')
    a = ap.parse_args()
    sys.path.insert(0, str(AQUI))
    romper = __import__('importlib').import_module('01_romper_meses')
    p = romper.rutas(a.parametros)
    escenario = leer_escenario(a.escenario)
    plan = json.loads(PLAN_MAIN.read_text(encoding='utf-8'))
    m = json.loads((p['csv'] / 'manifiesto_roturas.json').read_text(encoding='utf-8'))
    c = Controles()

    print('1/5 Sorteo', flush=True)
    filas = leer_importancia()
    pool = [r['variable'] for r in filas[:escenario['top']]]
    c('top del manifiesto igual al de la importancia guardada', m['top'] == pool)
    clave = lambda rs: [(r['mes'], r['orden'], r['columna'], r['tipo'], r['repetida']) for r in rs]
    c('el sorteo se reproduce con la semilla del escenario', clave(sortear(escenario, pool, plan['broken_masks'])) == clave(m['roturas']))
    c('todas las columnas rotas están en el top', all(r['columna'] in pool for r in m['roturas']))
    c('ninguna columna rota ya tiene máscara del plan en su mes',
      not [r for r in m['roturas'] if r['columna'] in plan['broken_masks'].get(str(r['mes']), [])])
    for mes, tipos in escenario['meses'].items():
        del_mes = [r for r in m['roturas'] if r['mes'] == mes]
        c(f'{mes}: tipos del escenario y columnas distintas',
          [r['tipo'] for r in del_mes] == tipos and len({r['columna'] for r in del_mes}) == len(del_mes))
    usadas = set()
    for mes in escenario['meses']:
        del_mes = [r for r in m['roturas'] if r['mes'] == mes]
        elegibles = [x for x in pool if x not in plan['broken_masks'].get(str(mes), [])]
        nuevas = [x for x in elegibles if x not in usadas]
        repetidas = sum(r['repetida'] for r in del_mes)
        c(f'{mes}: repetidas solo si no alcanzaban las nuevas', repetidas == max(0, len(del_mes) - len(nuevas)),
          repetidas=repetidas, nuevas_disponibles=len(nuevas))
        usadas.update(r['columna'] for r in del_mes)

    print('2/5 y 3/5 Archivos y roturas', flush=True)
    meses_banco = p['meses_historia'] + p['meses_nuevos']
    c('el manifiesto tiene todos los meses del banco', sorted(map(int, m['meses'])) == meses_banco)
    for mes in meses_banco:
        limpio, roto = p['csv_limpio'] / f'{mes}.csv', p['csv'] / f'{mes}.csv'
        del_mes = [r for r in m['roturas'] if r['mes'] == mes]
        if not del_mes:
            c(f'{mes}: sin romper, idéntico al limpio', sha256(limpio) == sha256(roto))
            continue
        c(f'{mes}: sha256 del manifiesto', sha256(roto) == m['meses'][str(mes)]['sha256'])
        enc_a, lin_a = leer_lineas(limpio)
        enc_b, lin_b = leer_lineas(roto)
        c(f'{mes}: mismo encabezado y mismas filas', enc_a == enc_b and len(lin_a) == len(lin_b),
          filas_limpio=len(lin_a), filas_roto=len(lin_b))
        rotas = {enc_a.index(r['columna']): r for r in del_mes}
        sanas_ok, claves_ok = True, True
        cols = {j: ([], []) for j in rotas}
        for la, lb in zip(lin_a, lin_b):
            fa, fb = la.split(','), lb.split(',')
            claves_ok &= fa[0] == fb[0] and fa[1] == fb[1]
            for j in rotas:
                cols[j][0].append(fa[j]); cols[j][1].append(fb[j])
                fa[j] = fb[j] = ''
            sanas_ok &= fa == fb
        c(f'{mes}: mismos numero_de_cliente y foto_mes, en el mismo orden', claves_ok)
        c(f'{mes}: columnas no rotas iguales campo por campo', sanas_ok)
        for j, r in rotas.items():
            controlar_rotura(c, r, *cols[j], escenario['intensidad'])

    if not a.sin_validar:
        print('4/5 Nodo 02 (referencia: el mes anterior limpio)', flush=True)
        carpeta = p['csv'] / 'validacion'
        carpeta.mkdir(exist_ok=True)
        for mes in escenario['meses']:
            prev = anterior(mes)
            ref = validar(p['csv_limpio'] / f'{prev}.csv', carpeta / f'limpio_{prev}.json')
            rep_limpio = validar(p['csv_limpio'] / f'{mes}.csv', carpeta / f'limpio_{mes}.json', carpeta / f'limpio_{prev}.json')
            rep_roto = validar(p['csv'] / f'{mes}.csv', carpeta / f'roto_{mes}.json', carpeta / f'limpio_{prev}.json')
            del_mes = [r for r in m['roturas'] if r['mes'] == mes]
            rotas = {r['columna'] for r in del_mes}
            nuevos = avisos(rep_roto) - avisos(rep_limpio)
            c(f'{mes}: el nodo 02 no frena el mes roto', rep_roto['status'] != 'INVALID', status=rep_roto['status'])
            c(f'{mes}: advertencias nuevas solo en columnas rotas', all(col in rotas for _, col in nuevos),
              fuera=sorted(col for _, col in nuevos if col not in rotas))
            for r in del_mes:
                r['avisos_nodo02'] = sorted(code for code, col in nuevos if col == r['columna'])
                if r['tipo'] == 'cero':
                    esperado = ref['profiles'][r['columna']]['zero_fraction'] <= REGLA['referencia']
                    c(f'{mes} cero {r["columna"]}: MASS_ZERO {"esperado" if esperado else "no esperado (ya era mayormente cero)"}',
                      ('MASS_ZERO' in r['avisos_nodo02']) == esperado)

    if not a.sin_reproducir:
        print('5/5 Reproducibilidad', flush=True)
        tmp = Path(tempfile.mkdtemp(prefix='reproducir_roturas_', dir=REPO / 'runs'))
        try:
            subprocess.run([sys.executable, str(AQUI / '01_romper_meses.py'), '--escenario', str(a.escenario),
                            '--parametros', str(a.parametros), '--destino', str(tmp)],
                           cwd=REPO, check=True, capture_output=True, text=True)
            otra = json.loads((tmp / 'manifiesto_roturas.json').read_text(encoding='utf-8'))
            c('misma semilla: mismos archivos', {k: v['sha256'] for k, v in otra['meses'].items()} ==
              {k: v['sha256'] for k, v in m['meses'].items()})
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        distinta = sortear(leer_escenario(a.escenario, escenario['semilla'] + 1), pool, plan['broken_masks'])
        c('otra semilla: otro sorteo', clave(distinta) != clave(m['roturas']))

    tabla = [{k: r.get(k) for k in ('mes', 'tipo', 'columna', 'rango', 'importancia_pct', 'entera', 'filas_cambiadas',
                                     'repetida', 'avisos_nodo02', 'control_ruido')} for r in m['roturas']]
    salida = dict(escenario=a.escenario.name, semilla=escenario['semilla'], controles=len(c.lista), fallas=c.fallas,
                  roturas=tabla, detalle=c.lista)
    escribir_json(AQUI / 'resultados' / 'verificacion_roturas.json', salida)
    print(f'{len(c.lista) - len(c.fallas)} de {len(c.lista)} controles OK')
    return 1 if c.fallas else 0


if __name__ == '__main__':
    sys.exit(main())
