# Nodo07 — Persistencia de scores

Estado: implementado con DuckDB y probado con datos sintéticos. No es publicación de campaña ni despliegue del pipeline completo en nube. Validación de docentes/equipo pendiente.

## Contrato

Entrada: reporte aprobado del nodo06 y su CSV `numero_de_cliente,score`. Exige modelo VERIFIED, historia completa, población exacta, score finito entre0y1 y hashes válidos. Conserva score y su semántica; no lo renombra probabilidad ni inventa enviar.

El store contrasta cada ingesta de origen contra ops.ingestions, verifica hash del archivo antes/después de leerlo, rechaza IDs fraccionarios/duplicados, NULL/infinito/NaN, filas faltantes o clientes ajenos. La población tiene que coincidir con core.clientes_mes del mes y con el digest validado por scoring. Carga masiva mediante DuckDB sobre staging temporal de dos columnas; no inserciones Python cliente por cliente.

## Tablas y vistas

Migración nueva009_scores.sql, sin editar migraciones anteriores:

- core.model_releases: ID inmutable, estrategia, hash de manifest/plan, semántica y cantidad de modelos.
- core.score_batches: lote completo por mes/estrategia/release; fuentes y su hash, hash del artefacto, población, filas y versión de código productora.
- core.scores: score por lote/cliente; PK y restricciones de rango/finitud.
- marts.scores: vista enriquecida por cliente/modelo/mes para posteriores comparaciones y campañas.
- marts.score_summary: cantidad, mínimo, máximo y promedio por lote/modelo/mes para seguimiento.

Las tres tablas pertenecen a core para conservar FKs nativas: DuckDB no admite FKs entre esquemas distintos. Metadata de intentos/hallazgos sigue en ops. Un mismo ID de release no puede cambiar su contrato.

## Atomicidad y reintentos

Registro de release, cabecera y todos los scores se confirman en una sola transacción. Si falla cualquier inserción, no queda un lote parcial. El ID lógico se deriva de mes, estrategia, release, hashes de manifest/plan y fuentes de ingesta normalizadas. Una restricción única sobre mes/estrategia/release evita duplicar el mismo resultado.

Mismo lote, fuentes, archivo y scores: ALREADY_STORED. Si cambian contrato/fuentes/archivo/valores: conflicto y rollback; no se sobreescriben resultados. La igualdad del artefacto es estricta por SHA256, incluso si otra representación CSV pudiera contener valores equivalentes. Un release nuevo puede coexistir para comparar versiones, sin selección automática del mejor/último.

El caller mantiene operation.lock. Las restricciones/transacciones también protegen consistencia ante fallos, pero el store no sustituye el protocolo de exclusión del ejecutor. Archivo intermedio, reporte de calidad y transacción de scores son pasos separados; si se confirma BD y luego falla reporte, repetir persistencia recupera el lote sin duplicarlo.

## Ejecución y recuperación

Actualizar paquete y ejecutar `python -m churn_pipeline inicializar-bd --root <runtime>` para instalar009 explícitamente. El comando `puntuar` encadena inferencia y persistencia automáticamente; no requiere un paso manual adicional en la operación normal.

Solo para diagnóstico/recuperación, sin cargar modelos ni recalcular features:

```powershell
.\.venv\Scripts\python.exe -m churn_pipeline persistir-scores --root runs/mi_pipeline --report runs/mi_pipeline/reports/scoring/202001_<run-id>.json
```

El reporte de scoring original queda inmutable y conserva el CSV para reanudar. La persistencia tiene reporte propio en reports/persistence y evento en QualityStore con nodo07_PERSISTENCIA_SCORES. Eventos exitosos tienen statusVALID y storage_statusSTORED/ALREADY_STORED; fallos contienen códigoSCORE_PERSISTENCE_ERROR y tipo de excepción, sin texto libre ni IDs de clientes.

Consultas iniciales para futuros dashboards:

```sql
SELECT * FROM marts.score_summary ORDER BY month,strategy,release_id;
SELECT month,node,status,count(*)
FROM marts.validation_runs_latest
WHERE node IN ('06_SCORING','07_PERSISTENCIA_SCORES')
GROUP BY month,node,status ORDER BY month,node;
```

El futuro ejecutor desatendido consumirá estas funciones directamente bajo un único lock. Requisito confirmado por Tomás: CSV completo en input/ dispara todo el DAG hasta campaña y dashboards. Este avance conecta nodos06→07; no instala todavía el watcher/servicio mensual ni marca meses publicados.

## Pruebas y límites

Pruebas DuckDB: guardado y replay, conflicto sin reemplazo, release inmutable, versiones coexistentes, población e IDs exactos, valores inválidos, fuente/archivo alterados y fallo inyectado después de cabecera con rollback de las tres tablas. Prueba de composición usa macroB0 real, predictor sintético, persistencia CLI automática y recuperación sin cargar modelos. No acredita calidad de MAIN, volumen real, SLA ni aceptación cloud.

Pendientes: BASE_EQ con contrato completo, reglas propias de envío, eventual calibración, persistencia de decisiones/publicación y dashboards. No registrar envíos como0 mientras esa lógica no exista.
