# Decisiones de envío, imputación y ejecutor

2026-12-01. Fuente: pedidos explícitos de Tomás. Validación del grupo/docentes pendiente.

| ID | Decisión | Motivo/estado |
| --- | --- | --- |
| 08-01 | Nodo separado para convertir scores en enviar | Permite cambiar políticas/versiones sin tocar entrenamiento; pedido de Tomás |
| 08-02 | Usar provisionalmente top4500 del MAIN, desempate por cliente | Reutilización de MAIN para el ensayo. Regla final sin cupo sigue pendiente; no heredar3750 de Clara |
| IMP-01 | Método de imputación pendiente; conservar faltantes y registrar0cambios | Respuesta explícita de Tomás; no introducir incompatibilidad con modelos entrenados |
| WF-01 | Dos modelos en un recorrido; MAIN oficial, BASE_EQ comparación | Pedido de Tomás; BASE_EQ target/pesos pendientes se exponen, no se inventan |
| WF-02 | Inferencia paralela acotada, coordinador único para escrituras | Leer DuckDB concurrentemente sin múltiples writers ni locks anidados; medir duración real |
| WF-03 | CSV+dosHTML+recibo con hashes+ready y publicación del ensayo | Hacer revisión concreta de entregables; no garantiza transacción filesystem/BD |
| WF-04 | Watcher de CSV completos, .part→rename y mes inicial de producción | Ejecución desatendida y separación de bootstrap; systemd supervisa errores/reinicios |

El ensayo no valida rentabilidad/calibración ni imputa datos. El estado producción de la política y del recorrido completo permanece no aprobado. Los costos y umbrales finales no se eligen con2020.

## WF-05 — Presupuesto mensual y ejecución SQL

El presupuesto900s incluye todos los pasos y debe dejar margen para futuras imputaciones. Tras detectar alto consumo de ventanas sobre filas anchas, se versionó optimización012:rankings estrechos y joins porcliente. No cambia estrategias/features/modelos. Se validó paridad exacta antes de probarla con volumen real. Los dos primeros intentos se detuvieron por guardia de recursos y no acreditan SLA. Más VM/disco queda como alternativa si la medición completa no alcanza; no se escaló hardware automáticamente.
