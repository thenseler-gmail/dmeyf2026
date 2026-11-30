# Historial de validaciones para el dashboard

Fecha: 2026-11-30. Origen: pedido de Tomás de disponer de errores/warnings en el dashboard. Implementado para el pipeline DuckDB; el frontend del dashboard todavía no está construido.

## Contrato de datos

Migración `007_quality.sql` agrega:

| Objeto | Contenido |
| --- | --- |
| `ops.validation_runs` | Una ejecución de validación, incluso sin hallazgos: ID, orden, mes, nodo, intento cuando existe, hash de contrato, versión de código, estado, fecha UTC, ruta y snapshot JSON |
| `ops.validation_issues` | Una fila por regla/columna dentro de esa ejecución: código, severidad, columna, cantidad de ocurrencias |
| `marts.validation_runs_latest` | Último resultado por mes + nodo + contrato, incluyendo validaciones sin hallazgos |
| `marts.validation_issues_latest` | Hallazgos de esos resultados actuales; no acumula warnings de reintentos anteriores |

El historial es append-only. Repetir la escritura con el mismo run_id y contenido es idempotente; cambiar su contenido o identidad se rechaza. Un nuevo intento o recálculo crea otro evento. Cabecera y hallazgos se confirman en una transacción. Los huecos de secuencia por rollback no tienen significado operativo.

`report_sha256` identifica el JSON canónico guardado en la base, no los bytes/indentación del archivo del disco. El snapshot permite recuperar la evidencia aun cuando se actualiza el JSON del mes. La ruta es una referencia de navegación, no la única fuente histórica. No se guardan IDs de clientes ni texto libre de excepciones en este nuevo registro; los reportes contienen perfiles agregados y, en raw, números de línea de diagnóstico.

## Qué se registra automáticamente

- `cargar --engine duckdb`: nodo `02_VALIDACION_RAW`, con attempt_id, tanto válido como rechazado, antes de avanzar a ingesta. Una corrección conserva el rechazo anterior.
- `features --engine duckdb`: nodo `05_VALIDACION_FEATURES`, con validation_run_id en JSON/stdout; registra aprobación, warnings y MatrixValidationError.
- Fallos de cálculo anteriores a una matriz completa, como historia faltante, esquema o SQL: estado ERROR y código estable (`HISTORY_MISSING`, `FEATURE_SCHEMA_ERROR`, `FEATURE_EXECUTION_ERROR`). Se guarda el tipo de excepción, sin su texto potencialmente sensible.

VALID/VALID_WITH_WARNINGS/INVALID son dictámenes de validación; ERROR significa que no se completó el cálculo. No son estados de publicación de campaña. Compatibilidad por modelo sigue PENDING aunque la estructura sea válida. Los perfiles y elegibilidad se consultan en report_json.

El comando `validar` ad hoc y el prototipo SQLite continúan generando JSON sin alimentar estas tablas. Recepción e ingesta conservan sus errores en ops.attempts; no se inventa un resultado de calidad para un nodo que no pudo ejecutar. Fallos previos a identificar mes/contrato o una BD inaccesible no pueden quedar garantizados en esa misma BD: se propaga error y se conserva la evidencia disponible en JSON/stderr. No se ocultan fallos de persistencia para aparentar una ejecución completa.

## Consultas del dashboard de Data Science

Estado actual y cantidad de reglas con error/warning, sin contar de nuevo los reintentos:

```sql
SELECT r.month, r.node, r.contract_sha256, r.status,
       COUNT(i.issue_no) FILTER (WHERE i.severity='ERROR') AS error_rules,
       COUNT(i.issue_no) FILTER (WHERE i.severity='WARNING') AS warning_rules
FROM marts.validation_runs_latest r
LEFT JOIN ops.validation_issues i ON i.run_id=r.run_id
GROUP BY r.month,r.node,r.contract_sha256,r.status
ORDER BY r.month,r.node;
```

Detalle por regla y columna:

```sql
SELECT month,node,code,severity,column_name,occurrence_count
FROM marts.validation_issues_latest
ORDER BY month,node,severity,code,column_name;
```

El dashboard puede comparar códigos/columnas entre meses para mostrar aparición, persistencia y desaparición. Todavía no hay un workflow de reconocimiento/cierre de alertas. No mezclar contratos distintos sin indicar el cambio de receta. `occurrence_count` cuenta ocurrencias definidas por cada regla; no equivale necesariamente a clientes únicos afectados ni se debe sumar como tal.

El dashboard de negocio podrá usar el estado agregado de calidad para indicar si una campaña está disponible o bloqueada, junto con la futura publicación. No mostrar detalles técnicos de columnas a marketing por defecto. Todavía faltan scores, campañas y ambos frontends.

## Instalación, operación y pruebas

Actualizar el paquete, ejecutar `inicializar-bd --root ...` para aplicar 007 y usar un root de ensayo nuevo si cambió el código que identificó cargas previas. No editar migraciones ya aplicadas ni borrar bases anteriores. Paquete: 25 SQL. No se importan automáticamente reportes históricos anteriores a 007; un backfill futuro debe preservar su fecha/orden real y no convertir evidencia antigua en el último resultado.

Un escritor, mismo operation.lock. Los dashboards deberán leer artefactos publicados o coordinar lecturas cuando el escritor haya cerrado sus conexiones; no abrir el archivo embebido desde otro proceso mientras se escribe. Backups incluyen estas tablas por estar dentro de DuckDB.

Pruebas con DuckDB real: persistencia/reapertura, idempotencia, rechazo de modificación, rollback si un hallazgo falla, vista actual sin doble conteo y contratos separados. Integración CLI verifica raw inválido/corregido, fallo por historia y registro de matrices. El ensayo sintético completo comprueba 15 ejecuciones históricas frente a 14 resultados actuales (reintento de junio incluido).

Rendimiento de volumen real, backfill, frontend, instalación cloud y validación del equipo/docentes pendientes.

## Nodo06: scoring

`puntuar` registra eventos con node=`06_SCORING`; contrato válido=hash(plan+manifest), intentos de release inválido=hash(plan+ruta). Las mismas vistas latest conservan versiones/releases separados. Reporte con perfil agregado, identidad y hash del artefacto; fallos sin texto libre de excepción en la BD. Warnings `UNCALIBRATED_WEIGHTED_SCORE` y `CONSTANT_SCORE`. No confundir un dictamen válido con publicación de campaña. Ver [contrato](NODO_06_SCORING.md).

## Nodo07

QualityStore también registra07_PERSISTENCIA_SCORES, usando hash(plan+manifest+release+estrategia). Separar éxito06 de éxito07: un CSV calculado todavía puede no estar en BD. Reportes07 tienen storage_status y score_batch_id; fallos sanitizadosSCORE_PERSISTENCE_ERROR. Las vistas existentes muestran los intentos, mientras marts.score_summary resume scores persistidos. No implica campaña publicada.
