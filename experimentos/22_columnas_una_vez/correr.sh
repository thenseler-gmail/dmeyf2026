#!/bin/bash
# Etapa 22: una base desde cero con la configuración de producción y los meses procesados de a uno.
# Sirve para la prueba de identidad en la Mac (con la muestra) y para el ensayo final.
#
#   experimentos/22_columnas_una_vez/correr.sh <runtime> <carpeta de CSV> <true|false> \
#       "<meses de historia>" "<meses con columnas guardadas>" "<meses a procesar>"
#
# El tercer argumento es shared_matrix: true arma las columnas una sola vez mientras se reentrena
# (etapa 22); false hace lo de tp3-pipeline (cada modelo arma las suyas después del reentrenamiento).
# Se corre desde dmeyf2026/ (o desde el worktree), con PYTHONPATH=src si el .venv tiene otro src.
set -euo pipefail
cd "$(dirname "$0")/../.."
PY=${PY:-.venv/bin/python}
RT=$1; CSV=$2; SHARED=$3; HISTORIA=$4; COLUMNAS=$5; MESES=$6
E=experimentos/22_columnas_una_vez
if [ -e "$RT" ]; then echo "Ya existe $RT: se arranca de una base vacía"; exit 1; fi
mkdir -p "$RT/logs"
$PY -m churn_pipeline inicializar-bd --root "$RT" > "$RT/logs/inicializar.json"
for rel in artifacts/models/releases/main-opt27-2019-rearmado-v1 artifacts/models/releases/sin90-estatico-201903-10-v1; do
    $PY tools/model_release.py install --release "$rel" --root "$RT" --plan config/features_paq_main.json > /dev/null
done
$PY experimentos/15_ensayo_2020/01_configurar.py --root "$RT" > /dev/null
$PY $E/01_comparar.py --ajustar "$RT/workflow.json" --shared "$SHARED"
for m in $HISTORIA; do
    $PY -m churn_pipeline cargar "$CSV/$m.csv" --root "$RT" --engine duckdb --schema config/validation.json \
        > "$RT/logs/cargar_$m.json"
done
$PY -m churn_pipeline guardar-columnas $COLUMNAS --root "$RT" --config "$RT/workflow.json" --threads 8 \
    > "$RT/logs/guardar_columnas.json"
for m in $MESES; do
    $PY -m churn_pipeline procesar "$CSV/$m.csv" --root "$RT" --config "$RT/workflow.json" > "$RT/logs/procesar_$m.json"
    echo "$(date) $RT: $m procesado"
done
