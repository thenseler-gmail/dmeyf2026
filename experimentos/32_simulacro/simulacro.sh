#!/bin/bash
# Etapa 32: la copia de una base para el simulacro del examen, y el control de que la base
# original no cambió. En la copia se procesan los meses a mano, con los comandos de la clase.
#
#   experimentos/32_simulacro/simulacro.sh copiar <base> <copia> <parametros.json>
#       guarda la huella de <base>, la copia a <copia> y escribe su workflow.json
#       (15_ensayo_2020/01_configurar.py: rutas absolutas y, con parametros_muestra.json, el tope de 420 s)
#   experimentos/32_simulacro/simulacro.sh comprobar <base> <copia>
#       compara la huella de <base> con la guardada al copiar: "base intacta" o corta con error
#
# Ejemplo (VM, desde dmeyf2026/):
#   experimentos/32_simulacro/simulacro.sh copiar runs/ensayo_2020 runs/simulacro experimentos/15_ensayo_2020/parametros.json
set -euo pipefail
cd "$(dirname "$0")/../.."
PY=.venv/bin/python; E=experimentos/15_ensayo_2020
CTRL=runs/simulacro_control
uso() { sed -n '2,12p' "$0"; exit 2; }
[ $# -ge 3 ] || uso
accion=$1 base=${2%/} copia=${3%/}
huella="$CTRL/huella_$(basename "$copia").json"

case "$accion" in
copiar)
    [ $# -eq 4 ] || uso
    parametros=$4
    [ -f "$base/state/churn.duckdb" ] || { echo "No hay una base en $base"; exit 1; }
    [ -e "$copia" ] && { echo "Ya existe $copia: borrarla a mano (por nombre) si se quiere empezar de nuevo"; exit 1; }
    necesita=$(( $(du -sk "$base" | cut -f1) + 4 * 1024 * 1024 ))
    libre=$(df -Pk . | awk 'NR == 2 {print $4}')
    if [ "$libre" -lt "$necesita" ]; then
        echo "SIN DISCO: hay $(( libre / 1024 / 1024 )) GB libres y la copia necesita $(( necesita / 1024 / 1024 )) GB"; exit 1
    fi
    mkdir -p "$CTRL"
    $PY $E/comun_ensayo.py --huella "$base" > "$huella"
    cp -a "$base" "$copia"
    ls "$copia"/output/*.provisorio.json > /dev/null 2>&1 && echo "OJO: la base tenía un mes a medio publicar (marcador .provisorio.json en output/)"
    $PY $E/01_configurar.py --parametros "$parametros" --root "$copia"
    mkdir -p "$copia/input" "$copia/logs"
    echo "copia lista: $copia ($(du -sh "$copia" | cut -f1)); huella de $base en $huella"
    echo "último mes publicado en la copia: $(ls "$copia"/output/churn_*.ready.json 2> /dev/null | sort | tail -1 | xargs -n1 basename 2> /dev/null || echo ninguno)"
    ;;
comprobar)
    [ -f "$huella" ] || { echo "No está $huella: la copia no se hizo con este script"; exit 1; }
    $PY $E/comun_ensayo.py --huella "$base" > "$huella.despues"
    if cmp -s "$huella" "$huella.despues"; then
        echo "base intacta: $base"
    else
        echo "LA BASE $base CAMBIÓ durante el simulacro"; exit 1
    fi
    ;;
*) uso ;;
esac
