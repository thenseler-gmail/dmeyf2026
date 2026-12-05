#!/bin/bash
# Etapa 05: cuánto cuestan los meses rotos. tp3-pipeline (con el refresco) procesa los CSV
# rotos de la etapa 04, con la misma configuración que la fase B, y se compara con la
# corrida limpia de la fase B. Apaga la VM al terminar, bien o mal.
# Se lanza desde dmeyf2026/ con: nohup setsid experimentos/05_costo_meses_rotos/correr_vm.sh > corrida_costo.log 2>&1 < /dev/null &
trap 'echo "$(date) apago la VM"; sudo poweroff' EXIT
set -euo pipefail
cd ~/TPs/competencia_2/dmeyf2026
PY=.venv/bin/python; B=experimentos/01_banco_2019; M=experimentos/04_meses_rotos; E=experimentos/05_costo_meses_rotos
P=$M/parametros_roto.json; RT=runs/banco_2019_roto
paso() { echo "$(date) empieza: $*"; /usr/bin/time -v "$@"; echo "$(date) termina OK"; }

# 1. Pruebas del repo: si alguna falla, la corrida corta acá.
paso $PY -B -m unittest discover -s tests
paso $PY -B -m unittest discover -s duckdb_tests
paso $PY -B -m unittest discover -s integration_tests

# 2. Los CSV rotos, con el escenario de la clase y el peso guardado (sin paquete). El paso 4 controla
#    que sean idénticos a los de la Mac.
paso $PY $M/01_romper_meses.py

# 3. La misma corrida de la fase B (03_refresco/correr_vm_fase_b.sh), cambiando solo los CSV.
paso $PY $B/03_banco.py --parametros $P preparar --refresco \
    --oficial runs/banco_2019_releases/banco-estatico-201903-06-v1 --control runs/refresco_2019_releases/sin90-estatico
paso $PY $B/03_banco.py --parametros $P procesar 201908
paso $PY $B/03_banco.py --parametros $P procesar 201909
paso $PY $B/03_banco.py --parametros $P procesar 201910 --paralelo

# 4. Controles fijados antes: CSV iguales a los de la Mac, base limpia correcta, refresco de 201908 idéntico a la fase A.
paso $PY $E/01_verificar_corrida.py

# 5. Cuánto cuestan los meses rotos, para las dos estrategias.
paso $PY $E/02_comparar.py

# 6. Lo que vuelve a la Mac: resultados/ y la corrida sin las matrices del refresco.
for f in $RT/banco/procesado_*.json; do cp "$f" "$E/resultados/roto_$(basename "$f")"; done
tar --exclude="$RT/state/matrices" -cf - $RT $E/resultados | zstd -T0 -3 > resultados_costo.tar.zst
echo "$(date) TODO OK"
