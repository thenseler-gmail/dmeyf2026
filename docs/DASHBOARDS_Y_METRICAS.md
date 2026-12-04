# Dashboards y contrato de métricas

Ambos HTML tienen selectores de **mes** y **modelo** (MAIN / BASE_EQ). Se generan desde agregados de DuckDB; son archivos autónomos, sin conexión de BD desde el navegador. Para actualizar, el pipeline vuelve a generarlos y el usuario refresca. El selector no vuelve a puntuar ni modifica la recomendación oficial. Aparecen meses con campañas registradas/publicadas, no todos los meses del calendario.

## Negocio

Para el mes/modelo elegido: clientes, envíos, ganancia del mes, ganancia acumulada, AUC BAJA+2, distribución de scores, comparación entre estrategias y tabla histórica hasta ese mes. El acumulado suma una campaña por mes del **modelo seleccionado**, solo donde haya evaluación. MAIN y BASE_EQ son alternativas: sus ganancias no se suman como una campaña conjunta. Se informa la cobertura de meses evaluados.

**Ganancia del mes** según el payoff congelado de MAIN (`config/evaluation_main.json`):

```text
ganancia = contactos BAJA+2 × 1.072.500
         + contactos de otras clases × (-27.500)
```

No contactar aporta cero. `1.072.500` ya es la ganancia neta por acierto: no volver a descontar el costo. Es la métrica económica del TP, no ingreso causal comprobado del banco. Cambiar el payoff exige una versión registrada de evaluación.

**AUC** mide ordenamiento del score en toda la población del mes, con BAJA+2 positiva y BAJA+1/CONTINUA negativas; usa rango promedio ante empates. No depende de cuántos clientes se envían. Si la población tiene una sola clase, no está definida y queda NULL. No se calcula solo sobre los seleccionados.

## Etiquetas con rezago t+2

La regla de MAIN sobre fotos completas es:

- Cliente de t ausente en t+1: BAJA+1.
- Presente en t+1 y ausente en t+2: BAJA+2.
- Presente en las tres fotos: CONTINUA.

Por ejemplo, noviembre requiere diciembre y enero; enero requiere febrero y marzo. Debe validarse que las fotos son completas, únicas y corresponden a la población correcta. Una extracción parcial no es evidencia de una baja. Feedback se guarda separado de features/scores; nunca se utiliza para cambiar el modelo ni los envíos de una campaña ya publicada. La evaluación debe mostrar hasta qué mes se observaron etiquetas.

El código incluye evaluación de campañas maduras cuando ingresa t+2, y CLI `evaluar` para feedback explícito. La evaluación de enero con fotos completas fue ejecutada; el encadenamiento automático se verificó después al completar enero–junio, evaluando enero–abril. Ver RESULTADO_SEIS_MESES_20261201.md.

Si hay un archivo oficial de etiquetas usar el contrato de `evaluation.py` y su metadata de fuente; no declarar oficial una etiqueta reconstruida. La interfaz no inventa ganancias o AUC cuando faltan etiquetas. El reporte muestra `Pendiente`, no cero.

## Mantenimiento de Data Science

Incluye calidad por nodo, severidad/código/cantidad de warnings y errores, duración donde esté registrada, release/modelo, plan/huellas, semántica del score y perfiles de faltantes. Los eventos persisten en DuckDB aunque no generen una campaña. Un fallo que detiene el workflow no necesariamente regenera el HTML: revisar logs y tablas de calidad para incidentes nuevos. No es aún un monitor en tiempo real ni tiene alertas externas.

El **score medio** es el promedio del score de todos los clientes. El **score medio seleccionado** es el promedio entre aquellos con enviar=1. Son diagnósticos técnicos del modelo, no tasas reales de baja ni ganancias; se presentan en detalles técnicos del dashboard DS. No comparar sus valores como probabilidades calibradas entre modelos con distintos targets/pesos.

MAIN usa score binario ponderado (BAJA+1/+2, mayor peso BAJA+2). BASE_EQ mantiene target/pesos sin procedencia completa y se admite solo como comparación. Drift contra una referencia de entrenamiento versionada, curvas de ganancia, métricas de calibración y alertas todavía requieren desarrollo/decisión; no se presentan como implementados.

## SQL y trazabilidad

Migración `013_evaluation.sql`: `core.delivery_campaigns`, `core.feedback_batches`, `core.feedback_labels`, `core.campaign_evaluations` y vista `marts.campaign_performance`. Guarda identidad de campaña, fuente/fecha de maduración, huellas, payoff y evaluaciones sin reemplazar la campaña original. Una repetición idéntica no duplica resultados. La vista toma la última evaluación registrada por campaña; no hay aún prioridad automática de etiquetas oficiales sobre reconstruidas.

Las publicaciones originales son inmutables. Evaluar después actualiza los HTML convencionales; no reescribe el bundle original ni su recibo. Para auditar la evaluación conservar también los reportes de evaluación y sus fuentes. El HTML no incluye IDs de clientes; BD, feedback y CSV marketing son privados.

## Evaluar un feedback explícito

Con el servicio detenido, usar un CSV de feedback completo con encabezado exacto `numero_de_cliente,clase_ternaria` y clases `BAJA+1`, `BAJA+2`, `CONTINUA`. Debe cubrir exactamente la población del mes publicado, sin duplicados. Su metadata JSON identifica `month`, `label_as_of`, `source_type` y `for_evaluation_only=true`. Para fotos observadas también requiere `source_months` y `monthly_counts` (por mes: mes, cantidad de filas, clientes únicos); conservar origen y hashes como evidencia, no inventar recuentos.

Ejemplo de relectura del feedback ya generado, desde el checkout con las variables de la guía:

```bash
.venv/bin/python -m churn_pipeline evaluar --root "$PIPE_ROOT" \
  --labels "$PIPE_ROOT/feedback/202001.csv" \
  --source "$PIPE_ROOT/feedback/202001.source.json" \
  --economics "$CODE/config/evaluation_main.json" \
  --official-strategy tp_main_optuna27
```

Una repetición idéntica conserva la evaluación. Cambiar fuente/etiquetas genera otra evaluación trazable; revisar la precedencia de la vista antes de cargar revisiones. Si la BD se recuperó desde otra VM y los recibos originales apuntan a rutas inaccesibles, `--receipt /ruta/receipt.json` permite registrar las campañas desde una copia del recibo; verificar que corresponde a esa BD. No reemplaza la reconciliación general de paths de publicaciones.

El comando regenera los dashboards convencionales. El servicio debe continuar detenido mientras se evalúa manualmente y reactivarse después de verificar el resultado. No poner el feedback en `input/` ni agregar clases a los archivos mensuales.


## Gráficos, alertas y Quarto — 4/12/2026

Ver [guía actualizada](DASHBOARDS_QUARTO.md): ganancia mensual/acumulada de ambos modelos, warnings únicos con detalle completo y plantilla Quarto elegida por Tomás. El workflow ya genera tres HTML; la presentación Quarto se probó localmente como capa opcional y aún no forma parte de la ejecución mensual cloud.
