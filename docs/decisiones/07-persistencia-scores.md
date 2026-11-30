# Decisiones del nodo07

2026-11-30. Pedido de Tomás: avanzar con persistencia en BD mientras entrena MAIN. Implementación técnica; validación externa pendiente.

| ID | Decisión/motivo | Alternativa | Estado/origen |
| --- | --- | --- | --- |
| 07-01 | Guardar score por cliente/mes/estrategia/release con trazabilidad de manifest/plan/fuentes | Solo CSV o reemplazar último resultado | Implementado, pedido de Tomás |
| 07-02 | Tres tablas core con FKs y transacción completa; SQL en migración009 | Cabecera/scores en transacciones distintas o FK entre schemas no soportada por DuckDB | Probado con rollback inyectado |
| 07-03 | Lote determinista por fuentes+contrato y unicidad mes/estrategia/release; identidad/score existente inmutables | INSERT duplicados o upsert que oculte cambios | Replay y conflicto probados |
| 07-04 | Validar archivo, ingestas y población contra BD; carga masiva desde staging SQL | Confiar solo en passed=true del reporte o insertar cliente por cliente | Probado en DuckDB |
| 07-05 | puntuar guarda automáticamente; persistir-scores solo para recuperar sin inferencia | Exigir comandos manuales en operación mensual | Requisito desatendido confirmado por Tomás; ejecutor general pendiente |
| 07-06 | Vistas de scores y perfil, eventosQualityStore nodo07 y sin estado publicado/envíos aún | Mezclar score ponderado con probabilidad calibrada o publicar prematuramente | Implementado; siguiente lógica comercial pendiente |

El nodo no usa targets de producción ni elige retrospectivamente el modelo ganador. Un nuevo release permite comparar versiones manteniendo historia. Reglas de selección y envío requieren contrato separado.
