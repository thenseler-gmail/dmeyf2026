# Nodo 04 — Decisiones de historia y features

Fecha: 2026-11-29. Todas pendientes de validación de docentes/equipo. [Contrato](../NODO_04_FEATURES.md).

| ID | Decisión | Motivo / alternativa | Origen | Estado técnico | Validación externa |
|---|---|---|---|---|---|
| 04-01 | Empezar por 634 features B0, sin adoptar el modelo | Reutilizar una receta verificable antes de PAQ | Clara y propuesta técnica | Implementada | Pendiente |
| 04-02 | Mantener nombres y orden exactos | El contrato de entrada del modelo depende de ambos | Clara | Implementada y probada | Pendiente |
| 04-03 | Lags por mes calendario, solo clientes actuales | Un registro previo no garantiza mes anterior; evitar fuga y clientes inventados | Clara | Implementada y probada | Pendiente |
| 04-04 | Consultar SQLite mediante joins y expresiones | Usar la BD sin cargar toda la historia en Python | Propuesta técnica | Implementada | Pendiente |
| 04-05 | Cuantizar raw a float32 antes de deltas y salida | Preservar orden de redondeo del flujo de Clara; no usar delta raw64 directamente | Clara, adaptación técnica | Paridad sintética aprobada | Pendiente |
| 04-06 | Máscaras conocidas del spec de 2019 en el plan | Reproducir receta sin mutar datos ni sanear anomalías nuevas | Clara | Implementada y probada | Pendiente |
| 04-07 | Bloquear si falta un mes histórico requerido | Hacer visible bootstrap incompleto; override solo para ensayo explícito | Propuesta técnica | Implementada | Pendiente |
| 04-08 | Bootstrap B0 mediante cargar 201911 y 201912 sin target | Reutilizar ingesta y separar etiquetas de features | Contrato B0 | Documentado y probado con datos sintéticos | Pendiente |
| 04-09 | Rango W6 propaga nulos si falta una foto | No cambiar fórmula por un agregado SQL que ignore nulos | Clara | Implementada en plan extensible | Pendiente |
| 04-10 | Resumen siempre y matriz CSV solo si se solicita | Evitar exportación voluminosa innecesaria; modelos podrán consumir lotes | Propuesta técnica | Implementada | Pendiente |
| 04-11 | Golden sintético generado por referencia original | Paridad obligatoria en CI sin dependencias de modelos | Propuesta técnica | Implementada y comprobada | Pendiente |
| 04-12 | No marcar PUBLISHED ni afirmar aptitud de la matriz | Faltan validación de features, modelos y entregas | Consigna y DAG | Implementada | Pendiente |

## Preguntas para validar

- ¿B0 será una de las estrategias definitivas? ¿Qué recetas/versiones PAQ se usarán?
- ¿Cuál es la fuente autorizada de los archivos históricos sin target y cómo se documenta su preparación?
- ¿Se ratifican máscaras y política de precisión, o corresponde entrenar una receta distinta?
- ¿Qué cobertura de historia y nulos por cliente/feature es suficiente para cada estrategia?
- ¿Persistir matrices completas, consultas versionadas o solo artefactos necesarios para reproducir scores?
- ¿El rendimiento de joins/UDF float32 cumple 15 minutos con el volumen real?

No hay aprobaciones externas. La paridad sintética no certifica ganancia ni reproduce todas las familias del trabajo de Clara.

## Ampliación — archivos SQL (2026-11-29)

| ID | Decisión | Motivo | Origen | Estado técnico | Validación externa |
|---|---|---|---|---|---|
| 04-13 | Fórmulas en .sql y B0 completo versionado | Poder revisar/ejecutar la consulta sin buscar fórmulas Python | Pedido de Tomás | Implementada | Pendiente |
| 04-14 | Registrar churn_f32 por conexión SQLite | Preservar precisión original; CAST AS REAL no garantiza la misma matriz | Restricción técnica de receta | Implementada y paridad comprobada | Pendiente |
| 04-15 | Empaquetar consultas con el código | La VM no debe depender de rutas del checkout para encontrarlas | Propuesta técnica | Configurado y smoke en CI | Pendiente |
| 04-16 | Identidad de código incluye .sql | Evitar que una modificación SQL quede fuera de trazabilidad | Propuesta técnica | Implementada | Pendiente |

Las consultas de features se ejecutan mensualmente sobre datos e historia cargados. Instalarlas como archivos no calcula ni publica una campaña. Detalles en ../SQL_FEATURES.md.

## 04-17 — Macros SQL persistentes DuckDB

Origen: pedido de Tomás de documentar instalación y stored procedures asumiendo DuckDB. Se usan `util.f32_v1` y macro de tabla `features.b0_v1`, persistentes en el catálogo. Python conserva cargas/transacciones/controles; una macro no certifica historia completa ni matriz apta para modelos. Alternativa: UDF Python por conexión, descartada para el nuevo motor porque FLOAT nativo conserva el contrato numérico probado. Parámetro sin tipo declarado para compatibilidad con el formato persistente predeterminado de DuckDB 1.5.6; conversión explícita dentro del SQL. Paridad sintética de 634 columnas y reapertura sin UDF verificadas. Lector/CLI siguen SQLite. Validación externa pendiente.

## 04-18 — Lector DuckDB B0 y ensayo instalado

Origen: pedido de Tomás de instalar/probar todo en este ambiente. Nuevo DuckDBFeatureReader reutiliza resumen y exportación atómica existentes, consulta catálogo/linaje/historia y macro de tabla B0 mediante SQL versionados. Valida hash del plan instalado y nombres/orden de columnas; receta desconocida bloquea, sin fallback. Lectura por lotes desde una transacción read-only bajo lock del ejecutor. Solo B0 disponible, PAQ/validación de matriz/modelos pendientes.

Paridad completa 634 columnas, bootstrap, historia parcial explícita y reintento se prueban por CLI con DuckDB real. Ensayo reproducible desde paquete instalado, 202001–202006 sintéticos, con tiempos y evidencia guardados fuera de Git. No es un benchmark de volumen real ni evaluación del TP. Equipo/docentes pendiente.
