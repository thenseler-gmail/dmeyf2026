#!/bin/bash
# Etapa 25: con CSV válidos, la lista para marketing sale idéntica byte a byte. Corrida larga: la lanza correr_vm.sh.
# Muestra de 202001-03 (clientes divisibles por 20) con 2019 como historia, dos bases desde cero
# con la configuración de producción y los meses procesados de a uno:
#   hoy    el código de tp3-pipeline (HOY_SRC: el src/ de un checkout de tp3-pipeline);
#   nuevo  el código de este branch.
# Los guiones y config/ son los de este branch (config/ no cambia en la etapa 25): solo cambia src/.
# Después compara puntajes, campañas y CSV para marketing con 03_comparar.py.
#
#   HOY_SRC=<checkout de tp3-pipeline>/src PY=<python> SALIDA=<nombre del json> \
#       experimentos/25_sanear_entrada/02_muestra.sh <carpeta con los CSV del ensayo> <carpeta de trabajo>
# Se corre desde la raíz del worktree. Nada se escribe en el checkout de tp3-pipeline.
set -euo pipefail
cd "$(dirname "$0")/../.."
PY=${PY:-.venv/bin/python}
: "${HOY_SRC:?Falta HOY_SRC: el src/ de un checkout de tp3-pipeline}"
ORIGEN=$1; T=$2; E=experimentos/25_sanear_entrada
HIST="201901 201902 201903 201904 201905 201906 201907 201908 201909 201910 201911 201912"
MESES="202001 202002 202003"
[ -e "$T" ] && { echo "Ya existe $T: se arranca de cero"; exit 1; }
mkdir -p "$T"
PYTHONPATH="$PWD/src" $PY experimentos/22_columnas_una_vez/00_muestra.py --origen "$ORIGEN" --destino "$T/csv" --cada 20 $HIST $MESES
for v in hoy nuevo; do
    if [ $v = hoy ]; then export PYTHONPATH="$HOY_SRC"; else export PYTHONPATH="$PWD/src"; fi
    $PY -c "import churn_pipeline,sys; print('$v usa', churn_pipeline.__file__)"
    RT=$T/$v; mkdir -p "$RT/logs"
    $PY -m churn_pipeline inicializar-bd --root "$RT" > "$RT/logs/inicializar.json"
    $PY experimentos/27_modelo_roturas/04_identidad.py --preparar "$RT" --comparacion roturas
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
PYTHONPATH="$PWD/src" $PY $E/03_comparar.py identidad --base "$T/hoy" --nuevo "$T/nuevo" --meses $MESES \
    --salida $E/resultados/${SALIDA:-identidad_muestra.json}
