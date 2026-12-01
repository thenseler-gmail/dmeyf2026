# Próximos pasos

> **Estado vigente — 1/12/2026:** Pendientes actuales: [DAG vigente](DAG_VIGENTE.md) y [checklist](01_CHECKLIST_VALIDACION.md). Este listado anterior queda como antecedente.

Actualizado: 2026-11-30.

## Estado actual

- DuckDB instalado en entorno propio; catálogo versionado y CLI con `--engine duckdb`.
- Recepción, validación raw e ingesta transaccional disponibles mediante `cargar`.
- Features B0 SQL: 634 columnas, bootstrap 201911–201912 sin target y paridad sintética con Clara.
- Validación estructural de matriz integrada en `features`: población exacta, columnas, valores y perfiles. Nulos/constantes informativos; compatibilidad por modelo pendiente.
- Ensayo sintético 202001–202006 desde paquete instalado; sin datos reales ni despliegue cloud.

## Secuencia siguiente

1. Revisar con el grupo recetas/modelos a reutilizar de Clara y procedencia de entrenamiento 2019. No entrenar ni cargar artefactos privados automáticamente.
2. Definir contrato por estrategia: features y orden exactos, dtype, política de faltantes, ventana histórica, artefacto/versiones y regla propia de `enviar`, sin cupo fijo. Al menos dos estrategias y una recomendación oficial.
3. Adaptar recetas adicionales (PAQ si corresponde), incorporar modelos y persistir scores/decisiones con linaje.
4. Publicación recuperable, etiquetas posteriores y dos dashboards.
5. Ensayar volumen real, tiempo completo, instalación cloud y restauración antes de aceptación de la secuencia 202001–202006.

No hay modelos activos ni campañas. `INGESTED`, features calculadas y validación estructural aprobada no equivalen a modelo compatible ni `PUBLISHED`.

## Revisión de scoring completada

Ver [candidatos](REVISION_CANDIDATOS_SCORING.md): BASE_EQ+RED permite reutilizar pesos de Clara; MAIN27+control incorpora el último trabajo del grupo pero necesita PAQ y modelos exportados. No hay estrategia activada. Resolver la combinación y su contrato antes de entrenar o usar modelos.
