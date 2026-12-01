# DAG del equipo — construcción paso a paso

> **Actualización:** completada y verificada la secuencia real enero–junio. Ver [resultado completo](RESULTADO_SEIS_MESES_20261201.md); las referencias a una secuencia pendiente que siguen describen el estado anterior.

> **Estado vigente — 1/12/2026:** Mapa operativo actualizado: [DAG vigente](DAG_VIGENTE.md). Este documento conserva el diseño y análisis inicial por etapas.

Actualización: 2026-11-30. Estado: nodos01–05 implementados (features B0 y PAQ); nodo06 parcial con inferencia de release explícito, probado con modelos sintéticos. MAIN entrenado/verificado; BASE_EQ importado para comparación; nodo07 persistencia disponible; dos estrategias, política de envíos, publicación y dashboards pendientes. Los puntos propuestos todavía requieren revisión con Tomás. La referencia de Clara se conserva intacta en referencias/clara_v1/.

## Avance actual

```mermaid
flowchart LR
    A[Archivo mensual] --> B[01 Recepción y registro]
    B --> C[02 Validación de datos]
    C --> D[03 Ingesta en BD]
    D --> M[03B Imputación pendiente: conservar faltantes]
    M --> E[04 Features B0 y PAQ en SQL]
    E --> F[05 Validación estructural de matriz]
    F --> G[06 Scoring por release explícito]
    G --> I[07 Persistencia scores]
    I --> H[08 Estrategia de envío por modelo]
    H --> J[CSV marketing y dashboards negocio/DS]
    J --> K[Recibo y publicación del ensayo]
```

Nodos 01 y 02 detallados en sus contratos y registros de decisiones. DuckDB elegido; modelos, contratos específicos e infraestructura pendientes. La política vigente excluye un cupo fijo de envíos.

## Nodo 01 — Recepción y registro

**Objetivo:** disponer de un original completo e identificable, registrar el intento y autorizar una sola ejecución mensual a la vez. La validación del contenido y la ingesta de clientes en la BD corresponden a pasos posteriores; este nodo registra metadatos operativos.

### Entrada

Un archivo mensual <yyyymm>.csv y una ejecución manual. La ruta operativa definitiva de recepción en nube queda pendiente. Se propone reutilizar la recepción controlada de Clara: archivo ya transferido a inbox/, comando manual que inicia la copia a input/ y procesamiento inmediato.

El reloj del presupuesto mensual empieza antes de copiar a input/ e incluye copia, hashes, validaciones y todo el flujo hasta CSV y dashboards actualizados. Si el equipo permite copiar directamente a input/, deberá registrar esa llegada; no empezar a medir recién al lanzar el script.

### Responsabilidades

1. Obtener exclusividad de ejecución; rechazar una segunda operación concurrente con un mensaje claro.
2. Verificar existencia, nombre y mes calendario válidos; comprobar copia completa y legible, sin interpretar todavía las columnas del CSV.
3. Registrar el inicio de llegada y del intento; conservar el original recibido sin sobrescribir originales anteriores.
4. Calcular SHA256 y tamaño del original estable, registrando mes, ruta, ejecución e identidad de configuración/código. Si se usan metadatos de fuente, incorporar también su hash a la identidad.
5. Consultar el registro mensual para distinguir un mes nuevo, un reintento y un mes ya publicado.
6. Registrar en la BD el intento y su resultado de recepción. No marcar el mes como procesado: eso ocurre al verificar las entregas finales.
7. Entregar el contexto de ejecución al nodo de validación.

Bloqueo, consulta y registro deben evitar carreras entre procesos. La exclusividad se mantiene durante el flujo mensual; el mecanismo concreto se define con la BD y el despliegue. No copiar el bloqueo dos veces en capas nuevas sin necesidad.

### Salida y decisiones

| Situación | Resultado |
|---|---|
| Mes nuevo y recepción correcta | RECEIVED; avanzar a validación |
| Mismo mes, archivo y metadatos ya publicados | ALREADY_PUBLISHED; devolver referencia a entrega original, sin volver a puntuar |
| Mes publicado con archivo o metadatos distintos | CONFLICT; detener y conservar evidencia, sin reemplazar campaña |
| Intento fallido previo | Crear nuevo intento ligado al anterior; conservar historial y reconciliar posibles publicaciones parciales |
| Otra ejecución activa | BUSY; no iniciar otra ejecución mensual |
| Nombre inválido, archivo ilegible o copia fallida | REJECTED o FAILED con motivo; no avanzar |

Propuesta para revisar: exigir el siguiente mes calendario después del último publicado, dejando el mes inicial en la configuración de bootstrap. Clara solo exige que sea posterior y permite saltos con advertencia. La política de saltos no queda aprobada por este documento.

### Metadatos mínimos propuestos

- run_id e attempt_id, mes y estado de recepción.
- SHA256, bytes y ubicación del original conservado.
- Hash de metadatos opcionales y versión de código/configuración.
- Inicio de llegada/copia, inicio y fin del intento, error si existe.
- Referencia al intento anterior y a la publicación original si corresponde.

Distinguir estado del intento y estado del mes publicado. Conservar el tiempo original de llegada/publicación: un reintento rápido no convierte una entrega tardía en cumplimiento del SLA. Los reintentos tras reinicio requieren timestamps persistidos; el reloj monotónico solo sirve dentro de un proceso.

### Qué reutilizamos de Clara

| Referencia | Reutilización |
|---|---|
| cloud/operacion.py: exclusive(), process() | Exclusividad, copia temporal y medición desde copia a input |
| codigo/runtime.py: sha() | Hash SHA256 por bloques |
| codigo/motor_resiliente.py: run_month() | Original por intento, IDs, hash de metadatos, duplicados y conflicto de mes publicado |
| codigo/test_motor_resiliente.py y cloud/test_cloud.py | Casos de reintento, conflicto y concurrencia para adaptar después |

Recepción adaptada a src/churn_pipeline/reception con registro operativo SQLite, dependencias inyectables y pruebas unitarias. La referencia original sigue intacta. Ver NODO_01_RECEPCION.md. La base de clientes y scores y la recuperación completa de publicaciones siguen pendientes.

### Casos de aceptación para la futura implementación

Archivo nuevo avanza una vez; archivo publicado idéntico no duplica; archivo distinto no reemplaza publicación; copia interrumpida no avanza; operación concurrente no inicia; reintento conserva evidencia y tiempo original; reintento después de publicación parcial reconcilia antes de ejecutar de nuevo.

## Próximo paso de diseño

Nodo 04: historia y features. Definir ventanas, bootstrap de 2019, semántica de meses ausentes y prueba de paridad con entrenamiento antes de implementar. La ingesta del nodo 03 ya está disponible.
## Política de envíos actualizada

Tomás indicó que no habrá cupo fijo de contactos. Cada modelo o estrategia decidirá enviar con su propia regla; se medirán sus decisiones y resultados sin forzar igual cantidad de envíos. Los 3.750 de Clara no se adoptan. Regla concreta pendiente; ver DECISIONES.md.

## Ejecutor de la primera versión — DEP-07

Decisión de Tomás del 2026-11-29: un único ejecutor Python por CLI coordinará los nodos del DAG. Cada nodo conserva un módulo y pruebas propias. Sin Workflows en el alcance inicial; pendiente validación externa. La nube y la base persistente siguen siendo requisitos.

## Nodo 02 — Validación de datos

Contrato implementado en [NODO_02_VALIDACION.md](NODO_02_VALIDACION.md). Código src/churn_pipeline/validation, CLI validar. Reglas bloqueantes y advertencias separadas; no sanea el original. Decisiones 02-01 a 02-15 en [registro del nodo](decisiones/02-validacion.md), todas pendientes de validación externa. Integración con recepción/registro y persistencia de resultados de etapa pendiente; no se considera un pipeline mensual completo. Siguiente nodo a definir: ingesta en BD.

Integración parcial 01+02: implementada en src/churn_pipeline/pipeline.py y probada con seis casos reales locales. Ver INTEGRACION_01_02.md. El DAG completo y su comando mensual siguen pendientes.

## Nodo 03 — Ingesta en BD

Implementado con SQLite como adaptador inicial compartido con el registro operativo. Contrato en NODO_03_INGESTA.md y decisiones 03-01 a 03-12 en decisiones/03-ingesta.md. CLI cargar coordina 01–03; estado INGESTED diferente de PUBLISHED. Pruebas locales: 93 unitarias y 10 de integración. Siguiente nodo a definir: historia y features, incluyendo bootstrap de 2019 y paridad con las variables de entrenamiento.

## Nodo 04 — Features B0

Consulta SQL con 634 columnas, lags/deltas exactos por calendario y precisión float32 compatible con la referencia sintética de Clara. Contrato NODO_04_FEATURES.md; decisiones 04-01 a 04-12 en decisiones/04-features.md. Bootstrap B0 documentado con 201911–201912 sin target. PAQ y otras familias pendientes. Siguiente decisión: recetas definitivas y validación de matrices por modelo, antes de cargar modelos.

## Estado implementado en DuckDB local

`inicializar-bd` prepara catálogo; `cargar --engine duckdb` ejecuta recepción → validación → ingesta, con estado INGESTED; `features --engine duckdb` calcula B0 desde historia. Hay ensayo sintético 202001–202006 con bootstrap 201911–201912. Validación estructural de matriz disponible; faltan contratos por modelo, modelos/estrategias, persistencia de scores/decisiones, publicación y dos dashboards. Ver [evidencia local](ENSAYO_LOCAL_DUCKDB.md).

## Nodo 05 — Validación estructural de features

[Contrato](NODO_05_VALIDACION_FEATURES.md) y [decisiones 05-01 a 05-05](decisiones/05-validacion-features.md). Se integra al comando features, compara población con la foto raw, valida estructura/valores y reporta perfiles. Nulos/constantes informativos; no decide imputación por modelo. Rechazo con código 8 antes del reemplazo del CSV. Modelos y validación específica siguen pendientes.
