# Entrenar y desplegar un modelo nuevo

Hay dos operaciones diferentes: **entrenar offline** y **copiar un release verificado al entorno del pipeline**. El procesamiento mensual no entrena. Una instalación de pesos tampoco habilita envíos automáticamente.

## Release MAIN inicial

`main-opt27-2019-20261130-v1`: MAIN del commit original `4c661f51ddc0acecb428204cc7f26effea8f9d88`, trial 27, 451 árboles, 20 semillas originales de producción. Entrena sobre marzo–octubre de 2019: 1.037.551 filas y 1.653 features PAQ. Enero–diciembre de 2019 sirve para historia y reconstrucción del target; noviembre/diciembre no entra como filas de entrenamiento. No se usan datos de 2020.

Positivos: BAJA+1 y BAJA+2; peso 3 para BAJA+2 y 1 para el resto. El resultado es un **score binario ponderado**, no una probabilidad calibrada de BAJA+2. El ensemble promedia las salidas de las 20 semillas. No tiene cantidad fija de envíos ni política comercial implícita.

## 1. Preparar entrenamiento en Linux

Usar un checkout del proyecto fijado a un commit. Crear un entorno separado si no hay uno adecuado; los scripts no modifican el experimento original. Dependencias opcionales:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install '.[duckdb,training]'
```

Para reproducir o reanudar una corrida existente conservar exactamente sus versiones: quedan registradas en `training.json`. La primera corrida cloud utilizó Python 3.14.4, LightGBM 4.7.0, NumPy 2.4.3 y DuckDB 1.5.5 del entorno de experimentos existente, leído sin modificarlo. El runtime mensual del proyecto usa DuckDB 1.5.6; esto no constituye un ensayo de ese runtime en nube.

El exportador inicial recibe un `SOURCE` con:

```text
data/base_2019.parquet
exp/pipeline/bloques/filas.npz
exp/pipeline/bloques/{AC,CURADA,ACH_V,ACH_Q,ACH_T,ACH_Z,MVH,R}.{npy,json}
```

Son datos privados generados por el experimento original. El exportador **verifica** sus ocho huellas conocidas, dtype float32, filas/IDs, columnas y orden contra el plan SQL. Reconstruye las etiquetas con SQL a partir de la secuencia completa de clientes de 2019 y las compara. No abre arrays pickle. Un desacuerdo corta la ejecución. Si cambian las features, este exportador congelado deja de ser apropiado: hay que construir y probar una receta/exportador nuevos, conservando los anteriores.

Definir rutas absolutas propias del entorno:

```bash
export SOURCE="$HOME/optuna_paq_p3_20261113"
export JOB="$HOME/tp3_main_release_20261130"
export RELEASE_ID=main-opt27-2019-20261130-v1
mkdir -p "$JOB"
.venv/bin/python tools/train_main_2019.py \
  --source "$SOURCE" --plan config/features_paq_main.json \
  --output "$JOB/release" --release-id "$RELEASE_ID" --validate-only
```

`--validate-only` valida y escribe metadata/checkpoint sin entrenar. El `SOURCE` nunca se modifica. Se necesita memoria para la matriz y LightGBM; el primer entrenamiento usa una VM existente con 12 vCPU y 256 GB. No es un requisito mínimo medido para el pipeline mensual.

## 2. Entrenar, respaldar y apagar

Para una ejecución interactiva, usar el comando anterior sin `--validate-only`. Para una VM Spot, usar el supervisor. Confirmar previamente acceso al bucket privado, permiso `sudo -n shutdown`, disco persistente conservado y que no haya otros trabajos en esa VM.

```bash
export BACKUP_URI='gs://TU_BUCKET_PRIVADO/tp3/models/main-opt27-2019-20261130-v1'
sudo -n systemd-run --unit=tp3-main-safety-stop \
  --on-active=4h /sbin/shutdown -h now
sudo -n systemd-run --unit=tp3-main-training --uid="$(id -un)" \
  --property=WorkingDirectory="$PWD" \
  --setenv=PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:/snap/bin \
  "$PWD/.venv/bin/python" "$PWD/tools/cloud_train_main.py" \
  --source "$SOURCE" --plan config/features_paq_main.json \
  --output "$JOB/release" --release-id "$RELEASE_ID" \
  --backup-uri "$BACKUP_URI"

```

El servicio systemd mantiene la supervisión fuera de la sesión SSH. No usar dos unidades simultáneas para el mismo release. El supervisor copia checkpoints cada 30 segundos y hace respaldo final del log. Solicita apagado a los tres minutos de finalizar, también ante fallos. El timer de cuatro horas limita una ejecución bloqueada; no equivale a respaldo garantizado. Si un respaldo falla, recuperar desde el disco persistente. No borrar la VM ni el disco. Nunca usar un prefijo de otro experimento ni hacer públicos los archivos.

```bash
tail -n 10 "$JOB/training.log"
sudo -n journalctl -u tp3-main-training -n 10 --no-pager
cat "$JOB/release/state.json"
```

Cada semilla se guarda como `model_<seed>.txt` mediante reemplazo atómico. Se vuelve a cargar con LightGBM y se exige igualdad exacta de predicción sobre una muestra de entrenamiento, columnas correctas y 451 árboles. Es una prueba técnica de serialización: **no mide calidad fuera de muestra**. El `manifest.json` final aparece solo al completar las 20 semillas.

Para reanudar tras una interrupción, ejecutar el mismo comando, con los mismos archivos, versiones y `release-id`. Verifica todos los checkpoints antes de omitir semillas terminadas. No lanzar dos supervisores a la vez. Ante un cambio deliberado usar un ID nuevo; nunca editar checkpoints ni reemplazar un release instalado.

## 3. Verificar el paquete

Desde un checkout de este proyecto:

```bash
.venv/bin/python tools/model_release.py verify \
  --release "$JOB/release" --plan config/features_paq_main.json
```

Comprueba integridad SHA-256 de los pesos, metadata de entrenamiento, ensemble completo, período permitido, contrato de features y cabeceras nativas LightGBM. Las huellas detectan cambios accidentales; no reemplazan el control de acceso al origen. No cargar archivos de procedencia desconocida.

El release incluye `manifest.json` y 20 archivos nativos `.txt`. Conservar también `training.json`, `state.json`, logs y código/commit como evidencia de la corrida. No versionar estos productos en Git. Ningún archivo `.pkl` es necesario.

## 4. Instalar en el entorno del pipeline

Copiar el prefijo privado al servidor, fijando el mismo ID que se verificó:

```bash
export DOWNLOAD="$HOME/model_download/main-opt27-2019-20261130-v1"
export PIPE_ROOT="$HOME/churn_runtime"
gcloud storage rsync "$BACKUP_URI" "$DOWNLOAD" --recursive
.venv/bin/python tools/model_release.py install \
  --release "$DOWNLOAD" --root "$PIPE_ROOT" \
  --plan config/features_paq_main.json
```

Destino: `$PIPE_ROOT/artifacts/models/releases/<release-id>/`. Copia únicamente manifest y pesos a un staging, verifica la copia y publica por rename en el mismo filesystem. Repetir la instalación idéntica es idempotente; reutilizar un ID con contenido diferente falla. No se modifica DuckDB ni el catálogo SQL.

Guardar releases anteriores permite volver a seleccionar sus pesos cuando exista activación del scorer. Para cambiar features, primero incorporar una migración SQL nueva y su plan, pruebas de paridad y datos de historia necesarios; **no editar una migración ya aplicada**. Para cambiar parámetros/semillas/target, entrenar y registrar un ID nuevo con su contrato completo.

## 5. Activación y ensayo: siguiente paso del DAG

El instalador entrega `VERIFIED_NOT_ACTIVATED`. El consumidor inicial del nodo06 ya permite puntuar un release explícito desde DuckDB; valida nuevamente matriz y contrato. Falta probarlo con MAIN real completo y adaptar BASE_EQ. El `enabled=false` de los candidatos se conserva. No existe todavía un comando de activación del pipeline completo; no cambiar ese flag manualmente como sustituto.

Antes de activar una estrategia tendremos que resolver su política de `enviar`, semántica/calibración de `probabilidad`, comparación entre estrategias. La persistencia de scores ya se encadena automáticamente con puntuar; instalar009 antes de usarlo. Después corresponde el ensayo integrado enero–junio y medir los 15 minutos con volumen real. Tener pesos entrenados, hacer roundtrip o instalar archivos no acredita esos pasos ni la aceptación del TP.

El comando puntuar ya registra por mes ID del release, plan/hash, tiempos y errores para el dashboard de DS; ver NODO_06_SCORING.md para comandos y límites. No reentrenar al instalar ni al procesar un archivo mensual.

## Resultado de la primera corrida — 2026-11-30

Release MAIN completado:20/20pesos nativos,1.037.551filas201903–201910,1.653features,451árboles por modelo. Proceso cloud returncode0,20roundtrips exactos. Respaldo final descargado y verificado por SHA256; pesos118.629.319bytes. Manifest SHA256:325184af7e6260294731f9549ddf66080d9fb0fdcbbf10b013be9c88b3a8bcc1.

Instalado localmente en artifacts/models/releases/main-opt27-2019-20261130-v1, fuera de Git. NativeEnsemble cargó los20modelos reales y completó inferencia sobre dos filas sintéticas (NULL/ceros); no es evaluación de calidad ni ensayo mensual con datos reales. Sin activación de campañas ni cambio de políticas de envío. Respaldo en prefijo privado previamente autorizado; pesos y logs permanecen fuera del repositorio.
