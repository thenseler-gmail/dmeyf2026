#!/bin/bash
# Etapas 10 y 11, en una sola VM, una tras otra:
#   10: el detector con la señal nueva (valores distintos de cero), contra la etapa 09;
#   11: además, la media columna reparada en sus celdas vacías, contra la etapa 10.
# En el limpio, los CSV de la etapa 11 son idénticos a los de la 10 (lo controla el paso 4):
# esa corrida no se repite. Apaga la VM al terminar, bien o mal.
# Se lanza desde dmeyf2026/ con: nohup setsid experimentos/11_media_columna/correr_vm.sh > corrida_10_11.log 2>&1 < /dev/null &
trap 'echo "$(date) apago la VM"; sudo poweroff' EXIT
set -euo pipefail
cd ~/TPs/competencia_2/dmeyf2026
PY=.venv/bin/python; B=experimentos/01_banco_2019; M=experimentos/04_meses_rotos
E10=experimentos/10_senal_no_ceros; E11=experimentos/11_media_columna
paso() { echo "$(date) empieza: $*"; /usr/bin/time -v "$@"; echo "$(date) termina OK"; }

banco() {   # banco <parametros> <runtime> <carpeta de resultados> <prefijo>
    paso $PY $B/03_banco.py --parametros $1 preparar --refresco \
        --oficial runs/banco_2019_releases/banco-estatico-201903-06-v1 --control runs/refresco_2019_releases/sin90-estatico
    paso $PY $B/03_banco.py --parametros $1 procesar 201908
    paso $PY $B/03_banco.py --parametros $1 procesar 201909
    paso $PY $B/03_banco.py --parametros $1 procesar 201910 --paralelo
    rm -rf $2/state/matrices
    for f in $2/banco/procesado_*.json; do cp "$f" "$3/resultados/$4_$(basename "$f")"; done
}

# 1. Pruebas del repo: si alguna falla, la corrida corta acá.
paso $PY -B -m unittest discover -s tests
paso $PY -B -m unittest discover -s duckdb_tests
paso $PY -B -m unittest discover -s integration_tests

# 2. Los CSV rotos de la etapa 04 y los CSV reparados de las etapas 10 y 11, en los dos escenarios.
paso $PY $M/01_romper_meses.py
paso $PY $E10/01_reparar_csv.py --escenario rota
paso $PY $E10/01_reparar_csv.py --escenario limpia
paso $PY $E11/01_reparar_csv.py --escenario rota
paso $PY $E11/01_reparar_csv.py --escenario limpia

# 3. Tres bancos con la configuración de la fase B, cambiando solo los CSV.
banco $E10/parametros_rota.json runs/banco_2019_roto_10 $E10 rota
banco $E10/parametros_limpia.json runs/banco_2019_limpio_10 $E10 limpia
banco $E11/parametros_rota.json runs/banco_2019_roto_11 $E11 rota

# 4. Controles fijados antes (CSV y reparaciones iguales a los de la Mac, bases, refresco de 201908;
#    en la etapa 11, CSV limpios idénticos a los de la 10).
paso $PY $E10/02_verificar.py --escenario rota
paso $PY $E10/02_verificar.py --escenario limpia
paso $PY $E11/02_verificar.py --escenario rota
paso $PY $E11/02_verificar.py --escenario limpia

# 5. Cuánto suma cada etapa, por escenario y estrategia, y la ganancia esperada (75 % rota, 25 % limpia).
paso $PY $E10/03_comparar.py
paso $PY $E11/03_comparar.py

# 6. Lo que vuelve a la Mac: resultados/ de las dos etapas, los manifiestos y las tres corridas.
cp runs/banco_2019_csv_roto_10/manifiesto_reparaciones.json $E10/resultados/manifiesto_rota.json
cp runs/banco_2019_csv_limpio_10/manifiesto_reparaciones.json $E10/resultados/manifiesto_limpia.json
cp runs/banco_2019_csv_roto_11/manifiesto_reparaciones.json $E11/resultados/manifiesto_rota.json
cp runs/banco_2019_csv_limpio_11/manifiesto_reparaciones.json $E11/resultados/manifiesto_limpia.json
tar -cf - runs/banco_2019_roto_10 runs/banco_2019_limpio_10 runs/banco_2019_roto_11 $E10/resultados $E11/resultados \
    | zstd -T0 -3 > resultados_10_11.tar.zst
echo "$(date) TODO OK"
