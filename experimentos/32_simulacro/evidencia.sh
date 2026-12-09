#!/bin/bash
# Etapa 32: arma resultados_32.tar.zst con lo que vuelve a la Mac del simulacro: registros, controles,
# reportes de cada paso, tablero y recibos de cada copia runs/sim*, las huellas y los manifiestos.
# Nada con clientes: no van output/, input/, raw/ ni la base.
#
#   experimentos/32_simulacro/evidencia.sh          (en la VM, desde dmeyf2026/)
set -euo pipefail
cd "$(dirname "$0")/../.."
lista=$(mktemp)
{
    for d in runs/sim*/; do
        d=${d%/}
        [ -f "$d/workflow.json" ] || continue
        for sub in logs reports dashboards workflow.json; do [ -e "$d/$sub" ] && echo "$d/$sub"; done
        find "$d/artifacts/publications" -name receipt.json 2> /dev/null || true
        find "$d/output" -name '*.json' 2> /dev/null || true   # .ready.json y marcadores: sin clientes
    done
    [ -d runs/simulacro_control ] && echo runs/simulacro_control
    for m in runs/simulacro_csv/manifiesto.json runs/simulacro_csv_muestra/manifiesto.json; do [ -f "$m" ] && echo "$m"; done
    ls corrida_32*.log 2> /dev/null || true
} > "$lista"
tar -cf - -T "$lista" | zstd -q -T0 -3 > resultados_32.tar.zst
rm -f "$lista"
echo "evidencia: resultados_32.tar.zst ($(du -h resultados_32.tar.zst | cut -f1))"
