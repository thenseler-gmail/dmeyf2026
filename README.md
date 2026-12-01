# TP 3 — Pipeline mensual de churn

Proyecto DMEyF 2026. Procesamiento mensual con scores para marketing y seguimiento acumulativo; objetivo final de menos de 15 minutos por mes.

## Estado actual

Disponibles recepción, validación, ingesta transaccional y features históricas B0 (634) y PAQ MAIN (1.653), con DuckDB o el prototipo SQLite. La matriz se valida estructuralmente antes de exportar. **Todavía faltan contratos por modelo, modelos, scores, campaña y dashboards.** Los ensayos sintéticos no certifican calidad ni rendimiento con datos reales. No hay despliegue en nube.

El código original revisado de Clara se conserva en `referencias/clara_v1/`; la receta B0 reutiliza su contrato y tiene comparación exacta contra una referencia sintética congelada.

## Ejecutar con DuckDB

Desde la raíz del proyecto, PowerShell con Python >=3.11:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install ".[duckdb]"
$env:PYTHONPATH = ''
.\.venv\Scripts\python.exe tools\check_installed_sql.py
.\.venv\Scripts\python.exe -m churn_pipeline --help
```

Para una operación nueva, con archivos mensuales completos en `inbox/`:

```powershell
.\.venv\Scripts\python.exe -m churn_pipeline inicializar-bd --root runs\mi_ensayo
.\.venv\Scripts\python.exe -m churn_pipeline cargar inbox\201911.csv --root runs\mi_ensayo --engine duckdb
.\.venv\Scripts\python.exe -m churn_pipeline cargar inbox\201912.csv --root runs\mi_ensayo --engine duckdb
.\.venv\Scripts\python.exe -m churn_pipeline cargar inbox\202001.csv --root runs\mi_ensayo --engine duckdb
.\.venv\Scripts\python.exe -m churn_pipeline features 202001 --root runs\mi_ensayo --engine duckdb --export-csv
```

Los archivos deben estar sin target, también el bootstrap histórico. `cargar` ejecuta nodos 01–03 bajo lock; `features` ejecuta la parte B0 del nodo 04. Se generan originales, evidencia de validación, datos en `state/churn.duckdb`, resumen de features con perfiles/validación y CSV opcional. Una matriz inválida devuelve código 8 y no reemplaza el CSV previo. Ver [contrato del nodo 05](docs/NODO_05_VALIDACION_FEATURES.md). `INGESTED` no significa campaña publicada.

La selección DuckDB es explícita: `--engine duckdb` en `recibir`, `cargar` y `features`. El valor predeterminado sigue siendo `sqlite` por compatibilidad con el prototipo. Se rechaza mezclar motores en el mismo root. Una base SQLite no se convierte cambiando su extensión.

Comandos independientes: `recibir` registra sin validar ni cargar; no ejecutarlo antes de `cargar` para el mismo mes, porque deja un intento inconcluso que requiere reconciliación. `validar archivo.csv --report reporte.json` verifica datos sin modificar estado. Opciones de configuración y códigos de error: `python -m churn_pipeline COMANDO --help` y contratos en `docs/`.

## Ensayo sintético reproducible

```powershell
.\.venv\Scripts\python.exe tools\smoke_duckdb.py --root runs\nuevo_ensayo_sintetico
```

Requiere un root inexistente. Usa el paquete instalado para cargar bootstrap 201911–201912 y procesar 202001–202006 sintéticos, comparar enero con las 634 columnas de referencia y comprobar reintento sin duplicación. Conserva base y `reports/smoke_duckdb.json`. Nunca reemplaza un ensayo anterior.

## Pruebas

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -B -m unittest discover -s integration_tests -v
.\.venv\Scripts\python.exe -B -m unittest discover -s duckdb_tests -v
```

Para probar fuentes sin reinstalar: `$env:PYTHONPATH = "$PWD/src"`. Para verificar el paquete instalado, dejarlo vacío. GitHub Actions verifica instalación y suites en Windows/Linux con Python 3.11/3.14. El ensayo sintético completo también se ejecuta en CI.

## Documentación y workspace

- [Instalación y operación DuckDB](docs/INSTALACION_DUCKDB.md), [ensayo local](docs/ENSAYO_LOCAL_DUCKDB.md) y [preparación de nube](docs/INSTALACION_NUBE.md).
- [Consigna original](docs/CONSIGNA_ORIGINAL.md), [DAG](docs/DAG_EQUIPO.md), [decisiones por nodo](docs/DECISIONES.md) y [memoria del proyecto](MEMORIA.md).
- Código productivo: `src/churn_pipeline/`; contratos: `config/`; SQL: `src/churn_pipeline/sql/duckdb/`; pruebas: `tests/`, `integration_tests/` y `duckdb_tests/`.

Abrir `tp3.code-workspace` en VS Code. Proyecto independiente de `Tp_experimentos`. Remoto `thenseler-gmail/dmeyf2026`, rama `tp3-pipeline`; `main` conserva los otros trabajos. Entornos, datos, bases, resultados y `runs/` están excluidos de Git.

## Calidad para el dashboard

Errores y warnings de `cargar/features --engine duckdb` se guardan en `ops.validation_runs`/`ops.validation_issues`, con snapshot del reporte. Las vistas `marts.validation_runs_latest` y `marts.validation_issues_latest` muestran resultados actuales sin duplicar reintentos. Ver [contrato, consultas y límites](docs/OBSERVABILIDAD_CALIDAD.md). Aplicar la nueva migración con inicializar-bd antes de operar una base anterior.

## Próximo nodo: scoring

[Comparación Clara y último MAIN/Optuna27](docs/REVISION_CANDIDATOS_SCORING.md) y [contrato del nodo06](docs/NODO_06_SCORING.md). config/scoring_candidates.json es un inventario inactivo de diseño; no configura modelos en ejecución ni contiene pesos. Disponible puntuar para un release explícito; scoring de dos estrategias y campaña todavía pendientes.

## Adaptación MAIN + BASE_EQ

Receta PAQ del último MAIN disponible en SQL con --plan config/features_paq_main.json; B0 se mantiene para BASE_EQ de Clara. [Semántica, paridad y comandos](docs/PAQ_MAIN_ADAPTACION.md). tools/smoke_main_baseeq.py ensaya ambas recetas con datos sintéticos. La selección está en fase de adaptación: pesos MAIN ya exportados/verificados; faltan BASE_EQ y contratos/reglas de envío para la operación completa.

## Entrenamiento offline y releases

[Tutorial de entrenamiento y despliegue de pesos](docs/MODELOS_DEPLOY.md). MAIN27 se entrena una vez con 2019, separado del pipeline mensual. `tools/train_main_2019.py` verifica fuentes y exporta 20 modelos nativos; `tools/model_release.py` verifica/instala releases inmutables. Entrenamiento cloud completado el 2026-11-30:20modelos exportados y verificados, sin activación comercial. La instalación no activa estrategias ni resuelve todavía reglas de envío/scoring mensual.

## Inferencia de release explícito

`python -m churn_pipeline puntuar <mes> --root <runtime> --release <release-completo> --plan config/features_paq_main.json` calcula scores por lotes desde DuckDB y registra calidad para DS. Instalar extra `[duckdb,models]`. [Comandos, validaciones y pendientes](docs/NODO_06_SCORING.md). Todavía no genera enviar ni campaña; espera el release MAIN completo y luego la adaptación del contrato de BASE_EQ.

## Scores en DuckDB

puntuar guarda resultados automáticamente, por cliente/mes/estrategia/release y sin duplicar reintentos. Aplicar migración009 mediante inicializar-bd. Recuperación sin recalcular: `python -m churn_pipeline persistir-scores --root <runtime> --report <reporte-scoring>`. [Contrato y consultas](docs/NODO_07_PERSISTENCIA_SCORES.md). El servicio final desatendido y las políticas de envío siguen pendientes.

## Ensayo desatendido hasta marketing y dashboards

`python -m churn_pipeline vigilar --root <runtime> --config config/e2e_trial.json` procesa CSVcompletos de input/ hasta output/churn_<mes>.csv y dashboards/negocio.html + data_science.html. MAIN20modelos yBASE_EQ3modelos, scoring paralelo y escrituras coordinadas. Política provisionalMAIN4500; imputación pendiente preserva faltantes. [Configuración, instalación, límites y prueba](docs/ENSAYO_PUNTA_A_PUNTA.md). No supone aceptación productiva ni rentabilidad/calibración.
