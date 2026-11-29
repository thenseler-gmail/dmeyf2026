# Próximos pasos

Trabajar por etapas, revisando cada una antes de avanzar.

1. **Workspace y repositorio local:** estructura inicial creada. Ubicación acordada: carpeta hermana de `Tp_experimentos`. Crear el remoto GitHub cuando se solicite.
2. **DAG:** acordar pasos, dependencias, entradas y salidas; definir contratos, validaciones y recuperación ante fallos antes de implementar cada paso.
3. **Entorno y diseño:** elegir Python y dependencias; definir dos estrategias, recomendación principal, política de envíos, historia necesaria y contrato de etiquetas para evaluación.
4. **Implementación por pasos:** implementar los nodos del DAG acordado y llegar al procesamiento de un primer mes con un comando manual.
5. **Operación:** agregar registro de meses, recuperación ante fallos, logs y reporte acumulativo.
6. **Validación:** ejecutar 202001–202006 en orden, verificar ausencia de información futura y medir el tiempo completo por mes.

## Antecedentes a revisar cuando corresponda

El proyecto de experimentación conserva `pipeline/funciones.py`, `pipeline/parametros.py` y la documentación de PAQ_P3 y Optuna. No forman parte de las dependencias de este proyecto.

No se han elegido modelos ni copiado hiperparámetros en esta etapa.
