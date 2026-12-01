# TP3 — Pipeline mensual de churn

Pipeline DMEyF 2026 en Python + DuckDB. Reutiliza la receta B0 y BASE_EQ de Clara e incorpora MAIN de Experimentos. Dos estrategias por mes, una recomendación oficial por cliente, CSV para marketing y dashboards acumulativos de negocio/Data Science con selectores de mes/modelo.

**[Empezar aquí: instalación, operación y validación del equipo](docs/00_EMPEZAR_AQUI.md).**

## Estado

Ensayo real de enero de 2020 completado en nube:142.929 clientes, MAIN (20 pesos) y BASE_EQ (3 pesos) en paralelo, persistencia, envíos, CSV y dashboards. Workflow: 328,66 s; cota externa conservadora: 333,35 s (<15 min). Evaluación posterior con fotos completas hasta marzo: MAIN ganancia del TP $264.550.000 / AUC 0,944231; BASE_EQ $256.850.000 / AUC 0,939809. [Evidencia y límites](docs/RESULTADO_ENSAYO_20261201.md).

Pendientes: secuencia real enero–junio, instalación independiente, imputación definitiva, política final de envíos sin cupo fijo y recuperación general ante cortes. Los 4.500 envíos actuales son provisionales; BASE_EQ es solo comparación por procedencia incompleta de su target. `probabilidad` contiene score nativo, aún sin calibración BAJA+2. No se declara aceptación productiva.

## Instalar y ejecutar

Python >=3.11, desde el proyecto:

```bash
python -m venv .venv
.venv/bin/python -m pip install '.[duckdb,models]'
.venv/bin/python tools/check_installed_sql.py
.venv/bin/python -m churn_pipeline --help
```

En Windows usar `.venv\Scripts\python.exe`. Datos y pesos no están en Git: seguir la [guía de VM](docs/GUIA_INSTALACION_VM.md) para instalarlos, cargar historia y preparar configuración. Después:

```bash
.venv/bin/python -m churn_pipeline inicializar-bd --root /ruta/runtime
.venv/bin/python -m churn_pipeline vigilar --root /ruta/runtime --config /ruta/runtime/workflow.json
```

Entregar archivos completos como `input/<yyyymm>.csv.part` y renombrar a `.csv`. El watcher encadena el DAG; consumir `output/churn_<yyyymm>.csv` al existir el marcador `.ready.json`. No ejecutar dos procesos contra el mismo runtime. DuckDB persiste en `state/churn.duckdb`, sin servicio/puerto de BD. Los comandos de ingesta aislada requieren `--engine duckdb`; SQLite queda como prototipo.

## Guías

- [VM propia](docs/GUIA_INSTALACION_VM.md), [VM compartida](docs/ACCESO_VM_EQUIPO.md), [operación y backup](docs/MANUAL_OPERACION.md).
- [Nuevo modelo y rollback](docs/MODELOS_DEPLOY.md), [dashboards y métricas](docs/DASHBOARDS_Y_METRICAS.md).
- [DAG vigente](docs/DAG_VIGENTE.md), [decisiones](docs/DECISIONES.md), [consigna](docs/CONSIGNA_ORIGINAL.md).
- [Checklist](docs/01_CHECKLIST_VALIDACION.md), [devolución](docs/02_DEVOLUCION_RESULTADOS.txt), [memoria](MEMORIA.md).

## Pruebas y estructura

```bash
.venv/bin/python -B -m unittest discover -s tests -v
.venv/bin/python -B -m unittest discover -s integration_tests -v
.venv/bin/python -B -m unittest discover -s duckdb_tests -v
```

Código en `src/churn_pipeline/`, SQL versionado en `src/churn_pipeline/sql/duckdb/`, contratos en `config/`. No editar migraciones ya aplicadas. Datos, pesos, BD y resultados quedan fuera de Git. Abrir `tp3.code-workspace` en VSCode.

Repositorio `thenseler-gmail/dmeyf2026`, rama `tp3-pipeline`; `main` conserva otros trabajos. Proyecto independiente de `Tp_experimentos`. Referencia de Clara conservada en `referencias/clara_v1/`, sin modificar su entrega privada.
