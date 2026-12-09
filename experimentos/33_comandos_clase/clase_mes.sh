#!/bin/bash
# Etapa 33: un mes de la clase con un solo comando, en la VM. Funciona desde cualquier carpeta.
#
#   ./clase_mes.sh <mes> [archivo] [--relanzar] [--root <base>]
#
#   archivo     por defecto ~/clase/<mes>.csv; si vino con otro nombre, su ruta (entre comillas si tiene espacios)
#   --relanzar  solo si el control del mes dice «relanzar»: vuelve a lanzar un mes que ya tuvo un intento
#   --root      la base; por defecto runs/ensayo_2020 (la de la clase). Para ensayar, otra
#
# 1. Si el mes ya corre (por ejemplo, se cortó el ssh), solo vuelve a mostrar el seguimiento y el control.
# 2. Si no, controla todo ANTES de copiar (antes_de_lanzar.py): si algo no cumple, no arranca y dice por qué.
#    Así un archivo que no pasa nunca llega a `procesar` y el reloj del mes no arranca.
# 3. Copia a <base>/input/<mes>.csv y lanza `procesar` suelto de la terminal: si se corta el ssh o se
#    aprieta Ctrl+C, el mes sigue.
# 4. Muestra el seguimiento (seguir_mes.sh) y al final corre el control (controlar_mes.py).
# Nunca relanza solo. Todo lo que muestra queda también en <base>/logs/clase_<mes>.txt.
set -uo pipefail
uso() { sed -n '2,16p' "$0"; exit 2; }

MES="" ARCHIVO="" RELANZAR="" ROOT=runs/ensayo_2020 OPC=""
while [ $# -gt 0 ]; do
    case "$1" in
        --relanzar) RELANZAR=--relanzar ;;
        --root) [ $# -ge 2 ] || uso; ROOT=$2; OPC=" --root $2"; shift ;;
        -h|--help) uso ;;
        -*) echo "opción desconocida: $1"; uso ;;
        *) if [ -z "$MES" ]; then MES=$1; elif [ -z "$ARCHIVO" ]; then ARCHIVO=$1; else uso; fi ;;
    esac
    shift
done
[ -n "$MES" ] || uso
if ! [[ "$MES" =~ ^[0-9]{6}$ ]]; then
    echo "NO ARRANCA: «${MES}» no es un mes: se escribe con año y mes, por ejemplo 202007"; exit 1
fi
ARCHIVO=${ARCHIVO:-$HOME/clase/$MES.csv}
case "$ARCHIVO" in /*) ;; *) ARCHIVO="$PWD/$ARCHIVO" ;; esac   # la ruta del archivo, antes del cd

cd "$(dirname "$0")/../.." || exit 1    # dmeyf2026/
ROOT=${ROOT%/}
PY=.venv/bin/python
E32=experimentos/32_simulacro
E33=experimentos/33_comandos_clase
[ -d "$ROOT" ] || { echo "NO ARRANCA: no existe la base $ROOT"; exit 1; }
mkdir -p "$ROOT/logs"
# Todo lo que se muestra va también al registro. tee ignora Ctrl+C: así el aviso del corte llega a la pantalla.
exec > >(trap '' INT; exec tee -a "$ROOT/logs/clase_$MES.txt") 2>&1
echo "$(date '+%F %T') clase_mes.sh $MES  (base $ROOT)"

seguir_y_controlar() {
    trap 'echo; echo "Se cortó solo el seguimiento: el mes $MES SIGUE CORRIENDO. Para volver a verlo: ./clase_mes.sh $MES$OPC"; exit 130' INT
    "$E32/seguir_mes.sh" "$ROOT" "$MES"
    trap - INT
    controlar
}
controlar() {
    echo "--- control del mes $MES"
    $PY "$E32/controlar_mes.py" --root "$ROOT" --mes "$MES" | tee "$ROOT/logs/control_$MES.txt"
    return "${PIPESTATUS[0]}"
}
ruta_real() { (cd "$(dirname "$1")" 2> /dev/null && echo "$(pwd -P)/$(basename "$1")"); }

# 1. ¿Corre algo del pipeline? (antes de abrir la base: si un proceso la tiene, no se toca)
base_real=$(cd "$ROOT" && pwd -P)
otro=""
for pid in $(pgrep -f "churn_pipeline" 2> /dev/null); do
    args=$(ps -o args= -p "$pid" 2> /dev/null) || continue
    entrada=$(printf '%s\n' "$args" | grep -oE '[^ ]*input/[0-9]{6}\.csv' | head -1)
    mes_corre=$(printf '%s\n' "$entrada" | grep -oE '[0-9]{6}\.csv' | cut -c1-6)
    base_corre=$( (cd "/proc/$pid/cwd" 2> /dev/null || true; cd "$(dirname "$(dirname "$entrada")")" 2> /dev/null && pwd -P) )
    if [ "$mes_corre" = "$MES" ] && [ "$base_corre" = "$base_real" ]; then
        echo "El mes $MES YA ESTÁ CORRIENDO (proceso $pid): no se relanza. Sigue el seguimiento."
        seguir_y_controlar; exit $?
    fi
    otro="$otro    $pid: ${args:0:160}"$'\n'
done
if [ -n "$otro" ]; then
    echo "NO ARRANCA: hay otro proceso del pipeline corriendo (no es $MES en esta base):"
    printf '%s' "$otro"
    echo "No lanzar otro. Si es un mes de esta base, se sigue con ./clase_mes.sh <ese mes>$OPC"
    exit 1
fi
if pgrep -f multiprocessing > /dev/null 2>&1; then
    echo "NO ARRANCA: quedaron procesos hijos del pipeline (multiprocessing) sin el proceso principal:"
    pgrep -fa multiprocessing 2> /dev/null || pgrep -fl multiprocessing
    echo 'Cortarlos y mirar que no quede nada antes de volver a correr este comando:'
    echo '    pkill -f multiprocessing; sleep 2; pgrep -fa "churn_pipeline|multiprocessing" || echo "nada corriendo"'
    exit 1
fi

# 2. Los controles antes de copiar.
echo "--- controles antes de copiar"
$PY "$E33/antes_de_lanzar.py" --root "$ROOT" --mes "$MES" --archivo "$ARCHIVO" $RELANZAR
case $? in
    0) ;;
    3) controlar; exit $? ;;
    4) controlar
       echo "Si el control dice «relanzar» (y solo en ese caso): ./clase_mes.sh $MES $( [ "$ARCHIVO" = "$HOME/clase/$MES.csv" ] || printf '"%s" ' "$ARCHIVO")--relanzar$OPC"
       exit 1 ;;
    *) echo "No se copió nada a input/ y no se lanzó nada: el reloj del mes no arrancó."; exit 1 ;;
esac

# 3. Copiar a input/ y lanzar, suelto de la terminal.
DEST="$ROOT/input/$MES.csv"
mkdir -p "$ROOT/input"
if [ "$(ruta_real "$ARCHIVO")" = "$(ruta_real "$DEST")" ]; then
    echo "el archivo ya está en input/ con el nombre correcto: no se copia"
elif [ -n "$RELANZAR" ] && [ -f "$DEST" ] && cmp -s "$ARCHIVO" "$DEST"; then
    echo "relanzamiento con el mismo archivo del intento anterior: no se copia"
else
    [ -n "$RELANZAR" ] && [ -f "$DEST" ] && echo "OJO: el archivo es DISTINTO del intento anterior (si el mes ya se había cargado, procesar responde IngestionConflict)"
    cp "$ARCHIVO" "$DEST" || { echo "NO ARRANCA: falló la copia a $DEST"; exit 1; }
fi
if [ -n "$RELANZAR" ]; then
    hora=$(date +%H%M%S)
    for ext in json err; do
        [ -f "$ROOT/logs/procesar_$MES.$ext" ] && mv "$ROOT/logs/procesar_$MES.$ext" "$ROOT/logs/procesar_${MES}_$hora.$ext"
    done
fi
nohup setsid "$PY" -m churn_pipeline procesar "$DEST" --root "$ROOT" --config "$ROOT/workflow.json" > "$ROOT/logs/procesar_$MES.json" 2> "$ROOT/logs/procesar_$MES.err" < /dev/null &
echo "$(date +%T) LANZADO procesar $MES. Suelto de la terminal: si se corta el ssh o se aprieta Ctrl+C, el mes sigue."
echo "--- seguimiento (cada 20 s; Ctrl+C corta solo el seguimiento)"

# 4. Seguimiento y control.
seguir_y_controlar
