# Decisiones de adaptación PAQ del MAIN

Fecha: 2026-11-30. Origen: Tomás autorizó MAIN de Experimentos junto a un modelo de Clara. Validación externa pendiente.

| ID | Decisión | Motivo/alternativa | Estado |
| --- | --- | --- | --- |
| 04-19 | Separar PAQ MAIN y B0 en planes y macros distintos | Nombres iguales no aseguran mismas máscaras ni fórmulas; no sustituir PAQ de Clara por MAIN | Implementada |
| 04-20 | Ejecutar PAQ completo en SQL persistente; congelar fuente original solo como oráculo | Evitar meter notebooks, Pandas o entrenamiento en operación mensual | Implementada y paridad sintética exacta |
| 04-21 | Preservar rankings completos del mes, signos/ceros, empates y límites float32 | Calcular por lotes de clientes cambia percentiles; redondeo y NULL afectan los modelos | SQL por población completa; export por lotes |
| 04-22 | Historia actual+9 meses; meses completos obligatorios en producción | Usar bootstrap B0 de2 meses altera PAQ; clientes individuales ausentes siguen NULL | Implementada; historia parcial solo diagnóstico |
| 06-05 | Preparar MAIN27 + BASE_EQ, manteniendo estrategias inactivas hasta verificar artefactos/contratos | MAIN no tiene pesos exportados locales; BASE_EQ sí tiene pesos compatibles con B0. No inventar modelos ni heredar cupos | Pareja seleccionada para adaptación, inferencia pendiente |

No se inicia entrenamiento ni se elige política económica por resultados2020. Máscaras2019 congeladas desde MAIN; raw y referencia de Clara intactos. Paridad en fixture no certifica todos los datos ni el presupuesto productivo de900segundos.
