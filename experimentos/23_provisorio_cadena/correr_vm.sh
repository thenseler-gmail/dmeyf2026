#!/bin/bash
# Etapa 23 en la VM (c2d-highmem-8). Sobre copias de la base de junio de la etapa 15 (runs/ensayo_2020):
#   nuevo       el 202007 sintético con la configuración de producción (tope del reentrenamiento 700 s).
#               Se compara con runs/c22_hoy (lo que publica tp3-pipeline, corrida de la etapa 22):
#               identidad byte a byte y el criterio de tiempo de la ficha 23.
#   tope_corto  el mismo mes con el reentrenamiento cortado a TOPE_CORTO s (60): cae al reentrenado
#               anterior, que es el del provisorio. Mide la cadena con el provisorio reusado.
#   muestra     clientes divisibles por 20, 2019 como historia y 202001–03 procesados con
#               shared_matrix=false y true (identidad con los modelos de producción). Se saltea si
#               no están los CSV mensuales en runs/ensayo_2020_csv.
# Antes, las tres suites del repo. Al terminar, bien o mal, arma el tar de evidencia (sin datos
# de clientes) y apaga la VM (SIN_APAGAR=1 para no apagarla).
#
# Se lanza desde dmeyf2026/ con:
#   nohup setsid experimentos/23_provisorio_cadena/correr_vm.sh > corrida_23.log 2>&1 < /dev/null &
set -euo pipefail
cd "$(dirname "$0")/../.."
PY=.venv/bin/python; E=experimentos/23_provisorio_cadena
MODOS=${MODOS:-nuevo tope_corto muestra}; ETIQUETA=${ETIQUETA:-1}
TOPE=${TOPE:-700}; TOPE_CORTO=${TOPE_CORTO:-60}
BASE=runs/ensayo_2020; SINT=runs/ensayo_2020_csv/sintetico/202007.csv; HOY=runs/c22_hoy
paso() { echo "$(date) empieza: $*"; "$@"; echo "$(date) termina OK"; }
final() {
    local codigo=$?
    set +e
    echo "$(date) fin del guion (código $codigo)"
    lista=()
    for d in runs/c23_nuevo runs/c23_tope_corto runs/c23_muestra_hoy runs/c23_muestra_nuevo; do
        for sub in logs reports workflow.json output; do [ -e "$d/$sub" ] && lista+=("$d/$sub"); done
    done
    lista+=("$E/resultados"); for l in corrida_23*.log; do [ -f "$l" ] && lista+=("$l"); done
    # output/ tiene los CSV para marketing (números de cliente): quedan en la VM, no viajan.
    filtrada=(); for x in "${lista[@]}"; do [[ "$x" == */output ]] || filtrada+=("$x"); done
    tar -cf - "${filtrada[@]}" | zstd -q -T0 -3 > resultados_23.tar.zst && echo "$(date) evidencia: resultados_23.tar.zst"
    [ -z "${SIN_APAGAR:-}" ] && { echo "$(date) apago la VM"; sudo poweroff; }
}
trap final EXIT

if [ ! -f "$BASE/state/churn.duckdb" ] || [ ! -f "$SINT" ]; then
    echo "FALTA_BASE_JUNIO: no están $BASE (de la etapa 15) o $SINT"; exit 1
fi
if [ ! -f "$HOY/logs/procesar_202007.json" ]; then echo "Falta la corrida de tp3-pipeline de la etapa 22 ($HOY)"; exit 1; fi
command -v quarto > /dev/null || { echo "Falta Quarto: sin Quarto el mes termina en error"; exit 1; }
mkdir -p "$E/resultados"; df -h . | tail -1; du -sh "$BASE"

# 1. Las tres suites del repo.
for s in tests duckdb_tests integration_tests; do paso $PY -m unittest discover -s $s; done

# 2. El sintético sobre copias de la base de junio, con GNU time.
sintetico() {   # $1 nombre, $2 tope del reentrenamiento
    local RT=runs/c23_$1
    rm -rf "$RT"; cp -a "$BASE" "$RT"
    $PY experimentos/15_ensayo_2020/01_configurar.py --root "$RT"
    $PY $E/01_comparar.py --ajustar "$RT/workflow.json" --shared true --tope "$2"
    echo "$(date) empieza 202007 ($1, tope $2 s)"
    /usr/bin/time -v -o "$RT/logs/tiempo_202007.txt" $PY -m churn_pipeline procesar "$SINT" --root "$RT" \
        --config "$RT/workflow.json" > "$RT/logs/procesar_202007.json"
    grep -E "Elapsed|Maximum resident" "$RT/logs/tiempo_202007.txt"
    rm -rf "$RT/state"   # la base y las tablas de la copia ya no hacen falta: libera disco
}
if [[ " $MODOS " == *" nuevo "* ]]; then
    sintetico nuevo "$TOPE"
    $PY $E/01_comparar.py --base "$HOY" --nuevo runs/c23_nuevo --meses 202007 --tope-mes 650 --tope-reentrenamiento 600 \
        --salida "$E/resultados/sintetico_vm_$ETIQUETA.json" || echo "NO CUMPLE el criterio (ver $E/resultados/sintetico_vm_$ETIQUETA.json)"
fi
if [[ " $MODOS " == *" tope_corto "* ]]; then
    sintetico tope_corto "$TOPE_CORTO"
    $PY $E/01_comparar.py --solo runs/c23_tope_corto --meses 202007 --espera-origen PREVIOUS_REFRESH \
        --salida "$E/resultados/tope_corto_vm_$ETIQUETA.json" || echo "La cadena con tope corto NO salió como se esperaba"
fi

# 3. La muestra 202001–03 con los dos caminos (identidad con los modelos de producción).
if [[ " $MODOS " == *" muestra "* ]]; then
    HIST="201901 201902 201903 201904 201905 201906 201907 201908 201909 201910 201911 201912"
    if ls runs/ensayo_2020_csv/201901.csv runs/ensayo_2020_csv/202003.csv > /dev/null 2>&1; then
        rm -rf runs/muestra_23_csv runs/c23_muestra_hoy runs/c23_muestra_nuevo
        $PY experimentos/22_columnas_una_vez/00_muestra.py --origen runs/ensayo_2020_csv --destino runs/muestra_23_csv \
            --cada 20 $HIST 202001 202002 202003
        for camino in hoy nuevo; do
            shared=$( [ $camino = nuevo ] && echo true || echo false )
            paso experimentos/22_columnas_una_vez/correr.sh runs/c23_muestra_$camino runs/muestra_23_csv $shared \
                "$HIST" "201910 201911 201912" "202001 202002 202003"
        done
        $PY $E/01_comparar.py --base runs/c23_muestra_hoy --nuevo runs/c23_muestra_nuevo --meses 202001 202002 202003 \
            --salida "$E/resultados/identidad_muestra_vm_$ETIQUETA.json" || echo "La muestra NO salió idéntica"
        rm -rf runs/c23_muestra_hoy/state runs/c23_muestra_nuevo/state runs/muestra_23_csv
    else
        echo "MUESTRA SALTEADA: no están los CSV mensuales en runs/ensayo_2020_csv"
    fi
fi
echo "$(date) TODO TERMINADO (leer los ok de cada comparación)"
