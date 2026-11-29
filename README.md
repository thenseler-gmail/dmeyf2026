# TP 3 — Pipeline mensual de churn

Proyecto de DMEyF 2026. El objetivo es procesar un archivo mensual, generar una recomendación por cliente y actualizar un reporte acumulativo en menos de 15 minutos.

## Estado actual

Primer nodo implementado en `src/churn_pipeline/reception/`: recepción, originales, hashes, registro operativo SQLite, exclusividad y control de reintentos. Incluye pruebas unitarias por componente. El resto del DAG todavía no está implementado. Se conserva la referencia de Clara en `referencias/clara_v1/`.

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