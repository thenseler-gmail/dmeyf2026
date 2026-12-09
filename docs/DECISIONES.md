# Registro de decisiones

4/12/2026: [REP-06, DAG con alertas por nodo](decisiones/09-reportes-evaluacion-operacion.md), Mantenimiento Quarto interactivo con filtros y estados basados en evidencia persistida. Sin registro permanece gris; no infiere causa raíz de fallos globales.

4/12/2026: [REP-05, Mantenimiento unificado](decisiones/09-reportes-evaluacion-operacion.md): dos pestañas Quarto, Negocio y Mantenimiento; alertas y controles técnicos juntos, sin gráficos en Mantenimiento. Implementación local, revisión visual pendiente.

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
| 02 Validación de datos | [Decisiones del nodo 02](decisiones/02-validacion.md) | Pendiente |
| Política de envíos sin cupo fijo | Instrucción de Tomás registrada arriba; regla por estrategia aún abierta | Pendiente |

Usar [la plantilla](decisiones/PLANTILLA.md) para los siguientes nodos. Registrar la respuesta, quién valida y la fecha cuando ocurra; no completar aprobaciones por inferencia.
## Entorno y despliegue

[Propuesta de despliegue](DESPLIEGUE_PROPUESTO.md): DEP-01 a DEP-05, todas pendientes de validación. No se creó infraestructura ni se aprobó el motor final de BD.

DEP-06: Google Workflows evaluado como alternativa de orquestación; recomendación provisional de conservar el ejecutor Python mientras se define el DAG y la BD. No adoptado. Detalle y condiciones en DESPLIEGUE_PROPUESTO.md; validación externa pendiente.

## 2026-11-29 — Primera versión con ejecutor Python

**DEP-07 — Decisión de Tomás:** construir la primera versión con un único ejecutor Python por línea de comando y nodos modulares. Google Workflows queda fuera del alcance inicial; se podrá evaluar después si hay tiempo e interés.

- Python coordina dependencias, errores y resultados de los nodos en una sola ejecución mensual.
- Se conservan los requisitos de nube, base de datos persistente, validaciones, al menos dos estrategias y dos dashboards. Python como ejecutor no elimina SQL ni la BD.
- Mantener la CLI y las funciones separadas permite probar cada componente y reemplazar la orquestación más adelante.
- No agregar un framework de orquestación ni distribuir nodos entre servicios en esta versión.
- Los tests de integración y aceptación se harán al completar los componentes, según lo acordado.

Estado: arquitectura inicial elegida por Tomás; ejecutor completo todavía pendiente. Validación de docentes y resto del equipo: pendiente. Esta decisión sustituye la indefinición de orquestador de DEP-06 para la primera versión; conserva Workflows como alternativa futura.

## Integración de nodos 01 y 02

INT-01 a INT-04: [composición y pruebas reales](INTEGRACION_01_02.md). Registro de rechazo antes de propagar excepción, identidad entre nodos y estado recibido separado de publicación. Implementadas con validación externa pendiente.

## Nodo 03 — Ingesta

[Registro 03-01 a 03-12](decisiones/03-ingesta.md): adaptador SQLite provisional en la misma BD operativa, mes transaccional, tabla ancha cliente/mes y reintentos sin reemplazos. No es aprobación del motor final por el equipo. Estado implementado y probado; validación externa pendiente.

## Guía progresiva de instalación — DEP-08

Pedido de Tomás: mantener una guía de instalación en nube a medida que se construye el pipeline. Documento INSTALACION_NUBE.md con pasos actuales y evidencia de destino pendiente. Ubuntu 24.04/Python 3.12 se presentan como entorno candidato de ensayo, no versión final aceptada. Creación de base explícita, código y operación separados, backup base+archivos bajo lock y restauración con rutas originales. Validación de equipo/docentes y ejecución real pendientes.

## Nodo 04 — Historia y features B0

[Decisiones 04-01 a 04-12](decisiones/04-features.md): receta B0 de 634 columnas, joins SQL por calendario, cuantización float32 antes de deltas, máscaras conocidas en plan y bootstrap sin target. Paridad sintética verificada, pero recetas definitivas y aptitud de modelos pendientes de validación del equipo/docentes.

## DEP-09 — DuckDB elegido (2026-11-29)

Origen: pedido explícito de Tomás. DuckDB sustituye SQLite como motor objetivo del despliegue; el código operativo SQLite permanece hasta migrar y verificar sus adaptadores. Un archivo persistente en disco de la VM, un proceso escritor Python y un lock común. Cálculos mediante macros SQL persistentes, transacciones coordinadas por Python. No incorporar servidor de BD ni orquestador adicional.

[Procedimiento y estado](INSTALACION_DUCKDB.md). Se conserva el historial de SQLite como implementación provisional. Catálogo/tablas/macros B0 probados aisladamente; migración de registro, ingesta, lector y CLI pendiente. Equipo/docentes: validación pendiente. No es despliegue cloud ni aprobación externa.

## Migración de recepción a DuckDB — 01-16 y 01-17

[Decisiones del nodo 01](decisiones/01-recepcion.md): nuevo adaptador con orden explícito de intentos, publicación transaccional e instalación SQL versionada con checksums. Contratos de registro e integración 01+02 reutilizados en DuckDB. Estado: implementado como componente Python; CLI e ingesta todavía SQLite. Equipo/docentes pendiente.

## DuckDB local operativo — 03-14, 03-15 y 04-18

Pedido de Tomás: instalar DuckDB en este ambiente y probar el recorrido construido. Entorno propio, ingesta transaccional masiva, lector B0 y CLI con selección explícita; roots separados durante transición SQLite/DuckDB. [Ensayo local](ENSAYO_LOCAL_DUCKDB.md), [ingesta](decisiones/03-ingesta.md) y [features](decisiones/04-features.md). Sin entrenamiento ni uso de datos privados. Validación externa, rendimiento real y nube pendientes.

## Nodo 05 — Validación de matriz

[Decisiones 05-01 a 05-05](decisiones/05-validacion-features.md). Validación estructural streaming y cobertura por población del snapshot, perfiles de nulos/ceros/extremos, separación de elegibilidad y contrato de modelo, preservación del export ante rechazo. Implementado en ambos motores; validación externa pendiente.

## OBS-01 — Historial de calidad para dashboard (2026-11-30)

Origen: pedido explícito de Tomás. Persistir ejecuciones y hallazgos de validación raw/matriz en DuckDB, con códigos/severidad/columna/ocurrencias, mes/nodo/contrato/código/intento y snapshot inmutable. Vistas de último resultado por mes+nodo+contrato para no duplicar reintentos. Alternativa de leer únicamente JSON del mes descartada porque se sobrescribe y pierde historia; almacenar solo fallos descartado porque no permite distinguir ausencia de problemas de falta de ejecución. JSON por ejecución sigue disponible, BD guarda evidencia canónica. Implementado para DuckDB; frontend, backfill, nube y validación de equipo/docentes pendientes. [Contrato](OBSERVABILIDAD_CALIDAD.md).

Detalle de OBS-01 a OBS-04: [decisiones de observabilidad de nodos 02/05](decisiones/observabilidad.md).

## Nodo06 — revisión de candidatos Clara/último MAIN

[Decisiones06-01 a06-04](decisiones/06-scoring.md), [revisión](REVISION_CANDIDATOS_SCORING.md) y [contrato propuesto](NODO_06_SCORING.md). Último main remoto confirmado4c661f5 y trial27. Nueve pesos de Clara verificados sin extraer ni ejecutar; BASE_EQ coincide con B0, PAQ/RED requieren recetas. MAIN local no exporta modelos en notebooks inspeccionados. Configuración de candidatos inactiva; elección, reglas de envío y preparación offline pendientes.

## Adaptación MAIN + BASE_EQ — 04-19/22 y 06-05

Tomás autorizó adaptar MAIN de Experimentos junto a un modelo de Clara. Pareja MAIN27+BASE_EQ, recetas PAQ/B0 separadas; [decisiones](decisiones/04-paq-main.md) y [implementación/paridad](PAQ_MAIN_ADAPTACION.md). PAQ nativo SQL y fuente de funciones congelada para oráculo sintético. Modelos no activos; entrenamiento, parámetros finales del release y política económica pendientes.

## Entrenamiento offline MAIN en nube — 06-06/10

Tomás autorizó entrenar una vez y luego indicó hacerlo en nube. [Decisiones y estado](decisiones/06-scoring.md) y [tutorial de releases](MODELOS_DEPLOY.md). Entrenamiento separado del procesamiento mensual, checkpoints por semilla, respaldo privado autorizado, instalación inmutable sin activar envíos. Aceptación externa y ensayo integral pendientes.

## Consumidor de scoring — 06-11/14

`puntuar` recibe un release explícito y obtiene scores por lotes con validación en el mismo snapshot. Artefactos por intento y eventos de calidad sin publicación comercial. [Contrato y comandos](NODO_06_SCORING.md), [decisiones](decisiones/06-scoring.md). Pendientes: release real completo, BASE_EQ, políticas y persistencia de scores.

## Nodo07 — Persistencia de scores

[Contrato, tablas y recuperación](NODO_07_PERSISTENCIA_SCORES.md), [decisiones](decisiones/07-persistencia-scores.md). puntuar ahora conecta automáticamente inferencia y guardado transaccional; replay idéntico no duplica y conflicto no reemplaza. Confirmado requisito del ejecutor desatendido: CSV completo en input/ dispara todo el DAG; servicio de detección/composición final pendiente.

## Envíos, imputación y ensayo desatendido —2026-12-01

[Nodo08](NODO_08_ESTRATEGIA_ENVIO.md), [ejecutor punta a punta](ENSAYO_PUNTA_A_PUNTA.md) y [decisiones08/IMP/WF](decisiones/08-envios-y-workflow.md). Tomás pidió marketing y dosdashboards, ambos modelos y ejecución idealmente paralela. Regla provisionalMAIN4500 para el ensayo; decisión final de política e imputación pendiente.

## Reportes, evaluación y operación — 1/12/2026

[Decisiones REP/EVA/OPS/MOD](decisiones/09-reportes-evaluacion-operacion.md): selectores, ganancia/AUC con t+2, activación por configuración, tutorial de VM y acceso individual. [DAG vigente](DAG_VIGENTE.md). Implementación técnica separada de aceptación externa; ver estado de cada punto.

## Verificación real enero–junio — 1/12/2026

[Resultado y evidencia](RESULTADO_SEIS_MESES_20261201.md): seis meses y dos estrategias, todos bajo900s; feedback maduro enero–abril y replay sin duplicación. Cálculo independiente de ganancias/AUC coincide con SQL. La evidencia acredita este ensayo, no instalación independiente ni aceptación productiva. Se agrega pendiente OPS-04: capturar warnings de runtime/finalizadores de multiprocessing en DS; seis advertencias ignoradas en febrero, sin fallo de artefactos, no repetidas marzo–junio.

## MAIN: imputación y 30 semillas — 1/12/2026

[Protocolo de pruebas](PRUEBAS_MEJORA_MAIN.md). Origen: Tomás. Dos cambios separados frente a MAIN20: imputación (por definir por Tomás) y ensamble30 que contiene las mismas20semillas más10nuevas. Baseline temporal2019 equivalente por verificar/reproducir; no reutilizar pesos de producción sobre meses de entrenamiento como validación. Ningún entrenamiento iniciado ni cambio de pipeline. Aceptación externa pendiente.

## Investigación BayesianRidge e indicadores — 1/12/2026

Tomás compartió el experimento E5 externo y pidió revisión/preguntas. [Revisión trazable](REVISION_IMPUTACION_BAYESIAN_RIDGE.md) y [mensaje para Zulip](PREGUNTAS_ZULIP_IMPUTACION.md). Propuso indicadores de valores imputados y consultó orden antes de lags: es válido, distinguiendo dato faltante de fila ausente y conservando calendario exacto. Ajuste offline por partición2019; transform congelado al puntuar. Añadir flags implica evaluar un cambio de features, no asumir efecto aislado de imputación. Candidato de diseño; sin implementar ni entrenar; aprobación final del grupo pendiente.

## IMP-Continuidad — 1/12/2026

Tomás corrigió explícitamente: si falla imputación, completar el pipeline sin imputar y mostrar warning. [Contrato03B](NODO_03B_IMPUTACION.md). Ruta de éxito usa nuevo MAIN imputado; fallback usa baseline actual con su propia receta/pesos, descarta staging parcial y registra modelo efectivo. Sustituye propuesta del asistente de fallo bloqueante por artefacto/transform de imputación. Requisito registrado, implementación y pruebas pendientes; sin entrenamiento ni cambios al pipeline vigente.

## IMP-Continuidad: mismo MAIN — aclaración posterior del 1/12/2026

Tomás indicó que con y sin imputación debe poder ejecutarse el mismo MAIN. Se corrige la interpretación anterior del asistente que exigía cambiar al baseline: fallback conserva release/pesos/esquema y solo cambia si se completaron los datos. Mismos indicadores y orden de columnas; flags originales y de reemplazo efectivo tienen significados distintos. LightGBM soporta NaN, pero hay que evaluar el candidato sin imputación sobre2019 antes de activarlo. El baseline es control experimental/reversión, no cambio automático del nodo. [Contrato actualizado](NODO_03B_IMPUTACION.md). Diseño, implementación pendiente.

## IMP-Ensayo mismos pesos2019 — 1/12/2026

Tomás confirmó comparación de mismos pesos con/sin Ridge y aceptó evaluar2019. [Implementación y protocolo](ENSAYO_RIDGE_2019.md). Dos particiones sep/oct, train hasta t−2,20semillas originales por partición y40modelos temporales en total, con pesos congelados entre tratamientos. Flags diagnósticos fuera del esquema1653; no se reentrena un modelo imputado adicional. NuméricaRidgeFloat64/salidaFloat32 por overflow observado en fixture extremo. Exigir paridad real SQL/cache antes de entrenar. Curvas de ganancia/banda/AUC y tiempo transform independiente de fit; no usar2020 para seleccionar ni promover automáticamente.


## Dashboards comparativos y Quarto — 4/12/2026

[REP-03/04](decisiones/09-reportes-evaluacion-operacion.md): gráficos mensual/acumulado de ambos modelos, alertas únicas con detalle, tercera página en publicación y plantilla Quarto opcional elegida por Tomás. Implementado/probado localmente; presentación y activación cloud pendientes de validación.

8/12/2026: [03-GUARD-LF](decisiones/03-ingesta.md), rangos de guardia con LF para conservar la huella configurada; corrección local verificada, repetición cloud pendiente.

8/12/2026: [SC-IMP-TRAIN](decisiones/06-scoring.md), retomada de la tarjeta de Trello: entrenamiento E0/E5 con indicadores frente a la prueba de mismos pesos del3/12. Protocolo preparado, sin entrenamiento; validación externa pendiente.

8/12/2026: [SC-IMP-MAIN](decisiones/06-scoring.md), Tomás indica MAIN directo, sustituyendo reproducción previa de Missings. [Protocolo vigente](PRUEBAS_MEJORA_MAIN.md); candidato reentrenado con imputación e indicadores, esquema/ejecutor pendientes.

8/12/2026: [SC-IMP-MAIN-RECIPE](decisiones/06-scoring.md), recetaBayesianRidge e indicadores concretados para MAINreentrenado2413features; [contrato/ejecutor](ENSAYO_MAIN_RIDGE_ENTRENADO.md). PruebaslocalesOK, preflightcloudencurso, nogananciaafirmada.

8/12/2026: [Resultado MAIN reentrenado Ridge](RESULTADO_MAIN_RIDGE_ENTRENADO_20261208.md),40candidatosverificados;−4.4Mensemblesep/oct4500, sinpromoción. Curvas/semillas/banda/fallback documentados; ampliacióntemporalpendiente.

8/12/2026: [SC-IMP-MAIN-EXPAND](decisiones/06-scoring.md), ampliaciónMayOctautorizada; [contrato](AMPLIACION_MAIN_RIDGE_2019.md).160modelosnuevosMayAug,SepOctpreservados,recetasin cambios. Preflightcloudencurso.

9/12/2026: [Resultado6meses](RESULTADO_MAIN_RIDGE_SEIS_MESES_20261209.md),−23.1M a4500 por mes,5/6mesespeor; mantenerMAINnativo. Publicaciónexperimentalautorizadaenbayesian-ridge,sinmerge alaprincipal.
