#!/bin/bash
# Etapa 15: primer ensayo de producción 202001-06 desde una base vacía, con el tp3-pipeline
# actual (reentrenamiento mensual + guardia de datos), mes por mes y cronometrado. Después,
# en una COPIA de la base, un 202007 sintético roto, y en otra copia el mismo mes con el
# reentrenamiento forzado a no terminar (etapa 24: el mes no pasa los 900 s). Al terminar, bien o mal: lee los
# resultados, arma el tar de evidencia (sin datos de clientes) y apaga la VM.
#
# Antes de lanzarlo: los CSV de 00_preparar_csv.py en runs/ensayo_2020_csv y runs/fuente_main
# (para rearmar los dos modelos; README).
# Se lanza desde dmeyf2026/ con:
#   nohup setsid experimentos/15_ensayo_2020/correr_vm.sh > corrida_15.log 2>&1 < /dev/null &
# Corrida con muestra antes del ensayo largo (README, «Corrida con muestra»):
#   PARAMETROS=experimentos/15_ensayo_2020/parametros_muestra.json SIN_PRUEBAS=1 ETIQUETA=muestra nohup setsid experimentos/15_ensayo_2020/correr_vm.sh > corrida_muestra.log 2>&1 < /dev/null &
# Con SIN_APAGAR=1 no apaga la máquina al terminar.
set -euo pipefail
cd "$(dirname "$0")/../.."
PY=.venv/bin/python; E=experimentos/15_ensayo_2020
OPC=(); [ -n "${PARAMETROS:-}" ] && OPC=(--parametros "$PARAMETROS")
eval "$($PY $E/comun_ensayo.py "${OPC[@]+"${OPC[@]}"}" --bash)"
RTF="${RTS%/}_lento"   # etapa 24: copia para el mes forzado a ir lento
ETIQUETA=${ETIQUETA:-15}   # nombre del registro (corrida_<etiqueta>.log) y del tar (resultados_<etiqueta>.tar.zst)
unset CHURN_DEMORA_PRUEBA

paso() { echo "$(date) empieza: $*"; "$@"; echo "$(date) termina OK"; }
libre_kb() { df -Pk . | awk 'NR == 2 {print $4}'; }
disco_para_copia() {   # disco_para_copia <runtime>: lugar para una copia más 4 GB de margen, o corta
    local necesita=$(( $(du -sk "$1" | cut -f1) + 4 * 1024 * 1024 )) libre; libre=$(libre_kb)
    if [ "$libre" -lt "$necesita" ]; then
        echo "SIN DISCO para copiar $1: hay $(( libre / 1024 / 1024 )) GB libres y hacen falta $(( necesita / 1024 / 1024 )) GB"; exit 1
    fi
}
if /usr/bin/time -v true > /dev/null 2>&1; then GNU_TIME=1; else GNU_TIME=; fi
cronometrar() {   # cronometrar <archivo de tiempo> <comando...>: tiempo y memoria con GNU time
    local salida=$1; shift
    if [ -n "$GNU_TIME" ]; then /usr/bin/time -v -o "$salida" "$@"; else "$@"; fi
}

evidencia() {   # lo que vuelve a la Mac: logs, reportes, dashboards y recibos; nada con clientes
    local lista=$CTRL/evidencia.txt
    mkdir -p "$CTRL"
    {
        for d in "$RT" "$RTS" "$RTF"; do
            [ -d "$d" ] || continue
            for sub in logs reports dashboards workflow.json; do [ -e "$d/$sub" ] && echo "$d/$sub"; done
            find "$d/artifacts/publications" -name receipt.json 2> /dev/null || true
            find "$d/artifacts/models/releases" -path '*/refresco-*/manifest.json' 2> /dev/null || true
            find "$d/feedback" -name '*.source.json' 2> /dev/null || true
        done
        echo "$CTRL"
        echo "$E/resultados"
        [ -f "corrida_$ETIQUETA.log" ] && echo "corrida_$ETIQUETA.log"
    } > "$lista"
    if command -v zstd > /dev/null; then
        tar -cf - -T "$lista" | zstd -q -T0 -3 > "resultados_$ETIQUETA.tar.zst"
        echo "$(date) evidencia: resultados_$ETIQUETA.tar.zst ($(du -h "resultados_$ETIQUETA.tar.zst" | cut -f1))"
    fi
}

final() {
    local codigo=$?
    set +e
    echo "$(date) fin del guion (código $codigo): resultados y evidencia"
    $PY $E/02_leer_resultados.py "${OPC[@]+"${OPC[@]}"}"
    evidencia
    if [ -z "${SIN_APAGAR:-}" ]; then echo "$(date) apago la VM"; sudo poweroff; fi
}
trap final EXIT

# 0. La máquina y Quarto (la configuración de producción publica el dashboard con Quarto:
#    sin Quarto el mes termina en error).
if ! command -v quarto > /dev/null; then
    wget -q -O /tmp/quarto.deb https://github.com/quarto-dev/quarto-cli/releases/download/v1.11.9/quarto-1.11.9-linux-amd64.deb
    sudo dpkg -i /tmp/quarto.deb
fi
echo "Quarto $(quarto --version); $(nproc 2> /dev/null || sysctl -n hw.ncpu) núcleos"
free -h 2> /dev/null || true
df -h .
# Disco para la base y sus dos copias (parametros.json, disco_necesario_gb): si no alcanza, corta acá,
# en el primer minuto, y no al copiar la base después de dos horas.
if [ "$(libre_kb)" -lt "$(awk -v g="$DISCO_GB" 'BEGIN {printf "%d", g * 1024 * 1024}')" ]; then
    echo "SIN DISCO: hay $(( $(libre_kb) / 1024 / 1024 )) GB libres y el ensayo necesita $DISCO_GB GB"; exit 1
fi
echo "disco: $(( $(libre_kb) / 1024 / 1024 )) GB libres, el ensayo necesita $DISCO_GB GB"
$PY -c 'from churn_pipeline.cli import code_identity; print("código", code_identity())'

# 1. Pruebas del repo: si alguna falla, la corrida corta acá.
if [ -z "${SIN_PRUEBAS:-}" ]; then
    paso $PY -B -m unittest discover -s tests
    paso $PY -B -m unittest discover -s duckdb_tests
    paso $PY -B -m unittest discover -s integration_tests
fi

# 2. Los dos modelos de config/e2e_trial.json, rearmados desde el repo (etapa 16): MAIN con
#    tools/train_main_2019.py (unos 80 min) y control_sin90 con tools/train_sin90_2019.py (unos 13 min),
#    desde runs/fuente_main (controlado por huella). Si un release ya está completo, solo se verifica;
#    si se cortó, sigue desde la última semilla guardada.
mkdir -p "$CTRL"
cronometrar "$CTRL/tiempo_rearmar.txt" env DESTINO="$RELDIR" FUENTE="$FUENTE" experimentos/16_modelos_repo/rearmar_modelos.sh
cp experimentos/16_modelos_repo/resultados/modelos.json "$CTRL/modelos.json"
for par in $RELEASES; do cp "${par%%:*}/manifest.json" "$CTRL/manifest_$(basename "${par%%:*}").json"; done

# 3. Insumos: los CSV son los del manifiesto y los releases están. El ensayo es desde cero.
paso $PY $E/comun_ensayo.py "${OPC[@]+"${OPC[@]}"}" --verificar
if [ -e "$RT" ] || [ -e "$RTS" ] || [ -e "$RTF" ]; then echo "Ya existe $RT, $RTS o $RTF: el ensayo arranca de una base vacía"; exit 1; fi
mkdir -p "$RT/logs"

# 4. Base vacía, los dos releases y la configuración (config/e2e_trial.json con rutas absolutas).
$PY -m churn_pipeline inicializar-bd --root "$RT" > "$RT/logs/inicializar.json"
for par in $RELEASES; do
    paso $PY tools/model_release.py install --release "${par%%:*}" --root "$RT" --plan "${par#*:}"
done
paso $PY $E/01_configurar.py "${OPC[@]+"${OPC[@]}"}" --root "$RT"

# 5. Historia: todo 2019 con `cargar` (no publica campañas), y las columnas del reentrenamiento
#    de los meses de historia que tienen sus 9 meses anteriores cargados.
for m in $HISTORIA; do
    cronometrar "$RT/logs/tiempo_cargar_$m.txt" $PY -m churn_pipeline cargar "$CSV/$m.csv" --root "$RT" \
        --engine duckdb --schema config/validation.json > "$RT/logs/cargar_$m.json"
    echo "$(date) cargado $m"
done
cronometrar "$RT/logs/tiempo_guardar_columnas.txt" $PY -m churn_pipeline guardar-columnas $COLUMNAS \
    --root "$RT" --config "$RT/workflow.json" --threads 8 > "$RT/logs/guardar_columnas.json"
echo "$(date) columnas guardadas: $COLUMNAS"

# 6. El ensayo: cada mes de 2020 con `procesar`, de a uno, como en clase.
for m in $ENSAYO; do
    echo "$(date) empieza $m"
    cronometrar "$RT/logs/tiempo_$m.txt" $PY -m churn_pipeline procesar "$CSV/$m.csv" --root "$RT" \
        --config "$RT/workflow.json" > "$RT/logs/procesar_$m.json"
    # La línea del mes es solo para leer: si falla, avisa y el ensayo sigue.
    $PY $E/02_leer_resultados.py "${OPC[@]+"${OPC[@]}"}" --mes "$m" || echo "LA LECTURA DE $m FALLÓ (el ensayo sigue)"
done

# 7. El sintético, en una copia: la base de junio (la que se lleva a clase) no se toca.
$PY $E/comun_ensayo.py --huella "$RT" > "$CTRL/huella_antes.json"
disco_para_copia "$RT"
cp -a "$RT" "$RTS"
paso $PY $E/01_configurar.py "${OPC[@]+"${OPC[@]}"}" --root "$RTS"
echo "$(date) empieza $SINT sintético (copia)"
cronometrar "$RTS/logs/tiempo_$SINT.txt" $PY -m churn_pipeline procesar "$CSV/sintetico/$SINT.csv" --root "$RTS" \
    --config "$RTS/workflow.json" > "$RTS/logs/procesar_$SINT.json"
$PY $E/02_leer_resultados.py "${OPC[@]+"${OPC[@]}"}" --mes "$SINT" --sintetico || echo "LA LECTURA DE $SINT FALLÓ (el ensayo sigue)"
$PY $E/comun_ensayo.py --huella "$RT" > "$CTRL/huella_despues.json"
if cmp -s "$CTRL/huella_antes.json" "$CTRL/huella_despues.json"; then
    echo "base de junio intacta"
else
    echo "LA BASE DE JUNIO CAMBIÓ al procesar el sintético"; exit 1
fi

# 8. Etapa 24: el mismo sintético con el reentrenamiento forzado a no terminar (una demora de prueba
#    que solo existe en esta corrida). Tiene que publicar en 900 s o menos, con lista, reporte y aviso.
disco_para_copia "$RT"
cp -a "$RT" "$RTF"   # la base de junio, ya comprobada intacta
paso $PY $E/01_configurar.py "${OPC[@]+"${OPC[@]}"}" --root "$RTF"
echo "$(date) empieza $SINT sintético con el reentrenamiento demorado (copia)"
cronometrar "$RTF/logs/tiempo_$SINT.txt" env CHURN_DEMORA_PRUEBA=reentrenamiento=900 $PY -m churn_pipeline procesar \
    "$CSV/sintetico/$SINT.csv" --root "$RTF" --config "$RTF/workflow.json" > "$RTF/logs/procesar_$SINT.json" \
    || echo "EL MES FORZADO TERMINÓ CON ERROR"
$PY experimentos/24_tope_900/01_controlar.py forzado --root "$RTF" --mes "$SINT" --espera REFRESH_CUT_MONTH_TIME \
    --salida "$CTRL/mes_forzado.json" || echo "EL MES FORZADO NO CUMPLE (ver $CTRL/mes_forzado.json)"
rm -rf "$RTF/state"
echo "$(date) TODO OK"
