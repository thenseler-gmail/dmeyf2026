# Decisiones de observabilidad — nodos 02 y 05

Fecha: 2026-11-30. Origen: Tomás pidió conservar errores y warnings para dashboard. Implementación técnica; validación del equipo/docentes pendiente.

| ID | Decisión y motivo | Alternativa | Estado |
| --- | --- | --- | --- |
| OBS-01 | Persistir ejecuciones y hallazgos estructurados en DuckDB, incluidos éxitos sin issues; permite consultar cobertura y evolución | Solo archivos del mes: se sobrescriben y complican tendencias; solo fallos: confunde ausencia de problemas con ausencia de ejecución | Implementada en raw integrado y matriz |
| OBS-02 | Conservar historial append-only y vistas del último resultado por mes/nodo/contrato; evita duplicar recálculos sin perder rechazos anteriores | Reemplazar filas o sumar todo el historial para el estado actual | Implementada y probada |
| OBS-03 | Snapshot JSON canónico inmutable, hash y referencia de archivo; BD conserva evidencia aunque cambie el JSON del mes | Guardar solo ruta al JSON mutable | Implementada, transacción común con issues |
| OBS-04 | Clasificar errores técnicos de features sin texto libre ni clientes; no fabricar validación de nodos que no ejecutaron | Registrar todo stdout/excepciones sin estructura ni límites | Implementada; fallos previos/BD inaccesible quedan fuera de garantía de persistencia en esa BD |

Contrato, consultas, operación y límites en [OBSERVABILIDAD_CALIDAD](../OBSERVABILIDAD_CALIDAD.md). El dashboard frontend, reconocimiento/cierre de alertas, backfill previo, volumen y nube siguen pendientes.
