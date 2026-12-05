#!/bin/bash
# Etapa 03, fase A: la corrida completa en la VM. Apaga la VM al terminar, bien o mal.
# Se lanza desde dmeyf2026/ con: nohup setsid experimentos/03_refresco/correr_vm.sh > corrida.log 2>&1 < /dev/null &
trap 'echo "$(date) apago la VM"; sudo poweroff' EXIT
set -euo pipefail
cd ~/TPs/competencia_2/dmeyf2026
PY=.venv/bin/python; B=experimentos/01_banco_2019; E=experimentos/03_refresco
P=$E/parametros.json; R=runs/refresco_2019_releases; RT=runs/refresco_2019
paso() { echo "$(date) empieza: $*"; /usr/bin/time -v "$@"; echo "$(date) termina OK"; }

# 1. Paquetes: refresco (3 x 3 semillas), control de las 90 columnas (3 x 3), control de los 268,95 M (20).
#    Al final verifica que las semillas de 201908 sean idénticas a las del estático.
paso $PY $E/01_entrenar_paquetes.py

# 2. Banco: oficial = refresco (un paquete por mes); comparación = MAIN estático de 20 semillas.
paso $PY $B/03_banco.py --parametros $P preparar \
    --oficial $R/refresco-4m-201908 --control runs/banco_2019_releases/banco-estatico-201903-06-v1
paso $PY $B/03_banco.py --parametros $P procesar 201908
paso $PY $B/03_banco.py --parametros $P procesar 201909 --paquete refresco_4m=$R/refresco-4m-201909
paso $PY $B/03_banco.py --parametros $P procesar 201910 --paquete refresco_4m=$R/refresco-4m-201910

# 3. Lo que decide: refresco − estático en la misma corrida, con el bootstrap pareado y semilla por semilla.
paso $PY $B/evaluar_banco.py --parametros $P --base $RT --candidata $RT \
    --estrategia-base tp_main_optuna27 --estrategia-candidata refresco_4m --por-semilla \
    --salida $E/resultados/comparacion.json

# 4. Los dos controles, fuera del pipeline (y la verificación de que ese camino reproduce lo publicado).
paso $PY $E/02_puntuar_paquete.py

cp $RT/banco/procesado_*.json $E/resultados/
echo "$(date) TODO OK"
