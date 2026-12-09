# TP3 — Pipeline mensual de churn

Pipeline DMEyF 2026 en Python + DuckDB. Reutiliza la receta B0 y BASE_EQ de Clara e incorpora MAIN de Experimentos. Dos estrategias por mes, una recomendación oficial por cliente, CSV para marketing y dashboards acumulativos de negocio/Data Science con selectores de mes/modelo.

**[Empezar aquí: instalación, operación y validación del equipo](docs/00_EMPEZAR_AQUI.md).**

## Estado

**Enero–junio de 2020 completado en nube**, con ambos modelos, seis CSV para marketing y dashboards acumulativos. Febrero–junio tardaron 347–358 s por mes; enero tuvo cota conservadora de 333,35 s. Ganancia evaluada enero–abril: MAIN $651.200.000, BASE_EQ $609.400.000. Mayo/junio esperan etiquetas t+2. [Resultado, métricas y evidencia](docs/RESULTADO_SEIS_MESES_20261201.md).

236 pruebas locales aprobadas y CI exitoso del código ensayado. Pendientes: instalación independiente, imputación definitiva, política final de envíos sin cupo fijo, procedencia BASE_EQ, recuperación ante cortes y warning de limpieza de procesos observado en febrero. Los 4.500 envíos son provisionales; `probabilidad` contiene score nativo sin calibración BAJA+2. No se declara aceptación productiva.

## Experimento BayesianRidge (rama `bayesian-ridge`)

Comparación offline de MAIN nativo frente a MAIN reentrenado con imputación e indicadores, sin activar modelos en el pipeline. En mayo–octubre de 2019 dio **−$23,1 M acumulados** a 4.500 contactos por mes; se conserva MAIN nativo. [Resultado y gráficos](docs/RESULTADO_MAIN_RIDGE_SEIS_MESES_20261209.md), [contrato](docs/ENSAYO_MAIN_RIDGE_ENTRENADO.md) y [ampliación a seis meses](docs/AMPLIACION_MAIN_RIDGE_2019.md). Los modelos y scores privados no se publican. No mergear esta rama como una mejora productiva validada.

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
