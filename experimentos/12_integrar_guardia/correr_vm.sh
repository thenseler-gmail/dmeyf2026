#!/bin/bash
# Etapa 12: el banco con la guardia integrada al pipeline, sobre los CSV sin reparar.
# Tiene que dar exactamente lo mismo que las corridas de la etapa 09 (CSV reparados por
# su script). Primero el escenario roto de la etapa 04, después el limpio. Apaga la VM al
# terminar, bien o mal.
# Se lanza desde dmeyf2026/ con: nohup setsid experimentos/12_integrar_guardia/correr_vm.sh > corrida_12.log 2>&1 < /dev/null &
trap 'echo "$(date) apago la VM"; sudo poweroff' EXIT
set -euo pipefail
cd ~/TPs/competencia_2/dmeyf2026
PY=.venv/bin/python; B=experimentos/01_banco_2019; M=experimentos/04_meses_rotos; E=experimentos/12_integrar_guardia
paso() { echo "$(date) empieza: $*"; /usr/bin/time -v "$@"; echo "$(date) termina OK"; }

# 1. Pruebas del repo (incluye las de la guardia): si alguna falla, la corrida corta acá.
paso $PY -B -m unittest discover -s tests
paso $PY -B -m unittest discover -s duckdb_tests
paso $PY -B -m unittest discover -s integration_tests

# 2. Los CSV rotos de la etapa 04 (los mismos de las etapas 05 y 09) y, como control, los
#    rangos sin 201907 rehechos en la VM: tienen que coincidir con los del repo. No byte a
#    byte: la correlación de DuckDB cambia en el último decimal entre la Mac (ARM) y la VM
#    (x86). Se exigen las mismas filas y los mismos valores con diferencia relativa < 1e-9.
paso $PY $M/01_romper_meses.py
paso $PY $E/01_rangos_201907.py --salida runs/rangos_sin_201907_vm.csv
$PY - runs/rangos_sin_201907_vm.csv $E/rangos_sin_201907.csv <<'EOF'
import csv, math, sys
leer = lambda p: {(r['columna'], r['distancia'], r['senal']): r for r in csv.DictReader(open(p, encoding='utf-8'))}
a, b = leer(sys.argv[1]), leer(sys.argv[2])
assert a.keys() == b.keys(), 'filas distintas'
def igual(x, y):
    return x == y or (x != '' and y != '' and math.isclose(float(x), float(y), rel_tol=1e-9, abs_tol=1e-12))
malos = [k for k in a if a[k]['n'] != b[k]['n'] or not all(igual(a[k][c], b[k][c]) for c in ('minimo', 'maximo'))]
dif = [k for k in a if a[k] != b[k]]
print(f'rangos sin 201907: {len(dif)} filas difieren en el último decimal, {len(malos)} fuera de tolerancia')
sys.exit(1 if malos else 0)
EOF

# 3. Un banco por escenario, igual que la etapa 09, con los CSV sin reparar y la guardia:
#    --guardia (nodo en 201908-10) y --guardia-historia 201907 (al preparar la historia).
for ESC in rota limpia; do
    P=$E/parametros_$ESC.json
    paso $PY $B/03_banco.py --parametros $P preparar --refresco --guardia \
        --guardia-historia 201907 --rangos-historia $E/rangos_sin_201907.csv \
        --oficial runs/banco_2019_releases/banco-estatico-201903-06-v1 --control runs/refresco_2019_releases/sin90-estatico
    paso $PY $B/03_banco.py --parametros $P procesar 201908
    paso $PY $B/03_banco.py --parametros $P procesar 201909
    paso $PY $B/03_banco.py --parametros $P procesar 201910 --paralelo
    RT=runs/banco_2019_$( [ $ESC = rota ] && echo roto || echo limpio )_guardia
    rm -rf $RT/state/matrices
    cp $RT/banco/preparado.json "$E/resultados/${ESC}_preparado.json"
    for f in $RT/banco/procesado_*.json; do cp "$f" "$E/resultados/${ESC}_$(basename "$f")"; done
done

# 4. Contra la etapa 09: mismas reparaciones, y la misma ganancia, envíos y AUC por mes en las dos estrategias.
paso $PY $E/03_comparar.py

# 5. Lo que vuelve a la Mac.
tar -cf - runs/banco_2019_roto_guardia runs/banco_2019_limpio_guardia $E/resultados | zstd -T0 -3 > resultados_12.tar.zst
echo "$(date) TODO OK"
