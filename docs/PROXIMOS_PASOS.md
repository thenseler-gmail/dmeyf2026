# Próximos pasos

## Estado actual

- Nodos 01 recepción, 02 validación y 03 ingesta implementados; CLI cargar los compone bajo un lock.
- SQLite inicial compartida para registro y clientes_mes; motor final pendiente de validación.
- 93 pruebas unitarias y 10 de integración locales aprobadas en Windows Python 3.14.6.
- Código original de Clara preservado. Sin modelos activos, nube desplegada ni campañas.

## Secuencia siguiente

1. Revisar decisiones de los tres nodos con equipo/docentes, especialmente calidad, base y correcciones de meses.
2. Definir nodo 04: bootstrap de historia 2019, ventanas, nulos, meses ausentes y features a calcular en SQL/Python.
3. Implementar features con pruebas unitarias y paridad contra la receta de entrenamiento; después validar las matrices.
4. Incorporar modelos y reglas propias de envío sin cupo fijo, persistiendo scores y decisiones de cada estrategia.
5. Implementar publicación recuperable, evaluación con etiquetas posteriores y dos dashboards.
6. Completar integración y aceptación 202001–202006 en nube con volumen real, tiempos, fallos y restauración.

INGESTED no significa PUBLISHED. No hay todavía ejecución completa de extremo a extremo.