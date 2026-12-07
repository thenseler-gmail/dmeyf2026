#!/bin/bash
# Etapa 21: el banco con la guardia y las familias (la columna que se movió sola en su familia
# se repara con el último valor sano), sobre los CSV sin reparar. Primero el escenario roto de
# la etapa 04, después el limpio. Es la misma corrida que la etapa 12 con un solo cambio:
# --familias. La comparación con la etapa 12 se hace después en la Mac (02_comparar.py), donde
# están las corridas de esa etapa. Apaga la VM al terminar, bien o mal.
# Se lanza desde dmeyf2026/ con: nohup setsid experimentos/21_familias_guardia/correr_vm.sh > corrida_21.log 2>&1 < /dev/null &
trap 'echo "$(date) apago la VM"; sudo poweroff' EXIT
set -euo pipefail
cd ~/TPs/competencia_2/dmeyf2026
PY=.venv/bin/python; B=experimentos/01_banco_2019; M=experimentos/04_meses_rotos
G=experimentos/12_integrar_guardia; E=experimentos/21_familias_guardia
export PYTHONPATH="$PWD/src"   # el código de este checkout, aunque el venv tenga instalado otro
paso() { echo "$(date) empieza: $*"; /usr/bin/time -v "$@"; echo "$(date) termina OK"; }

# 0. Lo que tiene que estar: el código de la etapa (subido con codigo_21.tar.zst, sin .git), los
#    datos del banco y lugar en disco.
grep -q 'FAMILY_ALARMS' src/churn_pipeline/guard.py || { echo "El código no es el de la etapa 21"; exit 1; }
$PY - <<'EOF' || { echo "Archivo de familias distinto del fijado en config/e2e_trial.json"; exit 1; }
import hashlib, json, sys
g = json.load(open('config/e2e_trial.json', encoding='utf-8'))['guard']
sys.exit(0 if hashlib.sha256(open('config/' + g['families'], 'rb').read()).hexdigest() == g['families_sha256'] else 1)
EOF
echo "código: guard.py $(sha256sum src/churn_pipeline/guard.py | cut -c1-12), familias $(sha256sum config/guard_families.json | cut -c1-12)"
for d in runs/fuente_main runs/banco_2019_csv runs/banco_2019_releases/banco-estatico-201903-06-v1 runs/refresco_2019_releases/sin90-estatico; do
    [ -e "$d" ] || { echo "Falta $d"; exit 1; }
done
LIBRE_GB=$(df -BG --output=avail . | tail -1 | tr -dc '0-9')
echo "disco libre: ${LIBRE_GB} GB"
[ "$LIBRE_GB" -ge 15 ] || { echo "Menos de 15 GB libres"; exit 1; }
for ESC in roto limpio; do
    [ ! -e runs/banco_2019_${ESC}_familias ] || { echo "Ya existe runs/banco_2019_${ESC}_familias: borrarla antes"; exit 1; }
done

# 1. Pruebas del repo (incluyen las de las familias): si alguna falla, la corrida corta acá.
paso $PY -B -m unittest discover -s tests
paso $PY -B -m unittest discover -s duckdb_tests
paso $PY -B -m unittest discover -s integration_tests

# 2. Los CSV rotos de la etapa 04 (los mismos de las etapas 05, 09 y 12) y, como control, los
#    rangos sin 201907 rehechos en la VM: las mismas filas y diferencias relativas < 1e-9 (la
#    correlación de DuckDB cambia en el último decimal entre ARM y x86; etapa 12).
paso $PY $M/01_romper_meses.py
paso $PY $G/01_rangos_201907.py --salida runs/rangos_sin_201907_vm.csv
$PY - runs/rangos_sin_201907_vm.csv $G/rangos_sin_201907.csv <<'EOF'
import csv, math, sys
leer = lambda p: {(r['columna'], r['distancia'], r['senal']): r for r in csv.DictReader(open(p, encoding='utf-8'))}
a, b = leer(sys.argv[1]), leer(sys.argv[2])
assert a.keys() == b.keys(), 'filas distintas'
def igual(x, y):
    return x == y or (x != '' and y != '' and math.isclose(float(x), float(y), rel_tol=1e-9, abs_tol=1e-12))
malos = [k for k in a if a[k]['n'] != b[k]['n'] or not all(igual(a[k][c], b[k][c]) for c in ('minimo', 'maximo'))]
print(f'rangos sin 201907: {len(malos)} filas fuera de tolerancia')
sys.exit(1 if malos else 0)
EOF

# 3. Un banco por escenario, igual que la etapa 12 más --familias: la guardia corre con las
#    familias en 201907 (al preparar la historia, con los rangos sin 201907) y en 201908-10.
for ESC in rota limpia; do
    P=$E/parametros_$ESC.json
    paso $PY $B/03_banco.py --parametros $P preparar --refresco --guardia --familias \
        --guardia-historia 201907 --rangos-historia $G/rangos_sin_201907.csv \
        --oficial runs/banco_2019_releases/banco-estatico-201903-06-v1 --control runs/refresco_2019_releases/sin90-estatico
    paso $PY $B/03_banco.py --parametros $P procesar 201908
    paso $PY $B/03_banco.py --parametros $P procesar 201909
    paso $PY $B/03_banco.py --parametros $P procesar 201910 --paralelo
    RT=runs/banco_2019_$( [ $ESC = rota ] && echo roto || echo limpio )_familias
    rm -rf $RT/state/matrices
    cp $RT/banco/preparado.json "$E/resultados/${ESC}_preparado.json"
    for f in $RT/banco/procesado_*.json; do cp "$f" "$E/resultados/${ESC}_$(basename "$f")"; done
done

# 4. Lo que vuelve a la Mac (la comparación con la etapa 12 corre allá: 02_comparar.py).
tar -cf - runs/banco_2019_roto_familias runs/banco_2019_limpio_familias $E/resultados | zstd -T0 -3 > resultados_21.tar.zst
echo "$(date) TODO OK"
