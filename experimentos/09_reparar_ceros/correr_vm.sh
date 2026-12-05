#!/bin/bash
# Etapa 09: reparar las columnas en cero con el último valor sano de cada cliente.
# Corre tp3-pipeline (con el refresco) sobre los CSV reparados, primero los rotos de la
# etapa 04 y después los limpios, con la misma configuración que la fase B, y compara
# cada corrida con su base. Apaga la VM al terminar, bien o mal.
# Se lanza desde dmeyf2026/ con: nohup setsid experimentos/09_reparar_ceros/correr_vm.sh > corrida_reparar.log 2>&1 < /dev/null &
trap 'echo "$(date) apago la VM"; sudo poweroff' EXIT
set -euo pipefail
cd ~/TPs/competencia_2/dmeyf2026
PY=.venv/bin/python; B=experimentos/01_banco_2019; M=experimentos/04_meses_rotos; E=experimentos/09_reparar_ceros
paso() { echo "$(date) empieza: $*"; /usr/bin/time -v "$@"; echo "$(date) termina OK"; }

# 1. Pruebas del repo: si alguna falla, la corrida corta acá.
paso $PY -B -m unittest discover -s tests
paso $PY -B -m unittest discover -s duckdb_tests
paso $PY -B -m unittest discover -s integration_tests

# 2. Los CSV rotos de la etapa 04 (los mismos que en la etapa 05) y los CSV reparados de los
#    dos escenarios. El paso 4 controla que sean idénticos a los de la Mac.
paso $PY $M/01_romper_meses.py
paso $PY $E/01_reparar_csv.py --escenario rota
paso $PY $E/01_reparar_csv.py --escenario limpia

# 3. Un banco por escenario, igual que la fase B (03_refresco/correr_vm_fase_b.sh), cambiando solo los CSV.
#    Las matrices del refresco de cada corrida se borran al terminarla (no vuelven a la Mac y ocupan disco).
for ESC in rota limpia; do
    P=$E/parametros_$ESC.json
    paso $PY $B/03_banco.py --parametros $P preparar --refresco \
        --oficial runs/banco_2019_releases/banco-estatico-201903-06-v1 --control runs/refresco_2019_releases/sin90-estatico
    paso $PY $B/03_banco.py --parametros $P procesar 201908
    paso $PY $B/03_banco.py --parametros $P procesar 201909
    paso $PY $B/03_banco.py --parametros $P procesar 201910 --paralelo
    RT=runs/banco_2019_$( [ $ESC = rota ] && echo roto || echo limpio )_reparado
    rm -rf $RT/state/matrices
    for f in $RT/banco/procesado_*.json; do cp "$f" "$E/resultados/${ESC}_$(basename "$f")"; done
done

# 4. Controles fijados antes: CSV y reparaciones iguales a los de la Mac, bases correctas,
#    refresco de 201908 idéntico a la fase A.
paso $PY $E/02_verificar.py --escenario rota
paso $PY $E/02_verificar.py --escenario limpia

# 5. Cuánto gana reparar, por escenario y estrategia, y la ganancia esperada (75 % rota, 25 % limpia).
paso $PY $E/03_comparar.py

# 6. Lo que vuelve a la Mac: resultados/, los manifiestos de reparaciones y las dos corridas.
cp runs/banco_2019_csv_roto_reparado/manifiesto_reparaciones.json $E/resultados/manifiesto_rota.json
cp runs/banco_2019_csv_limpio_reparado/manifiesto_reparaciones.json $E/resultados/manifiesto_limpia.json
tar -cf - runs/banco_2019_roto_reparado runs/banco_2019_limpio_reparado $E/resultados | zstd -T0 -3 > resultados_reparar.tar.zst
echo "$(date) TODO OK"
