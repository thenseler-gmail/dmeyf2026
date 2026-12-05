"""Etapa 04: CSV de 2019 rotos a propósito, como los meses que la cátedra modifica en clase.

Lee los CSV limpios del banco (`csv_limpio` de parametros_roto.json) y escribe en
`csv` una copia de cada mes del banco: los meses del escenario, con sus roturas;
los demás, sin cambios. Con esa carpeta, el banco corre igual que siempre:

  03_banco.py --parametros experimentos/04_meses_rotos/parametros_roto.json ...

Qué hace:
  1. Importancia de cada variable cruda en MAIN (ganancia de los cortes de los 20
     modelos del estático del banco). Con --paquete la calcula y la guarda en
     resultados/importancia_variables.csv; sin --paquete usa la guardada.
  2. Sorteo, con la semilla del escenario, entre las `top` variables más importantes:
     columnas distintas en cada mes, nuevas mientras alcancen; en cada mes no se
     rompen las columnas que el plan de MAIN ya marca como rotas en ese mes.
  3. Roturas, línea por línea: solo cambian los campos de las columnas rotas.
  4. manifiesto_roturas.json en la carpeta de salida (todo el detalle) y
     resultados/roturas_<escenario>.csv (una fila por rotura, versionable).

Nunca escribe sobre los CSV limpios. No toca numero_de_cliente ni foto_mes ni la
cantidad de filas: la evaluación del banco cruza la clase por cliente.

Uso (desde dmeyf2026/):
  .venv/bin/python experimentos/04_meses_rotos/01_romper_meses.py \\
      --paquete runs/banco_2019_releases/banco-estatico-201903-06-v1
  .venv/bin/python experimentos/04_meses_rotos/01_romper_meses.py --solo-sorteo
"""
import argparse
import json
import shutil
import sys
import time
from pathlib import Path

from roturas import (AQUI, PLAN_MAIN, escribir_json, guardar_importancia, importancia_por_variable,
                     leer_escenario, leer_importancia, parametros, romper_mes, sha256, sortear)


def rutas(path_parametros):
    p = parametros(path_parametros)
    base = Path(path_parametros).resolve().parent
    p['csv_limpio'] = (base / p['csv_limpio']).resolve()
    if p['csv_limpio'] == p['csv']:
        raise SystemExit('csv y csv_limpio son la misma carpeta: la herramienta no escribe sobre los CSV limpios')
    return p


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--escenario', type=Path, default=AQUI / 'escenario_clase.json')
    ap.add_argument('--parametros', type=Path, default=AQUI / 'parametros_roto.json')
    ap.add_argument('--paquete', type=Path, help='Paquete del estático del banco para calcular la importancia')
    ap.add_argument('--destino', type=Path, help='Otra carpeta de salida (controles de reproducibilidad)')
    ap.add_argument('--semilla', type=int, help='Reemplaza la semilla del escenario (solo para controles)')
    ap.add_argument('--solo-sorteo', action='store_true', help='Muestra qué columnas se rompen y no escribe CSV')
    a = ap.parse_args()

    p = rutas(a.parametros)
    escenario = leer_escenario(a.escenario, a.semilla)
    plan = json.loads(PLAN_MAIN.read_text(encoding='utf-8'))
    meses_banco = p['meses_historia'] + p['meses_nuevos']
    fuera = [m for m in escenario['meses'] if m not in meses_banco]
    if fuera:
        raise SystemExit(f'El escenario rompe meses que no están en el banco: {fuera}')

    if a.paquete:
        filas, origen = importancia_por_variable(a.paquete.resolve(), plan)
        guardar_importancia(filas, origen)
        print(f'Importancia calculada con {origen["release_id"]} ({origen["meses_entrenamiento"]})')
    else:
        filas = leer_importancia()
    if sorted(r['variable'] for r in filas) != sorted(plan['raw_columns']):
        raise SystemExit('La importancia guardada no tiene las mismas variables que el plan de MAIN')
    pool = [r['variable'] for r in filas[:escenario['top']]]
    rango = {r['variable']: r for r in filas}
    asignacion = sortear(escenario, pool, plan['broken_masks'])

    print(f'Semilla {escenario["semilla"]}; sorteo entre las {len(pool)} variables más importantes de MAIN')
    for r in asignacion:
        marca = ' (repetida)' if r['repetida'] else ''
        print(f'  {r["mes"]}  {r["tipo"]:<14} {r["columna"]:<36} rango {rango[r["columna"]]["rango"]:>2}'
              f'  {rango[r["columna"]]["importancia_pct"]:>6.2f} %{marca}')
    if a.solo_sorteo:
        return

    destino = (a.destino.resolve() if a.destino else p['csv'])
    if destino == p['csv_limpio']:
        raise SystemExit('El destino es la carpeta de los CSV limpios')
    destino.mkdir(parents=True, exist_ok=True)
    empezo = time.monotonic()
    meses, roturas = {}, []
    for mes in meses_banco:
        origen, salida = p['csv_limpio'] / f'{mes}.csv', destino / f'{mes}.csv'
        if not origen.exists():
            raise SystemExit(f'Falta {origen}: correr antes 01_banco_2019/01_preparar_csv.py')
        t = time.monotonic()
        del_mes = [r for r in asignacion if r['mes'] == mes]
        if del_mes:
            hechas = romper_mes(origen, salida, del_mes, escenario)
            for r in hechas:
                r.update(rango=rango[r['columna']]['rango'], importancia_pct=rango[r['columna']]['importancia_pct'])
            roturas.extend(hechas)
        else:
            shutil.copyfile(origen, salida)
        meses[str(mes)] = dict(roto=bool(del_mes), sha256_limpio=sha256(origen), sha256=sha256(salida))
        print(f'{mes}: {"roto, " + str(len(del_mes)) + " columnas" if del_mes else "copiado sin cambios"}'
              f' ({time.monotonic() - t:.1f} s)', flush=True)

    manifiesto = dict(escenario=a.escenario.name, escenario_completo=escenario, csv_limpio=str(p['csv_limpio']),
                      top=pool, mascaras_del_plan=plan['broken_masks'], meses=meses, roturas=roturas)
    escribir_json(destino / 'manifiesto_roturas.json', manifiesto)
    if not a.destino and a.semilla is None:
        tabla = AQUI / 'resultados' / f'roturas_{a.escenario.stem.removeprefix("escenario_")}.csv'
        tabla.parent.mkdir(parents=True, exist_ok=True)
        campos = ('mes', 'tipo', 'columna', 'rango', 'importancia_pct', 'entera', 'filas_cambiadas', 'repetida')
        with tabla.open('w', encoding='utf-8', newline='\n') as f:
            f.write(','.join(campos) + ',vacios_antes,vacios_despues,ceros_antes,ceros_despues\n')
            for r in roturas:
                f.write(','.join(str(r[c]) for c in campos) + f',{r["antes"]["fraccion_vacios"]},{r["despues"]["fraccion_vacios"]}'
                        f',{r["antes"]["fraccion_ceros"]},{r["despues"]["fraccion_ceros"]}\n')
        print(f'Tabla: {tabla}')
    print(f'Listo en {time.monotonic() - empezo:.0f} s -> {destino}')


if __name__ == '__main__':
    sys.exit(main())
