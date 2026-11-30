# Decisiones — nodo 05, validación de features

Fecha: 2026-11-30. Origen: continuación del DAG autorizada por Tomás; propuesta técnica del siguiente componente. Ninguna decisión implica aprobación del equipo o docentes.

| ID | Decisión y motivo | Alternativa considerada | Estado técnico | Equipo/docentes |
| --- | --- | --- | --- | --- |
| 05-01 | Validar mientras se calcula/exporta, sin otra matriz en memoria ni pasada sobre el CSV | Script separado que relee todo; aumenta I/O y riesgo de validar otra versión | Implementada en calculate para ambos motores | Pendiente |
| 05-02 | Comparar población por digest ordenado del mismo snapshot, además de conteo/ID único | Solo conteo no detecta reemplazo de clientes; set completo consume memoria proporcional a clientes | Implementada, prueba de reemplazo con igual conteo | Pendiente |
| 05-03 | Nulos/constantes informativos, sin umbral de faltantes o imputación inventados | Bloquear todo NULL rompe lags legítimos; tolerancias específicas requieren contrato de modelo | Perfiles y warnings implementados | Pendiente |
| 05-04 | Separar estructura/historia de compatibilidad con modelo: model_contract_status=PENDING | Etiquetar toda matriz como lista para scoring daría una aprobación no comprobada | Implementada; historia parcial no elegible | Pendiente |
| 05-05 | Error CLI 8 y reporte INVALID antes de reemplazar CSV; conservar export anterior | Reemplazar matriz antes de validar pierde el último artefacto correcto | Implementada con pruebas de rollback del export | Pendiente |

No se sustituyen decisiones de features B0 ni la referencia original de Clara. No se incorporan modelos, reglas de envíos, drift entrenado ni recursos cloud.
