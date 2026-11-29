# Nodo 01 — Recepción y registro

Fecha: 2026-11-29. Contrato: [DAG](../DAG_EQUIPO.md). Implementación y límites: [nodo 01](../NODO_01_RECEPCION.md).

Estas son las decisiones actuales de trabajo. Todas tienen validación de equipo/docentes pendiente; no se atribuye aprobación colectiva a una implementación ni a una conversación con Tomás.

## Registro

| ID | Decisión o propuesta | Motivo y alternativa considerada | Origen | Estado técnico | Validación equipo/docentes |
|---|---|---|---|---|---|
| 01-01 | Recepción manual desde inbox u otra ruta fuera de input | Mantener un original completo y medir desde la copia; recepción directa en input necesitaría otro registro de llegada | Clara, adaptación técnica | Implementada | Pendiente |
| 01-02 | Nombre exacto yyyymm.csv y mes calendario válido | Cumplir el contrato antes de interpretar contenido | Consigna | Implementada | Pendiente |
| 01-03 | Original separado por intento, tamaño y SHA256 | Identificar archivos y preservar evidencia; usar solo nombre no detecta cambios | Clara | Implementada | Pendiente |
| 01-04 | Copia temporal y renombre tras verificar | Evitar que una copia parcial avance; escritura directa no permite esa separación | Clara, adaptación técnica | Implementada | Pendiente |
| 01-05 | Una ejecución a la vez; lock durante todo el DAG | Simplificar orden y estado; concurrencia distribuida no se requiere actualmente | Clara, adaptación técnica | Implementada para una VM | Pendiente |
| 01-06 | SQLite para el registro operativo inicial | Persistencia sin dependencias; PostgreSQL u otro motor siguen abiertos para base final | Propuesta técnica del asistente | Implementada como adaptador inicial | Pendiente |
| 01-07 | Separar intento recibido y mes publicado | Recibir no demuestra que CSV y reportes estén completos | Adaptación técnica | Implementada; publicador pendiente | Pendiente |
| 01-08 | Mismo archivo y metadatos publicados devuelve entrega existente; distintos bloquean | Evitar duplicados y reemplazos silenciosos; corrección versionada aún por diseñar | Clara, adaptación técnica | Implementada | Pendiente |
| 01-09 | Mantener primera llegada del mes, incluso si se corrige la entrada | Evitar reiniciar SLA con reintentos; interpretación conservadora del inicio de los 15 minutos | Consigna y propuesta técnica | Implementada; SLA completo pendiente | Pendiente |
| 01-10 | Permitir un mes posterior no necesariamente consecutivo | Conservar comportamiento de referencia; exigir continuidad sigue como alternativa | Clara | Implementada provisionalmente | Pendiente |
| 01-11 | Bloquear reintentos ambiguos hasta reconciliar | No ocultar una recepción inconclusa o publicación parcial; no hay recuperación automática aún | Propuesta técnica del asistente | Bloqueo implementado; reconciliación pendiente | Pendiente |
| 01-12 | Usar timestamps UTC y registrar versión de código/configuración | Comparar ejecuciones y conservar trazabilidad; presentación local puede transformarse después | Propuesta técnica del asistente | Implementada | Pendiente |

## Evidencia y límites

- Código: [reception](../../src/churn_pipeline/reception/).
- Pruebas unitarias: [dominio](../../tests/test_reception_domain.py), [archivos](../../tests/test_reception_files.py), [bloqueo](../../tests/test_reception_locking.py), [registro](../../tests/test_reception_registry.py) y [servicio](../../tests/test_reception_service.py).
- Evidencia local registrada: 36 pruebas unitarias aprobadas en Windows Python 3.14.6. No constituye aceptación de integración, Linux o nube.
- No se implementaron los nodos de validación, features, modelos ni publicación final. No se probaron 15 minutos de extremo a extremo ni respaldo/restauración.
- La referencia de Clara se mantiene intacta. Tabla de reutilización en NODO_01_RECEPCION.md.

## Preguntas para validar

| IDs | Pregunta | Impacto | Responsable | Respuesta y fecha |
|---|---|---|---|---|
| 01-01, 01-09 | ¿Se acepta el ingreso controlado mediante inbox y la medición conservadora desde la primera recepción, incluso ante correcciones? | Operación en clase y definición de SLA | Docentes y equipo | Pendiente |
| 01-05, 01-06 | ¿Una sola VM y SQLite operativo alcanzan o unificamos el registro con la BD final? | Despliegue, concurrencia, backup y adaptador | Equipo | Pendiente |
| 01-08 | ¿Cómo se autoriza y versiona la corrección de un mes publicado? | Históricos, campañas y reporte acumulativo | Docentes y equipo | Pendiente |
| 01-10 | ¿Se debe exigir estrictamente el mes calendario siguiente? | Orden, historia y tratamiento de archivos faltantes | Docentes y equipo | Pendiente |
| 01-11 | ¿Quién revisa un intento inconcluso y qué evidencia permite reanudar? | Procedimiento de recuperación y responsabilidades | Equipo | Pendiente |

## Cambios posteriores

Registro inicial. No hay validaciones externas registradas ni decisiones sustituidas.
## Ampliación 2026-11-29 — Entrada manual por terminal

| ID | Decisión | Motivo y alternativa | Origen | Estado técnico | Validación equipo/docentes |
|---|---|---|---|---|---|
| 01-13 | Agregar python -m churn_pipeline recibir, ayuda y códigos de retorno | Operar el nodo desde terminal sin escribir un script propio; se conserva API Python para el futuro DAG | Pedido de Tomás | Implementada, tests unitarios CLI | Pendiente |
| 01-14 | CLI identifica automáticamente fuentes y configuración efectiva | Evitar versiones vacías o manuales; el TOML inicial sigue siendo contrato documental, no se simula que se consume | Propuesta técnica | Implementada | Pendiente |
| 01-15 | Comando recibir termina en RECEIVED y advierte que no generó campaña | Distinguir éxito de la recepción de finalización del mes; continuar/reconciliar sigue pendiente hasta próximos nodos | Propuesta técnica | Implementada | Pendiente |

Se añaden 8 pruebas de CLI aisladas con servicio sustituido. Total local: 44 pruebas unitarias aprobadas en Windows Python 3.14.6. Se verificó también la ayuda real mediante python -m churn_pipeline --help. No se ejecutó el flujo integrado con un archivo mensual.

## 01-16 — Adaptador DuckDB y orden persistente de intentos

Origen: continuación autorizada por Tomás tras DEP-09. Implementar `DuckDBRegistry` sin cambiar el servicio de recepción ni mezclarlo con el ingestor SQLite. Se reutiliza el contrato de siete pruebas de registro y seis integraciones reales de recepción/validación para ambos motores. La CLI continúa SQLite hasta migrar ingesta/lector.

El orden de intentos usa una secuencia explícita, sin depender de `rowid`, reloj o UUID. Los huecos de secuencia después de rollback son válidos. Identificar exige estado RECEIVING; un publicado no puede cambiar identidad ni degradarse. Publicación y estado se confirman juntos o se revierten. Referencias a intentos mutables se comprueban en el adaptador dentro de la transacción y bajo lock (sin FK física en estas dos tablas); escrituras SQL manuales quedan fuera del contrato. Se conserva clave única por mes y por intento publicado. Alternativa: mantener registro SQLite separado, descartada para el destino final porque rompería la transacción común con ingesta. Validación equipo/docentes pendiente.

## 01-17 — Instalación explícita y checksum de migraciones

Origen: implementación técnica de DEP-09. `install_catalog` aplica un prefijo conocido de SQL versionados de forma transaccional, preservando ledger y revisión de lo ya instalado. Rechaza archivos no versionados, checksums alterados, versiones desconocidas o huecos. El adaptador verifica al abrir y no instala automáticamente. Alternativa: CREATE IF NOT EXISTS disperso en constructores, descartada porque puede ocultar deriva de esquema. Pruebas con base persistente temporal y rollback inducido; no instalación ni recuperación en nube. Aprobación externa pendiente.
