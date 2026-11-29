# TP 3 — Pipeline mensual de churn

Proyecto de DMEyF 2026. El objetivo es procesar un archivo mensual, generar una recomendación por cliente y actualizar un reporte acumulativo en menos de 15 minutos.

## Estado actual

Nodos disponibles: recepción, validación e ingesta en `src/churn_pipeline/`. El comando `cargar` ejecuta los tres bajo el mismo bloqueo y persiste el mes en SQLite. Todavía faltan historia/features, modelos y publicación del pipeline completo. Se conserva la referencia de Clara en `referencias/clara_v1/`.

## Workspace

Abrir `tp3.code-workspace` en VS Code para trabajar únicamente sobre este proyecto. Este directorio tiene su propio repositorio Git y se ubica al mismo nivel que `Tp_experimentos`.

## Estructura

```text
config/             Configuración versionada del pipeline
docs/               Consigna, decisiones y próximos pasos
referencias/        Código original de Clara y procedencia
src/churn_pipeline/ Componentes del pipeline, empezando por reception/
tests/              Pruebas unitarias por componente
input/              Archivos mensuales <yyyymm>.csv
output/             Entregas churn_<yyyymm>.csv
reports/            Reporte acumulativo y métricas
artifacts/          Modelos y metadatos de entrenamiento
data/               Datos de entrenamiento e historia local
state/              Registro de procesamiento y recuperación
logs/               Logs de ejecución
```

Los datos, modelos, salidas, logs y estado de ejecución están excluidos de Git. Se conservan archivos `.gitkeep` para documentar las carpetas vacías.

## Próximo paso

Revisar el nodo 02 de validación y continuar por etapas. Ver `docs/DAG_EQUIPO.md`, `docs/NODO_01_RECEPCION.md` y `docs/PROXIMOS_PASOS.md`.

No se copiaron datos, credenciales ni código del proyecto anterior. El remoto es `https://github.com/thenseler-gmail/dmeyf2026.git`, rama dedicada `tp3-pipeline`. El pipeline vive en la raíz de esa rama; `main` conserva los otros trabajos. No hay recursos de nube configurados.

Para retomar el trabajo, leer primero `MEMORIA.md`. La consigna original está en `docs/CONSIGNA_ORIGINAL.md`.

Ver docs/IMPORTACION_CLARA.md para el alcance de la referencia y docs/REVISION_CLARA_DAG.md para los gaps y DAG propuesto.

## Pruebas unitarias

El nodo 01 usa únicamente biblioteca estándar de Python >=3.11. Desde la raíz, en PowerShell:

```powershell
$env:PYTHONPATH = "$PWD/src"
python -B -m unittest discover -s tests -v
```

En Linux: `PYTHONPATH=src python -B -m unittest discover -s tests -v`.

El workflow raíz configura estas pruebas en Linux/Windows con Python 3.11/3.14. No se han realizado todavía pruebas de integración ni aceptación en nube.
## Ejecución por línea de comando

Desde la raíz del proyecto, en PowerShell:

```powershell
$env:PYTHONPATH = "$PWD/src"
python -m churn_pipeline --help
python -m churn_pipeline recibir --help
python -m churn_pipeline recibir .\inbox\202001.csv --root .
```

El archivo debe existir y estar completo en inbox u otra ubicación fuera de input. El nombre es yyyymm.csv. `--root` indica dónde crear raw/, input/ y state/registry.sqlite3. Por defecto se usa el directorio actual. Para separar código y operación se puede indicar otra carpeta persistente.

Opcional: `--metadata ruta/al/metadata.json` (objeto JSON UTF-8). La CLI registra un hash del código fuente ejecutado y de su configuración efectiva; no interpreta todavía config/pipeline.toml como configuración operativa.

Salida JSON por stdout con RECEIVED, rutas, hash y estado de recepción. Los errores se escriben en stderr. Códigos: 0 recepción terminada o entrega ya publicada; 1 fallo operativo; 2 entrada/argumentos inválidos; 3 otra ejecución activa; 4 conflicto con mes publicado; 5 requiere reconciliación; 130 interrupción del usuario.

**RECEIVED no es una campaña terminada.** El comando actual solo ejecuta el nodo 01. Deja el intento recibido para los próximos pasos; volver a recibir ese mes sin completar o reconciliar el intento devuelve código 5. No borrar la BD ni marcar publicaciones para eludir ese control. Todavía falta implementar la continuación y recuperación del DAG.

No se necesita instalación para `python -m` con PYTHONPATH. Alternativamente, instalado el proyecto con `python -m pip install -e .`, el mismo comando está disponible como `churn-pipeline recibir ...`.

## Validación de datos — nodo 02

```powershell
$env:PYTHONPATH = "$PWD/src"
python -m churn_pipeline validar .\input\202001.csv --report .\reports\validacion_202001.json
```

Código 0 si no hay errores bloqueantes; 6 si los datos son inválidos. `--schema` selecciona contrato, `--month` permite validar una copia archivada y `--reference` admite un reporte previo válido. El comando no modifica datos ni el estado mensual. Ver [contrato y reglas](docs/NODO_02_VALIDACION.md) y [decisiones pendientes](docs/decisiones/02-validacion.md).
## Integración de recepción y validación

```powershell
$env:PYTHONPATH = "$PWD/src"
python -B -m unittest discover -s integration_tests -v
```

Seis casos con componentes reales, CSV sintéticos y SQLite temporal. La composición Python parcial está en `src/churn_pipeline/pipeline.py`; no es todavía el ejecutor mensual completo. Ver [alcance y decisiones](docs/INTEGRACION_01_02.md).

## Carga integrada — nodos 01 a 03

```powershell
$env:PYTHONPATH = "$PWD/src"
python -m churn_pipeline cargar .\inbox\202001.csv --root .
```

Recibe, valida y carga `clientes_mes` en `state/registry.sqlite3`. Repetir un archivo idéntico con las mismas versiones reutiliza la carga. Otro archivo para ese mes se rechaza. El estado INGESTED no equivale a campaña publicada. Para ensayar sin tocar datos previos, usar un directorio de operación nuevo con `--root`.

Ver [contrato de ingesta](docs/NODO_03_INGESTA.md) y [decisiones](docs/decisiones/03-ingesta.md). SQLite es el adaptador inicial para una VM, pendiente de validación de arquitectura. Verificación local actual: 93 pruebas unitarias y 10 de integración aprobadas.
## Instalación en nube

[Guía progresiva de instalación en Google Cloud](docs/INSTALACION_NUBE.md): VM, versión del código, entorno, creación explícita de SQLite, pruebas, carga, respaldo y restauración pendiente. Es un procedimiento preparado, todavía no ejecutado en nube. Se actualizará con cada nodo.

## Features B0 — primera parte del nodo 04

```powershell
$env:PYTHONPATH = "$PWD/src"
python -m churn_pipeline features 202001 --root .
```

Calcula 634 features B0 desde SQLite, sin modificar datos ni publicar el mes. Para enero requiere cargar previamente 201911 y 201912 sin target. --export-csv materializa la matriz en artifacts/features; sin esa opción solo guarda resumen agregado. Ver [contrato y bootstrap](docs/NODO_04_FEATURES.md) y [decisiones](docs/decisiones/04-features.md).

Paridad exacta con resultado sintético congelado de la función original de Clara. No equivale a aceptación de todos los meses, modelos ni familia PAQ. Verificación local actual: 109 unitarios y 12 tests de integración aprobados. Producción y suites obligatorias continúan sin dependencias externas.
## SQL de features

[Consultas SQLite versionadas](src/churn_pipeline/sql/sqlite/features_b0.sql) y [guía de ejecución](docs/SQL_FEATURES.md). Se ejecutan contra la base cargada en cada mes; Python coordina y registra churn_f32 para mantener precisión. No son una migración que se ejecute una única vez al instalar.

## Base de datos elegida: DuckDB

[Instalación de DuckDB y rutinas SQL](docs/INSTALACION_DUCKDB.md): entorno, scripts ordenados, macros persistentes, verificación, backups y pendientes de migración. Los SQL iniciales están probados con datos sintéticos; la CLI existente todavía usa SQLite. Para verificar solo el catálogo DuckDB: instalar `python -m pip install ".[duckdb]"` y ejecutar `python -B -m unittest discover -s duckdb_tests -v`.

Avance de migración: `DuckDBRegistry` y `install_catalog` implementados y probados; instalación explícita bajo lock con historial/checksums. La misma suite `duckdb_tests/` incluye contratos de recepción/validación reales con DuckDB. La CLI aún no selecciona el nuevo motor: falta migrar ingesta y lector para mantener una sola base por ejecución.
