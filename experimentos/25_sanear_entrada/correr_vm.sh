#!/bin/bash
# Etapa 25 en la VM (c2d-highmem-8), sobre copias de la base de junio del ensayo (etapa 15, runs/ensayo_2020):
#   0. Controles de entrada y las tres suites del repo (con el código de este branch).
#   1. hoy    el 202007 sintético con el código de tp3-pipeline (HOY_SRC: src/ de un checkout de tp3-pipeline).
#      nuevo  el mismo CSV con el código de este branch.
#      Con un CSV válido, puntajes, campañas y CSV para marketing tienen que salir idénticos byte a byte.
#   2. formato  el 202007 sintético con las roturas de formato de escenario_202007.json (columna que
#      falta, filas cortadas, clientes repetidos, un 1e39), con el código de este branch: tiene que
#      publicar dentro de los 900 s; se mide cuánto suma contra `nuevo`.
#   3. muestra  clientes divisibles por 20, 2019 como historia y 202001-03 procesados con los dos
#      códigos desde cero (02_muestra.sh): idénticos byte a byte. Se saltea si no están los CSV
#      mensuales en runs/ensayo_2020_csv.
# Cada corrida borra su base al terminar. Al final arma resultados_25.tar.zst (resultados y logs;
# sin datos de clientes) y apaga la VM, bien o mal (SIN_APAGAR=1 para no apagarla).
#
# Se lanza desde competencia_2/dmeyf2026/ (codigo_25.tar.zst), con el src/ de tp3-pipeline en
# competencia_2/dmeyf2026_tp3/src (tp3_src_25.tar.zst):
#   HOY_SRC=$PWD/../dmeyf2026_tp3/src nohup setsid experimentos/25_sanear_entrada/correr_vm.sh > corrida_25.log 2>&1 < /dev/null &
set -euo pipefail
cd "$(dirname "$0")/../.."
PY=${PY:-.venv/bin/python}; E=experimentos/25_sanear_entrada
BASE=runs/ensayo_2020; SINT=runs/ensayo_2020_csv/sintetico/202007.csv; ROTO=runs/ensayo_2020_csv/sintetico_formato
NUEVO_SRC="$PWD/src"
paso() { echo "$(date) empieza: $*"; "$@"; echo "$(date) termina OK"; }
final() {
    local codigo=$?
    set +e
    echo "$(date) fin del guion (código $codigo)"
    lista=("$E/resultados")
    for d in runs/c25_hoy runs/c25_nuevo runs/c25_formato runs/c25_muestra/hoy runs/c25_muestra/nuevo; do
        for sub in logs reports workflow.json; do [ -e "$d/$sub" ] && lista+=("$d/$sub"); done
        for f in "$d"/raw/*/saneado.json "$d"/raw/*/validation*.json; do [ -f "$f" ] && lista+=("$f"); done
    done
    for l in corrida_25*.log; do [ -f "$l" ] && lista+=("$l"); done
    tar -cf - "${lista[@]}" | zstd -q -T0 -3 > resultados_25.tar.zst && echo "$(date) evidencia: resultados_25.tar.zst"
    [ -z "${SIN_APAGAR:-}" ] && { echo "$(date) apago la VM"; sudo poweroff; }
}
trap final EXIT

: "${HOY_SRC:?Falta HOY_SRC: el src/ de un checkout de tp3-pipeline}"
[ -f "$HOY_SRC/churn_pipeline/workflow.py" ] || { echo "HOY_SRC no tiene churn_pipeline"; exit 1; }
if [ ! -f "$BASE/state/churn.duckdb" ] || [ ! -f "$SINT" ]; then
    echo "FALTA_BASE_JUNIO: no están $BASE (de la etapa 15) o $SINT"; exit 1
fi
command -v quarto > /dev/null || { echo "Falta Quarto: sin Quarto el mes termina en error"; exit 1; }
echo "workflow.py del branch: $(sha256sum src/churn_pipeline/workflow.py | cut -c1-12); de tp3-pipeline: $(sha256sum "$HOY_SRC/churn_pipeline/workflow.py" | cut -c1-12)"
[ -f src/churn_pipeline/validation/sanitize.py ] || { echo "Este checkout no tiene la etapa 25"; exit 1; }
[ ! -f "$HOY_SRC/churn_pipeline/validation/sanitize.py" ] || { echo "HOY_SRC ya tiene la etapa 25: no es tp3-pipeline"; exit 1; }
mkdir -p "$E/resultados"; df -h . | tail -1; du -sh "$BASE"

# 0. Las tres suites, con el código de este branch.
export PYTHONPATH="$NUEVO_SRC"
for s in tests duckdb_tests integration_tests; do paso $PY -m unittest discover -s $s; done

# 1 y 2. El 202007 sobre copias de la base de junio, con GNU time.
correr() {   # $1 nombre, $2 src, $3 CSV
    local RT=runs/c25_$1
    export PYTHONPATH="$2"
    rm -rf "$RT"; cp -a "$BASE" "$RT"; mkdir -p "$RT/logs"
    $PY -c "import churn_pipeline; print('$1 usa', churn_pipeline.__file__)"
    $PY experimentos/27_modelo_roturas/04_identidad.py --preparar "$RT" --comparacion roturas
    echo "$(date) empieza 202007 ($1)"
    /usr/bin/time -v -o "$RT/logs/tiempo_202007.txt" $PY -m churn_pipeline procesar "$3" --root "$RT" \
        --config "$RT/workflow.json" > "$RT/logs/procesar_202007.json"
    grep -E "Elapsed|Maximum resident" "$RT/logs/tiempo_202007.txt"
    rm -rf "$RT/state"   # la base de la copia ya no hace falta: libera disco
}
correr hoy "$HOY_SRC" "$SINT"
correr nuevo "$NUEVO_SRC" "$SINT"
export PYTHONPATH="$NUEVO_SRC"
$PY $E/03_comparar.py identidad --base runs/c25_hoy --nuevo runs/c25_nuevo --meses 202007 \
    --salida "$E/resultados/sintetico_vm.json" || echo "NO CUMPLE la identidad (ver $E/resultados/sintetico_vm.json)"
rm -rf "$ROTO"
$PY $E/03_comparar.py sintetico-formato --origen "$SINT" --destino "$ROTO" > "$E/resultados/sintetico_formato_csv.json"
correr formato "$NUEVO_SRC" "$ROTO/202007.csv"
export PYTHONPATH="$NUEVO_SRC"
$PY $E/03_comparar.py formato --limpio runs/c25_nuevo --roto runs/c25_formato --mes 202007 \
    --salida "$E/resultados/formato_vm.json" || echo "El mes con formato roto NO cumple (ver $E/resultados/formato_vm.json)"
# 3. La muestra 202001-03 con los dos códigos.
if ls runs/ensayo_2020_csv/201901.csv runs/ensayo_2020_csv/202003.csv > /dev/null 2>&1; then
    rm -rf runs/c25_muestra
    paso env HOY_SRC="$HOY_SRC" PY="$PY" SALIDA=identidad_muestra_vm.json $E/02_muestra.sh runs/ensayo_2020_csv runs/c25_muestra \
        || echo "La muestra NO salió idéntica (ver $E/resultados/identidad_muestra_vm.json)"
    rm -rf runs/c25_muestra/hoy/state runs/c25_muestra/nuevo/state runs/c25_muestra/csv
else
    echo "MUESTRA SALTEADA: no están los CSV mensuales en runs/ensayo_2020_csv"
fi
echo "$(date) TODO TERMINADO (leer los ok de cada comparación)"
