#!/bin/bash
# Etapa 24 en la VM (c2d-highmem-8), sobre copias de la base de junio del ensayo (etapa 15, runs/ensayo_2020):
#   0. Controles de entrada y las tres suites del repo (con el código de este branch).
#   1. hoy    el 202007 sintético con el código de tp3-pipeline (HOY_SRC) y su tope de 700 s.
#      nuevo  el mismo CSV con el código de este branch (el tope lo pone el reloj del mes).
#      Sin presión de tiempo: puntajes, campañas y CSV para marketing idénticos byte a byte, REFRESHED.
#   2. Escenarios forzados con el código de este branch (CHURN_DEMORA_PRUEBA, solo en esta prueba):
#        reentrenamiento  el reentrenamiento no termina: lo corta el reloj del mes;
#        armado           la comparación no termina: se publica la oficial con la tabla y el provisorio;
#        quarto           Quarto no termina: se publican las páginas sin Quarto;
#        ingesta          300 s de más antes del reentrenamiento (una ingesta lenta).
#      Cada uno tiene que terminar en 900 s o menos, con lista, reporte y su aviso.
#   3. El peor mes: resumen de las seis corridas.
# Cada corrida borra su base al terminar. Al final arma resultados_24.tar.zst (resultados y logs;
# sin datos de clientes) y apaga la VM, bien o mal (SIN_APAGAR=1 para no apagarla).
# Unas 2 h: suites ~25 min y seis meses de 11 a 15 min.
#
# Se lanza desde competencia_2/dmeyf2026/ (codigo_24.tar.zst), con el src/ de tp3-pipeline en
# competencia_2/dmeyf2026_tp3/src (tp3_src_24.tar.zst):
#   HOY_SRC=$PWD/../dmeyf2026_tp3/src nohup setsid experimentos/24_tope_900/correr_vm.sh > corrida_24.log 2>&1 < /dev/null &
# Para repetir solo algunas corridas: SOLO="hoy nuevo armado" (las demás quedan como estaban).
# SIN_SUITES=1 saltea las suites.
# Antes de cada copia controla que haya disco para la base y 4 GB de margen; si no, corta con SIN_DISCO.
set -euo pipefail
cd "$(dirname "$0")/../.."
PY=${PY:-.venv/bin/python}; E=experimentos/24_tope_900
BASE=runs/ensayo_2020; SINT=runs/ensayo_2020_csv/sintetico/202007.csv
NUEVO_SRC="$PWD/src"
CORRIDAS="hoy nuevo reentrenamiento armado quarto ingesta"
SOLO=${SOLO:-}
quiere() { [ -z "$SOLO" ] || [[ " $SOLO " == *" $1 "* ]]; }
paso() { echo "$(date) empieza: $*"; "$@"; echo "$(date) termina OK"; }
final() {
    local codigo=$?
    set +e
    echo "$(date) fin del guion (código $codigo)"
    lista=("$E/resultados")
    for c in $CORRIDAS; do
        d=runs/c24_$c
        for sub in logs reports workflow.json; do [ -e "$d/$sub" ] && lista+=("$d/$sub"); done
        for f in "$d"/artifacts/publications/*/receipt.json; do [ -f "$f" ] && lista+=("$f"); done
    done
    for l in corrida_24*.log; do [ -f "$l" ] && lista+=("$l"); done
    tar -cf - "${lista[@]}" | zstd -q -T0 -3 > resultados_24.tar.zst && echo "$(date) evidencia: resultados_24.tar.zst"
    [ -z "${SIN_APAGAR:-}" ] && { echo "$(date) apago la VM"; sudo poweroff; }
}
trap final EXIT

: "${HOY_SRC:?Falta HOY_SRC: el src/ de un checkout de tp3-pipeline}"
[ -f "$HOY_SRC/churn_pipeline/workflow.py" ] || { echo "HOY_SRC no tiene churn_pipeline"; exit 1; }
if [ ! -f "$BASE/state/churn.duckdb" ] || [ ! -f "$SINT" ]; then
    echo "FALTA_BASE_JUNIO: no están $BASE (de la etapa 15) o $SINT"; exit 1
fi
command -v quarto > /dev/null || { echo "Falta Quarto"; exit 1; }
[ -f src/churn_pipeline/demoras_prueba.py ] || { echo "Este checkout no tiene la etapa 24"; exit 1; }
[ ! -f "$HOY_SRC/churn_pipeline/demoras_prueba.py" ] || { echo "HOY_SRC ya tiene la etapa 24: no es tp3-pipeline"; exit 1; }
[ -f "$HOY_SRC/churn_pipeline/validation/sanitize.py" ] || { echo "HOY_SRC no tiene la etapa 25: no es el tp3-pipeline de hoy"; exit 1; }
unset CHURN_DEMORA_PRUEBA
echo "workflow.py del branch: $(sha256sum src/churn_pipeline/workflow.py | cut -c1-12); de tp3-pipeline: $(sha256sum "$HOY_SRC/churn_pipeline/workflow.py" | cut -c1-12)"
mkdir -p "$E/resultados"; df -h . | tail -1; du -sh "$BASE"

# 0. Las tres suites, con el código de este branch.
export PYTHONPATH="$NUEVO_SRC"
echo "$(date) corridas: ${SOLO:-todas}"
if [ -z "${SIN_SUITES:-}" ]; then
    for s in tests duckdb_tests integration_tests; do paso $PY -m unittest discover -s $s; done
else
    echo "$(date) SIN_SUITES: sin suites"
fi

# 1 y 2. El 202007 sobre copias de la base de junio, con GNU time.
correr() {   # $1 nombre, $2 src, $3 demora de prueba ('' = ninguna), $4 tope propio del reentrenamiento ('' = el de la configuración)
    local RT=runs/c24_$1
    export PYTHONPATH="$2"
    rm -rf "$RT"
    local libre necesita
    libre=$(df -k --output=avail . | tail -1); necesita=$(( $(du -sk "$BASE" | cut -f1) + 4 * 1024 * 1024 ))
    [ "$libre" -gt "$necesita" ] || { echo "SIN_DISCO para $1: libre $((libre / 1048576)) GB, hacen falta $((necesita / 1048576)) GB"; exit 1; }
    cp -a "$BASE" "$RT"; mkdir -p "$RT/logs"
    $PY -c "import churn_pipeline; print('$1 usa', churn_pipeline.__file__)"
    PYTHONPATH="$NUEVO_SRC" $PY experimentos/27_modelo_roturas/04_identidad.py --preparar "$RT" --comparacion roturas
    [ -n "$4" ] && PYTHONPATH="$NUEVO_SRC" $PY experimentos/23_provisorio_cadena/01_comparar.py --ajustar "$RT/workflow.json" --tope "$4"
    echo "$(date) empieza 202007 ($1) demora: '${3:-ninguna}'"
    env ${3:+CHURN_DEMORA_PRUEBA="$3"} /usr/bin/time -v -o "$RT/logs/tiempo_202007.txt" $PY -m churn_pipeline procesar "$SINT" \
        --root "$RT" --config "$RT/workflow.json" > "$RT/logs/procesar_202007.json" \
        || echo "EL MES $1 TERMINÓ CON ERROR (ver $RT/reports)"
    grep -E "Elapsed|Maximum resident" "$RT/logs/tiempo_202007.txt"
    rm -rf "$RT/state"   # la base de la copia ya no hace falta: libera disco
}
controlar() { PYTHONPATH="$NUEVO_SRC" $PY $E/01_controlar.py "$@" || echo "NO CUMPLE: $*"; }

if quiere hoy; then correr hoy "$HOY_SRC" '' 700; fi
if quiere nuevo; then correr nuevo "$NUEVO_SRC" '' ''; fi
if quiere hoy || quiere nuevo; then
    controlar identidad --base runs/c24_hoy --nuevo runs/c24_nuevo --salida "$E/resultados/identidad_vm.json"
fi

forzar() {   # $1 nombre, $2 demora, $3... lo que se espera (argumentos de 01_controlar.py forzado)
    local nombre=$1 demora=$2; shift 2
    quiere "$nombre" || return 0
    correr "$nombre" "$NUEVO_SRC" "$demora" ''
    controlar forzado --root "runs/c24_$nombre" "$@" --salida "$E/resultados/${nombre}_vm.json"
}
forzar reentrenamiento 'reentrenamiento=900' --espera REFRESH_CUT_MONTH_TIME
# El reentrenamiento del mes terminó bien: se publica aunque la comparación no llegue.
forzar armado 'armado=900' --espera COMPARISON_SKIPPED_NO_TIME --publica REFRESHED
forzar quarto 'quarto=900' --espera PRESENTATION_PLAIN_PAGES
forzar ingesta 'ingesta=300' --espera REFRESH_CUT_MONTH_TIME

# 3. El peor mes.
raices=(); for c in $CORRIDAS; do raices+=("$c=runs/c24_$c"); done
controlar resumen --raiz "${raices[@]}" --salida "$E/resultados/peor_mes_vm.json"
echo "$(date) TODO TERMINADO (leer los ok de cada control)"
