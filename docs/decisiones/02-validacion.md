# Nodo 02 — Registro de decisiones

Fecha: 2026-11-29. Contrato: [nodo 02](../NODO_02_VALIDACION.md). Origen técnico: revisión y adaptación de calidad.py de Clara. Todas las validaciones de docentes y equipo están pendientes.

| ID | Decisión | Motivo / alternativa | Origen | Estado técnico | Validación externa |
|---|---|---|---|---|---|
| 02-01 | Separar errores bloqueantes y advertencias | Evitar confundir cambio de distribución con corrupción demostrada | Propuesta técnica comentada a Tomás | Implementada | Pendiente |
| 02-02 | No modificar, imputar ni sanear automáticamente | Clara marca columnas completas como nulas; ese tratamiento necesita justificación | Revisión técnica | Implementada | Pendiente |
| 02-03 | Contrato inicial con las 152 columnas numéricas de Clara | Reutilizar un esquema conocido sin adoptar su modelo; esquema definitivo podría cambiar | Clara, adaptación técnica | Implementada provisionalmente | Pendiente |
| 02-04 | Bloquear columnas requeridas ausentes y numéricos inválidos | Evitar completar silenciosamente con nulos, alternativa permitida por Clara | Propuesta técnica | Implementada | Pendiente |
| 02-05 | Bloquear todo ID duplicado, incluso idéntico | Preservar original y evitar elegir/eliminar registros antes de acordarlo | Propuesta técnica; difiere de Clara | Implementada | Pendiente |
| 02-06 | Usar Decimal y límite técnico 9e12 para IDs; aceptar cero | Evitar redondeos y mantener rango heredado; validez comercial de cero pendiente | Clara, adaptación técnica | Implementada | Pendiente |
| 02-07 | foto_mes opcional; mes esperado explícito si falta | Archivo de entrada no garantiza esa columna; no alterar archivo para completarla | Clara | Implementada | Pendiente |
| 02-08 | Tokens de faltantes explícitos, sin confundir cero y nulo | Interpretación reproducible y configurable | Propuesta técnica | Implementada | Pendiente |
| 02-09 | Umbrales de advertencia 95%/50% y población 10% | Reusar detector como alerta; no tratarlo como prueba de defecto | Clara | Implementada, experimental | Pendiente |
| 02-10 | Una referencia explícita válida de mismo contrato; sin futuro | Evolución temporal reproducible; mediana de varias referencias queda como alternativa | Propuesta técnica | Implementada | Pendiente |
| 02-11 | Fuentes atrasadas/completitud incierta advierten; fuentes futuras bloquean | Separar evidencia declarada de certificación de origen | Clara, sin saneamiento | Implementada | Pendiente |
| 02-12 | Reporte agregado sin IDs ni valores individuales | Evidencia útil sin duplicar datos de clientes; muestras limitadas a líneas | Propuesta técnica | Implementada | Pendiente |
| 02-13 | CLI validar independiente, sin cambiar estado mensual | Probar y operar el nodo antes de integrar el ejecutor completo | Secuencia acordada con Tomás | Implementada | Pendiente |
| 02-14 | Bloquear fila sin ninguna feature observada | Evitar scoring sin información; mínimos por estrategia se definirán en validación de features | Revisión técnica | Implementada | Pendiente |
| 02-15 | CSV streaming y conjunto de IDs con hashes | Reducir uso de memoria frente a cargar toda la tabla; rendimiento real aún sin medir | Propuesta técnica | Implementada | Pendiente |

## Preguntas para el equipo y docentes

- ¿Las 152 columnas son obligatorias para todos los meses o admitiremos algunas ausentes para estrategias alternativas?
- ¿Se rechazan duplicados idénticos o se permite deduplicación explícita, registrada y versionada?
- ¿El límite técnico de ID y la aceptación de cero corresponden al contrato real?
- ¿Qué tokens de faltantes y formatos de entrada entrega la cátedra?
- ¿Qué problemas de calidad deben bloquear, degradar o permitir campaña? Las advertencias actuales no certifican aptitud comercial.
- ¿Se acepta foto_mes opcional y la validación por mes de archivo?
- ¿Qué metadatos de origen existen realmente? No asumir que se proveerán.
- ¿Conservamos una referencia explícita o mediana de varios meses? ¿Qué umbrales se justifican con 2019?
- ¿Qué correcciones conocidas de origen corresponden aplicar en otra etapa y con qué evidencia?

## Límites y cambios

No se adoptó el detector de escala ni los tratamientos automáticos de Clara. No hay integración con BD, recepción, modelos o dashboards. Tests unitarios únicamente; pendientes aceptación real, rendimiento y decisiones grupales. No hay aprobaciones externas registradas ni decisiones sustituidas.
