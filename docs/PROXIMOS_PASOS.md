# Próximos pasos

## Estado actual

- Recepción, validación e ingesta disponibles mediante CLI cargar.
- Features B0 SQL (634 columnas) disponibles con comando features; PAQ no migrado.
- Bootstrap B0 documentado: cargar 201911 y 201912 sin target antes de 202001. No se cargó historia real.
- 109 pruebas unitarias y 12 de integración locales aprobadas en Windows Python 3.14.6.
- Paridad del fixture sintético con la función original de Clara, sin dependencias externas en producción/CI obligatorio.

## Secuencia siguiente

1. Revisar decisiones y fuentes autorizadas de historia 2019 con equipo/docentes.
2. Acordar recetas/modelos definitivos y adaptar PAQ si corresponde; no confundir B0 con todas las features del proyecto de Clara.
3. Definir validación de matrices por estrategia: columnas, orden, nulos, cobertura y disponibilidad histórica.
4. Incorporar artefactos de modelos y reglas de envío propias sin cupo fijo, persistiendo todos los scores y decisiones.
5. Publicación recuperable, etiquetas posteriores y dos dashboards.
6. Ensayar volumen real, tiempo completo, instalación Linux/cloud y restauración antes de aceptación 202001–202006.

No hay modelos activos ni campañas. Los estados INGESTED y features calculadas no equivalen a PUBLISHED.