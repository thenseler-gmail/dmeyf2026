"""Etapa 32: la lista de control después de cada mes. Solo lee; no cambia nada.

Muestra en pocas líneas lo que hay que mirar al terminar `procesar`:
  1. la lista para marketing (output/churn_<mes>.csv): una fila por cliente y 4.500 envíos;
  2. el mes cerrado: output/churn_<mes>.ready.json está, el marcador .provisorio.json no, y las
     tres páginas del tablero son las de este mes;
  3. el tiempo desde que llegó el archivo hasta la publicación, contra el tope;
  4. los avisos (saneado de la entrada, guardia, respaldo y cierre) y qué modelo publicó;
  5. con --manifiesto (solo el simulacro): los avisos esperados y las columnas rotas a propósito
     que la guardia tiene que marcar o reparar;
  y el disco libre, que se mira antes del mes siguiente.
Si el mes no cerró, dice qué hay en output/ y qué hacer según el marcador (procedimiento de la clase).
Si la lista oficial del mes ya está registrada en la base, dice NO relanzar y, si en output/ quedó otra
lista, da el comando para restaurar la oficial (simulacro, caso F3). Si el proceso murió durante la
carga, dice que el mes quedó trabado y da el comando para destrabarlo (caso F4). Si se salteó un mes,
dice cuál falta procesar antes (caso F5). Para saber si el mes
sigue corriendo prueba un instante el bloqueo de `procesar` y lo suelta.
Termina con TODO OK (código 0) o con lo que falta (código 1). No muestra datos de clientes.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/32_simulacro/controlar_mes.py --root runs/simulacro --mes 202007
  .venv/bin/python experimentos/32_simulacro/controlar_mes.py --root runs/simulacro --mes 202007 \\
      --manifiesto runs/simulacro_csv/manifiesto.json
"""
import argparse
import csv
import hashlib
import json
import shutil
import sys
from pathlib import Path

ENVIOS = 4500
CONSIGNA_S = 900
PAGINAS = ('negocio', 'data_science', 'warnings')
OCUPADA = 'OCUPADA'
ACCION = {
    'PROVISIONAL': 'en output/ está la lista PROVISORIA. Relanzar el mismo comando (mismo archivo, sin cambiar código).',
    'OFFICIAL_NOT_VERIFIED': 'en output/ ya está la lista OFICIAL. NO relanzar: presentar esa lista y explicar que el reporte de este mes no se actualizó.',
}


def leer(path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for parte in iter(lambda: f.read(1 << 20), b''):
            h.update(parte)
    return h.hexdigest()


def recibo(root, listo):
    """El recibo del mes. La ruta guardada es absoluta (de la máquina donde corrió); si no existe,
    se busca la misma carpeta del intento dentro de este root (evidencia traída a otra máquina)."""
    guardado = Path(listo['receipt'])
    if not guardado.exists():
        guardado = root / 'artifacts' / 'publications' / guardado.parent.name / 'receipt.json'
    return leer(guardado), guardado


def leer_lista(path):
    with path.open(newline='', encoding='utf-8') as f:
        lector = csv.reader(f)
        encabezado = next(lector, [])
        filas = clientes = envios = 0
        vistos = set()
        i_cli, i_env = encabezado.index('numero_de_cliente'), encabezado.index('enviar')
        for r in lector:
            filas += 1
            vistos.add(r[i_cli])
            envios += r[i_env] == '1'
        clientes = len(vistos)
    return encabezado, filas, clientes, envios


def avisos_del_mes(root, rec):
    """Código -> columnas (o [None]) de todos los avisos del intento, más los del saneado."""
    avisos = {}
    for f in sorted((root / 'reports/workflow' / rec['attempt_id']).glob('*.json')):
        for issue in (leer(f) or {}).get('issues', []):
            avisos.setdefault(issue['code'], []).append(issue.get('column'))
    saneado = rec.get('sanitized')
    if saneado and saneado.get('status') == 'SANITIZED':
        from churn_pipeline.validation.sanitize import sanitize_issues
        for issue in sanitize_issues(saneado):
            avisos.setdefault(issue.code, []).append(issue.column)
    return avisos


def entrega_oficial(root, mes):
    """La lista oficial ya registrada del mes, None si no hay, u OCUPADA si la base existe pero no se
    puede abrir en solo lectura (un proceso la tiene tomada: sigue corriendo).

    Una vez registrada, la entrega oficial no se reemplaza (evaluation.register_delivery): relanzar
    falla siempre y, antes de fallar, deja otra lista en output/ (simulacro, caso F3)."""
    base = root / 'state' / 'churn.duckdb'
    if not base.exists():
        return None
    try:
        import duckdb
        with duckdb.connect(str(base), read_only=True) as db:
            fila = db.execute('SELECT campaign_id,strategy FROM core.delivery_campaigns '
                              'WHERE month=? AND is_official', [mes]).fetchone()
    except Exception:
        return OCUPADA
    if not fila:
        return None
    campaign_id, estrategia = fila
    # La campaña se guarda en artifacts/campaigns/<intento>/<estrategia>.csv y el intento que la
    # creó la anota en reports/workflow/<intento>/<estrategia>_send.json con su huella.
    for f in sorted((root / 'reports/workflow').glob(f'*/{estrategia}_send.json')):
        envio = leer(f) or {}
        if envio.get('campaign_id') == campaign_id:
            archivo = root / 'artifacts/campaigns' / f.parent.name / f'{estrategia}.csv'
            ok = archivo.exists() and sha256(archivo) == envio.get('output_sha256')
            return dict(estrategia=estrategia, archivo=archivo if ok else None, sha256=envio.get('output_sha256'))
    return dict(estrategia=estrategia, archivo=None, sha256=None)


def proceso_vivo(root):
    """True si un `procesar` tiene tomado el bloqueo de la base (state/operation.lock). Lo prueba un
    instante y lo suelta enseguida; no cambia nada."""
    import fcntl
    candado = root / 'state' / 'operation.lock'
    if not candado.exists():
        return False
    with candado.open('rb') as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        fcntl.flock(f, fcntl.LOCK_UN)
    return False


def intentos_colgados(root, mes):
    """Intentos del mes en RECEIVING o RECEIVED: con el proceso muerto, traban el mes (simulacro, caso F4)."""
    try:
        import duckdb
        with duckdb.connect(str(root / 'state' / 'churn.duckdb'), read_only=True) as db:
            return db.execute('SELECT attempt_order,status FROM ops.attempts WHERE month=? '
                              "AND status IN ('RECEIVING','RECEIVED') ORDER BY attempt_order", [mes]).fetchall()
    except Exception:
        return []


def ultimo_publicado(root):
    """El último mes publicado en la base (ops.publications), o None."""
    try:
        import duckdb
        with duckdb.connect(str(root / 'state' / 'churn.duckdb'), read_only=True) as db:
            return db.execute('SELECT MAX(month) FROM ops.publications').fetchone()[0]
    except Exception:
        return None


def mes_siguiente(mes):
    return mes + 1 if mes % 100 < 12 else (mes // 100 + 1) * 100 + 1


def mes_sin_cerrar(root, mes, marcador):
    print(f'{mes}: EL MES NO CERRÓ (no está output/churn_{mes}.ready.json)')
    lista = root / 'output' / f'churn_{mes}.csv'
    print(f'  lista en output/: {"sí" if lista.exists() else "NO"}')
    oficial = OCUPADA if proceso_vivo(root) else entrega_oficial(root, mes)
    if oficial is OCUPADA:
        print('  la base está tomada por otro proceso: el mes sigue corriendo. NO relanzar: esperar y volver a controlar')
        print('  (pgrep -fa "churn_pipeline|multiprocessing" muestra el proceso).')
        print('FALTA: el mes todavía no publicó')
        return 1
    if oficial:
        print(f'  la lista OFICIAL del mes ya está registrada ({oficial["estrategia"]}): NO relanzar.')
        if oficial['archivo'] is None:
            print('  qué hacer: no se encuentra la copia guardada de la lista oficial; no relanzar y avisar.')
        elif lista.exists() and sha256(lista) == oficial['sha256']:
            print('  qué hacer: en output/ está la lista oficial. Presentarla y explicar que el reporte de este mes no se actualizó.')
            print('  (si el marcador dice otra cosa, quedó de un relanzamiento: no importa, manda esta línea)')
        else:
            print('  qué hacer: en output/ quedó OTRA lista. Restaurar la oficial con este comando y volver a controlar:')
            print(f'    cp {oficial["archivo"]} {lista}')
            print('FALTA: el mes no publicó; output/ no tiene la lista oficial')
            return 1
        print('FALTA: el mes no publicó')
        return 1
    colgados = intentos_colgados(root, mes)
    if colgados:
        print('  el mes quedó TRABADO: el proceso murió durante la carga (intento '
              + ', '.join(f'{o} en {s}' for o, s in colgados) + '). Relanzar sin destrabar responde ReconciliationRequired.')
        print('  qué hacer: destrabar con este comando y después relanzar el mismo comando de siempre (mismo archivo):')
        print(f'    .venv/bin/python experimentos/32_simulacro/destrabar_mes.py --root {root} --mes {mes} --si')
        print('FALTA: el mes no publicó; está trabado')
        return 1
    ultimo = ultimo_publicado(root)
    if ultimo is not None and mes_siguiente(ultimo) < mes:
        falta_mes = mes_siguiente(ultimo)
        print(f'  falta procesar {falta_mes} (el último publicado es {ultimo}): sin ese mes, {mes} no se puede puntuar,')
        print(f'  porque sus columnas usan la historia de los meses anteriores. Relanzar {mes} ahora vuelve a fallar.')
        print(f'  qué hacer: procesar {falta_mes} y después relanzar {mes} con el mismo comando y el mismo archivo.')
        print(f'FALTA: el mes no publicó; falta {falta_mes}')
        return 1
    if marcador:
        estado = marcador.get('state')
        quedo = marcador.get('list_state') if estado == 'MONTH_FAILED' else estado
        print(f'  marcador: {estado}' + (f' (lista que quedó: {quedo}; error {marcador.get("error_type")})'
                                         if estado == 'MONTH_FAILED' else ''))
        print(f'  qué hacer: {ACCION.get(quedo, "mirar el registro del proceso antes de decidir.")}')
    else:
        print('  marcador: no está. Si el proceso sigue corriendo, esperar (pgrep -fa "churn_pipeline|multiprocessing");')
        print('  si murió, relanzar el mismo comando.')
    print('FALTA: el mes no publicó')
    return 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--root', type=Path, required=True)
    ap.add_argument('--mes', type=int, required=True)
    ap.add_argument('--manifiesto', type=Path, help='manifiesto.json del simulacro: avisos y roturas esperados')
    a = ap.parse_args()
    root, mes = a.root.resolve(), a.mes
    marcador = leer(root / 'output' / f'churn_{mes}.provisorio.json')
    listo = leer(root / 'output' / f'churn_{mes}.ready.json')
    if not listo:
        return mes_sin_cerrar(root, mes, marcador)
    rec, ruta_recibo = recibo(root, listo)
    if not rec:
        print(f'{mes}: está el .ready.json pero no se puede leer el recibo {ruta_recibo}')
        return 1
    falta = []

    # 1. La lista para marketing.
    lista = root / 'output' / f'churn_{mes}.csv'
    oficial = next(c for c in rec['campaigns'] if c['strategy'] == rec['published']['strategy'])
    if lista.exists():
        encabezado, filas, clientes, envios = leer_lista(lista)
        print(f'{mes}: lista output/churn_{mes}.csv: {filas} filas, {clientes} clientes, {envios} envíos')
        if encabezado[:3] != ['numero_de_cliente', 'probabilidad', 'enviar']:
            falta.append(f'encabezado {encabezado[:3]}')
        if filas != clientes:
            falta.append('clientes repetidos en la lista')
        if filas != oficial['rows']:
            falta.append(f'la lista tiene {filas} filas y la campaña oficial {oficial["rows"]}')
        if envios != ENVIOS:
            falta.append(f'{envios} envíos (se esperaban {ENVIOS})')
        saneado = rec.get('sanitized')
        if saneado and saneado.get('rows_written') not in (None, filas):
            falta.append(f'la copia saneada tiene {saneado["rows_written"]} clientes y la lista {filas}')
    else:
        falta.append('no está la lista en output/')

    # 2. El mes cerrado y el tablero de este mes.
    if marcador:
        falta.append(f'quedó el marcador .provisorio.json ({marcador.get("state")})')
    tablero = []
    for p in PAGINAS:
        publicada = root / 'dashboards' / f'{p}.html'
        ok = publicada.exists() and sha256(publicada) == rec['artifacts'][p]['sha256']
        tablero.append(f'{p} {"del mes" if ok else "NO ES DE ESTE MES"}')
        if not ok:
            falta.append(f'la página {p} no es la de este mes')
    print(f'  tablero: {", ".join(tablero)}; Quarto: {"sí" if (rec.get("presentation") or {}).get("status") == "RENDERED" else "no (páginas simples)"}')

    # 3. El tiempo.
    llegada, tope = rec['arrival_to_artifacts_seconds'], rec['budget_seconds']
    print(f'  tiempo: {llegada:.1f} s desde la llegada (tope {tope} s, margen {tope - llegada:.1f} s)')
    if not rec['within_budget'] or llegada > min(tope, CONSIGNA_S):
        falta.append(f'{llegada:.1f} s: fuera del tope')

    # 4. Avisos y modelo publicado.
    avisos = avisos_del_mes(root, rec)
    pub, ref = rec['published'], rec.get('refresh') or {}
    print(f'  publicó: {pub["strategy"]} ({pub["release_id"]}, {pub.get("source")}); reentrenamiento {ref.get("source")}'
          + (f' con {ref.get("training_months")}' if ref.get('training_months') else ''))
    entrada = sorted(c for c in avisos if c.startswith('INPUT_'))
    print(f'  entrada: {"CSV saneado: " + ", ".join(entrada) if entrada else "CSV válido, sin saneado"}')
    guardia = leer(root / 'reports/workflow' / rec['attempt_id'] / 'guard.json') or {}
    marcadas, reparadas = set(guardia.get('marks', {})), set(guardia.get('repaired', {}))
    print(f'  guardia: {guardia.get("status")}; {len(marcadas | reparadas)} columnas marcadas, {len(reparadas)} reparadas')
    otros = sorted(c for c in avisos if not c.startswith(('INPUT_', 'GUARD_')))
    if otros:
        print(f'  otros avisos: {", ".join(otros)}')

    # 5. Lo esperado del simulacro.
    if a.manifiesto:
        esperado = (leer(a.manifiesto) or {}).get('meses', {}).get(str(mes), {}).get('esperado')
        if not esperado:
            falta.append(f'el manifiesto no tiene el mes {mes}')
        else:
            faltan_codigos = [c for c in esperado['codigos'] if c not in avisos]
            sin_reparar = [c for c in esperado['guardia_repara'] if c not in reparadas]
            sin_marcar = [c for c in esperado['guardia_marca_o_repara'] if c not in marcadas | reparadas]
            print(f'  esperado: {len(esperado["codigos"]) - len(faltan_codigos)}/{len(esperado["codigos"])} avisos; '
                  f'guardia repara {len(esperado["guardia_repara"]) - len(sin_reparar)}/{len(esperado["guardia_repara"])}, '
                  f'marca {len(esperado["guardia_marca_o_repara"]) - len(sin_marcar)}/{len(esperado["guardia_marca_o_repara"])}')
            if faltan_codigos:
                falta.append(f'faltan avisos {faltan_codigos}')
            if sin_reparar:
                falta.append(f'la guardia no reparó {sin_reparar}')
            if sin_marcar:
                falta.append(f'la guardia no marcó {sin_marcar}')
            if esperado['sin_avisos_de_entrada'] and entrada:
                falta.append(f'avisos de entrada inesperados {entrada}')

    libre = shutil.disk_usage(root).free / 1024 ** 3
    print(f'  disco libre: {libre:.1f} GB')
    if libre < 4:
        falta.append(f'quedan {libre:.1f} GB de disco: liberar antes del mes siguiente')
    print('TODO OK' if not falta else 'FALTA: ' + '; '.join(falta))
    return 0 if not falta else 1


if __name__ == '__main__':
    sys.exit(main())
