# Nodo 05 — Validación estructural de features

Fecha: 2026-11-30. Implementado después del cálculo B0 y antes de publicar su CSV opcional. Se ejecuta automáticamente dentro de `features`, tanto con DuckDB como con el prototipo SQLite. No agrega una segunda lectura de la matriz ni modifica datos. Este nodo es distinto de la validación del archivo raw: verifica la salida de los joins y transformaciones.

## Contrato

Entrada: columnas reales de la consulta, contrato del plan, filas calculadas y población del mes en el mismo snapshot SQL. Salida: `validation` dentro del reporte de features, con estado VALID, VALID_WITH_WARNINGS o INVALID, perfiles agregados y elegibilidad para la futura validación específica de modelo.

La lista ordenada de IDs de origen se resume con SHA256 sobre `id` decimal y salto de línea. Se compara con la lista emitida por la matriz; junto con orden estricto, IDs enteros y conteo, detecta duplicación, omisión, reemplazo y desorden sin mantener todos los IDs en memoria. No registra IDs individuales en el reporte. Es un control de cobertura; la consulta causal y las pruebas de paridad siguen siendo necesarias para validar las fórmulas.

| Control | Tratamiento |
| --- | --- |
| Nombres y orden exactos, ID + features del plan | Bloquea |
| Ancho de cada fila, población no vacía y conteo esperado | Bloquea |
| IDs enteros no negativos int64, únicos y ordenados | Bloquea |
| Misma población que el mes raw | Bloquea |
| Valores numéricos finitos dentro del rango float32 | Bloquea |
| NULL, columna sin observaciones o constante | Informa; no imputa ni bloquea por sí solo |
| Fila sin ninguna feature observada | Advierte |
| Meses faltantes con override diagnóstico explícito | No elegible para validación de modelo |

Se conservan nulos legítimos de historia ausente por cliente. Los perfiles incluyen observados, nulos, ceros, fracción faltante y extremos por columna. Los extremos no se usan para cambiar datos ni inventar umbrales. No se eligen reglas específicas de imputación ni tolerancias de drift antes de conocer los modelos.

`passed=true` solo significa que pasaron los controles estructurales. `eligible_for_model_validation=true` requiere además historia completa. `model_contract_status=PENDING` deja explícito que todavía no se comprobó compatibilidad con un modelo entrenado; no significa autorización de scoring o campaña.

## Ejecución y fallos

```powershell
.\.venv\Scripts\python.exe -m churn_pipeline features 202001 --root runs\mi_ensayo --engine duckdb --export-csv
```

Reporte en `reports/features/<mes>_<plan_sha>.json`. Contiene versiones de código/plan, linaje, cobertura y `validation`. Sin export también se valida. Si se detecta una matriz inválida: código CLI **8**, estado INVALID_FEATURES, reporte INVALID y `output=null`. No se reemplaza un CSV previo y se limpia el temporal. El conteo/cálculo de la BD no se modifica y no se publica campaña.

Un CSV anterior puede seguir existiendo después de un rechazo: no consumirlo solo por ruta; revisar reporte vigente y hash de salida. JSON y CSV no comparten transacción. Errores SQL, overflow detectado por la macro, historia faltante y errores de esquema pueden ocurrir antes de producir filas y conservan sus códigos anteriores; no se disfrazan como un reporte de matriz completa. El futuro ejecutor debe propagar cualquier error y nunca continuar hacia modelos con un reporte anterior.

`FeatureReader.rows` continúa siendo una API SQL de bajo nivel para pruebas y composición: no representa una matriz aprobada. La integración futura de modelos deberá consumir datos validados y además verificar su contrato de columnas/precisión/faltantes, dentro del lock y con el mismo linaje. No se implementaron modelos en este paso.

## Pruebas y límites

Pruebas unitarias de perfiles, nulos, valores no numéricos/no finitos/overflow, IDs, población, ancho y columnas. Prueba de exportación rechazada preservando el archivo anterior y reporte CLI. Integración DuckDB con consulta deliberadamente alterada que devuelve otros clientes con el mismo conteo: el nodo detecta el error y conserva el export previo. La paridad B0 de Clara no cambia.

Validación con meses reales, volumen, contratos por modelo y aceptación del equipo/docentes pendientes. Ver [decisiones](decisiones/05-validacion-features.md).

## Evidencia para dashboard

Con DuckDB, cada cálculo registra su dictamen y hallazgos en el [historial de calidad](OBSERVABILIDAD_CALIDAD.md). Incluye rechazos de matriz y errores anteriores a completarla. Los JSON incluyen validation_run_id para enlazar con BD. Vistas actuales por mes/nodo/contrato evitan sumar otra vez hallazgos de recálculos. No autoriza una campaña ni valida compatibilidad por modelo.
