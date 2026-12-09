#!/bin/bash
# Etapa 33: trae el tablero del mes desde la VM y lo abre (en la Mac).
#
#   ./tablero.sh <mes> [base]        base: por defecto runs/ensayo_2020 (la de la clase)
#
# Antes de traerlo controla que el último mes publicado en la VM sea <mes>: la carpeta dashboards/
# tiene siempre el último. Trae negocio.html y data_science.html a ~/tablero_clase/<mes>/ (con otra
# base, a ~/tablero_clase/<nombre de la base>/<mes>/) y los abre en el navegador: son archivos
# completos, sin servidor ni internet. A veces scp no muestra la barra de un archivo, pero lo copia.
set -uo pipefail
VM=c2-integrar-guardia
ZONA=northamerica-northeast2-b
REPO='~/TPs/competencia_2/dmeyf2026'
uso() { sed -n '2,9p' "$0"; exit 2; }
[ $# -ge 1 ] && [ $# -le 2 ] || uso
MES=$1 BASE=${2:-runs/ensayo_2020}
BASE=${BASE%/}
if ! [[ "$MES" =~ ^20[0-9]{2}(0[1-9]|1[0-2])$ ]]; then
    echo "NO SE TRAJO: «${MES}» no es un mes (año y mes, por ejemplo 202007)"; exit 1
fi
if [ "$BASE" = runs/ensayo_2020 ]; then DESTINO=~/tablero_clase/$MES; else DESTINO=~/tablero_clase/$(basename "$BASE")/$MES; fi
ultimo=$(gcloud compute ssh "$VM" --zone="$ZONA" --command="ls $REPO/$BASE/output/ | grep -E '^churn_[0-9]{6}\.ready\.json$' | sort | tail -1" 2> /dev/null | grep -oE '[0-9]{6}')
if [ -z "$ultimo" ]; then
    echo "NO SE TRAJO: no se pudo leer $BASE/output/ en la VM (¿VM prendida? ¿base correcta?)"; exit 1
fi
if [ "$ultimo" != "$MES" ]; then
    echo "NO SE TRAJO: el tablero de la VM es de $ultimo (el último mes publicado), no de $MES."
    echo "Si $MES todavía corre, esperar a que el control diga TODO OK."; exit 1
fi
mkdir -p "$DESTINO"
gcloud compute scp "$VM":"$REPO/$BASE/dashboards/negocio.html" "$VM":"$REPO/$BASE/dashboards/data_science.html" "$DESTINO/" --zone="$ZONA" \
    || { echo "NO SE TRAJO: falló el scp"; exit 1; }
open "$DESTINO/negocio.html" "$DESTINO/data_science.html"
echo "$(date +%T) TABLERO DE $MES abierto: $DESTINO/negocio.html y data_science.html"
