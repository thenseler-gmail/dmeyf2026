#!/bin/bash
# Etapa 22 en la VM (c2d-highmem-8): el 202007 sintético de la etapa 15, dos veces, sobre copias
# de la base de junio (runs/ensayo_2020): una con el camino nuevo (shared_matrix=true) y otra con
# el de hoy (false). Primero el nuevo, para que el caché de disco favorezca al de hoy y no al nuevo.
# Después compara puntajes, campañas y CSV byte a byte, y los tiempos. Al terminar, bien o mal,
# arma el tar de evidencia (sin datos de clientes) y apaga la VM.
#
# Se lanza desde dmeyf2026/ con:
#   TOPE=600 nohup setsid experimentos/22_columnas_una_vez/correr_vm.sh > corrida_22.log 2>&1 < /dev/null &
# TOPE es el tope del reentrenamiento en segundos para esta medición (el de config/e2e_trial.json es 600).
# MODOS="nuevo" corre solo el camino nuevo y lo compara con runs/c22_hoy de una corrida anterior
# (el camino de hoy no cambia entre corridas). ETIQUETA numera el archivo de resultados.
set -euo pipefail
cd "$(dirname "$0")/../.."
PY=.venv/bin/python; E=experimentos/22_columnas_una_vez
TOPE=${TOPE:-600}; MODOS=${MODOS:-nuevo hoy}; ETIQUETA=${ETIQUETA:-1}
BASE=runs/ensayo_2020; SINT=runs/ensayo_2020_csv/sintetico/202007.csv
paso() { echo "$(date) empieza: $*"; "$@"; echo "$(date) termina OK"; }
final() {
    local codigo=$?
    set +e
    echo "$(date) fin del guion (código $codigo)"
    lista=()
    for d in runs/c22_nuevo runs/c22_hoy; do
        for sub in logs reports workflow.json; do [ -e "$d/$sub" ] && lista+=("$d/$sub"); done
    done
    lista+=("$E/resultados"); for l in corrida_22*.log; do [ -f "$l" ] && lista+=("$l"); done
    tar -cf - "${lista[@]}" | zstd -q -T0 -3 > resultados_22.tar.zst && echo "$(date) evidencia: resultados_22.tar.zst"
    [ -z "${SIN_APAGAR:-}" ] && { echo "$(date) apago la VM"; sudo poweroff; }
}
trap final EXIT

if [ ! -f "$BASE/state/churn.duckdb" ] || [ ! -f "$SINT" ]; then
    echo "FALTA_BASE_JUNIO: no están $BASE (de la etapa 15) o $SINT"; exit 1
fi
command -v quarto > /dev/null || { echo "Falta Quarto: sin Quarto el mes termina en error"; exit 1; }
df -h . | tail -1; du -sh "$BASE"
if [[ " $MODOS " != *" hoy "* ]] && [ ! -f runs/c22_hoy/logs/procesar_202007.json ]; then
    echo "Falta la corrida anterior del camino de hoy (runs/c22_hoy)"; exit 1
fi

# 1. Las tres suites del repo.
for s in tests duckdb_tests integration_tests; do paso $PY -m unittest discover -s $s; done

# 2. El sintético en cada copia, con GNU time.
for modo in $MODOS; do
    RT=runs/c22_$modo
    rm -rf "$RT"; cp -a "$BASE" "$RT"
    $PY experimentos/15_ensayo_2020/01_configurar.py --root "$RT"
    $PY $E/01_comparar.py --ajustar "$RT/workflow.json" --shared $( [ $modo = nuevo ] && echo true || echo false )
    $PY - "$RT/workflow.json" "$TOPE" <<'EOF'
import json, sys
p = sys.argv[1]; cfg = json.load(open(p, encoding='utf-8')); cfg['refresh']['max_seconds'] = int(sys.argv[2])
open(p, 'w', encoding='utf-8').write(json.dumps(cfg, indent=2, ensure_ascii=False) + '\n')
print(f'{p}: tope del reentrenamiento {cfg["refresh"]["max_seconds"]} s')
EOF
    echo "$(date) empieza 202007 ($modo)"
    /usr/bin/time -v -o "$RT/logs/tiempo_202007.txt" $PY -m churn_pipeline procesar "$SINT" --root "$RT" \
        --config "$RT/workflow.json" > "$RT/logs/procesar_202007.json"
    grep -E "Elapsed|Maximum resident" "$RT/logs/tiempo_202007.txt"
    rm -rf "$RT/state"   # la base y las tablas de la copia ya no hacen falta: libera disco
done

# 3. Identidad y tiempos.
$PY $E/01_comparar.py --hoy runs/c22_hoy --nuevo runs/c22_nuevo --meses 202007 --salida $E/resultados/sintetico_vm_$ETIQUETA.json
echo "$(date) TODO OK"
