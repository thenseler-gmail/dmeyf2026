# Instalación de DuckDB y rutinas SQL

Fecha: 2026-11-29. Motor elegido por Tomás: DuckDB. Ejecutor: un proceso Python en una VM con disco persistente. Validación del equipo/docentes y ensayo en nube pendientes.

**Estado real:** los scripts de este documento crean el catálogo inicial, la tabla histórica y las macros B0. Se probaron con datos sintéticos. La CLI `cargar` y `features` todavía usa SQLite: instalar estos scripts NO migra esos comandos ni sus registros operativos. No hay una base productiva creada en la nube.

## 1. Entender qué vamos a instalar

DuckDB es una base embebida: el proceso Python abre un archivo persistente, sin servicio ni puerto de base de datos. Usaremos `/srv/churn/ensayo/state/churn.duckdb` para ensayo. No usar `:memory:` ni renombrar `registry.sqlite3`: los formatos son diferentes.

Para los cálculos usamos **macros SQL persistentes**, que son las rutinas de este diseño. Una macro de tabla devuelve una consulta; no sustituye un procedimiento que controla transacciones, realiza cargas y registra estados. Python conserva esas responsabilidades. Referencia: [CREATE MACRO de DuckDB](https://duckdb.org/docs/1.5/sql/statements/create_macro).

| Esquema | Responsabilidad | Disponible ahora |
| --- | --- | --- |
| `ops` | Versiones SQL y, después, intentos/ingestas/publicaciones | Solo `schema_migrations` |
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

## 3. Instalar SQL en una base nueva

Orden obligatorio, desde `src/churn_pipeline/sql/duckdb/` o los recursos del paquete instalado:

1. `001_schemas.sql`: esquemas y registro de migraciones.
2. `002_clientes_mes.sql`: tabla histórica, clave única `(foto_mes, numero_de_cliente)` y 152 variables raw.
3. `003_helpers.sql`: macro escalar `util.f32_v1`.
4. `004_features_b0_v1.sql`: macro de tabla `features.b0_v1`; depende de los objetos anteriores.

Los archivos 002/004 se generan con `python tools/render_duckdb_sql.py` desde el contrato B0 y la proyección revisada. El generador es una herramienta de desarrollo: en despliegue se instalan los SQL versionados, no se regeneran.

Ejecutar una sola vez con el entorno activado, desde el checkout fijado. El ejemplo bloquea el root de operación y rechaza una base existente, incluso vacía, para evitar instalaciones parciales inadvertidas:

```bash
export CHURN_REVISION="$(git rev-parse HEAD)"
python - <<'PY'
import hashlib
import os
from importlib.resources import files
from pathlib import Path
import duckdb
from churn_pipeline.reception.locking import FileLock

root = Path('/srv/churn/ensayo')
path = root / 'state/churn.duckdb'
scripts = ('001_schemas.sql', '002_clientes_mes.sql',
           '003_helpers.sql', '004_features_b0_v1.sql')
assets = files('churn_pipeline').joinpath('sql', 'duckdb')
with FileLock(root / 'state/operation.lock').hold():
    if path.exists():
        raise SystemExit('La base ya existe: verificar estado y migraciones antes de continuar')
    con = duckdb.connect(str(path))
    try:
        con.execute('BEGIN TRANSACTION')
        for name in scripts:
            content = assets.joinpath(name).read_bytes()
            con.execute(content.decode('utf-8'))
            con.execute('INSERT INTO ops.schema_migrations '
                        '(version,sha256,code_revision) VALUES (?,?,?)',
                        [name, hashlib.sha256(content).hexdigest(), os.environ['CHURN_REVISION']])
        con.execute('COMMIT')
    except BaseException:
        con.execute('ROLLBACK')
        raise
    finally:
        con.close()
print('Catálogo inicial instalado:', path)
PY
```

Si falla, conservar el error y revisar el archivo creado: el rollback revierte SQL pero puede quedar un archivo vacío. No continuar la carga ni eliminar/reemplazar una base existente automáticamente. Este procedimiento presupone que todos los procesos respetan el mismo lock; al migrar la CLI debe unificarse su ruta con la del ejecutor.

Para una base ya instalada, comparar nombres/checksums de `ops.schema_migrations` con los recursos del commit. No repetir 002 ni sobrescribir macros mediante `CREATE OR REPLACE` como mecanismo de actualización. Una receta nueva usa `b0_v2` y una migración revisada. Los backups y pruebas preceden a cada cambio.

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

Esperado: cuatro versiones, macros persistentes `f32_v1`/`b0_v1`, resultado `(1000000000.0, None)` y cero clientes en una base recién creada. Una consulta vacía solo valida instalación: no aprueba datos ni matriz para scoring.

Después de migrar la ingesta: cargar noviembre/diciembre 2019 sin target como bootstrap mínimo B0 y enero 2020, validar meses requeridos y ejecutar `SELECT * FROM features.b0_v1(?)` con parámetro `202001`. La macro calcula la receta, pero NO comprueba por sí sola que haya historia completa, valida el archivo ni registra el mes como procesado. Esos controles siguen en el ejecutor. Los joins no consultan meses futuros; ausencia de cliente histórico produce NULL. La validación posterior de matriz sigue pendiente.

## 5. Operación, backups y recuperación

- Un único proceso escritor por archivo, protegido por el lock del ejecutor. No abrir escritores independientes desde notebooks, consola o dashboards.
- Los dashboards consumirán artefactos publicados o lecturas coordinadas cuando el escritor esté cerrado. No asumir acceso concurrente de varios procesos con lectura/escritura al archivo embebido. Ver [concurrencia](https://duckdb.org/docs/1.5/connect/concurrency).
- Para backup: adquirir el mismo lock, esperar que cierren las demás conexiones, abrir el escritor, ejecutar `CHECKPOINT`, cerrarlo y copiar el archivo cerrado. Incluir raw, reportes, artefactos, configuración, SQL, versiones y manifiesto de hashes. Copiar el backup fuera de la VM.
- No copiar un archivo mientras se escribe. Ante caída, conservar base y posibles archivos WAL para recuperación; no borrar WAL manualmente.
- Restaurar primero en un directorio de ensayo separado, con la misma versión DuckDB/código/configuración. Verificar apertura, migraciones, conteos y repetibilidad B0 antes de habilitar operación. La restauración operativa completa depende además de migrar y probar el registro de intentos y sus rutas.

## 6. Trabajo pendiente antes de usarlo en el pipeline

1. Adaptar registro de recepción y transacciones de ingesta a DuckDB, manteniendo contratos e idempotencia. Crear migraciones de intentos, publicaciones e ingestas en `ops`.
2. Adaptar lector de features y configuración de la CLI a `state/churn.duckdb`. Revisar usos de `sqlite3.Row`, `rowid`, `PRAGMA`, parámetros `:month`, `BEGIN IMMEDIATE` y la API de backup SQLite; no son un contrato portable.
3. Mantener prueba transaccional de datos + estado INGESTED y pruebas de reintento, bloqueo y recuperación. No convertir una base SQLite de ensayo mediante cambio de extensión; preferir reconstrucción controlada desde originales verificados.
4. Agregar validación de matriz, modelos, persistencia de scores/decisiones y marts de negocio/mantenimiento, a medida que definamos sus contratos. Cada estrategia decide sus envíos; no adoptar cupo fijo.
5. Probar instalación/restauración en VM y secuencia 202001–202006 con datos autorizados. Medir los 15 minutos incluyendo validaciones, SQL, scoring, salida y reportes; estos SQL sintéticos no certifican rendimiento.

## Evidencia

Pruebas aisladas `duckdb_tests/`: paridad exacta de las 634 features con golden sintético de Clara, NULL/float32 y overflow, persistencia al reabrir sin UDF Python, aislamiento de meses futuros e identificadores BIGINT/clave única. No prueban un adaptador productivo DuckDB. Las suites existentes siguen verificando el prototipo SQLite. Instalación cloud, datos reales, backup/restauración y aceptación del equipo/docentes: pendientes.
