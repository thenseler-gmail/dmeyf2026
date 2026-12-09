"""Etapa 33: los controles antes de copiar el archivo del mes a input/. Solo lee; no cambia nada.

El reloj del mes arranca con el primer intento de `procesar`, también si es rechazado (simulacro, F1).
Por eso todo se controla antes de copiar: un archivo que no pasa nunca llega a `procesar`.
  1. el mes: seis dígitos, un mes válido, desde el primer mes de producción;
  2. el archivo: existe, no está vacío y no viene comprimido;
  3. el encabezado tiene numero_de_cliente (sin distinguir mayúsculas, con `,`, `;` o tabulador).
     Si trae foto_mes, más de la mitad de las primeras filas tiene que ser del mes pedido: la misma
     regla con la que el saneado rechaza un archivo de otro mes. Si no trae foto_mes, el pipeline
     toma el mes del nombre: se avisa y se sigue;
  4. la base: se puede leer y nadie la tiene tomada;
  5. el mes es el siguiente al último publicado (saltear un mes lo deja fuera de tiempo, F5);
  6. el mes no tuvo intentos antes; con --relanzar sí, pero no si la lista oficial ya está registrada
     (F3) ni si el mes quedó trabado (F4);
  7. hay disco.
Lee el archivo con las mismas funciones del saneado del pipeline (validation/sanitize.py).

Termina con código 0 (se puede lanzar), 1 (no arranca), 3 (el mes ya está publicado) o 4 (el mes ya
tuvo un intento y no se pidió --relanzar). No muestra datos de clientes.

Uso (desde dmeyf2026/; lo llama clase_mes.sh):
  .venv/bin/python experimentos/33_comandos_clase/antes_de_lanzar.py --root runs/ensayo_2020 \\
      --mes 202007 --archivo ~/clase/202007.csv [--relanzar]
"""
import argparse
import csv
import hashlib
import json
import shutil
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / '32_simulacro'))
from controlar_mes import (entrega_oficial, intentos_colgados, mes_siguiente,  # noqa: E402
                           proceso_vivo, ultimo_publicado)
from churn_pipeline.reception.domain import InvalidInput, parse_month  # noqa: E402
from churn_pipeline.validation.sanitize import detect_delimiter, key_text  # noqa: E402
from churn_pipeline.validation.validator import integer_key  # noqa: E402

DISCO_MIN_GB = 4          # el mismo umbral que controlar_mes.py
FILAS_MES = 1000          # filas que se miran para saber de qué mes es el archivo
YA_PUBLICADO, INTENTO_PREVIO = 3, 4


class NoArranca(Exception):
    """Un control que no pasa: el mensaje dice por qué y qué hacer."""


def ok(texto):
    print(f'  ok  {texto}')


def controlar_mes_pedido(mes, root):
    try:
        parse_month(f'{mes}.csv')
    except InvalidInput:
        raise NoArranca(f'«{mes}» no es un mes: se escribe con año y mes, por ejemplo 202007')
    cfg = json.loads((root / 'workflow.json').read_text(encoding='utf-8'))
    primero = cfg.get('first_production_month', 202001)
    if int(mes) < primero:
        raise NoArranca(f'{mes} es anterior al primer mes de producción ({primero})')
    return int(mes)


def controlar_archivo(archivo):
    if not archivo.is_file():
        carpeta = archivo.parent
        hay = sorted(p.name for p in carpeta.iterdir()) if carpeta.is_dir() else None
        detalle = (f'en {carpeta} hay: {", ".join(hay)}' if hay else
                   f'{carpeta} está vacía' if hay is not None else f'no existe la carpeta {carpeta}')
        raise NoArranca(f'no está el archivo {archivo}; {detalle}.\n'
                        f'      Si el archivo vino con otro nombre, pasarlo como segundo argumento, entre comillas si tiene espacios:\n'
                        f'      ./clase_mes.sh <mes> "{carpeta}/<nombre del archivo>"')
    tam = archivo.stat().st_size
    if tam == 0:
        raise NoArranca(f'{archivo} está vacío: pedir el archivo de nuevo')
    with archivo.open('rb') as f:
        inicio = f.read(4)
    if inicio.startswith(b'PK') or inicio.startswith(b'\x1f\x8b'):
        raise NoArranca(f'{archivo} está comprimido (zip o gz): descomprimirlo primero (unzip o gunzip) '
                        'y pasar el .csv que sale')
    h = hashlib.sha256()
    with archivo.open('rb') as f:
        for parte in iter(lambda: f.read(1 << 20), b''):
            h.update(parte)
    fecha = datetime.fromtimestamp(archivo.stat().st_mtime).strftime('%Y-%m-%d %H:%M')
    ok(f'archivo {archivo} ({tam / 1024 ** 2:.1f} MB, del {fecha}, sha256 {h.hexdigest()[:8]})')


def codificacion(archivo):
    """La de la primera línea: utf-8-sig y, si no se puede, latin-1 (como el saneado)."""
    with archivo.open('rb') as f:
        primera = f.readline()
    try:
        primera.decode('utf-8-sig')
        return 'utf-8-sig'
    except UnicodeDecodeError:
        return 'latin-1'


def controlar_encabezado(archivo, mes):
    enc = codificacion(archivo)
    sep = detect_delimiter(archivo, enc)
    with archivo.open('r', encoding=enc, errors='replace', newline='') as f:
        lector = csv.reader(f, delimiter=sep, strict=False)
        encabezado = next(lector, None) or []
        nombres = [c.strip().strip('"\'').strip().casefold() for c in encabezado]
        if 'numero_de_cliente' not in nombres:
            raise NoArranca('la primera línea no tiene numero_de_cliente: no parece el archivo del mes '
                            f'(empieza con: {", ".join(encabezado[:4])[:120]}). Pedir el archivo correcto')
        separador = {',': 'coma', ';': 'punto y coma', '\t': 'tabulador'}[sep]
        en = nombres.index('foto_mes') if 'foto_mes' in nombres else None
        meses, filas = Counter(), 0
        for fila in lector:
            if not fila:
                continue
            filas += 1
            if filas > FILAS_MES:
                break
            if en is not None and len(fila) > en:
                m = integer_key(key_text(fila[en], sep == ';'), 999912)
                if m is not None:
                    meses[m] += 1
    if filas == 0:
        raise NoArranca('el archivo tiene el encabezado pero ninguna fila: el pipeline lo rechaza. Pedir el archivo de nuevo')
    if en is None:
        ok(f'encabezado con numero_de_cliente ({len(encabezado)} columnas, separador {separador}); '
           'AVISO: no trae foto_mes, el pipeline toma el mes del nombre')
        return
    leidas = sum(meses.values())
    otro = leidas - meses[mes]
    if leidas and otro * 2 > leidas:
        trae = ', '.join(f'{m} ({n} filas)' for m, n in meses.most_common(3))
        raise NoArranca(f'el archivo trae otro mes en foto_mes: {trae} de las primeras {leidas} filas, '
                        f'y se pidió {mes}. Revisar qué mes es; si es el de otro mes, pedir el correcto')
    ok(f'encabezado con numero_de_cliente y foto_mes ({len(encabezado)} columnas, separador {separador}); '
       f'foto_mes = {mes} en {meses[mes]} de las primeras {leidas} filas legibles')


def controlar_base(root):
    if not (root / 'state' / 'churn.duckdb').is_file():
        raise NoArranca(f'no hay una base en {root} (falta state/churn.duckdb)')
    if not (root / 'workflow.json').is_file():
        raise NoArranca(f'falta {root}/workflow.json')
    if proceso_vivo(root):
        raise NoArranca('la base está tomada por otro proceso: hay un mes corriendo. No lanzar otro; '
                        'pgrep -fa "churn_pipeline|multiprocessing" muestra cuál')
    ultimo = ultimo_publicado(root)
    if ultimo is None:
        raise NoArranca('no se pudo leer el último mes publicado de la base (base tomada o sin meses '
                        'publicados). No lanzar: revisar con pgrep -fa "churn_pipeline|multiprocessing"')
    return ultimo


def intentos(root, mes):
    import duckdb
    try:
        with duckdb.connect(str(root / 'state' / 'churn.duckdb'), read_only=True) as db:
            return db.execute('SELECT attempt_order,status FROM ops.attempts WHERE month=? '
                              'ORDER BY attempt_order', [mes]).fetchall()
    except Exception as error:
        raise NoArranca(f'no se pudieron leer los intentos del mes en la base ({type(error).__name__})')


def controlar(a):
    root = a.root.resolve()
    mes = controlar_mes_pedido(a.mes, root)
    ultimo = controlar_base(root)
    if mes <= ultimo:
        print(f'  {mes} ya está publicado (el último publicado es {ultimo}): no se vuelve a procesar.')
        return YA_PUBLICADO
    siguiente = mes_siguiente(ultimo)
    if mes != siguiente:
        raise NoArranca(f'el último publicado es {ultimo}: el que sigue es {siguiente}, no {mes}. '
                        f'Nunca saltear un mes: procesar {siguiente} primero')
    ok(f'mes {mes}: el siguiente al último publicado ({ultimo})')
    previos = intentos(root, mes)
    if previos and not a.relanzar:
        print(f'  {mes} ya tuvo {len(previos)} intento(s): ' + ', '.join(s for _, s in previos)
              + '. No se relanza solo: mirar el control que sigue.')
        return INTENTO_PREVIO
    if previos:
        if entrega_oficial(root, mes):
            raise NoArranca('la lista OFICIAL del mes ya está registrada: NO relanzar (falla y deja otra lista '
                            'en output/). Lo que hay que hacer lo dice el control: ./clase_mes.sh sin --relanzar')
        if intentos_colgados(root, mes):
            raise NoArranca('el mes quedó TRABADO (el proceso murió durante la carga). Primero destrabar:\n'
                            f'      .venv/bin/python experimentos/32_simulacro/destrabar_mes.py --root {root} --mes {mes} --si\n'
                            '      y después volver a correr ./clase_mes.sh con --relanzar')
        ok(f'relanzamiento: {len(previos)} intento(s) anterior(es), sin lista oficial y sin intento trabado. '
           'El reloj del mes sigue contando desde el primer intento')
    controlar_archivo(a.archivo)
    controlar_encabezado(a.archivo, mes)
    libre = shutil.disk_usage(root).free / 1024 ** 3
    if libre < DISCO_MIN_GB:
        raise NoArranca(f'quedan {libre:.1f} GB de disco (hacen falta {DISCO_MIN_GB}): liberar antes, '
                        'borrando por nombre')
    ok(f'disco: {libre:.1f} GB libres')
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--root', type=Path, required=True)
    ap.add_argument('--mes', required=True)
    ap.add_argument('--archivo', type=Path, required=True)
    ap.add_argument('--relanzar', action='store_true')
    a = ap.parse_args()
    try:
        return controlar(a)
    except NoArranca as motivo:
        print(f'NO ARRANCA: {motivo}')
        return 1


if __name__ == '__main__':
    sys.exit(main())
