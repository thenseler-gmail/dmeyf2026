# Nodo 03 — Registro de decisiones

Fecha: 2026-11-29. Todas las decisiones técnicas están pendientes de validación por equipo/docentes. [Contrato](../NODO_03_INGESTA.md).

| ID | Decisión | Motivo y alternativa | Origen | Estado técnico | Validación externa |
|---|---|---|---|---|---|
| 03-01 | SQLite como adaptador inicial de datos en una VM | Probar sin otro servicio; PostgreSQL sigue abierto para arquitectura final | Propuesta técnica comunicada a Tomás | Implementada provisionalmente | Pendiente |
| 03-02 | Compartir BD con registro operativo | Filas y estado se confirman juntos; dos bases no darían esa atomicidad local | Propuesta técnica | Implementada | Pendiente |
| 03-03 | Tabla ancha tipada, clave mes/cliente | Facilitar SQL histórico y bloquear duplicados; JSON/EAV se descartan para este primer esquema | Propuesta técnica | Implementada | Pendiente |
| 03-04 | Leer original validado y verificar hashes antes/después | Conservar identidad con validación; input no es fuente definitiva de la carga | Contrato de nodos | Implementada | Pendiente |
| 03-05 | Carga completa transaccional por lotes | No dejar meses parciales sin cargar todo en memoria | Propuesta técnica | Implementada y probada con fallo | Pendiente |
| 03-06 | No reemplazar un mes cargado con otra identidad | Evitar correcciones silenciosas; revisiones versionadas quedan por diseñar | Adaptación del criterio de Clara | Implementada | Pendiente |
| 03-07 | Reutilizar carga idéntica según hashes y versiones | No duplicar tras reintento o fallo posterior | Propuesta técnica | Implementada | Pendiente |
| 03-08 | Features REAL nullable, IDs/mes INTEGER | Mantener cero separado de nulo, normalización técnica explícita y datos consultables | Propuesta técnica | Implementada | Pendiente |
| 03-09 | Materializar foto_mes del contexto si falta | Clave mensual consistente sin modificar el CSV original | Contrato nodo 02 | Implementada | Pendiente |
| 03-10 | Estado INGESTED no es PUBLISHED | Permitir reintento de una carga completa sin declarar entrega de campaña | Propuesta técnica | Implementada | Pendiente |
| 03-11 | CLI cargar une 01–03 bajo un lock | Operación manual reproducible; no llamar pipeline completo a una carga | Pedido de avance de Tomás | Implementada | Pendiente |
| 03-12 | Cambios físicos o de versión requieren revisión explícita | Preservar trazabilidad; no alterar datos históricos automáticamente | Propuesta técnica | Implementada | Pendiente |

## Preguntas

- ¿SQLite en una VM alcanza para el volumen e históricos o se adopta PostgreSQL antes de la aceptación?
- ¿Cómo se carga el bootstrap de historia 2019 y qué columnas/meses se requieren para los modelos?
- ¿Qué procedimiento versiona correcciones de un mes y reconstrucción de features afectadas?
- ¿Qué política de retención y backup necesitan datos, originales y reportes?
- ¿Los tipos REAL y las reglas de nulos reproducen las features del entrenamiento cuando se calculen? Se requiere prueba de paridad, especialmente float32 frente a float64.
- ¿Quién puede modificar la base? La reutilización controla identidad/conteos; no detecta todas las alteraciones manuales de valores con el mismo conteo.

No se implementaron migración automática, bootstrap, features, scores, modelos ni despliegue. No hay validación externa registrada.

## 03-13 — Motor objetivo DuckDB

Origen: decisión de Tomás (DEP-09). Sustituye la elección provisional de SQLite como destino, conservando su implementación hasta migrar. Mantener misma transacción para datos y estado, claves cliente/mes, hashes y reintentos sin sobrescritura. Raw DOUBLE e identificador BIGINT. Alternativas: conservar SQLite o introducir PostgreSQL; se elige DuckDB embebido con escritor único para este alcance. Tabla `core.clientes_mes` disponible en SQL; tablas operativas y adaptador pendientes. Procedimiento en [INSTALACION_DUCKDB](../INSTALACION_DUCKDB.md). Equipo/docentes: pendiente.
