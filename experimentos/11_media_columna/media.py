"""Etapa 11: reparar también la media columna vacía, solo en las celdas vacías.

Único cambio contra la etapa 10 (mismo detector, con la señal nueva): las columnas
marcadas con vacíos que suben (`vacios_sube`) y sin ceros que suben también se reparan.
En ellas, el cliente que llegó vacío recibe su valor del mes de referencia del detector;
el que llegó con valor lo conserva. Si el cliente estaba vacío también en la referencia,
o no estaba, sigue vacío. Las demás reparaciones son las de la etapa 10 (columna entera).
"""
import shutil
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / '10_senal_no_ceros'))
sys.path.insert(0, str(AQUI.parent / '09_reparar_ceros'))
from senal import MESES_DETECTOR, a_reparar, sha256  # noqa: E402
from reparar import clave, leer_csv  # noqa: E402


def a_reparar_11(res):
    """Las reparaciones de la etapa 10 (modo `columna`) más la media columna (modo `vacias`)."""
    lista = [dict(r, modo='columna') for r in a_reparar(res)]
    ya = {(r['mes'], r['columna']) for r in lista}
    for mes in MESES_DETECTOR:
        for c, x in sorted(res[mes]['marcas'].items()):
            if (mes, c) not in ya and 'vacios_sube' in x['alarmas'] and 'ceros_sube' not in x['alarmas']:
                lista.append(dict(mes=mes, columna=c, referencia=x['referencia'], alarmas=x['alarmas'], modo='vacias'))
    return sorted(lista, key=lambda r: (r['mes'], r['columna']))


def reparar_mes(origen, referencias, destino, del_mes):
    """Como 09_reparar_ceros/reparar.py:reparar_mes, con el modo de cada reparación: `columna`
    reemplaza toda la columna; `vacias`, solo las celdas vacías del mes."""
    enc, lineas = leer_csv(origen)
    pos = {c: j for j, c in enumerate(enc)}
    j_id = pos['numero_de_cliente']
    por_ref = {}
    for r in del_mes:
        por_ref.setdefault(r['referencia'], []).append(r['columna'])
    valores = {}
    for ref, cols in por_ref.items():
        enc_r, lin_r = leer_csv(referencias[ref])
        if enc_r != enc:
            raise ValueError(f'{referencias[ref]}: encabezado distinto de {origen}')
        js = [pos[c] for c in cols]
        mapas = {c: {} for c in cols}
        for linea in lin_r:
            f = linea.split(',')
            k = clave(f[j_id])
            for c, j in zip(cols, js):
                mapas[c][k] = f[j]
        for c in cols:
            valores[(ref, c)] = mapas[c]
    reps = [(r['referencia'], r['columna'], r['modo']) for r in del_mes]
    cambios = {(ref, c): dict(cambiadas=0, vacias=0, llegaron_vacias=0) for ref, c, _ in reps}
    tmp = destino.with_name('.' + destino.name + '.tmp')
    with tmp.open('w', encoding='utf-8', newline='') as f:
        f.write(','.join(enc) + '\n')
        for i, linea in enumerate(lineas):
            campos = linea.split(',')
            if len(campos) != len(enc):
                raise ValueError(f'{origen}, línea {i + 2}: {len(campos)} campos, se esperaban {len(enc)}')
            k = clave(campos[j_id])
            for ref, c, modo in reps:
                cuenta, actual = cambios[(ref, c)], campos[pos[c]]
                if actual == '':
                    cuenta['llegaron_vacias'] += 1
                nuevo = valores[(ref, c)].get(k, '') if (modo == 'columna' or actual == '') else actual
                if nuevo == '':
                    cuenta['vacias'] += 1
                if nuevo != actual:
                    cuenta['cambiadas'] += 1
                campos[pos[c]] = nuevo
            f.write(','.join(campos) + '\n')
    tmp.replace(destino)
    for r in del_mes:
        r.update(filas=len(lineas), **cambios[(r['referencia'], r['columna'])])
    return del_mes


def escribir_reparados(origen, destino, meses_banco, lista):
    """Copia los meses sin reparaciones y repara los demás. Devuelve {mes: info}."""
    destino.mkdir(parents=True, exist_ok=True)
    meses = {}
    for mes in meses_banco:
        o, d = Path(origen) / f'{mes}.csv', destino / f'{mes}.csv'
        del_mes = [r for r in lista if r['mes'] == mes]
        if del_mes:
            refs = {r['referencia']: Path(origen) / f'{r["referencia"]}.csv' for r in del_mes}
            reparar_mes(o, refs, d, del_mes)
        else:
            shutil.copyfile(o, d)
        meses[str(mes)] = dict(reparado=bool(del_mes), sha256_origen=sha256(o), sha256=sha256(d))
    return meses
