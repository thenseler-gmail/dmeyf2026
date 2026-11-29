# Incorporación del avance de Clara

Importado el 2026-11-29 en `referencias/clara_v1/`. Se conservan 34 archivos públicos sin modificaciones y un manifiesto propio `PROCEDENCIA.json` con sus SHA256 y el hash del manifiesto fuente. No se copió contenido privado.

## Cómo usar esta referencia

Es una base versionada para reutilizar progresivamente. No es el pipeline activo de `src/churn_pipeline`, no está desplegada y no se ejecuta al abrir el workspace. Los workflows GitHub Actions permanecen anidados en la referencia: no se activan como CI de este repo. El instalador espera activos privados que no se importaron; la copia de código no es una distribución ejecutable completa.

Conservar el snapshot para contrastar cambios. Las adaptaciones irán en módulos del proyecto con pruebas de paridad cuando correspondan. No editar hashes para ocultar diferencias ni adoptar automáticamente modelos, K, umbrales o políticas. Las reglas originales de `codigo/AGENTS.md` siguen junto al código de referencia.

## Mapa de reutilización

| Origen dentro de repositorio/ | Uso previsto |
|---|---|
| codigo/calidad.py | Validación y perfiles; separar detección y tratamiento al adaptar |
| codigo/seleccion/features.py y historicas_equipo.py | Referencia de features y semántica calendario |
| codigo/preparacion_catalogo.py y spec.json | Contrato de variables y control de compatibilidad |
| codigo/runtime.py y puntuar.py | Carga y predicción aislada de modelos |
| codigo/motor_resiliente.py | Scoring, fallback, idempotencia y publicación como referencia |
| codigo/operar.py y operar_prototipo.py | Interfaz de operación y supervisor |
| codigo/test_*.py | Casos existentes para conservar y adaptar |
| cloud/ | Preparación GCP, instalación, aceptación y sus pruebas |
| README, manifests, locks y workflows | Contexto de entrega, reproducibilidad y CI de referencia |

Se conserva el conjunto público completo para no romper imports ni perder contexto. Tener código de entrenamiento o parámetros dentro de historicas_equipo.py no autoriza ejecutarlo ni lo convierte en una decisión del nuevo proyecto.

## Pendientes antes de integrar

Ver `REVISION_CLARA_DAG.md`: acordar DAG y contratos; política de calidad y campaña; persistencia en BD; scores de todas las estrategias; dos dashboards; etiquetas posteriores; pruebas Linux y aceptación cloud. No se eligió aún motor de BD.

## Verificación de esta importación

Se contrastaron SHA256 de los 34 originales con el manifiesto fuente y luego con sus copias. Git conserva sus bytes sin normalizar fines de línea mediante una regla localizada de .gitattributes. Las pruebas funcionales de integración y el ensayo mensual quedan para la etapa acordada con Tomás.