# Próximos pasos

1. Nodo 01 de recepción implementado en src/churn_pipeline/reception con 36 pruebas unitarias locales aprobadas. Ver docs/NODO_01_RECEPCION.md.
2. Definir el contrato del nodo 02 de validación: reglas bloqueantes, advertencias y tratamiento de datos, reutilizando calidad.py de Clara.
3. Implementar ese nodo con pruebas unitarias aisladas, luego continuar con ingesta, historia y modelos según el DAG acordado.
4. Definir la base de clientes/scores y la integración con el registro operativo. SQLite actual solo registra intentos y publicaciones.
5. Acordar reglas de decisión por estrategia: sin cupo fijo de envíos, según instrucción de Tomás. Guardar scores y decisiones de todas las estrategias.
6. Diseñar publicación recuperable, etiquetas posteriores y dos dashboards.
7. Ejecutar pruebas de integración cuando corresponda y luego aceptación completa 202001–202006 en nube, con tiempos y restauración verificados.

La referencia de Clara está en referencias/clara_v1/ y permanece intacta. Sus modelos, K y políticas no son decisiones adoptadas automáticamente. No se entrenó ni se desplegó infraestructura.