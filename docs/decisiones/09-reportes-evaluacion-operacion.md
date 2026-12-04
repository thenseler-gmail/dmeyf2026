# Reportes, evaluación y operación — decisiones del 1/12/2026

Origen: pedidos de Tomás de métricas mensuales/acumuladas, AUC, selectores mes/modelo, despliegue de modelos y tutorial para el equipo. Validación de docentes/equipo pendiente en todas las decisiones.

| ID | Decisión y motivo | Alternativas / límites | Estado técnico |
|---|---|---|---|
| REP-01 | Dos HTML autónomos con mes/modelo y agregados de BD: facilita distribución sin servidor de aplicación | Aplicación web permanente diferida; refresco por regeneración | Implementado; JavaScript compilado y selectores presentes; prueba de navegación independiente pendiente |
| REP-02 | Ganancia mensual/acumulada y AUC BAJA+2; score medio en detalles DS | Promedio de scores no reemplaza resultado económico | Enero evaluado con datos reales |
| EVA-01 | Etiquetado por fotos completas t,t+1,t+2; feedback separado de scoring | Archivos oficiales admitidos por contrato; fotos parciales rechazadas | Evaluación enero ejecutada; secuencia automática completa pendiente |
| EVA-02 | Payoff MAIN versionado y acumulado por modelo/campaña, sin sumar alternativas | No se afirma ingreso causal ni probabilidad calibrada | Migración013 y evaluación idempotente implementadas |
| OPS-01 | VM con DuckDB embebido y Python/systemd, un escritor | Workflows/BD de servidor diferidos hasta necesidad concreta | Ensayo enero en nube ejecutado; nueva instalación pendiente |
| OPS-02 | Acceso individual OS Login/IAP y carpetas compartidas con permisos | No compartir claves ni asumir acceso a home de Tomás | Propuesto/documentado; IAM y permisos no modificados |
| OPS-03 | Tutorial, checklist y devolución inspirados en organización de Clara | No reutilizar evidencia de Clara como aceptación de este pipeline | Documentación creada; validación por compañero pendiente |
| MOD-01 | Release inmutable, configuración efectiva como activación, ensayo separado y rollback de configuración | No existe comando mágico activate ni reemplazo retroactivo de campañas | Instalador/scorer existentes; tutorial actualizado |

Se mantienen pendientes de grupo la imputación definitiva y política de envío sin cupo fijo. La regla de 4.500 es una excepción provisional para el ensayo, no la decisión final. La documentación distingue procedimientos propuestos de ejecuciones comprobadas y no atribuye aceptación externa.


## REP-03/04 — 4/12/2026

Origen: Tomás. Comparación gráfica de ambos modelos, mensual/acumulada, manteniendo NULL pendiente y acumulación por modelo. Contador de alertas (no suma de cantidades heterogéneas), detalle sin corte de 60 filas y con feature, explicación y acción. Últimos controles por contrato; copias del mismo reporte se unifican por SHA/ordinal y muestran todos los nodos. Página `warnings.html` incluida en hashes/publicación/replay. Implementado y probado localmente; stderr no persistido queda pendiente.

Tomás eligió Customer Churn de J. J. Allaire como referencia de Quarto. Formato dashboard, cinco valueboxes y cards nativos con tema propio sin fuentes remotas; capa opcional que reutiliza agregados/JS del generador. Alternativa descartada: depender de Jupyter/R para recalcular datos durante el reporte. Prueba local Quarto1.11.9, render7,66s, no cloud. Primera adaptación creó columnas sin cards; corregida en v3 y validada estructuralmente. Revisión visual externa pendiente. [Guía](../DASHBOARDS_QUARTO.md).
