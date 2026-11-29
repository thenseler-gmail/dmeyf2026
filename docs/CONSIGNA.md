# Requisitos del TP 3

Resumen de la consigna compartida por Tomás. Este documento registra requisitos; no acredita que estén implementados.

- Definir estrategias y modelos únicamente con datos de 201901–201912. Diciembre de 2019 no tiene target.
- Se permite reentrenar mes a mes respetando el límite de tiempo. La incorporación de datos o etiquetas posteriores debe aclararse antes de implementarla; no se asume autorizada para entrenar.
- Leer `input/<yyyymm>.csv`, separado por comas, con encabezado y sin clase.
- Cada archivo se procesa una sola vez; se debe diseñar la recuperación ante interrupciones sin duplicar una entrega completada.
- La ejecución puede iniciarse manualmente.
- Ejecutar al menos dos modelos o estrategias y entregar una sola recomendación por cliente. Comparar las alternativas en el reporte.
- Completar salida y actualización del reporte en un máximo de 15 minutos desde la copia del archivo en `input/`, incluyendo el tiempo previo al inicio manual.
- Escribir `output/churn_<yyyymm>.csv`, separado por comas, con encabezado y columnas `numero_de_cliente`, `probabilidad`, `enviar` (1 o 0). Se admiten campos comerciales adicionales.
- Actualizar un reporte acumulativo de control y evolución de modelos.
- Probar la secuencia completa 202001–202006 antes de clase.
- Durante la clase se procesarán archivos equivalentes a 202007, 202008 y 202009, de a uno.
- Compartir un repositorio GitHub con README claro. Fecha y usuarios con acceso pendientes de la cátedra.

## Evaluación

Calidad y estabilidad de scores; exploración y justificación de estrategias; calidad de medición; industrialización y facilidad de operación por todo el equipo.

## Aclaraciones para el diseño

El input sin clase permite monitorear datos, distribuciones, scores y envíos. Ganancia realizada y métricas supervisadas requieren etiquetas posteriores. Queda pendiente definir cómo llegarán esas etiquetas y cómo se incorporarán al reporte.

Las variables históricas deben calcularse con información disponible al momento de cada mes. Es necesario definir qué historia se conserva y cómo se inicia enero de 2020.
