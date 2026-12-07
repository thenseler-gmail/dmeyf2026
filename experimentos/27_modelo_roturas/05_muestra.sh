#!/bin/bash
# Etapa 27: la oficial idéntica con la muestra de 202001-03 (clientes divisibles por 20), en la Mac.
# Dos bases desde cero con la configuración de producción y los meses procesados de a uno, como
# experimentos/22_columnas_una_vez/correr.sh:
#   hoy    la comparación es control_sin90 (lo que corre tp3-pipeline);
#   nuevo  la comparación es modelo_roturas (la configuración de la etapa).
# Después compara la oficial byte a byte con 04_identidad.py. Necesita el modelo de producción
# (artifacts/models/releases/roturas-estatico-201903-10-v1), que entrena la VM.
#
#   experimentos/27_modelo_roturas/05_muestra.sh <carpeta con los CSV del ensayo> <carpeta de trabajo>
# Se corre desde la raíz del repo (o del worktree). PY=<python> si el .venv no está en el repo.
set -euo pipefail
cd "$(dirname "$0")/../.."
PY=${PY:-.venv/bin/python}
export PYTHONPATH="$PWD/src"
ORIGEN=$1; T=$2; E=experimentos/27_modelo_roturas
HIST="201901 201902 201903 201904 201905 201906 201907 201908 201909 201910 201911 201912"
MESES="202001 202002 202003"
[ -e "$T" ] && { echo "Ya existe $T: se arranca de cero"; exit 1; }
mkdir -p "$T"
$PY experimentos/22_columnas_una_vez/00_muestra.py --origen "$ORIGEN" --destino "$T/csv" --cada 20 $HIST $MESES
for v in hoy nuevo; do
    RT=$T/$v; mkdir -p "$RT/logs"
    comp=$( [ $v = hoy ] && echo sin90 || echo roturas )
    $PY -m churn_pipeline inicializar-bd --root "$RT" > "$RT/logs/inicializar.json"
    $PY $E/04_identidad.py --preparar "$RT" --comparacion $comp
    for m in $HIST; do
        $PY -m churn_pipeline cargar "$T/csv/$m.csv" --root "$RT" --engine duckdb --schema config/validation.json \
            > "$RT/logs/cargar_$m.json"
    done
    $PY -m churn_pipeline guardar-columnas 201910 201911 201912 --root "$RT" --config "$RT/workflow.json" --threads 8 \
        > "$RT/logs/guardar_columnas.json"
    for m in $MESES; do
        $PY -m churn_pipeline procesar "$T/csv/$m.csv" --root "$RT" --config "$RT/workflow.json" > "$RT/logs/procesar_$m.json"
        echo "$(date) $v: $m procesado"
    done
done
$PY $E/04_identidad.py --base "$T/hoy" --nuevo "$T/nuevo" --meses $MESES --salida $E/resultados/identidad_muestra_mac.json
