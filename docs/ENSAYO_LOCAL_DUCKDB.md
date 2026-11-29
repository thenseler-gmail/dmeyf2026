# Ensayo local con DuckDB

Instalación ejecutada en Windows, Python 3.14.6 y DuckDB 1.5.6, dentro de `.venv` propio de `dmeyf-tp3-pipeline`. No se modifica el entorno de `Tp_experimentos`.

## Qué se prueba

Recepción → validación → ingesta → features B0, mediante CLI del paquete instalado. Bootstrap sin target 201911–201912 y seis meses 202001–202006 **sintéticos**, derivados del golden de Clara. Enero se compara exactamente con sus 634 columnas y tres clientes. Febrero–junio reutilizan los valores de enero cambiando el mes: verifican calendario, estado y continuidad; no son datos reales ni validan desempeño comercial.

También se verifica reintento idéntico sin duplicación, rollback, bloqueo de escritor, rechazo de duplicados y corrección preservando primera llegada/originales, historia incompleta y rechazo de recetas no instaladas. El reporte registra tiempos del recorrido implementado, desde escribir el archivo sintético hasta completar carga/features; no acredita el SLA del TP, porque faltan modelos, salida comercial y dashboards y el volumen es mínimo.

## Entorno y archivos creados

- Intérprete: `.venv/Scripts/python.exe`.
- Paquete instalado: `.venv/Lib/site-packages/churn_pipeline/`.
- Base de ensayo: `runs/duckdb_smoke/state/churn.duckdb`.
- Originales por intento: `runs/duckdb_smoke/raw/`.
- Reportes y evidencia: `runs/duckdb_smoke/reports/`, incluido `smoke_duckdb.json`.
- Matrices: `runs/duckdb_smoke/artifacts/features/<plan_sha>/<mes>.csv`.

Estos productos y el entorno no se publican en Git. `tools/smoke_duckdb.py` permite regenerarlos en un root nuevo, sin borrar el anterior. No usar el root sintético para cargar datos reales.

## Repetir desde PowerShell

Desde la raíz del proyecto:

```powershell
$env:PYTHONPATH = ''
.\.venv\Scripts\python.exe -m pip install ".[duckdb]"
.\.venv\Scripts\python.exe tools\check_installed_sql.py
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -B -m unittest discover -s integration_tests -v
.\.venv\Scripts\python.exe -B -m unittest discover -s duckdb_tests -v
.\.venv\Scripts\python.exe tools\smoke_duckdb.py --root runs\otro_ensayo
```

Si se modifica `src/` o un `.sql`, reinstalar antes de operar el paquete. El código ejecutado se identifica por hash: modificarlo impide reutilizar silenciosamente una carga hecha con otra versión. Para ensayar una versión nueva, usar otro root o definir una migración/reproceso explícito; no editar versiones guardadas en BD.

## Consultar la base

Sin ejecuciones escritoras activas:

```powershell
.\.venv\Scripts\python.exe -c "import duckdb; db=duckdb.connect('runs/duckdb_smoke/state/churn.duckdb', read_only=True); print(db.execute('SELECT month,rows FROM ops.ingestions ORDER BY month').fetchall()); db.close()"
```

Se esperan ocho meses ingeridos (dos de bootstrap y seis de ensayo), ningún registro de campaña publicada y reintento de junio `ALREADY_INGESTED`. Consultar `reports/smoke_duckdb.json` para evidencia y tiempos de esta máquina. No abrir la base desde otro proceso mientras la CLI escribe.

## Pendiente

Validación de matriz, segunda estrategia/receta, modelos, scores y decisiones de envío, salida comercial y dos dashboards. Después: ensayo con meses reales autorizados, recuperación/backup y despliegue en VM. Este ensayo no implica aceptación del equipo o docentes.
