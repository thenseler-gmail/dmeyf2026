# Guía de instalación en Google Cloud

4/12, ajuste visual v8: regenerar Quarto para nodos compactos y color verde claro en estados sin registro (etiqueta y estado técnico conservados). Mismas dependencias/comandos/tablas. Render y JS locales aprobados, sin instalación cloud; revisión en 127.0.0.1:8773.

4/12, REP-06: el builder Quarto incluye tools/quarto_maintenance.js; distribuirlo junto con tools/build_quarto_dashboards.py y templates/quarto. No agrega dependencias, comandos ni tablas. El DAG colorea únicamente evidencia del HTML agregado; pasos no instrumentados aparecen sin registro. Verificación local v7 con Quarto y pruebas JS; no se desplegó ni validó este cambio en VM. Snapshot servido en 127.0.0.1:8772.

Actualización local 4/12: Quarto opcional genera Negocio y Mantenimiento (data_science.html), con filtros superiores. Mantenimiento incluye alertas sin gráficos; warnings.html es redirección compatible. Mismo comando de generación, sin dependencias nuevas. El pipeline Python sigue publicando sus tres archivos; no se instaló ni activó esta presentación en nube. Snapshot de revisión v6 servido localmente en 127.0.0.1:8771.

> **Estado vigente — 1/12/2026:** Guía vigente de instalación completa: [VM propia](GUIA_INSTALACION_VM.md). Este archivo conserva el desarrollo por etapas, incluidos comandos del prototipo SQLite; para instalar hoy seguir el recorrido nuevo sin mezclar motores.

> Actualización 2026-11-29: DuckDB es el motor elegido por Tomás y ya está disponible en la CLI con `--engine duckdb`. Ver [instalación DuckDB y rutinas SQL](INSTALACION_DUCKDB.md). Las instrucciones SQLite de este documento describen el prototipo anterior; no se aplican a DuckDB. Instalación en nube pendiente.

Versión inicial: 2026-11-29. **Procedimiento preparado, aún no ejecutado ni aceptado en Google Cloud.** Se mantendrá actualizado al agregar cada nodo.

Referencia histórica SQLite de las secciones siguientes: recepción, validación, ingesta (01–03) y primera parte B0 de features (04). No instala modelos privados ni genera campañas o dashboards. Versión de referencia de ese prototipo: `8342379d76ff36c23df01f38e88494feaa8105f2`. Para instalar el motor elegido usar la guía DuckDB enlazada arriba y un commit actual revisado; ningún ensayo local certifica el entorno de nube.

## 1. Completar antes de instalar

| Dato | Valor a completar |
|---|---|
| Proyecto GCP con facturación | PENDIENTE |
| Zona | PENDIENTE; us-central1-a es solo el ejemplo de Clara |
| VM y disco | PENDIENTE; dimensionar con mediciones |
| Operador del sistema | PENDIENTE |
| Integrantes con acceso | PENDIENTE |
| Destino privado de backups fuera de la VM | PENDIENTE |
| Presupuesto y responsable | PENDIENTE |
| Fecha y responsable de aceptación | PENDIENTE |

Propuesta para ensayo: Linux x86_64, Ubuntu 24.04 LTS y Python 3.12 provisto por la distribución. La versión patch y SQLite se registran al instalar; todavía no están congeladas ni probadas en esta VM. El paquete admite Python >=3.11 y no tiene dependencias de ejecución externas en los nodos actuales. Los futuros modelos podrán cambiar esos requisitos.

## 2. Crear o seleccionar la VM

Desde consola GCP o Google Cloud CLI del operador, seleccionar el proyecto autorizado. No usar los datos de ejemplo como destino real.

Se puede reutilizar el plan de Clara desde un checkout local del repo:

```powershell
python referencias/clara_v1/repositorio/cloud/gcp.py --project ID_REAL_DEL_PROYECTO --zone ZONA_ELEGIDA
```

Sin --apply imprime el plan. Revisar máquina, red, disco y permisos. La referencia propone e2-standard-8, 32 GiB y 80 GB: **es una referencia sin benchmark del pipeline nuevo**, no un mínimo demostrado. Agregar --apply crea recursos facturables y usa nombres fijos; no reejecutarlo sobre recursos existentes ni reutilizarlo si el plan no corresponde al proyecto. También se puede crear la VM manualmente siguiendo [la documentación de Compute Engine](https://docs.cloud.google.com/compute/docs/instances/create-start-instance).

No ejecutar cloud/instalar.sh de la referencia para instalar nuestro proyecto: corresponde a otra entrega, otro Python y activos privados que no estamos incorporando.

Conservar disco al eliminar VM, definir acceso por IAP/OS Login y mantener cerrados los puertos públicos que no se usen. Una VM sin IP externa necesita una salida de red configurada para descargar GitHub y paquetes; IAP no proporciona esa salida. La referencia de Clara incluye IP externa para descargas.

El administrador asigna acceso individual; IAM no concede automáticamente permisos sobre los directorios Linux del operador. Ver [OS Login](https://docs.cloud.google.com/compute/docs/oslogin/set-up-oslogin) e [IAP](https://docs.cloud.google.com/iap/docs/using-tcp-forwarding). Para una instancia compartida, acordar usuario/grupo operativo y permisos antes de usar datos reales; no compartir claves personales.

## 3. Conectarse

En la computadora del operador o Cloud Shell, con gcloud autenticado:

```sh
gcloud compute ssh NOMBRE_VM --project=ID_REAL_DEL_PROYECTO --zone=ZONA_ELEGIDA --tunnel-through-iap
```

No se abre un servidor web para ejecutar la CLI. [Referencia del comando SSH](https://docs.cloud.google.com/sdk/gcloud/reference/compute/ssh).

**Los bloques siguientes, salvo cuando se indica lo contrario, corren en Bash dentro de la VM.** Mantener las variables en esa sesión; volver a definirlas al reconectarse.

## 4. Preparar Linux y carpetas

```bash
set -euo pipefail
sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pip git ca-certificates tmux
python3 --version
python3 -c 'import sys, sqlite3; print(sys.version); print("SQLite", sqlite3.sqlite_version); assert sys.version_info >= (3, 11)'

umask 077
sudo install -d -m 0750 -o "$(id -un)" -g "$(id -gn)" /srv/churn
mkdir -p /srv/churn/ensayo /srv/churn/backups /srv/churn/evidencia

export CHURN_CODE="$HOME/churn-code"
export CHURN_DATA="/srv/churn/ensayo"
export CHURN_COMMIT="8342379d76ff36c23df01f38e88494feaa8105f2"
```

Estas carpetas estarán en el disco persistente de la VM; no en /tmp. Si el equipo usa un disco de datos adicional, debe estar montado antes de preparar /srv/churn. En ese caso verificar el montaje tras reiniciar. Código y operación se separan por directorios; esta guía no crea automáticamente un segundo disco.

Se inicia en **ensayo**, sin crear ni reutilizar una producción existente. Directorios preparados no equivalen a una base creada o datos cargados.

## 5. Instalar una versión identificada

Para la primera instalación, CHURN_CODE debe ser una carpeta nueva:

```bash
test ! -e "$CHURN_CODE"
git clone --single-branch --branch tp3-pipeline https://github.com/thenseler-gmail/dmeyf2026.git "$CHURN_CODE"
cd "$CHURN_CODE"
git checkout --detach "$CHURN_COMMIT"
test "$(git rev-parse HEAD)" = "$CHURN_COMMIT"
python3 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/python -m pip check
.venv/bin/churn-pipeline --help
.venv/bin/churn-pipeline cargar --help
.venv/bin/python tools/check_installed_sql.py
```

Si test indica carpeta existente, detener ese bloque y revisar la instalación; no clonar encima. No mover el venv de Windows a Linux. Si GitHub pasa a privado, configurar acceso individual mediante el mecanismo autorizado; no colocar tokens en comandos o archivos del repo.

La instalación actual puede descargar dependencias de construcción de setuptools. No constituye todavía un entorno offline con hashes fijados. Registrar las versiones instaladas y congelar el entorno completo antes de aceptación con modelos.

Guardar evidencia, sin incluir secretos:

```bash
CHURN_STAMP=$(date -u +%Y%m%dT%H%M%SZ)
{
  date -u
  git rev-parse HEAD
  .venv/bin/python --version
  .venv/bin/python -c 'import sqlite3; print("SQLite", sqlite3.sqlite_version)'
  .venv/bin/python -m pip freeze --all
  sha256sum config/validation.json
} > "/srv/churn/evidencia/instalacion-$CHURN_STAMP.txt"
```

## 6. Ejecutar pruebas en destino

```bash
cd "$CHURN_CODE"
set -o pipefail
.venv/bin/python -B -m unittest discover -s tests -v 2>&1 | tee "/srv/churn/evidencia/unitarios-$CHURN_STAMP.log"
.venv/bin/python -B -m unittest discover -s integration_tests -v 2>&1 | tee "/srv/churn/evidencia/integracion-$CHURN_STAMP.log"
```

Como el paquete está instalado en el venv, no hace falta PYTHONPATH. Revisar el código de salida de cada comando y detenerse si falla. Con el commit indicado se esperan 111 unitarios y 12 de integración. Conservar logs y versión. La aceptación de los meses reales es una etapa posterior, no está demostrada por estas pruebas sintéticas.

## 7. Crear la base vacía explícitamente

Este paso inicializa tablas sin inventar datos ni procesar un mes. Ejecutar solo para la nueva instancia de ensayo, con el contrato del código instalado:

```bash
cd "$CHURN_CODE"
mkdir -p "$CHURN_DATA/inbox" "$CHURN_DATA/input" "$CHURN_DATA/raw" "$CHURN_DATA/state" "$CHURN_DATA/reports"
.venv/bin/python - "$CHURN_DATA" "$CHURN_CODE/config/validation.json" <<'PY'
from pathlib import Path
import sys
from churn_pipeline.reception import SQLiteRegistry
from churn_pipeline.validation import load_schema
from churn_pipeline.ingestion import SQLiteIngestor

root, schema_path = map(Path, sys.argv[1:])
db_path = root / "state" / "registry.sqlite3"
if db_path.exists():
    raise SystemExit("La base ya existe; revisar la instancia antes de inicializar")
registry = SQLiteRegistry(db_path)
SQLiteIngestor(registry.path, load_schema(schema_path))
print("Base vacía creada:", db_path)
PY
```

Ubicación de la base: `/srv/churn/ensayo/state/registry.sqlite3`. Incluye attempts, publications, ingestion_schema, ingestions y clientes_mes. SQLite no necesita un servidor independiente; [referencia de Python/SQLite](https://docs.python.org/3.12/library/sqlite3.html).

## 8. Transferir y cargar un mes

En la computadora que tiene el CSV, subirlo a inbox, fuera de input. El usuario SSH debe poder escribir en la carpeta preparada:

```sh
gcloud compute scp 202001.csv NOMBRE_VM:/srv/churn/ensayo/inbox/202001.csv --project=ID_REAL_DEL_PROYECTO --zone=ZONA_ELEGIDA --tunnel-through-iap
```

[Referencia de transferencia SCP](https://docs.cloud.google.com/sdk/gcloud/reference/compute/scp). Esperar a que finalice la transferencia antes de ejecutar carga.

En la VM:

```bash
export CHURN_CODE="$HOME/churn-code"
export CHURN_DATA="/srv/churn/ensayo"
cd "$CHURN_CODE"
.venv/bin/churn-pipeline cargar "$CHURN_DATA/inbox/202001.csv" --root "$CHURN_DATA" --schema "$CHURN_CODE/config/validation.json"
```

Se conserva original y validación por intento y se carga clientes_mes. INGESTED no es PUBLISHED. Si la entrada es inválida, no se cargan filas; revisar el JSON y el reporte del intento. Si antes se usó solo recibir, puede quedar RECEIVED inconcluso: no borrar estado para eludir la reconciliación.

Un reintento idéntico de carga completa, con el mismo código/configuración, devuelve ALREADY_INGESTED. Otra entrada, metadatos o versión para un mes cargado bloquea; la corrección versionada sigue por definir.

Todavía no se genera churn_yyyymm.csv ni dashboards. No declarar cumplimiento de 15 minutos de extremo a extremo por completar este comando.

## 8 bis. Historia inicial y features B0

El plan B0 actual tiene 634 columnas y necesita dos meses previos. Para enero2020 cargar 201911 y 201912 sin target; no se eliminan clases automáticamente. Preparar esos archivos desde una fuente autorizada y conservar su procedencia. El bootstrap de PAQ será distinto y todavía no está resuelto.

Desde la computadora que tiene los archivos:

```sh
gcloud compute scp 201911.csv 201912.csv NOMBRE_VM:/srv/churn/ensayo/inbox/ --project=ID_REAL_DEL_PROYECTO --zone=ZONA_ELEGIDA --tunnel-through-iap
```

En la VM, con la versión de código indicada por esta guía:

```bash
cd "$CHURN_CODE"
for CHURN_MONTH in 201911 201912; do
  .venv/bin/churn-pipeline cargar "$CHURN_DATA/inbox/$CHURN_MONTH.csv" --root "$CHURN_DATA" --schema "$CHURN_CODE/config/validation.json"
done
.venv/bin/churn-pipeline features 202001 --root "$CHURN_DATA" --plan "$CHURN_CODE/config/features_b0.json"
```

El mes actual debe estar cargado también. Por defecto falta de historia devuelve código7; no usar --allow-missing-history como sustituto de bootstrap para aceptar modelos. Puede usarse explícitamente en ensayo y quedará registrado como historia parcial. Clientes nuevos pueden tener lags nulos aun con los meses completos.

Sin --export-csv solo se guarda resumen en reports/features. Con esa opción se exporta la matriz a artifacts/features, no output/churn_yyyymm.csv. Ninguna opción ejecuta modelos ni publica campaña.

La instalación no necesita NumPy/Pandas para calcular features o correr las pruebas obligatorias: el fixture de referencia es JSON sintético congelado. La generación manual de ese fixture es una tarea de desarrollo que sí necesita esas librerías y no forma parte de instalar/operar.

## 9. Comprobar datos sin modificarlos

```bash
.venv/bin/python - "$CHURN_DATA/state/registry.sqlite3" <<'PY'
from contextlib import closing
from pathlib import Path
import sqlite3
import sys

path = Path(sys.argv[1]).resolve()
with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
    print("Integridad:", db.execute("PRAGMA quick_check").fetchall())
    print("Meses y filas:", db.execute("SELECT foto_mes, COUNT(*) FROM clientes_mes GROUP BY foto_mes ORDER BY foto_mes").fetchall())
    print("Intentos:", db.execute("SELECT month, status, COUNT(*) FROM attempts GROUP BY month, status").fetchall())
    print("Publicaciones:", db.execute("SELECT COUNT(*) FROM publications").fetchone()[0])
PY
```

La conexión de lectura falla si la base no existe, en lugar de crear una base vacía por error. Con los nodos actuales se esperan cero publicaciones.

## 10. Respaldo consistente de base y archivos

Respaldar fuera de los horarios de ejecución. El siguiente procedimiento usa el mismo lock del pipeline y la API de backup de SQLite; conserva base, originales, entradas y reportes en un archivo privado. No copiar únicamente un archivo SQLite activo con cp. [API de backup](https://docs.python.org/3.12/library/sqlite3.html#sqlite3.Connection.backup).

```bash
.venv/bin/python - "$CHURN_DATA" /srv/churn/backups "$CHURN_CODE" <<'PY'
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import uuid
from churn_pipeline.reception import FileLock

root, backups, code = (Path(p).resolve() for p in sys.argv[1:])
backups.mkdir(parents=True, exist_ok=True)
stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
archive_path = backups / ("churn-" + stamp + ".tar.gz")
with FileLock(root / "state" / "operation.lock").hold():
    with tempfile.TemporaryDirectory(dir=backups) as temporary:
        folder = Path(temporary)
        copy = folder / "registry.sqlite3"
        source = root / "state" / "registry.sqlite3"
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as src:
            with closing(sqlite3.connect(copy)) as dst:
                src.backup(dst)
                if dst.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                    raise RuntimeError("El respaldo de la base no pasa quick_check")
        revision = folder / "source-revision.txt"
        revision.write_text(subprocess.check_output(["git", "-C", str(code), "rev-parse", "HEAD"], text=True))
        with tarfile.open(archive_path, "x:gz") as archive:
            archive.add(copy, arcname="state/registry.sqlite3")
            archive.add(revision, arcname="source-revision.txt")
            archive.add(code / "config" / "validation.json", arcname="validation-contract.json")
            if (code / "config" / "features_b0.json").exists():
                archive.add(code / "config" / "features_b0.json", arcname="features-b0-plan.json")
            for name in ("raw", "input", "reports", "output", "artifacts"):
                if (root / name).exists():
                    archive.add(root / name, arcname=name)
digest = hashlib.sha256()
with archive_path.open("rb") as backup_file:
    for block in iter(lambda: backup_file.read(1024 * 1024), b""):
        digest.update(block)
archive_path.with_suffix(archive_path.suffix + ".sha256").write_text(digest.hexdigest() + "  " + archive_path.name + "\n")
print("Backup privado:", archive_path)
PY
```

Un error o interrupción puede dejar un archivo de backup incompleto: considerar utilizable solo el que terminó, tiene su SHA256 y pasó verificación posterior. No publicar backups en GitHub. Copiar archivo y .sha256 a un destino privado fuera de la VM, con scp o el almacenamiento acordado; el mismo disco no protege contra pérdida de la VM/disco. Conservar también evidencia de instalación y versiones.

La guía usa código instalado y checkout coincidentes; mantenerlos inmutables. Si se editaron fuentes sin reinstalar, el SHA del checkout no identifica necesariamente el paquete instalado: reconstruir una instalación identificada antes de aceptar el backup.

## 11. Restauración y actualización

La prueba de restauración debe realizarse en una instancia aislada. Descargar el backup privado, verificar sha256sum -c y su integridad antes de restaurar. No extraer sobre una operación existente.

El registro conserva rutas absolutas de originales y la identidad de configuración incluye root. Para reanudar en otra VM, reconstruir la versión exacta y **restaurar en la misma ruta absoluta**, con permisos correctos. Copiar a otra carpeta y consultar SQLite solo prueba lectura/integridad, no demuestra recuperación operativa. Este procedimiento completo de restauración todavía no fue ensayado y debe validarse antes de declarar recuperación disponible.

Para actualizar código: conservar backup, instalar un nuevo checkout/venv identificado en ensayo, ejecutar ambas suites y revisar compatibilidad de datos/esquema antes de usar la instancia existente. No hacer git pull automático durante el procesamiento. Cambios de versión pueden bloquear reutilización de cargas; no modificar sus hashes para eludirlo.

## 12. Cierre y aceptación pendiente

Detener procesamiento antes de apagar. Desde el operador:

```sh
gcloud compute instances stop NOMBRE_VM --project=ID_REAL_DEL_PROYECTO --zone=ZONA_ELEGIDA
```

[Referencia de apagado](https://docs.cloud.google.com/sdk/gcloud/reference/compute/instances/stop). Apagar no elimina todos los costos de disco/otros recursos. Los snapshots pueden complementar los respaldos, pero deben planificarse de forma consistente con las aplicaciones; ver [snapshots de Compute Engine](https://docs.cloud.google.com/compute/docs/disks/create-snapshots).

Antes de considerar disponible el TP completo faltan: features/historia 2019, modelos, scores y decisiones por estrategia, campaña única, dos dashboards, recepción de etiquetas y evaluación, supervisor/deadline mensual completo, respaldo/restauración ensayados y aceptación secuencial 202001–202006 en la VM. Otro integrante debe poder repetir la instalación y operar con su acceso.

## Registro de ejecución de esta guía

Completar al realizarla, sin anticipar resultados:

| Verificación | Evidencia y resultado |
|---|---|
| Proyecto/VM/zona/imagen | Pendiente |
| SHA y entorno Python/SQLite/build | Pendiente |
| Unitarios Linux | Pendiente |
| Integración Linux | Pendiente |
| Base creada y consulta de tablas | Pendiente |
| Mes de ensayo cargado | Pendiente |
| Backup copiado fuera de VM | Pendiente |
| Restauración operativa probada | Pendiente |
| Otro integrante repitió operación | Pendiente |
| Aceptación del TP completo | Pendiente |
Actualización 2026-11-29: features B0 disponible, sin PAQ/modelos. El commit fijado identifica código probado localmente; toda evidencia de destino sigue pendiente. Conservar además planes personalizados si se usan fuera de config, para reproducir y restaurar cada cálculo.
## Consultas SQL incluidas en la instalación

El paquete instala src/churn_pipeline/sql/sqlite/*.sql y sus plantillas. El smoke tools/check_installed_sql.py verifica los 11 archivos desde el paquete instalado (ejecutar sin PYTHONPATH=src). La consulta concreta features_b0.sql se ejecuta con :month; no hay que copiarla separadamente al directorio de datos.

Las consultas de features se ejecutan cada mes, después de la carga de datos/historia. No se ejecutan una sola vez para instalar la BD. El CLI registra churn_f32 por conexión SQLite y llama al SELECT versionado; esa función no persiste en el archivo .sqlite3. Un cliente SQL externo debe proveerla también. Ver SQL_FEATURES.md para ejecución directa y diferencias entre consulta concreta y plantillas.

## Avance DuckDB: recepción e instalador

Disponible `churn_pipeline.database.install_catalog` para instalación/upgrade bajo lock, y `DuckDBRegistry` para composición Python del nodo 01. Ver la [guía DuckDB](INSTALACION_DUCKDB.md), actualizada con 005_reception.sql. No conectar el nuevo registro al ingestor SQLite: el cambio de CLI espera la ingesta DuckDB. Evidencia de nube pendiente.

## DuckDB disponible por CLI — actualización local

La migración de nodos 01–04 B0 ya permite `inicializar-bd` y `--engine duckdb` en recibir/cargar/features. Guía vigente de base y ejecución: [INSTALACION_DUCKDB](INSTALACION_DUCKDB.md). [Instalación y ensayo local](ENSAYO_LOCAL_DUCKDB.md) ejecutados con datos sintéticos; paquete instalado y 22 SQL verificados. La preparación de VM de este documento continúa como propuesta; sus comandos SQLite son referencia del prototipo. No hay instalación ni aceptación en nube.

## Actualización 2026-11-30 — Validación de features

El comando features también ejecuta el nodo 05 estructural, sin dependencias ni tablas nuevas. Reinstalar paquete al actualizar fuentes; paquete contiene 24 SQL. Validación/perfiles en reports/features; error 8 conserva el CSV anterior y guarda dictamen INVALID. Historia parcial solo diagnóstico. Ver [contrato](NODO_05_VALIDACION_FEATURES.md). Nuevos ensayos sintéticos deben usar otro root para conservar las versiones anteriores; no editar hashes en BD. Despliegue y aceptación cloud pendientes.

## Actualización 2026-11-30 — Calidad acumulativa

Migración 007_quality.sql agrega historial de ejecuciones/hallazgos y vistas para DS dashboard. Paquete ahora contiene 25 SQL. Reinstalar y ejecutar inicializar-bd para actualizar catálogos previos; no editar hashes ni sobreescribir migraciones. cargar/features con --engine duckdb registran reportes válidos y rechazados. Ver [observabilidad de calidad](OBSERVABILIDAD_CALIDAD.md). Sin frontend, backfill automático ni despliegue cloud.

## Actualización 2026-11-30 — PAQ MAIN

Migración008_features_paq_main.sql agrega macro PAQ, sin tablas nuevas. Catálogo8 migraciones, paquete27 SQL. Actualizar paquete e inicializar-bd antes de usar --plan config/features_paq_main.json con --engine duckdb. Para enero2020 cargar abril–diciembre2019 sin target. B0 mantiene noviembre/diciembre como mínimo. Ver [adaptación MAIN+BASE_EQ](PAQ_MAIN_ADAPTACION.md). No inicia entrenamiento ni scoring; aceptación real/cloud pendiente.

## Entrenamiento offline en nube — 2026-11-30

Primera operación cloud autorizada: entrenamiento/exportación MAIN27 sobre 2019 en una VM existente de experimentos, dentro de un directorio nuevo. No es todavía despliegue del DAG mensual ni instalación de su base DuckDB en nube. [Tutorial de entrenamiento y releases](MODELOS_DEPLOY.md): dependencias opcionales `[duckdb,training]`, preflight, supervisor, recuperación Spot, respaldo y apagado.

Preflight ejecutado: 1.037.551 filas de entrenamiento, ocho bloques con huellas originales correctas y 1.653 columnas en orden exacto; etiquetas verificadas contra reconstrucción SQL usando exclusivamente 2019. Entorno de entrenamiento existente sin modificar: Python3.14.4 / LightGBM4.7.0 / NumPy2.4.3 / DuckDB1.5.5. No confundir con runtime mensual DuckDB1.5.6. Corrida iniciada, finalización y prueba de instalación con pesos finales pendientes al registrar este avance.

El primer supervisor usa directorio aislado y respalda cada30s en el prefijo privado que Tomás autorizó explícitamente. Programa apagado +3min al terminar y cuenta con timer de seguridad4h. Validar respaldo final/manifest antes de dar por completa la exportación; si hay interrupción, conservar disco y reanudar mismos checkpoints/entorno. Herramienta parametrizable versionada: `tools/cloud_train_main.py`; instalación sin activar: `tools/model_release.py`. No requiere migraciones SQL nuevas ni activa estrategias. Ensayo enero–junio, dashboard y SLA productivo siguen pendientes.

## Consumidor de scoring disponible — ensayo cloud pendiente

Reinstalar paquete con `python -m pip install ".[duckdb,models]"` en el entorno del pipeline. Extra models instala LightGBM4.7.0 y dependencias numéricas; no hace falta pandas para inferir. Ejecutar `python -m churn_pipeline puntuar <mes> --root <runtime> --release <release-completo> --plan config/features_paq_main.json`. [Contrato operativo](NODO_06_SCORING.md).

No hay migración nueva: ops.validation_runs/issues admite nodo06_SCORING y las vistas existentes exponen sus eventos. Misma exclusión por operation.lock. Requiere release final y bootstrap de historia, no reentrena ni consume checkpoints incompletos. Copiar respaldos de releases/planes/reportes junto con la base al preparar recuperación. Scoring conserva score intermedio; no produce campaña, no inserta aún scores cliente a la BD ni instala dashboards. Implementación/pruebas locales; no se ejecutó consumidor mensual en nube ni se certificó SLA.

## Nodo07: persistencia automática de scores

Reinstalar paquete y correr inicializar-bd para009_scores.sql (9migraciones,28SQL). puntuar conecta scoring y guardado transaccional, sin intervención adicional. Persistencia recuperable con persistir-scores --report <reporte-scoring> --root <runtime>. Respaldar BD, reportes y artefactos intermedios; solo BD no conserva el material de recuperación de un lote aún no confirmado. [Tablas, vistas y límites](NODO_07_PERSISTENCIA_SCORES.md). Pruebas locales sintéticas, no despliegue/aceptación cloud.

Tomás confirmó operación final desatendida: detectar CSV completo en input/ y ejecutar todo hasta campaña y dashboards. Falta implementar ese servicio/composición; los comandos de nodos son diagnóstico, no el procedimiento manual final. Mantener un único operation.lock al componer funciones.

Incidente de entrenamiento: se detectó ausencia del supervisor/hijo sin manifest final ni cloud_result; cuatro checkpoints intactos. No se comprobó causa del fin del proceso. Se reanudó mismo job/checkpoints como servicio systemd tp3-main-training-20261130, conservando timer y respaldo autorizados. No modificar el entorno/firma al reanudar ni usar nohup como garantía suficiente de supervisión.

## Cierre técnico del entrenamiento MAIN

2026-11-30:20/20modelos terminados, returncode0. Se descargó respaldo final autorizado, se verificaron todos los hashes y se instaló release local ignorado por Git. Prueba de carga/inferencia del ensemble real sobre dos filas sintéticas aprobada. No confundir con procesamiento mensual completo en nube; esa aceptación sigue pendiente. El apagado automático de la VM se verifica por estado del proveedor antes de declarar cierre operativo.

Apagado automático comprobado en GCP:TERMINATED el2026-11-30 a18:43:44ART, disco conservado. Cierre operativo de esta corrida completado; aceptación del pipeline mensual sigue pendiente.

## Ejecutor de dos estrategias y entregables

Actualizar paquete con[duckdb,models] e inicializar-bd para010_campaigns.sql:10migraciones/30SQL. Confige2e_trial declara paths de ambos releases,4hilos porworker y política provisional. Vigilar bajo systemd; CSV completo mediante.part→rename, --once para prueba. El coordinador serializa escrituras y mantiene un único lock. Ver [procedimiento, salida y límites](ENSAYO_PUNTA_A_PUNTA.md). No instalar fuentes privadas ni pesos en GitHub.

Preparación y ensayo actual en ~/tp3_e2e_20261201: venv independiente, historiaabril–diciembre2019 sin target yenero2020 real142.929clientes. El ensayo incluye archivo marketing y ambosHTML, sin entrenar ni evaluar decisiones con2020. Estado real/evidencia se registra al terminar; no atribuir aceptación cloud al test sintético local.

## Nodo Ridge opcional — implementación 1/12/2026

[Ensayo y comandos](ENSAYO_RIDGE_2019.md). Extra `imputation` agrega sklearn1.9.1/joblib1.5.2/pandas para fit/transform; usar entorno propio del experimento. El workflow puede fijar artefacto y manifestSHA por estrategia, con cacheDuckDB separado y fallback WARNING al mismo MAIN. Macro temporal adicional:34SQL/13migraciones, sin editar el catálogo aplicado. Reportes separan fit offline de transform mensual y exponen aplicación/fallback en DS. La configuración del ensayo enero–junio no se activó con imputación. Validación real de Ridge pendiente al registrar este procedimiento.


Actualizaci?n 3/12/2026: [ensayo Ridge finalizado](RESULTADO_RIDGE_2019.md). La macro opcional usa DOUBLE en c?lculos intermedios, conservando el contrato final del release. Instalar la versi?n corregida del paquete antes de usar la ruta imputada. La configuraci?n productiva sigue sin imputaci?n: esta prueba con los mismos pesos no mostr? mejora. No hace falta reentrenar para instalar esta correcci?n.


## Dashboards y Quarto — 4/12/2026

El generador actualizado agrega `dashboards/warnings.html` al recibo y la publicación. No cambia tablas ni agrega dependencias Python. Para copiar/respaldar reportes, incluir los tres HTML juntos. La plantilla opcional de Quarto tiene [guía de instalación y uso](DASHBOARDS_QUARTO.md): requiere Quarto CLI adicional si se activa; no se instaló ni se midió en la VM. El render local no sustituye la prueba cloud del SLA.


Correcci?n local 4/12: plantilla Quarto inicializa filtros con DOMContentLoaded porque el sidebar puede quedar al final del HTML. Regenerar con tools/build_quarto_dashboards.py en nuevo directorio. Snapshot local v4, servidor de revisi?n 127.0.0.1:8769; sin nuevas dependencias ni instalaci?n/validaci?n cloud.

## Reproducción aislada — 8/12/2026

Ensayo autorizado del commit bc04573 en la VM existente, carpeta nueva /home/tomas_henseler/tp3_reproduction_20261208. Snapshot SHA256 38523b67526c54ea8162aa891c25d743c783a401ce09439a88e8dfc703a505c6 verificado en destino. Entorno independiente con extras duckdb,models,training; Quarto1.11.9 extraído con dpkg-deb -x dentro de quarto-local (sin instalación global). Ejecutor local runs/reproduction_20261208/run.py y copia remota run.py; supervisión systemd tp3-reproduction-20261208. Primero suites unitarias/integración/DuckDB; luego CSV crudos sin clase, bootstrap201901–12, guardar-columnas201910–12 y procesar202001–06. No usa el guion de etapa15 porque también lanza sintéticos y elimina estado de una copia; este ensayo conserva todo y limita alcance a seis meses reales. Evidencia STATE.json, INPUTS.json y logs por paso. Pendiente cierre real y verificación; preparación no equivale a reproducción aceptada. Disco inicial18GiB libres, control mínimo4GiB antes de pasos. Sin timer: Tomás indicó mantener encendida hasta finalizar y apagar al cierre.

Seguimiento8/12: instalación/SQL y suites en VM aprobadas (198unitarias/5omitidas;12integración;170DuckDB/4omitidas). Primer ejecutor falló antes del runtime por importación del helper del banco sin sys.path; corregido solo el ejecutor externo, sin cambiar snapshot bc04573. Reanudación omite pasos aprobados y conserva estado anterior. Unidad transitoria recreada y active confirmado. No hay aún evidencia mensual ni aceptación del pipeline. Disco15GiB libres, ampliación pendiente de autorización.

Limpieza8/12: pip cache purge del usuario Tomás y eliminación del instalador quarto.deb ya extraído recuperaron459247616B; Quarto instalado local preservado. No se limpiaron cachés de otros usuarios ni apt: auto-review bloqueó borrado cross-user, consulta específica pendiente. /swap39GB se conserva durante ejecución. Bootstrap201901–12 aprobado; matrices históricas en curso, aceptación mensual pendiente.

8/12: Tomás autorizó específicamente limpiar /home/ds/.cache/R/pkgcache/pkg/src. Ruta canónica verificada, sin symlink en destino; borrado solo de archivos regulares bajo esa caché, sin seguir enlaces. Recuperados3148140544B (~3.15GB); biblioteca R instalada intacta. Libre final14760357888B con ensayo activo. Sin resize ni cambios a swap.

Supervisión8/12: unidad transitoria tp3-reproduction-monitor-20261208 ejecuta /usr/bin/python3 /home/tomas_henseler/tp3_reproduction_20261208/monitor.py bajo tomas_henseler. Control60s; MONITOR.json/JSONL y journal. Umbrales disco<4GiB, mensual>900s o sin cambio de paso observado20min, servicio inactivo y fallo. Se detiene con estado terminal. Sin nuevas dependencias/tablas, sin reinicios/apagados ni avisos automáticos al chat. Revisión humana del cierre sigue pendiente.

Hallazgo8/12: enero publicado426.212s pero guardia falló por hash de guard_ranges.csv: snapshotCRLF da ccb8be0e9571db309387eb79573f1f10ab7813528313874bbb03f24baaed0b35; solo convertir aLF reproduce exactamente el hash configurado4eddcd0b81b40678bbdd702c07bb8db81e6cd36907b7f5842b1964e6d0e76319. Verificar y fijar finalesLF de ese recurso antes de una reproducción válida de guardia. No confundir publicación con validación funcional completa. Sin cambios al snapshot/corrida en esta consulta.

Corrección local8/12: .gitattributes fija /config/guard_ranges.csv text eol=lf; contenidoLF verifica exactamente el hash ya exigido. No se cambia configuración numérica/expected_sha. Diagnóstico detenido por systemctl stop (ejecutor y monitor) en marzo después de publicar enero426.212s/febrero436.680s; archivos conservados. Repetición desde base nueva pendiente de capacidad:11.26GB libres y runtime diagnóstico7.0GiB. Se consultó ampliar a200GB o descargar evidencia y borrar runtime diagnóstico; no ejecutar ninguna sin respuesta.

Ampliación8/12 autorizada explícitamente por Tomás: disco GCP existente150→200GB (la raíz anterior se mostraba145GiB), gcloud compute disks resize. Verificado /dev/sda200GiB, raíz/dev/sda1 ext4; sudo growpart /dev/sda 1 y sudo resize2fs /dev/sda1 completados online. Filesystem207071854592B, libre63327338496B (~63GB/59GiB). No borrados datasets/resultados. Diagnóstico respaldado en ~/tp3_diagnostic_evidence_20261208.tar.gz, descarga local runs/reproduction_20261208/diagnostic_evidence.tar.gz verificada SHA256 ed981eee72dbc5a1a6b98926c43a84a47ba825a8490bd254b1c47ecd0a1fc2c7 (privado).

Repetición preparada en /home/tomas_henseler/tp3_reproduction_20261208_lf: snapshot bc04573 + solo normalizaciónLF de config/guard_ranges.csv, SHA configurado verificado en destino. Venv/base nuevos; CSV reutilizados solo como entradas inmutables con manifiestoSHA verificado, bootstrap se carga nuevamente. Ejecutor run_corrected.py local/copia remota run.py comprueba igualdad de cada fuente con snapshot probado, usa evidencia de suites previas del código idéntico y preflight real load_ranges/load_families antes de iniciar BD. Verifica SHA del recibo y cuatro entregables por mes; falla el ensayo si guardia devuelve error_type. Unidad tp3-reproduction-lf-20261208 active confirmada; monitor tp3-reproduction-lf-monitor-20261208 con ROOT/UNIT explícitos, registro60s sin avisos al chat. Pendiente cierre/SLA mensual/descarga/apagado.

Cierre funcional8/12: reproducciónLF COMPLETED/within_900_all true. Verificación final independiente de archivos VERIFIED_SIX_MONTHS: seisCSV con cliente único, scorefinito0–1/enviar0–1, filas/envíos correctos y hashes de recibos/todos los artefactos. Guardia sin excepción en6meses, refrescoSTATICenero/febrero por historia y REFRESHEDmarzo–junio. Máximo521.228s. Evidencia privada20MB descargada y extraída localmente; SHA95b256e1e182b3be441912b7cdc64df17694bd40376974a53165af88e652ae7a coincideVM. Resultados: RESULTADO_REPRODUCCION_20261208.md. APIstop solicitado por autorización vigente; verificarTERMINATED antes de declarar cierre operativo.

CierreAPI8/12 confirmado: VMTERMINATED. Evidencia local verificada antes del apagado; disco200GB permanece conservado.

## Entrenamiento imputado e indicadores — retomada8/12

Ensayo separado experimentos/04_imputacion_entrenada/comparar.py, sin promover releases. Preparar venvpropio compatible con referencias/missings_exp2_7f499d3/requirements.txt (referenciaPython3.13; no reutilizar runtimeLightGBM4.7.0 como si fuera entornopeer4.5.0). No instalar sobre el pipeline validado. Primero localizar dataset etiquetado2019 y verificar huella contra run_identity; el crudo mensual sin clase usado porpipeline no debe asumirse entrada equivalente. Comando de preflight dentro de Linux: python experimentos/04_imputacion_entrenada/comparar.py --data RUTA_FUENTE --work DIRECTORIO_NUEVO --threads 8 --preflight-only. Solo después ejecutar el mismo comando sin --preflight-only, con presupuesto offline explícito. Si fuente difiere, no usar --allow-different-source silenciosamente: declarar recreación y documentar motivo. Versiones previstas requieren verificación efectiva enVM. Procedimiento preparado, no instalación/corrida ejecutada8/12;3pruebascontrato localesOK. Recursospeer preservan bytes y huellas; no repetir el problema de finales delCSVdeguardia.

## MAINreentrenadoBayesianRidge — inicio8/12

Ensayoaislado /home/tomas_henseler/tp3_main_trained_ridge_20261208,unidadsystemd tp3-main-trained-ridge-20261208. Snapshotbasebc04573 ya existente + overlaynuevoejecutor/test/docs SHAadeb5807d45baa6708a187db8af4070845ad666e861d87715eff718d8c6a5e71 verificadoVM. Venvnuevoextrasduckdb/models/training/imputation,instalación/pipcheck/SQL/testcontrato antesdepreflight. Fuentesycomandos en ENSAYO_MAIN_RIDGE_ENTRENADO.md. Lanzador /home/tomas_henseler/launch_main_trained_ridge_20261208.sh correpreflight-only ysoloaléxitolanzaentrenamientocompleto. EstadoahoraVERIFYING_SOURCE_AND_BASELINE, aúnnopesoscandidatos. Control40pesospreviosprivados se verificanperono se modifican. Monitor60s tp3-main-trained-ridge-monitor-20261208 escribeMONITOR.json/JSONL,alarmafallo/disco<4GiB/sinprogreso30min; noenvíachat ni reinicia/apaga. Preservarruntimepipelineyensayosanteriores. Cierre/descarga/apagadopendientes; no timersegúninstrucciónvigente.

Preflightcloud MAINentrenado8/12 completadoOKparaambosfolds; controles40modelosreutilizablesverificados. Lanzadorcontinuóautomáticamenteconprocesocompleto, sinresultadoaún. Versionesefectivasendependencies.txt deldirectorioaislado. Noequivaleaganancia ni promoción.

CierreMAINentrenado8/12:COMPLETED23:42:45UTC(20:42:45ART). Verificaciónindependientedepayoff/AUCporrangos/banda/semillas/ensembles,40payloads/451árboles/esquema2413 e imputadoresOK. Evidencia238MiBdescargadayextraídaenruns/main_trained_ridge_20261208,hash1775302fe865da316ad104d6331a3fbc8b57baf6abc6f1dfbe3df37491b0d304 coincideVM;ignoradoporGit. VMstopsegúninstrucciónvigente,TERMINATEDconfirmadoporAPI. Nuevocomandolocalparagráfico: python tools/plot_main_trained_ridge.py --curves docs/evidencia/main_trained_ridge_20261208/curves.csv --verification docs/evidencia/main_trained_ridge_20261208/FINAL_VERIFICATION.json --output docs/evidencia/main_trained_ridge_20261208/ganancia_main_ridge. Matplotlib3.11.2instaladocon--no-cache-dirsolo envenvlocal paraPNG/SVG, sinagregardependencia aejecuciónmensual/VM. Gráfico inspeccionadovisualmente yvaloresa4500cotejadoscontraresumenverificado. Mayorventanatemporalporacordar; noVMnuevaencendidaparaampliación.

## Ampliación MAINRidgeMayOct — iniciada8/12

VMexistente encendidaporsolicituddecorrida. Nuevo/home/tomas_henseler/tp3_main_trained_ridge_expanded_20261208 conprojectbc04573+overlay86135d646ae18d8b9dc13eb78a47decfe7c8e86c48ed1efcf30a941e1eccd878 verificadoporSHAenVM. Venvnuevo,requirements_locked.txt conversiones==delaejecuciónanterior, paquetepropioreinstaladosin-deps. Nointervenirruntimepipeline/Pythonanterior. Script /home/tomas_henseler/launch_main_ridge_expanded_20261208.sh,unidadtp3-main-ridge-expanded-20261208 active: instala,SQL/pipcheck/tests7específicos,preflightMayAug ysolotraséxito160modelos(80controles/80candidatos). Verificador tools/verify_main_trained_ridge.py --root ROOTalterminar,combinador tools/combine_main_trained_ridge.py --inputs PREVIOUS/result ROOT/result --output ROOT/combined exige6mesesdisjuntosprotocolo/fuenteigual. RUN_COMPLETED.jsonsolodespuésverificación+consolidación;fallodewrapper enSUPERVISOR_FAILURE.json. ROOTresultSTATE registra entrenamiento, native_controlsSTATEdetallacontroles. Supervisor60s tp3-main-ridge-expanded-monitor-20261208 contemplaambosheartbeats+RUNmarkerfinal,disco<4GiByestancamiento30min;sinalertaschat ni apagadoautomático.47–48GiBlibresiniciales. Estimación5–8h; descarga/verificaciónrespaldo/apagadoalcierrependientes. ProcedimientoycontratoenAMPLIACION_MAIN_RIDGE_2019.md.

Cierre ampliación9/12:RUN_COMPLETED=VERIFIED_AND_COMBINED02:02ART.160modelosnuevosconverificaciónindependiente dearchivos/score/métricas,consolidado6meses nativo1639.0M/candidato1615.9M. Respaldoprivado581MiB descargado yextraído en runs/main_trained_ridge_expanded_20261208/verified;SHAf6c0407e2802d6d34e385d6324ac671e6aa0fda295c7d2d45f76c5a17fef334b coincideVM. Modelos/IDs/scoresnoGit. Soloagregadosen docs/evidencia/main_trained_ridge_expanded_20261209. GráficosPNG/SVGtotalymensualregenerados con tools/plot_main_trained_ridge.py y6meses,anclas4500cotejadascontraJSON e inspecciónvisualreal. VMTERMINATEDporAPIdespuésrespaldo. Sinpromoción/desplieguemodeloscandidatos. Publicaciónenbranch experimental bayesian-ridge autorizadaporTomás,noactualizarVMporpush.
