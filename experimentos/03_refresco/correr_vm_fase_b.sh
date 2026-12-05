#!/bin/bash
# Etapa 03, fase B: el refresco dentro del pipeline, en el banco. Apaga la VM al terminar, bien o mal.
# Se lanza desde dmeyf2026/ con: nohup setsid experimentos/03_refresco/correr_vm_fase_b.sh > corrida_fase_b.log 2>&1 < /dev/null &
trap 'echo "$(date) apago la VM"; sudo poweroff' EXIT
set -euo pipefail
cd ~/TPs/competencia_2/dmeyf2026
PY=.venv/bin/python; B=experimentos/01_banco_2019; E=experimentos/03_refresco
P=$E/parametros_fase_b.json; R=runs/refresco_2019_releases; RT=runs/refresco_2019_b
paso() { echo "$(date) empieza: $*"; /usr/bin/time -v "$@"; echo "$(date) termina OK"; }

# 1. Pruebas del repo (regla de merge): si alguna falla, la corrida corta acá.
paso $PY -B -m unittest discover -s tests
paso $PY -B -m unittest discover -s duckdb_tests
paso $PY -B -m unittest discover -s integration_tests

# 2. Banco con el refresco dentro del pipeline. La oficial es MAIN: arranca con el estático
#    de 20 semillas como respaldo y renueva su paquete cada mes. La comparación es sin90-estatico
#    (otra estrategia con el plan de MAIN: el banco no tiene el modelo de Clara).
#    preparar --refresco guarda además las columnas de 201903–07 (carga inicial).
paso $PY $B/03_banco.py --parametros $P preparar --refresco \
    --oficial runs/banco_2019_releases/banco-estatico-201903-06-v1 --control $R/sin90-estatico
paso $PY $B/03_banco.py --parametros $P procesar 201908
paso $PY $B/03_banco.py --parametros $P procesar 201909
# 201910 no pide historia anterior al dataset: se puntúa en paralelo, 4 hilos por estrategia, como producción.
paso $PY $B/03_banco.py --parametros $P procesar 201910 --paralelo

# 3. Lo que se fijó antes: modelos idénticos a la fase A, la misma ganancia y cada mes en menos de 900 s.
paso $PY $E/03_verificar_fase_b.py

for f in $RT/banco/procesado_*.json; do cp "$f" "$E/resultados/fase_b_$(basename "$f")"; done
echo "$(date) TODO OK"
