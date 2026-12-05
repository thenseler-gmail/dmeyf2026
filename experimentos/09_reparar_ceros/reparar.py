"""Etapa 09: reparar las columnas en cero con el último valor sano de cada cliente.

Corre el detector de la etapa 07 (rangos por distancia), mes por mes, sobre una carpeta
de CSV del banco. Cada columna marcada con ceros a la suba (`ceros_sube`) se reemplaza,
cliente por cliente, por el texto exacto de su valor en el mes de referencia del
detector: el anterior, o el último en que esa columna estaba sana. Un cliente que no
estaba en ese mes queda vacío. El resto de cada línea queda intacto, byte a byte.

Solo usa meses pasados: el mismo orden y la misma referencia que tendría un nodo de
guardia al recibir cada mes. Es la forma de medir en el banco sin tocar src/; si gana,
se integra al pipeline como nodo.
"""
import json
import shutil
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / '07_detector_cascada'))
from cascada import (DISTANCIAS, RANGOS as RANGOS_07, REPO, SENALES, Meses, columnas_csv,  # noqa: E402,F401
                     detectar_por_distancia, escribir_json, leer, modulo_06, plan_main, rango_normal, restar_meses)

sys.path.insert(0, str(AQUI.parent / '01_banco_2019'))
from comun import parametros, sha256  # noqa: E402

MESES_DETECTOR = [201907, 201908, 201909, 201910]   # los de las pruebas de las etapas 06 y 07
PRIMER_MES = 201901


def leer_csv(path):
    """Encabezado y líneas (sin fin de línea). Exige \\n, sin \\r y sin comillas, como la etapa 04."""
    texto = Path(path).read_text(encoding='utf-8')
    if '\r' in texto or '"' in texto or not texto.endswith('\n'):
        raise ValueError(f'{path}: se esperaba fin de línea \\n, sin \\r ni comillas')
    lineas = texto[:-1].split('\n')
    return lineas[0].split(','), lineas[1:]


def clave(texto):
    """numero_de_cliente como entero (algún CSV lo trae en notación científica)."""
    return int(float(texto))


def reparaciones(carpeta, rangos, rangos_201907):
    """Las columnas en cero que marca el detector de la etapa 07, con su mes de referencia.

    Solo meses pasados: 201907 se revisa con rangos que no lo incluyen (`rangos_201907`,
    sacados de 201901-06); 201908-10, con los de la etapa 07 (201901-07, anteriores a ellos).
    Las marcas de 201907 pasan como historia a la revisión de 201908-10.
    """
    _, mascaras = plan_main()
    cols = columnas_csv(Path(carpeta) / f'{MESES_DETECTOR[0]}.csv')
    meses = Meses(cols)
    previas = {k for k in mascaras if k[0] < MESES_DETECTOR[0]}
    primero, resto = MESES_DETECTOR[0], MESES_DETECTOR[1:]
    res = detectar_por_distancia(meses, 'origen', carpeta, [primero], PRIMER_MES, previas, rangos_201907)
    marcadas = {(primero, c) for c in res[primero]['marcas']}
    res.update(detectar_por_distancia(meses, 'origen', carpeta, resto, PRIMER_MES, previas | marcadas, rangos))
    out = [dict(mes=mes, columna=c, referencia=x['referencia'], alarmas=x['alarmas'])
           for mes in MESES_DETECTOR for c, x in sorted(res[mes]['marcas'].items()) if 'ceros_sube' in x['alarmas']]
    segundos = {str(m): res[m]['segundos'] for m in MESES_DETECTOR}
    return out, segundos, meses, res


def rangos_sin(carpeta_limpia, excluir):
    """Rangos del detector de la etapa 07 recalculados sin el mes `excluir` (control de fuga)."""
    _, mascaras = plan_main()
    sanos = [m for m in (201901, 201902, 201903, 201904, 201905, 201906, 201907) if m != excluir]
    cols = columnas_csv(Path(carpeta_limpia) / '201901.csv')
    meses = Meses(cols)
    rangos = {}
    for d in DISTANCIAS:
        valores = {c: {s: [] for s in SENALES} for c in cols}
        for t in sanos:
            if d == 1:   # como la etapa 06: con el último mes sano como referencia
                por_ref = {}
                for c in cols:
                    if (t, c) in mascaras or t == sanos[0]:
                        continue
                    r = restar_meses(t, 1)
                    while (r, c) in mascaras:
                        r = restar_meses(r, 1)
                    if r not in sanos:
                        continue
                    por_ref.setdefault(r, []).append(c)
            else:        # como la etapa 07: pares sanos a esa distancia exacta
                r = restar_meses(t, d)
                por_ref = {r: [c for c in cols if (t, c) not in mascaras and (r, c) not in mascaras]} if r in sanos else {}
            for r, cs in por_ref.items():
                sen = meses.senales(meses.tabla('limpio', carpeta_limpia, t), meses.tabla('limpio', carpeta_limpia, r), cs)
                for c, s in sen.items():
                    for k in SENALES:
                        valores[c][k].append(s[k])
        for c in cols:
            rangos[(c, d)] = {s: rango_normal(valores[c][s]) for s in SENALES}
    return rangos


def reparar_mes(origen, referencias, destino, del_mes):
    """Escribe `destino`: `origen` con las columnas de `del_mes` reemplazadas por el valor del cliente
    en su mes de referencia (`referencias`: {mes: carpeta/mes.csv})."""
    enc, lineas = leer_csv(origen)
    pos = {c: j for j, c in enumerate(enc)}
    j_id = pos['numero_de_cliente']
    por_ref = {}
    for r in del_mes:
        por_ref.setdefault(r['referencia'], []).append(r['columna'])
    valores = {}   # (referencia, columna) -> {cliente: texto}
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
    cambios = {(r['referencia'], r['columna']): dict(cambiadas=0, vacias=0) for r in del_mes}
    tmp = destino.with_name('.' + destino.name + '.tmp')
    with tmp.open('w', encoding='utf-8', newline='') as f:
        f.write(','.join(enc) + '\n')
        for i, linea in enumerate(lineas):
            campos = linea.split(',')
            if len(campos) != len(enc):
                raise ValueError(f'{origen}, línea {i + 2}: {len(campos)} campos, se esperaban {len(enc)}')
            k = clave(campos[j_id])
            for (ref, c), cuenta in cambios.items():
                nuevo = valores[(ref, c)].get(k, '')
                if nuevo == '':
                    cuenta['vacias'] += 1
                if nuevo != campos[pos[c]]:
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
