"""Etapa 15, paso 1 (en la Mac): los CSV del ensayo, tal como llegarían al pipeline.

1. Parte el dataset crudo en un CSV por mes: la historia (todo 2019) y 202001-06.
   Copia las líneas sin tocarlas (mismo texto y orden de columnas, sin clase), igual
   que 01_banco_2019/01_preparar_csv.py; controla las filas de 201901-10 contra las
   de ese script.
2. Arma el mes sintético en <csv>/sintetico/<mes>.csv: el CSV de 202006 con foto_mes
   cambiado y roto con la herramienta de la etapa 04 (escenario_202007.json). Se
   procesa solo en una copia de la base (correr_vm.sh).
   Etapa 25: si el escenario trae "formato", después rompe también el formato del CSV
   (columna que falta, filas cortadas, clientes repetidos, un valor fuera de float32);
   --sin-formato arma el sintético de antes.
3. Escribe <csv>/manifiesto.json y resultados/csv.json: filas y sha256 de cada CSV y
   las roturas del sintético (columnas y fracciones, sin datos de clientes).

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/15_ensayo_2020/00_preparar_csv.py
  .venv/bin/python experimentos/15_ensayo_2020/00_preparar_csv.py --meses 202006 --csv /tmp/x   (prueba)
"""
import argparse
import csv
import importlib.util
import json
import random
import sys
import time
from pathlib import Path

from comun_ensayo import AQUI, REPO, escribir_json, parametros, sha256

ETAPA04 = REPO / 'experimentos' / '04_meses_rotos'
sys.path.insert(0, str(ETAPA04))
from roturas import leer_escenario, leer_importancia, romper_mes, sortear  # noqa: E402


def filas_2019():
    """Filas esperadas por mes de 2019, las del script del banco (un solo lugar)."""
    spec = importlib.util.spec_from_file_location('preparar_banco', REPO / 'experimentos/01_banco_2019/01_preparar_csv.py')
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo.FILAS


def partir(dataset, destino, meses, controlar_filas=True):
    """Un CSV por mes con las líneas del dataset sin tocar. Devuelve las filas por mes."""
    with dataset.open('r', encoding='utf-8', newline='') as fuente:
        encabezado = fuente.readline()
        columnas = encabezado.rstrip('\r\n').split(',')
        if columnas[:2] != ['numero_de_cliente', 'foto_mes'] or len(columnas) != 154:
            raise ValueError('El dataset no tiene las 154 columnas esperadas')
        if any('clase' in c.lower() for c in columnas):
            raise ValueError('El dataset trae una columna de clase: el pipeline no puede recibirla')
        tmp = {m: destino / f'.{m}.csv.tmp' for m in meses}
        salidas, cuentas = {}, dict.fromkeys(meses, 0)
        try:
            for m in meses:
                salidas[m] = tmp[m].open('w', encoding='utf-8', newline='')
                salidas[m].write(encabezado)
            objetivo = {str(m): m for m in meses}
            for linea in fuente:
                mes = objetivo.get(linea.split(',', 2)[1])
                if mes is not None:
                    salidas[mes].write(linea)
                    cuentas[mes] += 1
        finally:
            for f in salidas.values():
                f.close()
    esperadas = filas_2019() if controlar_filas else {}
    for m in meses:
        if cuentas[m] == 0:
            raise ValueError(f'{m}: el dataset no tiene filas de ese mes')
        if m in esperadas and cuentas[m] != esperadas[m]:
            raise ValueError(f'{m}: {cuentas[m]} filas, se esperaban {esperadas[m]}')
        tmp[m].replace(destino / f'{m}.csv')
    return cuentas


def cambiar_mes(origen, destino, desde, hasta):
    """Copia `origen` cambiando solo el campo foto_mes de cada línea (desde -> hasta)."""
    filas = 0
    with origen.open('r', encoding='utf-8', newline='') as f, destino.open('w', encoding='utf-8', newline='') as g:
        g.write(f.readline())
        for linea in f:
            cliente, mes, resto = linea.split(',', 2)
            if mes != str(desde):
                raise ValueError(f'{origen.name}: una fila no es de {desde}')
            g.write(f'{cliente},{hasta},{resto}')
            filas += 1
    return filas


def romper_formato(path, formato, semilla):
    """Etapa 25: rompe el formato del CSV en el lugar. Devuelve lo hecho, sin datos de clientes."""
    with path.open(newline='', encoding='utf-8') as f:
        filas = list(csv.reader(f))
    encabezado, cuerpo = filas[0], filas[1:]
    azar = random.Random(semilla)
    hecho = {}
    valor = formato.get('valor_fuera_de_float32')
    if valor:
        at = encabezado.index(valor['columna'])
        for i in azar.sample(range(len(cuerpo)), valor['celdas']):
            cuerpo[i][at] = valor['valor']
        hecho['valor_fuera_de_float32'] = dict(columna=valor['columna'], celdas=valor['celdas'])
    # Las filas cortadas salen de clientes que no se repiten: así cada rotura se cuenta sola.
    repetir = azar.sample(range(len(cuerpo)), formato.get('clientes_repetidos') or 0)
    libres = sorted(set(range(len(cuerpo))) - set(repetir))
    repetidas = [list(cuerpo[i]) for i in repetir]
    for i in azar.sample(libres, formato.get('filas_cortadas') or 0):
        cuerpo[i] = cuerpo[i][:len(cuerpo[i]) // 2]
    cuerpo += repetidas
    if repetidas:
        hecho['clientes_repetidos'] = len(repetidas)
    if formato.get('filas_cortadas'):
        hecho['filas_cortadas'] = formato['filas_cortadas']
    if formato.get('columna_faltante'):
        at = encabezado.index(formato['columna_faltante'])
        encabezado = encabezado[:at] + encabezado[at + 1:]
        cuerpo = [r[:at] + r[at + 1:] if len(r) > at else r for r in cuerpo]
        hecho['columna_faltante'] = formato['columna_faltante']
    with path.open('w', newline='', encoding='utf-8') as f:
        csv.writer(f, lineterminator='\n').writerows([encabezado, *cuerpo])
    return hecho


def sintetico(p, destino, con_formato=True):
    """El mes sintético: copia del mes `desde` con foto_mes cambiado y roto con el escenario."""
    s = p['sintetico']
    escenario = leer_escenario(s['escenario'])
    if list(escenario['meses']) != [s['mes']]:
        raise ValueError(f'El escenario tiene que romper solo {s["mes"]}')
    filas_imp = leer_importancia()
    pool = [r['variable'] for r in filas_imp[:escenario['top']]]
    rango = {r['variable']: r for r in filas_imp}
    carpeta = destino / 'sintetico'
    carpeta.mkdir(parents=True, exist_ok=True)
    limpio = carpeta / f'.{s["mes"]}_sin_romper.csv'
    filas = cambiar_mes(destino / f'{s["desde"]}.csv', limpio, s['desde'], s['mes'])
    # Una rotura que no cambia ninguna fila no prueba nada (columna ya en cero en el mes de
    # origen, o ruido que se redondea al mismo valor en una columna 0/1): esa columna sale
    # del sorteo y se vuelve a sortear con la misma semilla. Regla fijada antes de correr.
    sin_efecto = []
    try:
        while True:
            asignacion = sortear(escenario, pool, {str(s['mes']): sin_efecto})
            hechas = romper_mes(limpio, carpeta / f'{s["mes"]}.csv', asignacion, escenario)
            nuevas = [r['columna'] for r in hechas if r['filas_cambiadas'] == 0]
            if not nuevas:
                break
            sin_efecto += nuevas
    finally:
        limpio.unlink(missing_ok=True)
    formato = json.loads(Path(s['escenario']).read_text(encoding='utf-8')).get('formato') if con_formato else None
    hecho_formato = romper_formato(carpeta / f'{s["mes"]}.csv', formato, escenario['semilla']) if formato else None
    roturas = [dict(mes=r['mes'], tipo=r['tipo'], columna=r['columna'], rango=rango[r['columna']]['rango'],
                    importancia_pct=rango[r['columna']]['importancia_pct'], filas_cambiadas=r['filas_cambiadas'],
                    antes=r['antes'], despues=r['despues']) for r in hechas]
    return dict(mes=s['mes'], desde=s['desde'], filas=filas, escenario=s['escenario'].name,
                semilla=escenario['semilla'], excluidas_sin_efecto=sin_efecto, roturas=roturas,
                formato=hecho_formato)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--parametros', type=Path)
    ap.add_argument('--meses', type=int, nargs='+', help='Solo estos meses (para probar)')
    ap.add_argument('--csv', type=Path, help='Otra carpeta de salida (para probar)')
    ap.add_argument('--sin-sintetico', action='store_true')
    ap.add_argument('--sin-formato', action='store_true', help='El sintético sin las roturas de formato (como antes de la etapa 25)')
    ap.add_argument('--sin-control-filas', action='store_true', help='Dataset reducido (pruebas): no controla las filas de 2019')
    a = ap.parse_args()
    p = parametros(a.parametros)
    meses = a.meses or (p['meses_historia'] + p['meses_ensayo'])
    destino = (a.csv.resolve() if a.csv else p['csv'])
    destino.mkdir(parents=True, exist_ok=True)
    empezo = time.monotonic()

    cuentas = partir(p['dataset'], destino, meses, not a.sin_control_filas)
    hacer_sintetico = not a.sin_sintetico and p['sintetico']['desde'] in meses
    roto = sintetico(p, destino, not a.sin_formato) if hacer_sintetico else None

    manifiesto = dict(dataset=p['dataset'].name,
                      meses={str(m): dict(filas=cuentas[m], sha256=sha256(destino / f'{m}.csv')) for m in meses})
    if roto:
        roto['sha256'] = sha256(destino / 'sintetico' / f'{roto["mes"]}.csv')
        manifiesto['sintetico'] = roto
    escribir_json(destino / 'manifiesto.json', manifiesto)
    if not a.csv and not a.meses and not a.parametros:
        escribir_json(AQUI / 'resultados' / 'csv.json', manifiesto)
    for m in meses:
        print(f'{m}: {cuentas[m]:>7} filas')
    if roto:
        print(f'{roto["mes"]} sintético (desde {roto["desde"]}, {roto["filas"]} filas;'
              f' sin efecto y resorteadas: {roto["excluidas_sin_efecto"] or "ninguna"}):')
        for r in roto['roturas']:
            print(f'  {r["tipo"]:<14} {r["columna"]:<36} rango {r["rango"]:>2}  {r["importancia_pct"]:>6.2f} %'
                  f'  {r["filas_cambiadas"]} filas')
    if roto and roto.get('formato'):
        print(f'  formato: {roto["formato"]}')
    print(f'Listo en {time.monotonic() - empezo:.0f} s -> {destino}')


if __name__ == '__main__':
    main()
