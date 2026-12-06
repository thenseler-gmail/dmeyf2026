"""Etapa 06: detector de columnas rotas, comparando a cada cliente con su propio mes anterior.

Para una columna, el mes t y su referencia r (el mes anterior, o el último mes en que
esa columna estaba sana), se calculan cinco señales sobre los clientes que están en
los dos meses:
  - ceros:     fracción de ceros en t;
  - vacios:    fracción de vacíos en t;
  - corr:      correlación entre el valor de t y el de r (clientes con los dos valores);
  - iguales:   fracción de clientes con el mismo valor exacto en t y en r (con los dos valores);
  - cociente:  mediana de t / r (clientes con los dos valores distintos de 0).

La columna queda marcada si alguna señal sale del rango normal de esa columna, sacado
de sus cambios entre meses sanos (01_rangos_normales.py). Regla fijada antes de medir
(fichas/etapa_06_detector_columnas.md, en el laboratorio):
  - ceros o vacíos: más que el máximo normal + 0,10;
  - corr: menos que la mitad del mínimo normal (solo si el mínimo es positivo);
  - iguales, o ceros a la baja: menos que la mitad del mínimo normal (solo si el mínimo
    es al menos 0,02);
  - cociente: fuera del rango normal estirado un 20 % para cada lado.

Cada señal que dispara sugiere un tipo de rotura: ceros → cero; vacios → media_columna;
corr → mezcla; iguales o ceros a la baja → ruido; cociente → escala.

No repara nada, no toca el pipeline: solo marca.
"""
import csv
import json
import sys
import time
from pathlib import Path

import duckdb

AQUI = Path(__file__).resolve().parent
REPO = AQUI.parents[1]
sys.path.insert(0, str(AQUI.parent / '01_banco_2019'))
from comun import escribir_json, restar_meses  # noqa: E402,F401

PLAN_MAIN = REPO / 'config' / 'features_paq_main.json'
IMPORTANCIA = AQUI.parent / '04_meses_rotos' / 'resultados' / 'importancia_variables.csv'
RANGOS = AQUI / 'resultados' / 'rangos_normales.csv'
CLAVES = ('numero_de_cliente', 'foto_mes')
SENALES = ('ceros', 'vacios', 'corr', 'iguales', 'cociente')

# Márgenes de la regla: fijados antes de medir; no se ajustan después.
MARGEN_FRACCION = 0.10
FACTOR_MINIMO = 0.5
MINIMO_APLICABLE = 0.02
ESTIRAR_COCIENTE = 1.2

TIPO_DE_ALARMA = dict(ceros_sube='cero', vacios_sube='media_columna', corr_baja='mezcla',
                      iguales_baja='ruido', ceros_baja='ruido', cociente_fuera='escala')


def columnas_csv(path):
    with Path(path).open(encoding='utf-8') as f:
        cab = f.readline().strip().split(',')
    return [c for c in cab if c not in CLAVES]


class Meses:
    """Carga CSV del banco en DuckDB, una tabla por (fuente, mes), con todo como DOUBLE.

    Lee todo como texto y convierte: vacío → NULL; numero_de_cliente pasa por DOUBLE porque
    algún CSV lo trae en notación científica.
    """

    def __init__(self, columnas):
        self.con = duckdb.connect()
        self.columnas = columnas
        self.tablas = {}

    def tabla(self, fuente, carpeta, mes):
        clave = (fuente, int(mes))
        if clave not in self.tablas:
            nombre = f't_{fuente}_{mes}'
            path = Path(carpeta) / f'{mes}.csv'
            cols = ', '.join(f'TRY_CAST(NULLIF("{c}", \'\') AS DOUBLE) AS "{c}"' for c in self.columnas)
            self.con.execute(f'''CREATE TABLE {nombre} AS SELECT
                CAST(CAST(numero_de_cliente AS DOUBLE) AS BIGINT) AS numero_de_cliente, {cols}
                FROM read_csv('{path}', header=true, all_varchar=true)''')
            self.tablas[clave] = nombre
        return self.tablas[clave]

    def soltar(self, fuente):
        for clave in [k for k in self.tablas if k[0] == fuente]:
            self.con.execute(f'DROP TABLE {self.tablas.pop(clave)}')

    def filas(self, tabla):
        return self.con.execute(f'SELECT count(*), count(DISTINCT numero_de_cliente), sum(numero_de_cliente) FROM {tabla}').fetchone()

    def senales(self, tabla_t, tabla_r, columnas):
        """Las cinco señales de cada columna, para el par (t, r), en una sola consulta."""
        if not columnas:
            return {}
        partes = []
        for c in columnas:
            a, b = f'a."{c}"', f'b."{c}"'
            partes += [f'avg(CASE WHEN {a} = 0 THEN 1.0 ELSE 0.0 END)',
                       f'avg(CASE WHEN {a} IS NULL THEN 1.0 ELSE 0.0 END)',
                       f'corr({a}, {b})',
                       f'avg(CASE WHEN {a} IS NULL OR {b} IS NULL THEN NULL WHEN {a} = {b} THEN 1.0 ELSE 0.0 END)',
                       f'median(CASE WHEN {a} <> 0 AND {b} <> 0 THEN {a} / {b} END)']
        fila = self.con.execute(f'SELECT {", ".join(partes)} FROM {tabla_t} a JOIN {tabla_r} b USING (numero_de_cliente)').fetchone()
        return {c: dict(zip(SENALES, fila[5 * i:5 * i + 5])) for i, c in enumerate(columnas)}


def plan_main():
    plan = json.loads(PLAN_MAIN.read_text(encoding='utf-8'))
    mascaras = {(int(m), c) for m, cols in plan['broken_masks'].items() for c in cols}
    return plan, mascaras


def leer_importancia():
    with IMPORTANCIA.open(encoding='utf-8') as f:
        filas = list(csv.DictReader(line for line in f if not line.startswith('#')))
    return {r['variable']: dict(rango=int(r['rango']), importancia_pct=float(r['importancia_pct'])) for r in filas}


def rango_normal(valores):
    v = [x for x in valores if x is not None]
    return dict(minimo=min(v), maximo=max(v), n=len(v)) if v else dict(minimo=None, maximo=None, n=0)


def guardar_rangos(rangos, path=RANGOS):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='\n') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['columna', 'senal', 'minimo', 'maximo', 'n'])
        for c, por_senal in rangos.items():
            for s in SENALES:
                r = por_senal[s]
                w.writerow([c, s, '' if r['minimo'] is None else repr(r['minimo']),
                            '' if r['maximo'] is None else repr(r['maximo']), r['n']])


def leer_rangos(path=RANGOS):
    rangos = {}
    with Path(path).open(encoding='utf-8') as f:
        for r in csv.DictReader(f):
            rangos.setdefault(r['columna'], {})[r['senal']] = dict(
                minimo=float(r['minimo']) if r['minimo'] else None,
                maximo=float(r['maximo']) if r['maximo'] else None, n=int(r['n']))
    return rangos


def alarmas(s, rango):
    """Qué señales salen del rango normal. `s`: señales del mes; `rango`: rangos de la columna."""
    out = []
    for senal, alarma in (('ceros', 'ceros_sube'), ('vacios', 'vacios_sube')):
        mx = rango[senal]['maximo']
        if s[senal] is not None and mx is not None and s[senal] > mx + MARGEN_FRACCION:
            out.append(alarma)
    mn = rango['corr']['minimo']
    if s['corr'] is not None and mn is not None and mn > 0 and s['corr'] < FACTOR_MINIMO * mn:
        out.append('corr_baja')
    for senal, alarma in (('iguales', 'iguales_baja'), ('ceros', 'ceros_baja')):
        mn = rango[senal]['minimo']
        if s[senal] is not None and mn is not None and mn >= MINIMO_APLICABLE and s[senal] < FACTOR_MINIMO * mn:
            out.append(alarma)
    mn, mx = rango['cociente']['minimo'], rango['cociente']['maximo']
    if s['cociente'] is not None and mn is not None:
        abajo = mn / ESTIRAR_COCIENTE if mn > 0 else mn * ESTIRAR_COCIENTE
        arriba = mx * ESTIRAR_COCIENTE if mx > 0 else mx / ESTIRAR_COCIENTE
        if not abajo <= s['cociente'] <= arriba:
            out.append('cociente_fuera')
    return out


def detectar(meses, fuente, carpeta, a_revisar, primer_mes, rotas_previas, rangos):
    """Corre el detector en orden sobre `a_revisar`.

    Referencia de cada columna: el mes anterior; si ahí estaba rota (marcada por el
    detector, o en `rotas_previas` para los meses anteriores al primero revisado),
    el último mes en que estaba sana, hasta `primer_mes`.
    Devuelve {mes: {'marcas': {columna: {...}}, 'segundos': s}}. Los segundos cuentan solo
    las consultas del detector, no la lectura de los CSV: en el pipeline los meses ya
    están cargados en DuckDB.
    """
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
            for c, s in sen.items():
                referencias[c] = r
                a = alarmas(s, rangos[c])
                if a:
                    marcas[c] = dict(referencia=r, alarmas=a, tipos=sorted({TIPO_DE_ALARMA[x] for x in a}),
                                     senales={k: (None if v is None else round(v, 4)) for k, v in s.items()})
                    rotas.add((mes, c))
        out[mes] = dict(marcas=marcas, segundos=round(segundos, 2),
                        referencias_no_anteriores={c: r for c, r in referencias.items() if r != restar_meses(mes, 1)})
    return out
