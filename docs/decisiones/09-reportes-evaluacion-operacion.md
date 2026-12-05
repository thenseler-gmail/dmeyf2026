# Reportes, evaluación y operación — decisiones del 1/12/2026

## REP-07 — Sin histograma y despliegue diferido, 4/12/2026

Tomás señaló que el histograma de scores no aporta; se elimina de Negocio (Quarto y generador base), conservando ganancias y comparación. Vista previa local v9 renderizada, filtros/DAG verificados. Pidió terminar diseño antes de publicar: commit/push solo cuando lo indique, después actualización de VM. Prototipo local de integración Quarto/servidor privado todavía sin desplegar; no atribuir aceptación cloud a sus pruebas. La VM encendida para preparación se apagó sin instalar ni transferir archivos. Validación del diseño pendiente de Tomás.

### Ajuste visual REP-06 — 4/12/2026

Origen: Tomás pidió nodos menores y verde para validados/sin registro. Sustituye el gris anterior por verde claro/borde discontinuo para “Sin registro”; validado usa verde más intenso/borde continuo. Se conserva unknown como estado técnico distinto de validación aprobada. Warnings/errores mantienen ámbar/rojo. Nodos hasta 160px, diagrama hasta 960px. Render local v8 y comprobación JS real OK; revisión visual y validación externa pendientes. Sin despliegue cloud.

## REP-06 — DAG y alertas por nodo, 4/12/2026

Origen: pedido de Tomás. Mantenimiento Quarto incorpora topología de DAG_VIGENTE.md contrastada con workflow.process_month, con ramas por modelo y etapas comunes. Botones accesibles con estado textual, color, contadores y selección de nodo para filtrar el detalle. Alternativa descartada: diagrama estático sin acceso a alertas. Se conserva REP-05 sin gráficos comerciales en Mantenimiento.

Estado técnico: implementado y renderizado localmente, cuatro pruebas dashboard y comprobación JS de HTML real. Sin nueva persistencia: solo controles ya disponibles en el snapshot. Rojo por error/error de validación, ámbar por warnings, verde solo con controles válidos registrados y gris cuando falta evidencia. Un control compartido puede aparecer en 05 y 06; los contadores de nodos no se suman para obtener un total. WORKFLOW_FAILED registrado en 09 indica fallo global sin afirmar causa raíz. No se infiere éxito por una campaña posterior ni se inventan errores de pasos no instrumentados. Validación visual de Tomás y aprobación docente/equipo pendientes; sin activación ni aceptación cloud.

## REP-05 — Mantenimiento unificado, 4/12/2026

Origen: Tomás pidió eliminar duplicación, fusionar Data Science y Alarmas y quitar los gráficos de esa pestaña. La presentación Quarto ahora tiene Negocio y Mantenimiento. Este último reúne alertas completas, filtros de severidad/búsqueda, estado de nodos, imputación y contrato/faltantes/scores. Ganancias, AUC, clientes/envíos e histórico quedan en Negocio. Sustituye la navegación Quarto de tres pestañas de REP-04; historial y publicación Python de tres archivos se conservan. Alternativa descartada: mantener Alarmas como pestaña separada duplicando contexto. Estado técnico: implementado y renderizado localmente; tres pruebas y validación JS de filtros aprobadas. Validación visual de Tomás y aprobación docente/equipo pendientes; sin adopción cloud.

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


### Correcci?n t?cnica de REP-04 ? 4/12/2026
Origen: reporte de Tom?s de combos vac?os. El sidebar de Quarto aparece despu?s del script en HTML. Se difiere inicializaci?n a DOMContentLoaded en alcance local; alternativa de mover manualmente sidebar descartada por depender del layout de Quarto. Estado t?cnico: v4 renderizada, tres pruebas dashboard y verificaci?n JS de inicializaci?n/cambios en tres HTML reales aprobadas. Validaci?n visual de Tom?s y validaci?n docente/equipo pendientes; sin activaci?n cloud. V3 conservada.
