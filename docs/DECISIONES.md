# Registro de decisiones

## 2026-11-29 — Sin cupo fijo de envíos

Instrucción de Tomás: no imponer un umbral de cantidad de envíos. Cada modelo o estrategia debe decidir cuántos hace y posteriormente se medirá su desempeño.

- No adoptar K=3750 ni otro top K fijo como regla del pipeline activo.
- Cada estrategia produce scores y sus propias decisiones enviar; persistir ambos.
- Comparar campañas con sus cantidades reales y costos; no forzar igual cantidad de contactos.
- Se mantiene la entrega de una sola recomendación oficial por cliente. La elección de estrategia oficial sigue pendiente.
- La regla de decisión de cada estrategia todavía debe definirse con la información permitida por la consigna. No se decidió aún un umbral de probabilidad ni una política alternativa concreta.
- La referencia original de Clara no se modifica; sus valores son antecedentes, no configuración vigente del equipo.

## 2026-11-29 — Registro inicial del nodo 01

Se implementa SQLite como adaptador del registro operativo local sin dependencias externas. No determina el motor final de clientes, features y scores. El bloqueo actual es para una sola VM con disco local. Las pruebas de integración y despliegue Linux quedan para una etapa posterior.
## Seguimiento por nodo

A partir del pedido de Tomás del 2026-11-29, cada nodo tendrá un registro con ID, decisión, motivo, alternativa, origen, estado técnico, evidencia y validación pendiente. Se actualizará junto con el código; las decisiones sustituidas conservarán historial.

**Estado técnico y aprobación son independientes.** Una decisión puede estar implementada y seguir pendiente de validar por docentes y equipo. Las instrucciones explícitas de Tomás se identifican como tales; no equivalen a consenso grupal.

| Nodo o tema | Registro | Estado de validación externa |
|---|---|---|
| 01 Recepción y registro | [Decisiones del nodo 01](decisiones/01-recepcion.md) | Pendiente |
| 02 Validación de datos | Se creará al definir su contrato | Pendiente |
| Política de envíos sin cupo fijo | Instrucción de Tomás registrada arriba; regla por estrategia aún abierta | Pendiente |

Usar [la plantilla](decisiones/PLANTILLA.md) para los siguientes nodos. Registrar la respuesta, quién valida y la fecha cuando ocurra; no completar aprobaciones por inferencia.
## Entorno y despliegue

[Propuesta de despliegue](DESPLIEGUE_PROPUESTO.md): DEP-01 a DEP-05, todas pendientes de validación. No se creó infraestructura ni se aprobó el motor final de BD.

DEP-06: Google Workflows evaluado como alternativa de orquestación; recomendación provisional de conservar el ejecutor Python mientras se define el DAG y la BD. No adoptado. Detalle y condiciones en DESPLIEGUE_PROPUESTO.md; validación externa pendiente.
