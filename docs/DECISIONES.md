# Decisiones del equipo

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