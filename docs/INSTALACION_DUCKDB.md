# Instalación de DuckDB y rutinas SQL

> **Estado vigente — 1/12/2026:** Actualización1/12/2026: catálogo13, con scores009, campañas010, optimizaciónPAQ011/012 y evaluación013; modelos, CSV y dashboards ya ensayados en nube para enero. Seguir [guía vigente](GUIA_INSTALACION_VM.md) y [resultado](RESULTADO_ENSAYO_20261201.md). Las descripciones de etapas iniciales de este archivo son antecedentes.

Fecha: 2026-11-29. Motor elegido por Tomás: DuckDB. Ejecutor: un proceso Python en una VM con disco persistente. Validación del equipo/docentes y ensayo en nube pendientes.

**Estado real:** DuckDB instalado localmente en el entorno propio del proyecto. Recepción, ingesta y features B0 disponibles por CLI con `--engine duckdb`. Probados con datos sintéticos, incluyendo paquete instalado. No hay despliegue productivo en nube ni modelos/campañas/dashboards implementados. Ver [ensayo local](ENSAYO_LOCAL_DUCKDB.md).

## Catálogo actual y verificación

Además de001–008, el instalador aplica009 (scores/releases),010 (campañas/decisiones),011/012 (ejecución PAQ optimizada) y013 (feedback/evaluación). Son 13 migraciones y 33 recursos SQL totales en el paquete, incluyendo plantillas y consultas. `inicializar-bd` aplica versiones faltantes transaccionalmente y comprueba las huellas previas; no vuelve a cargar datos ni entrena.

Las rutinas persistentes de features son macros SQL de tabla (`features.b0_v1` y la macro PAQ definida en el SQL versionado). El instalador las crea directamente en el archivo DuckDB. No hay que instalar un servidor ni copiar stored procedures mediante una consola externa. Python invoca las macros y coordina ingesta/estados/modelos; no es una implementación de procedimientos almacenados de PostgreSQL.

```bash
.venv/bin/python tools/check_installed_sql.py
.venv/bin/python -m churn_pipeline inicializar-bd --root "$PIPE_ROOT"
```

Consultar con el servicio detenido para evitar conflicto entre procesos de DuckDB:

```bash
.venv/bin/python - <<'PY'
import os, duckdb
from pathlib import Path
with duckdb.connect(str(Path(os.environ['PIPE_ROOT'])/'state/churn.duckdb'), read_only=True) as db:
    print(db.execute('SELECT version,sha256 FROM ops.schema_migrations ORDER BY version').fetchall())
    print(db.execute('SELECT month,strategy,clients,sends,month_gain,auc,evaluation_status FROM marts.campaign_performance ORDER BY month,strategy').fetchall())
PY
```

No editar SQL ya registrado. Ante una huella incompatible detenerse y revisar versión/origen; no borrar el ledger para forzar aplicación. La propuesta anterior por etapas que sigue conserva el razonamiento de diseño; usar el catálogo actual y el tutorial enlazado al inicio para instalar.

## 1. Entender qué vamos a instalar

DuckDB es una base embebida: el proceso Python abre un archivo persistente, sin servicio ni puerto de base de datos. Usaremos `/srv/churn/ensayo/state/churn.duckdb` para ensayo. No usar `:memory:` ni renombrar `registry.sqlite3`: los formatos son diferentes.

Para los cálculos usamos **macros SQL persistentes**, que son las rutinas de este diseño. Una macro de tabla devuelve una consulta; no sustituye un procedimiento que controla transacciones, realiza cargas y registra estados. Python conserva esas responsabilidades. Referencia: [CREATE MACRO de DuckDB](https://duckdb.org/docs/1.5/sql/statements/create_macro).

| Esquema | Responsabilidad | Disponible ahora |
| --- | --- | --- |
| `ops` | Versiones SQL y, después, intentos/ingestas/publicaciones | `schema_migrations`, `attempts`, `publications`, `ingestions` |
| `core` | Datos históricos por mes y cliente | `clientes_mes` |
| `util` | Funciones auxiliares de cálculo | `f32_v1` |
| `features` | Recetas versionadas | `b0_v1(mes)`, 634 features |
| `marts` | Scores y métricas para dashboards | Esquema vacío; contratos pendientes |

Raw numérico se conserva en `DOUBLE`; identificadores en `BIGINT`. `util.f32_v1` convierte a `FLOAT` y vuelve a `DOUBLE`, preservando el redondeo float32 antes de las diferencias que usa Clara. Cero y NULL siguen siendo distintos. No requiere registrar una UDF Python por conexión. Ver [tipos numéricos](https://duckdb.org/docs/1.5/sql/data_types/numeric).

## 2. Preparar VM, código y entorno

Reutilizar la preparación de VM, acceso y disco de [INSTALACION_NUBE.md](INSTALACION_NUBE.md). Sus comandos de creación/consulta/backup de SQLite son exclusivos del prototipo anterior.

Desde un checkout limpio de la rama `tp3-pipeline`, fijar un commit revisado que contenga `sql/duckdb` y registrar su SHA. Nunca desplegar una rama móvil sin registrar versión. Ejemplo en Ubuntu, dentro del repositorio:

```bash
set -euo pipefail
git rev-parse HEAD
python3 -m venv .venv
source .venv/bin/activate
python -m pip install ".[duckdb]"
python tools/check_installed_sql.py
python -B -m unittest discover -s duckdb_tests -v
install -d -m 700 /srv/churn/ensayo/state
```

El usuario operativo debe ser dueño de ese directorio y tener permisos para crear archivos auxiliares junto a la base. DuckDB queda fijado en `1.5.6` en el extra `duckdb`; una actualización requiere pruebas y cambio explícito. No almacenar el archivo en el repositorio ni en un bucket montado como disco. No exponer datos de clientes mediante permisos públicos.

## 3. Instalar o actualizar el catálogo SQL

Orden obligatorio, desde `src/churn_pipeline/sql/duckdb/` o los recursos del paquete instalado:

1. `001_schemas.sql`: esquemas y registro de migraciones.
2. `002_clientes_mes.sql`: tabla histórica, clave única `(foto_mes, numero_de_cliente)` y 152 variables raw.
3. `003_helpers.sql`: macro escalar `util.f32_v1`.
4. `004_features_b0_v1.sql`: macro de tabla `features.b0_v1`; depende de los objetos anteriores.
5. `005_reception.sql`: secuencia de orden, intentos y publicaciones del nodo 01.
6. `006_ingestion.sql`: registro mensual de ingestas con identidad y linaje.
7. `007_quality.sql`: historial de calidad y vistas de último resultado para dashboard.
8. `008_features_paq_main.sql`: macro PAQ MAIN de1653 columnas.

Los archivos 002/004 se generan con `python tools/render_duckdb_sql.py` desde el contrato B0 y la proyección revisada. El generador es una herramienta de desarrollo: en despliegue se instalan los SQL versionados, no se regeneran.

El instalador `install_catalog` crea una base nueva o aplica únicamente el sufijo pendiente de un historial conocido. Verifica nombres, orden y SHA256 antes de modificar una base existente. DDL y registro se confirman en una transacción. Una segunda ejecución sin cambios devuelve una lista vacía; no sobrescribe rutinas ni revisiones anteriores.

Con el entorno activado, desde el checkout fijado y después de un backup si la base ya existe:

```bash
export CHURN_REVISION="$(git rev-parse HEAD)"
python - <<'PY'
import os
from pathlib import Path
from churn_pipeline.database import install_catalog
from churn_pipeline.reception import FileLock

root = Path('/srv/churn/ensayo')
with FileLock(root / 'state/operation.lock').hold():
    applied = install_catalog(root / 'state/churn.duckdb',
                              code_revision=os.environ['CHURN_REVISION'])
print('Migraciones aplicadas:', applied)
PY
```

Si se instalaron los cuatro SQL de la guía anterior, se verifica ese prefijo y se agregan 005/006, conservando datos históricos. Una base existente sin ledger, con versiones desconocidas, huecos o checksums diferentes se rechaza: revisar manualmente, sin borrar datos ni editar el ledger para forzar aceptación. Si falla una migración, se revierte SQL; en una creación fallida puede quedar un archivo vacío, que también requiere revisión.

`DuckDBRegistry(path)` exige un catálogo completo y verificado; no crea ni actualiza tablas al abrirlo. Las escrituras del adaptador deben ejecutarse bajo el mismo `state/operation.lock` usado por `Reception.session`. Para cambios futuros se agregan migraciones y versiones de recetas: no editar un SQL ya aplicado ni usar `CREATE OR REPLACE` como actualización silenciosa.

## 4. Verificar instalación y persistencia

Con el escritor cerrado, abrir en modo lectura (una ruta inexistente debe fallar):

```bash
python - <<'PY'
import duckdb
with duckdb.connect('/srv/churn/ensayo/state/churn.duckdb', read_only=True) as con:
    print(con.execute('SELECT version,sha256,code_revision,CAST(applied_at AS VARCHAR) '
                      'FROM ops.schema_migrations ORDER BY version').fetchall())
    print(con.execute("SELECT schema_name,function_name,function_type FROM duckdb_functions() "
                      "WHERE schema_name IN ('util','features') ORDER BY 1,2").fetchall())
    print(con.execute('SELECT util.f32_v1(1000000001),util.f32_v1(NULL)').fetchone())
    print(con.execute('SELECT COUNT(*) FROM core.clientes_mes').fetchone())
    print(con.execute('SELECT COUNT(*) FROM features.b0_v1(?)', [202001]).fetchone())
PY
```

Esperado: ocho versiones, macros persistentes `f32_v1`/`b0_v1`/`paq_main_v1`, resultado `(1000000000.0, None)` y cero clientes en una base recién creada. Una consulta vacía solo valida instalación: no aprueba datos ni matriz para scoring.

Con la CLI DuckDB disponible: cargar noviembre/diciembre 2019 sin target como bootstrap mínimo B0 y enero 2020, validar meses requeridos y ejecutar `SELECT * FROM features.b0_v1(?)` con parámetro `202001`. La macro calcula la receta, pero NO comprueba por sí sola que haya historia completa, valida el archivo ni registra el mes como procesado. Esos controles siguen en el ejecutor. Los joins no consultan meses futuros; ausencia de cliente histórico produce NULL. La validación posterior de matriz sigue pendiente.

## 5. Operación, backups y recuperación

- Un único proceso escritor por archivo, protegido por el lock del ejecutor. No abrir escritores independientes desde notebooks, consola o dashboards.
- Los dashboards consumirán artefactos publicados o lecturas coordinadas cuando el escritor esté cerrado. No asumir acceso concurrente de varios procesos con lectura/escritura al archivo embebido. Ver [concurrencia](https://duckdb.org/docs/1.5/connect/concurrency).
- Para backup: adquirir el mismo lock, esperar que cierren las demás conexiones, abrir el escritor, ejecutar `CHECKPOINT`, cerrarlo y copiar el archivo cerrado. Incluir raw, reportes, artefactos, configuración, SQL, versiones y manifiesto de hashes. Copiar el backup fuera de la VM.
- No copiar un archivo mientras se escribe. Ante caída, conservar base y posibles archivos WAL para recuperación; no borrar WAL manualmente.
- Restaurar primero en un directorio de ensayo separado, con la misma versión DuckDB/código/configuración. Verificar apertura, migraciones, conteos y repetibilidad B0 antes de habilitar operación. La restauración operativa completa depende además de migrar y probar el registro de intentos y sus rutas.

## 6. Cargar datos y ejecutar B0 por CLI

Con el entorno activado, desde el checkout y con originales sin target disponibles:

```bash
python -m churn_pipeline inicializar-bd --root /srv/churn/ensayo
python -m churn_pipeline cargar inbox/201911.csv --root /srv/churn/ensayo --engine duckdb
python -m churn_pipeline cargar inbox/201912.csv --root /srv/churn/ensayo --engine duckdb
python -m churn_pipeline cargar inbox/202001.csv --root /srv/churn/ensayo --engine duckdb
python -m churn_pipeline features 202001 --root /srv/churn/ensayo --engine duckdb --export-csv
```

`inicializar-bd` instala/actualiza explícitamente bajo lock y registra identidad de fuentes ejecutadas. `--engine duckdb` es obligatorio para seleccionar DuckDB en recibir/cargar/features; SQLite sigue siendo el predeterminado histórico. El root no puede contener bases de ambos motores. No reutilizar un root de ensayo sintético para datos reales.

La ingesta usa la conversión streaming compartida y un CSV temporal normalizado dentro de state, seguido de INSERT masivo SQL. No deduce tipos del original ni redondea IDs. Datos, cabecera de ingesta y estado INGESTED se confirman juntos. Reservar disco para originales, temporal y base; el temporal se limpia al finalizar normalmente o por excepción, pero una muerte abrupta puede requerir revisar carpetas `.ingestion-*` bajo lock.

El lector valida catálogo, receta y cobertura temporal, consulta la macro B0 y reutiliza exportación atómica/resumen. Solo admite la receta B0 instalada; otros planes requieren sus propias macros/versiones. No hay fallback silencioso a otra receta. Error 7 indica historia insuficiente; `--allow-missing-history` es un diagnóstico explícito, sin certificar aptitud para modelos.

## 7. Pendientes y evidencia

Pruebas locales: 111 unitarias, 12 integraciones SQLite y 44 pruebas DuckDB. Las últimas incluyen rollback de carga masiva, NULL/cero/precisión/ID, catálogo, integración CLI 01–04 y paridad exacta de 634 features. Paquete instalado verificado con sus 22 SQL. Ensayo sintético con bootstrap 201911–201912 y secuencia 202001–202006 documentado en [ENSAYO_LOCAL_DUCKDB](ENSAYO_LOCAL_DUCKDB.md).

Pendientes: validación posterior de matriz, al menos dos estrategias, modelos, scores/decisiones, salida comercial y dos dashboards; después instalación/restauración en VM y secuencia con meses reales autorizados. Medir 15 minutos incluyendo todos los nodos; la evidencia sintética de volumen mínimo no acredita ese límite. Instalación cloud, backup/restauración operativa y aceptación del equipo/docentes siguen pendientes.

## Actualización 2026-11-30 — Validación de features

El comando features también ejecuta el nodo 05 estructural, sin dependencias ni tablas nuevas. Reinstalar paquete al actualizar fuentes; paquete contiene 24 SQL. Validación/perfiles en reports/features; error 8 conserva el CSV anterior y guarda dictamen INVALID. Historia parcial solo diagnóstico. Ver [contrato](NODO_05_VALIDACION_FEATURES.md). Nuevos ensayos sintéticos deben usar otro root para conservar las versiones anteriores; no editar hashes en BD. Despliegue y aceptación cloud pendientes.

## Actualización 2026-11-30 — Calidad acumulativa

Migración 007_quality.sql agrega historial de ejecuciones/hallazgos y vistas para DS dashboard. Paquete ahora contiene 25 SQL. Reinstalar y ejecutar inicializar-bd para actualizar catálogos previos; no editar hashes ni sobreescribir migraciones. cargar/features con --engine duckdb registran reportes válidos y rechazados. Ver [observabilidad de calidad](OBSERVABILIDAD_CALIDAD.md). Sin frontend, backfill automático ni despliegue cloud.

## Actualización 2026-11-30 — PAQ MAIN

Migración008_features_paq_main.sql agrega macro PAQ, sin tablas nuevas. Catálogo8 migraciones, paquete27 SQL. Actualizar paquete e inicializar-bd antes de usar --plan config/features_paq_main.json con --engine duckdb. Para enero2020 cargar abril–diciembre2019 sin target. B0 mantiene noviembre/diciembre como mínimo. Ver [adaptación MAIN+BASE_EQ](PAQ_MAIN_ADAPTACION.md). No inicia entrenamiento ni scoring; aceptación real/cloud pendiente.

## Nodo07: resultados de modelos

Aplicar migración009_scores.sql con inicializar-bd después de reinstalar el paquete. Catálogo9 migraciones,28SQL empaquetados. Agrega core.model_releases/score_batches/scores y vistas marts.scores/score_summary. Conserva datos e historial previos. [Contrato y consultas](NODO_07_PERSISTENCIA_SCORES.md). puntuar persiste al terminar; persistir-scores reintenta desde reporte existente sin inferir. No hacer INSERT/UPDATE manual de scores ni editar el ledger/checksums.

## Estrategia de envío

010_campaigns.sql agrega decisiones/versiones de políticas y vista de resumen. apply_send_policy.sql ejecuta ranking/envíos por lote. Actualizar catálogo explícitamente con inicializar-bd.10migraciones/30SQL. [Contrato y provisionalidad](NODO_08_ESTRATEGIA_ENVIO.md).

## Rendimiento de PAQ con población real

Migraciones011_materialized_paq.sql y012_narrow_rank_paq.sql mantienen nombres/orden/fórmulas/float32 y el hash del plan; cambian la ejecución física. La012 calcula90rankings en subconsultas estrechas(cliente,valor) materializadas y une resultados, evitando arrastrar miles de columnas por cada ventana. No editar008 ni reentrenar para este cambio. Aplicar inicializar-bd tras actualizar paquete:12migraciones,32SQL. Paridad exacta con referencia deenero/junio comprobada en los6testsPAQ.
