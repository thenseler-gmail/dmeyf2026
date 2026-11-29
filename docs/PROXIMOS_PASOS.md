# Próximos pasos

## Estado actual

- Nodo 01 de recepción y registro implementado con CLI recibir.
- Nodo 02 de validación implementado con CLI validar, sin modificar datos ni avanzar el estado mensual.
- 79 pruebas unitarias locales aprobadas en Windows Python 3.14.6; 35 corresponden al nodo 02 y su CLI.
- Referencia de Clara conservada íntegra en referencias/clara_v1/.
- Ejecutor integrado, pruebas de integración y despliegue pendientes.

## Secuencia siguiente

1. Revisar decisiones de validación en docs/decisiones/02-validacion.md; son políticas iniciales pendientes de validar con equipo/docentes.
2. Definir contrato de ingesta en BD, esquema de clientes por mes y motor de base final; distinguirlo del SQLite operativo actual.
3. Implementar ingesta con pruebas unitarias y coordinar los nodos en el ejecutor Python único.
4. Continuar con historia, validación de features y modelos; cada estrategia decide sus envíos sin cupo fijo.
5. Persistir todos los scores/decisiones y construir publicación recuperable, etiquetas posteriores y dos dashboards.
6. Realizar pruebas de integración cuando corresponda y aceptación 202001–202006 en nube, incluyendo tiempos, fallos y restauración.

No se entrenó ni desplegó infraestructura. El comando mensual completo todavía no existe.
Actualización 2026-11-29: composición parcial 01+02 probada con 6 tests de integración reales; se mantienen 79 unitarios aprobados. Falta todavía integración del DAG completo y aceptación en nube.
