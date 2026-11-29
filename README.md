# TP 3 — Pipeline mensual de churn

Proyecto de DMEyF 2026. El objetivo es procesar un archivo mensual, generar una recomendación por cliente y actualizar un reporte acumulativo en menos de 15 minutos.

## Estado actual

Esqueleto del pipeline nuevo y referencia versionada del avance de Clara en `referencias/clara_v1/`. La referencia contiene un motor previo; todavía no está integrado en `src/churn_pipeline`. No requiere instalar dependencias para revisar la estructura.

## Workspace

Abrir `tp3.code-workspace` en VS Code para trabajar únicamente sobre este proyecto. Este directorio tiene su propio repositorio Git y se ubica al mismo nivel que `Tp_experimentos`.

## Estructura

```text
config/             Configuración versionada del pipeline
docs/               Consigna, decisiones y próximos pasos
referencias/        Código original de Clara y procedencia
src/churn_pipeline/ Código del pipeline (pendiente)
tests/              Pruebas (pendientes)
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

Acordar el entorno Python y las dependencias antes de implementar. Ver `docs/PROXIMOS_PASOS.md` y `docs/CONSIGNA.md`.

No se copiaron datos, credenciales ni código del proyecto anterior. El remoto es `https://github.com/thenseler-gmail/dmeyf2026.git`, rama dedicada `tp3-pipeline`. El pipeline vive en la raíz de esa rama; `main` conserva los otros trabajos. No hay recursos de nube configurados.

Para retomar el trabajo, leer primero `MEMORIA.md`. La consigna original está en `docs/CONSIGNA_ORIGINAL.md`.

Ver docs/IMPORTACION_CLARA.md para el alcance de la referencia y docs/REVISION_CLARA_DAG.md para los gaps y DAG propuesto.
