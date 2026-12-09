#!/bin/bash
# Etapa 32: seguir un mes mientras `procesar` corre (procesar no escribe nada hasta el final).
# Cada 20 s: segundos desde que llegó el archivo a input/, los pasos que ya terminaron y el
# marcador de output/. Solo lee. Se corta con Ctrl+C sin afectar al proceso.
#
#   experimentos/32_simulacro/seguir_mes.sh <root> <mes>
set -uo pipefail
[ $# -eq 2 ] || { sed -n '2,6p' "$0"; exit 2; }
ROOT=${1%/} M=$2
llegada() { stat -c %Y "$ROOT/input/$M.csv" 2> /dev/null || stat -f %m "$ROOT/input/$M.csv"; }
paso() {   # el nombre que el pipeline le da a cada reporte, en palabras
    case "$1" in
        guard) echo guardia ;; missing) echo faltantes ;; refresh) echo reentrenamiento ;;
        provisional) echo respaldo ;; dashboards) echo tablero ;; closing*) echo cierre ;;
        failure) echo FALLA ;; *_scores) echo "puntajes ${1%_scores}" ;; *) echo "" ;;
    esac
}
sleep 3   # recién lanzado, el proceso puede no figurar todavía
while true; do
    corre=$(pgrep -f "churn_pipeline procesar" > /dev/null && echo sí || echo no)
    t=$(( $(date +%s) - $(llegada 2> /dev/null || date +%s) ))
    intento=$(ls -td "$ROOT"/reports/workflow/*/ 2> /dev/null | head -1)
    hechos=""
    # la carpeta del intento de este mes es posterior a la llegada del archivo; si no, es la del mes anterior
    if [ -n "$intento" ] && [ "$(stat -c %Y "$intento" 2> /dev/null || stat -f %m "$intento")" -ge "$(llegada 2> /dev/null || echo 0)" ]; then
        for f in $(ls -tr "$intento" 2> /dev/null); do p=$(paso "${f%.json}"); [ -n "$p" ] && hechos="$hechos $p,"; done
    fi
    marcador=$(grep -o '"state": "[A-Z_]*"' "$ROOT/output/churn_$M.provisorio.json" 2> /dev/null | cut -d'"' -f4)
    [ -f "$ROOT/output/churn_$M.ready.json" ] && marcador="PUBLICADO (.ready.json)"
    echo "$(date +%T)  ${t} s  corre: $corre  hecho:${hechos%,}  marcador: ${marcador:-ninguno}"
    if [ "$corre" = no ]; then
        if grep -q '"status": "TRIAL_COMPLETED"' "$ROOT/logs/procesar_$M.json" 2> /dev/null; then
            echo "procesar terminó bien. Ahora: controlar_mes.py"
        else
            echo "procesar terminó SIN PUBLICAR. Ahora: controlar_mes.py (dice qué hacer). Final de logs/procesar_$M.err:"
            tail -5 "$ROOT/logs/procesar_$M.err" 2> /dev/null
        fi
        exit 0
    fi
    sleep 20
done
