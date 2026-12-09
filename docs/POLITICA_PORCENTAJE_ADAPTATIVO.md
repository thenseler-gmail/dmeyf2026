# Porcentaje adaptativo de envíos

Implementación solicitada por Tomás en una rama separada. No implica validación del equipo/docentes ni merge o despliegue. [Resultados exploratorios](RESULTADO_ENVIOS_20261209.md): mejora acumulada7,3425M enero–abril2020 con historia2019limpia; IC95% de diferencia media mensual incluye cero.

## DAG y contratos

Recepción/ingesta → etiquetas maduras de campañas anteriores → resolver y congelar el porcentaje → guardia/features/refresco/scoring → campañas/provisorio → publicación/reportes. El refresco y los modelos mantienen sus contratos. El cálculo se hace en el coordinador antes de los lectores paralelos y bajo operation.lock.

Política: config/send_main_adaptive_trial.json, seleccionada en config/e2e_trial.json de esta rama. Solo afecta a tp_main_optuna27. La alternativa modelo_roturas conserva top4500; si termina como respaldo oficial, conserva también ese cupo. El archivo legacy permanece disponible para volver a la política anterior cambiando config/e2e_trial.json:policy a send_main_legacy_trial.json.

Cada mes usa los últimos tres meses disponibles (o los disponibles si son menos) con scores publicados del MAIN y etiquetas maduras hasta t−2; feedback.label_as_of debe ser <=t. No se usan etiquetas del mes actual. Se ordena score descendente/cliente ascendente y se evalúa la grilla original del ensayo:0,5%–8%,paso0,05puntosporcentuales. Se maximiza ganancia media por mes; empate hacia menor porcentaje. Contactos=floor(porcentaje×población). Se preserva la representación flotante de la grilla del ensayo para reproducir decisiones. Una población muy pequeña puede dar cero envíos.

Economía fija del experimento:+1072500 por BAJA+2 contactada,−27500 por otro contacto. El workflow rechaza discrepancias con su configuración económica. No interpreta scores como probabilidades ni reentrena para elegir el porcentaje.

## Arranque e idempotencia

La política incluye curvas agregadas de agosto–octubre2019limpio y su procedencia (sin clientes, scores individuales ni modelos). Se exportaron desde el banco de tres semillas que sustentó el resultado. La disponibilidad de esas etiquetas se declara a t+2; se filtra igual que la historia en BD. Si coincide un mes con feedback maduro de BD, este reemplaza la curva inicial, nunca se duplica.

Sin historia, utiliza min(4500,población) y registra ADAPTIVE_HISTORY_UNAVAILABLE. Si la cobertura de etiquetas no coincide con la de scores, utiliza el mismo respaldo con ADAPTIVE_HISTORY_INVALID. No entrena ni cambia la política para compensar el problema.

Migración014_adaptive_send.sql: core.send_policy_resolutions conserva mes,estrategia,hash de política,población,cupo y decision_json. Esta registra porcentaje,meses,orígenes,IDs de lotes/feedback,hash del historial y motivo del respaldo. La primera resolución mensual queda fija; un reintento o reexportación no incorpora feedback nuevo. Cambiar parámetros requiere otra definición/hash. La campaña continúa identificándose por score_batch_id+policy_sha256. La configuración completa, incluidas curvas iniciales, participa del hash.

La evaluación de meses anteriores se adelanta tras ingesta para que t−2 esté disponible antes de decidir. El provisorio recibe el mismo cupo congelado que la campaña final, manteniendo identidad si usa los mismos scores. Para top_k se conserva el orden previo de evaluación y la misma semántica.

## Validación

- Reproducción exacta, sin entrenamiento, de cuatro meses sobre los scores reales guardados:4287,4385,4152,3869contactos y ganancias259407500,31212500,152020000,190602500. [Evidencia](evidencia/envios_20261209/adaptive_replay_verification.json). Base original solo lectura; resolución en memoria.
- Pruebas DuckDB de exclusión de feedback futuro, últimos tres meses, respaldo sin historia/incompleta, alternativa fija, campaña/provisorio idénticos y reintentos inmutables.
- Prueba de pipeline completo con CSV y modelos sintéticos: campaña adaptativa, publicación y replay sin recálculo. Pruebas legacy de campañas y workflow para conservar compatibilidad.

La reproducción de ganancias no es una nueva validación estadística. Las pruebas sintéticas no certifican el SLA de900s con la nueva integración ni el ensayo limpio del examen. Esa corrida operativa permanece pendiente.
