#!/bin/bash
# Etapa 27 en la VM (c2d-highmem-8): el modelo de comparación entrenado con columnas rotas a propósito.
#   0. Controles de entrada (código, datos, disco, Quarto) y las tres suites del repo.
#   1. control: con los CSV limpios, el camino nuevo (CSV -> base -> columnas del pipeline -> entrenador)
#      tiene que dar las columnas de los bloques de MAIN y los mismos modelos que sin90-estatico, el
#      paquete de comparación del banco. Si no, corta: la medición no compararía lo mismo.
#   2. Los dos modelos del banco (201903-06): sin solapamiento (número oficial) y libre (cota alta).
#   3. El modelo de producción (201903-10) en artifacts/models/releases/, verificado.
#   4. El 202007 sintético sobre copias de la base de junio del ensayo (etapa 15): `hoy` con
#      control_sin90 y `nuevo` con modelo_roturas. La oficial tiene que salir idéntica byte a byte y
#      el mes dentro de los 900 s (04_identidad.py).
# La medición de la ganancia (03_medir.py) corre después en la Mac, con las corridas del banco de la
# etapa 26 que están allá: este guion devuelve los dos modelos del banco.
# Cada juego borra su base y sus columnas al terminar (unos 9 GB el de producción). Al final arma
# resultados_27.tar.zst (modelos, resultados y logs; sin datos de clientes) y apaga la VM, bien o mal
# (SIN_APAGAR=1 para no apagarla).
#
# Se lanza desde dmeyf2026/ con:
#   nohup setsid experimentos/27_modelo_roturas/correr_vm.sh > corrida_27.log 2>&1 < /dev/null &
set -euo pipefail
cd "$(dirname "$0")/../.."
PY=.venv/bin/python; E=experimentos/27_modelo_roturas; W=runs/27_roturas; REL=$W/releases
PLAN=config/features_paq_main.json; PROD=roturas-estatico-201903-10-v1
BASE=runs/ensayo_2020; SINT=runs/ensayo_2020_csv/sintetico/202007.csv; SIN90_BANCO=runs/refresco_2019_releases/sin90-estatico
export PYTHONPATH="$PWD/src"   # el código de este checkout, aunque el venv tenga instalado otro
paso() { echo "$(date) empieza: $*"; /usr/bin/time -v "$@"; echo "$(date) termina OK"; }
final() {
    local codigo=$?
    set +e
    echo "$(date) fin del guion (código $codigo)"
    lista=("$E/resultados")
    for d in $REL/* artifacts/models/releases/$PROD; do [ -f "$d/manifest.json" ] && lista+=("$d"); done
    for d in runs/c27_hoy runs/c27_nuevo; do
        for sub in logs reports workflow.json; do [ -e "$d/$sub" ] && lista+=("$d/$sub"); done
    done
    for d in $W/*; do for f in manifiesto_roturas.json columnas.json; do [ -f "$d/$f" ] && lista+=("$d/$f"); done; done
    for l in corrida_27*.log; do [ -f "$l" ] && lista+=("$l"); done
    tar -cf - "${lista[@]}" | zstd -q -T0 -3 > resultados_27.tar.zst && echo "$(date) evidencia: resultados_27.tar.zst"
    [ -z "${SIN_APAGAR:-}" ] && { echo "$(date) apago la VM"; sudo poweroff; }
}
trap final EXIT

# 0. Lo que tiene que estar.
grep -q '"modelo_roturas"' config/e2e_trial.json || { echo "El código no es el de la etapa 27"; exit 1; }
for d in runs/fuente_main runs/banco_2019_csv $SIN90_BANCO "$BASE/state/churn.duckdb" "$SINT"; do
    [ -e "$d" ] || { echo "Falta $d"; exit 1; }
done
command -v quarto > /dev/null || { echo "Falta Quarto: sin Quarto el mes termina en error"; exit 1; }
[ ! -e "$W" ] || { echo "Ya existe $W: borrarla antes (rm -rf $W)"; exit 1; }
[ ! -e "artifacts/models/releases/$PROD" ] || { echo "Ya existe artifacts/models/releases/$PROD: borrarla antes"; exit 1; }
LIBRE_GB=$(df -BG --output=avail . | tail -1 | tr -dc '0-9')
echo "disco libre: ${LIBRE_GB} GB; base de junio: $(du -sh $BASE | cut -f1)"
[ "$LIBRE_GB" -ge 25 ] || { echo "Menos de 25 GB libres"; exit 1; }
mkdir -p "$E/resultados" "$REL"
for s in tests duckdb_tests integration_tests; do paso $PY -B -m unittest discover -s $s; done

juego() {   # $1 juego, $2 carpeta del release, $3 release-id, $4 estrategia
    [ "$1" = control ] || paso $PY $E/01_romper_entrenamiento.py --juego "$1"
    paso $PY $E/02_armar_columnas.py --juego "$1"
    paso $PY tools/train_roturas_2019.py --source runs/fuente_main --plan $PLAN --output "$2" --release-id "$3" \
        --juego "$1" --estrategia "$4"
    $PY tools/model_release.py verify --release "$2" --plan $PLAN
    rm -rf "$W/$1/runtime" "$W/$1/csv"   # base, columnas y CSV rotos: ya no hacen falta (los rearma el manifiesto)
}

# 1. Control del camino nuevo, con los CSV limpios.
juego control $REL/roturas-control-201903-06-v1 roturas-control-201903-06-v1 control_sin90
$PY - $REL/roturas-control-201903-06-v1 $SIN90_BANCO $E/resultados/control_modelo.json <<'EOF'
import json, sys
a, b = (json.load(open(f'{d}/manifest.json')) for d in sys.argv[1:3])
salida = sys.argv[3]
ha, hb = {e['seed']: e['sha256'] for e in a['models']}, {e['seed']: e['sha256'] for e in b['models']}
r = dict(que_es='Etapa 27: con los CSV limpios, el camino nuevo da los mismos modelos que sin90-estatico (paquete del banco)',
         nuevo=a['release_id'], banco=b['release_id'], mismos_meses=a['training_months'] == b['training_months'],
         semillas={str(s): dict(nuevo=ha.get(s), banco=hb.get(s), identico=ha.get(s) == hb.get(s)) for s in sorted(hb)})
r['ok'] = r['mismos_meses'] and ha.keys() == hb.keys() and all(v['identico'] for v in r['semillas'].values())
open(salida, 'w').write(json.dumps(r, indent=2, ensure_ascii=False) + '\n')
print('control del modelo:', 'idéntico a sin90-estatico' if r['ok'] else 'DISTINTO', {s: v['identico'] for s, v in r['semillas'].items()})
sys.exit(0 if r['ok'] else 1)
EOF

# 2. Los dos modelos del banco.
juego banco_sin_solapamiento $REL/roturas-banco-sinsolap-201903-06-v1 roturas-banco-sinsolap-201903-06-v1 modelo_roturas
juego banco_libre $REL/roturas-banco-libre-201903-06-v1 roturas-banco-libre-201903-06-v1 modelo_roturas

# 3. El modelo de producción.
juego produccion artifacts/models/releases/$PROD $PROD modelo_roturas

# 4. El 202007 sintético: la oficial idéntica y el tiempo del mes.
sintetico() {   # $1 nombre, $2 comparación (sin90 | roturas)
    local RT=runs/c27_$1
    rm -rf "$RT"; cp -a "$BASE" "$RT"
    $PY $E/04_identidad.py --preparar "$RT" --comparacion "$2"
    echo "$(date) empieza 202007 ($1)"
    /usr/bin/time -v -o "$RT/logs/tiempo_202007.txt" $PY -m churn_pipeline procesar "$SINT" --root "$RT" \
        --config "$RT/workflow.json" > "$RT/logs/procesar_202007.json"
    grep -E "Elapsed|Maximum resident" "$RT/logs/tiempo_202007.txt"
    rm -rf "$RT/state" "$RT/output"   # la base y los CSV para marketing de la copia no viajan
}
sintetico hoy sin90
sintetico nuevo roturas
$PY $E/04_identidad.py --base runs/c27_hoy --nuevo runs/c27_nuevo --meses 202007 --salida $E/resultados/sintetico_vm.json \
    || echo "NO CUMPLE el criterio (ver $E/resultados/sintetico_vm.json)"
echo "$(date) TODO TERMINADO (leer los ok de cada control)"
