#!/bin/bash
# Etapa 16: rearma los dos modelos de config/e2e_trial.json desde el repo y runs/fuente_main.
#   tp_main_optuna27 (oficial)    tools/train_main_2019.py   20 semillas, unos 80 min en una c2d-highmem-8
#   control_sin90 (comparación)   tools/train_sin90_2019.py   3 semillas, unos 13 min
#   modelo_roturas (comparación desde la etapa 27)   tools/train_roturas_2019.py   3 semillas; rompe y arma
#                                 las columnas desde runs/banco_2019_csv (unos 25 min en total)
# Los nombres de los releases salen de config/e2e_trial.json. Los dos están en git, en
# artifacts/models/releases/ (etapa 20), donde los busca la configuración: en un clon del repo
# solo se verifican, en segundos. Si faltan, se entrenan ahí; si un release ya está completo,
# solo se verifica; si se cortó, sigue desde la última semilla guardada. Al final escribe
# experimentos/16_modelos_repo/resultados/modelos.json (huellas, meses, filas, tiempos, entorno).
#
# Uso, desde dmeyf2026/ (cualquier máquina con el .venv del repo y runs/fuente_main):
#   experimentos/16_modelos_repo/rearmar_modelos.sh
# Control de reproducción (opcional): con CONTROL=<carpeta del paquete sin90-estatico del banco>,
# entrena además control_sin90 con los meses del banco (201903-06) y compara archivo por archivo.
#   CONTROL=runs/refresco_2019_releases/sin90-estatico experimentos/16_modelos_repo/rearmar_modelos.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
PY=.venv/bin/python; E=experimentos/16_modelos_repo
FUENTE=${FUENTE:-runs/fuente_main}; DESTINO=${DESTINO:-artifacts/models/releases}
mkdir -p "$DESTINO" "$E/resultados"

# estrategia, herramienta, release y receta de cada modelo de la configuración de producción
MODELOS=$($PY - <<'EOF'
import json
from pathlib import Path
herramienta = {'tp_main_optuna27': 'tools/train_main_2019.py', 'control_sin90': 'tools/train_sin90_2019.py',
               'modelo_roturas': 'tools/train_roturas_2019.py'}   # etapa 27: pide runs/banco_2019_csv
cfg = json.loads(Path('config/e2e_trial.json').read_text(encoding='utf-8'))
for s in cfg['strategies']:
    if s['id'] not in herramienta:
        raise SystemExit(f'No hay herramienta para rearmar {s["id"]}: el pipeline no se puede rearmar desde el repo')
    print(s['id'], herramienta[s['id']], Path(s['release']).name, 'config/' + s['plan'])
EOF
)

while read -r estrategia herramienta release plan; do
    if [ -f "$DESTINO/$release/manifest.json" ]; then
        echo "$(date) $release ya está: solo se verifica"
    else
        echo "$(date) empieza $release ($estrategia) con $herramienta"
        inicio=$(date +%s)
        $PY "$herramienta" --source "$FUENTE" --plan "$plan" --output "$DESTINO/$release" --release-id "$release"
        echo "$(date) termina $release en $(( $(date +%s) - inicio )) s"
    fi
    $PY tools/model_release.py verify --release "$DESTINO/$release" --plan "$plan"
done <<< "$MODELOS"

if [ -n "${CONTROL:-}" ]; then
    REP="$DESTINO/../sin90_reproduccion_201903-06"
    echo "$(date) control: control_sin90 con 201903-06 contra $CONTROL"
    $PY tools/train_sin90_2019.py --source "$FUENTE" --plan config/features_paq_main.json --output "$REP" \
        --release-id sin90-reproduccion-201903-06 --meses 201903 201904 201905 201906
fi

$PY - "$DESTINO" "${CONTROL:-}" "$E/resultados/modelos.json" <<'EOF'
import hashlib, json, sys
from pathlib import Path
destino, control, salida = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
cfg = json.loads(Path('config/e2e_trial.json').read_text(encoding='utf-8'))
r = dict(que_es='Etapa 16: los modelos de config/e2e_trial.json, rearmados desde el repo y runs/fuente_main', modelos=[])
for s in cfg['strategies']:
    rel = destino / Path(s['release']).name
    m = json.loads((rel / 'manifest.json').read_text(encoding='utf-8'))
    r['modelos'].append(dict(estrategia=s['id'], release=m['release_id'], oficial=not s['comparison_only'],
        meses=m['training_months'], filas=m['training_rows'], semillas=m['seeds'], arboles=m['num_boost_round'],
        columnas_vacias=m.get('emptied_blocks'), entrenador=m.get('trainer', 'tools/train_main_2019.py'),
        entorno=m['environment'], sha256_manifest=sha(rel / 'manifest.json'),
        modelos={e['file']: dict(sha256=e['sha256'], segundos=e.get('seconds')) for e in m['models']}))
if control:
    rep = destino.parent / 'sin90_reproduccion_201903-06'
    a = {e['file']: e['sha256'] for e in json.loads((rep / 'manifest.json').read_text())['models']}
    b = {e['file']: e['sha256'] for e in json.loads((Path(control) / 'manifest.json').read_text())['models']}
    r['control_reproduccion'] = dict(contra=str(control), archivos_identicos={f: a[f] == b.get(f) for f in sorted(a)})
    print('control de reproducción:', r['control_reproduccion']['archivos_identicos'])
salida.write_text(json.dumps(r, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
for x in r['modelos']:
    print(f'{x["estrategia"]}: {x["release"]}, {len(x["semillas"])} semillas, {x["meses"][0]}-{x["meses"][-1]}, {x["filas"]} filas')
print('->', salida)
if control and not all(r['control_reproduccion']['archivos_identicos'].values()):
    sys.exit('El control de reproducción no dio archivos idénticos')
EOF
echo "$(date) MODELOS OK"
