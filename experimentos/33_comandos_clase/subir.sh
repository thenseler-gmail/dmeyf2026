#!/bin/bash
# Etapa 33: sube el archivo de la cátedra a la VM, siempre como ~/clase/<mes>.csv, y lo verifica (en la Mac).
#
#   ./subir.sh <mes> <archivo>        por ejemplo: ./subir.sh 202007 "$HOME/Downloads/202007 (1).csv"
#
# Espera a que la VM responda, copia con scp y compara el sha256 de los dos lados.
# Subir todavía no cuenta en el tiempo del mes: el reloj arranca en la VM, con clase_mes.sh.
set -uo pipefail
VM=c2-integrar-guardia
ZONA=northamerica-northeast2-b
uso() { sed -n '2,7p' "$0"; exit 2; }
[ $# -eq 2 ] || uso
MES=$1 ARCHIVO=$2
if ! [[ "$MES" =~ ^20[0-9]{2}(0[1-9]|1[0-2])$ ]]; then
    echo "NO SE SUBIÓ: «${MES}» no es un mes (año y mes, por ejemplo 202007)"; exit 1
fi
[ -f "$ARCHIVO" ] || { echo "NO SE SUBIÓ: no está el archivo $ARCHIVO"; exit 1; }
[ -s "$ARCHIVO" ] || { echo "NO SE SUBIÓ: $ARCHIVO está vacío"; exit 1; }
local_sha=$(shasum -a 256 "$ARCHIVO" | cut -c1-64)
tam=$(( $(stat -f %z "$ARCHIVO") / 1024 / 1024 ))
echo "$(date +%T) subir $ARCHIVO ($tam MB, sha256 ${local_sha:0:8}) como ~/clase/$MES.csv"
until gcloud compute ssh "$VM" --zone="$ZONA" --command=true --ssh-flag="-o ConnectTimeout=5" > /dev/null 2>&1; do
    echo "$(date +%T) la VM todavía no responde…"; sleep 10
done
gcloud compute ssh "$VM" --zone="$ZONA" --command="mkdir -p ~/clase" || { echo "NO SE SUBIÓ: falló el ssh"; exit 1; }
gcloud compute scp "$ARCHIVO" "$VM":clase/"$MES".csv --zone="$ZONA" || { echo "NO SE SUBIÓ: falló el scp"; exit 1; }
remoto_sha=$(gcloud compute ssh "$VM" --zone="$ZONA" --command="sha256sum ~/clase/$MES.csv" 2> /dev/null | cut -c1-64)
if [ "$remoto_sha" = "$local_sha" ]; then
    echo "$(date +%T) SUBIDO Y VERIFICADO: ~/clase/$MES.csv en la VM ($tam MB, sha256 ${local_sha:0:8}). En la VM: ./clase_mes.sh $MES"
else
    echo "NO COINCIDE: el sha256 en la VM (${remoto_sha:0:8}) no es el de la Mac (${local_sha:0:8}). Volver a subir."; exit 1
fi
