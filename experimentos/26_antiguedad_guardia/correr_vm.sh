#!/bin/bash
# Etapa 26: el banco con la guardia, las familias y el límite de antigüedad de la referencia
# (k de config/e2e_trial.json), sobre los CSV sin reparar. Primero el escenario roto de la etapa 04,
# después el limpio. Es la corrida de la etapa 21 con un solo cambio: --antiguedad. Corre con el
# tope de reentrenamiento de producción (700 s): desde la etapa 22 las columnas del mes se arman
# mientras se reentrena, y con el tope por defecto del banco (450 s) el reentrenamiento podría
# cortarse y mezclar el respaldo en la diferencia. La comparación con la etapa 21 se hace después
# en la Mac (02_comparar.py), donde están las corridas de esa etapa. Apaga la VM al terminar, bien o mal.
# Se lanza desde dmeyf2026/ con: nohup setsid experimentos/26_antiguedad_guardia/correr_vm.sh > corrida_26.log 2>&1 < /dev/null &
trap 'echo "$(date) apago la VM"; sudo poweroff' EXIT
set -euo pipefail
cd ~/TPs/competencia_2/dmeyf2026
PY=.venv/bin/python; B=experimentos/01_banco_2019; M=experimentos/04_meses_rotos
G=experimentos/12_integrar_guardia; E=experimentos/26_antiguedad_guardia
TOPE=700
export PYTHONPATH="$PWD/src"   # el código de este checkout, aunque el venv tenga instalado otro
paso() { echo "$(date) empieza: $*"; /usr/bin/time -v "$@"; echo "$(date) termina OK"; }

# 0. Lo que tiene que estar: el código de la etapa (subido con codigo_26.tar.zst, sin .git), los
#    datos del banco y lugar en disco.
grep -q 'guard_accepted' src/churn_pipeline/guard.py || { echo "El código no es el de la etapa 26"; exit 1; }
$PY - <<'EOF' || { echo "Familias distintas de las fijadas o sin max_reference_age en config/e2e_trial.json"; exit 1; }
import hashlib, json, sys
g = json.load(open('config/e2e_trial.json', encoding='utf-8'))['guard']
ok = hashlib.sha256(open('config/' + g['families'], 'rb').read()).hexdigest() == g['families_sha256']
print(f"k = {g.get('max_reference_age')}")
sys.exit(0 if ok and g.get('max_reference_age') == 2 else 1)
EOF
echo "código: guard.py $(sha256sum src/churn_pipeline/guard.py | cut -c1-12), familias $(sha256sum config/guard_families.json | cut -c1-12)"
for d in runs/fuente_main runs/banco_2019_csv runs/banco_2019_releases/banco-estatico-201903-06-v1 runs/refresco_2019_releases/sin90-estatico; do
    [ -e "$d" ] || { echo "Falta $d"; exit 1; }
done
LIBRE_GB=$(df -BG --output=avail . | tail -1 | tr -dc '0-9')
echo "disco libre: ${LIBRE_GB} GB"
[ "$LIBRE_GB" -ge 15 ] || { echo "Menos de 15 GB libres"; exit 1; }
for ESC in roto limpio; do
    [ ! -e runs/banco_2019_${ESC}_antiguedad ] || { echo "Ya existe runs/banco_2019_${ESC}_antiguedad: borrarla antes"; exit 1; }
done

# 1. Pruebas del repo (incluyen las del límite): si alguna falla, la corrida corta acá.
paso $PY -B -m unittest discover -s tests
paso $PY -B -m unittest discover -s duckdb_tests
paso $PY -B -m unittest discover -s integration_tests

# 2. Los CSV rotos de la etapa 04 (los mismos de las etapas 05 a 21) y, como control, los rangos
#    sin 201907 rehechos en la VM: las mismas filas y diferencias relativas < 1e-9 (la correlación
#    de DuckDB cambia en el último decimal entre ARM y x86; etapa 12).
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

# 3. Un banco por escenario, igual que la etapa 21 más --antiguedad y el tope de producción.
for ESC in rota limpia; do
    P=$E/parametros_$ESC.json
    paso $PY $B/03_banco.py --parametros $P preparar --refresco --tope-refresco $TOPE --guardia --familias --antiguedad \
        --guardia-historia 201907 --rangos-historia $G/rangos_sin_201907.csv \
        --oficial runs/banco_2019_releases/banco-estatico-201903-06-v1 --control runs/refresco_2019_releases/sin90-estatico
    paso $PY $B/03_banco.py --parametros $P procesar 201908
    paso $PY $B/03_banco.py --parametros $P procesar 201909
    paso $PY $B/03_banco.py --parametros $P procesar 201910 --paralelo
    RT=runs/banco_2019_$( [ $ESC = rota ] && echo roto || echo limpio )_antiguedad
    rm -rf $RT/state/matrices
    cp $RT/banco/preparado.json "$E/resultados/${ESC}_preparado.json"
    for f in $RT/banco/procesado_*.json; do cp "$f" "$E/resultados/${ESC}_$(basename "$f")"; done
done

# 4. Lo que vuelve a la Mac (la comparación con la etapa 21 corre allá: 02_comparar.py).
tar -cf - runs/banco_2019_roto_antiguedad runs/banco_2019_limpio_antiguedad $E/resultados | zstd -T0 -3 > resultados_26.tar.zst
echo "$(date) TODO OK"
