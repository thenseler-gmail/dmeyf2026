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

## 03-14 — Ingesta DuckDB y carga masiva

Origen: pedido de Tomás de instalar DuckDB y probar todo localmente. Se completa adaptador DuckDB sobre `core.clientes_mes` y `ops.ingestions`, manteniendo datos + registro + INGESTED en una transacción. Reutiliza read_rows para conservar exactamente reglas de ID/NULL/mes y no interpretar el original por segunda vez con otro parser. Materializa temporal normalizado y ejecuta INSERT masivo desde SQL; alternativa executemany por fila descartada por coste de carga, lectura directa del original descartada para evitar deriva semántica. Coste: espacio temporal adicional, a dimensionar con datos reales. Limpieza automática ante excepción normal; caída abrupta requiere revisión bajo lock.

Pruebas: carga/cero/NULL/ID BIGINT/precisión, repetición, conflicto por archivo/código, duplicados, interrupción y cambio posterior a inserción, con rollback y limpieza. Implementado localmente; rendimiento real, nube y aprobación equipo/docentes pendientes.

## 03-15 — Selección explícita y roots separados

Origen: implementación del ensayo autorizado por Tomás. CLI `inicializar-bd` para DuckDB; `--engine duckdb` selecciona adaptadores de recepción/ingesta/features. Se conserva default sqlite durante transición para no cambiar silenciosamente operaciones existentes; se rechaza root con la base del otro motor. Alternativa: detección automática por existencia, descartada para evitar saltar controles o crear un registro vacío sobre datos de otra ejecución. No hay conversión automática SQLite→DuckDB ni reproceso de meses publicados. Validación externa pendiente.

## 03-GUARD-LF — Recurso de rangos con finales LF (8/12/2026)

- Decisión: fijar /config/guard_ranges.csv text eol=lf en .gitattributes. Mantener el SHA256 esperado original de config/e2e_trial.json.
- Motivo/evidencia: CSV extraído del snapshot en VM tenía CRLF y hash ccb8be0e9571db309387eb79573f1f10ab7813528313874bbb03f24baaed0b35. Convertir únicamente CRLF a LF produce exactamente4eddcd0b81b40678bbdd702c07bb8db81e6cd36907b7f5842b1964e6d0e76319, el esperado. La guardia rechazó el recurso antes de procesar datos y continuó con WARNING sin reparación.
- Alternativas: cambiar el hash esperado se descarta porque ocultaría el problema de distribución; no se cambian valores ni reglas de la guardia.
- Origen: diagnóstico técnico durante reproducción solicitada por Tomás; asentimiento para continuar corrección.
- Estado técnico: regla local implementada, hash y atributos verificados; no publicado. Corrida de diagnóstico detenida en marzo, archivos conservados. Repetición funcional pendiente desde nueva base.
- Validación externa: docentes/equipo pendiente; esta corrección no demuestra todavía aceptación cloud de la guardia.

Validación técnica03-GUARD-LF8/12: repetición desdeBDnueva completó6meses con guardia sin error_type, reparaciones2/3/3/11/9/35 y entregables verificados; recursoLF cargado con hash original. No implica aprobación docentes/equipo ni validación de calidad predictiva de cada reparación.
