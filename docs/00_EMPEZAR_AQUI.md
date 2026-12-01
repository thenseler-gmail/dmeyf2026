# Empezar aquí — pipeline TP3

Actualizado el 1 de diciembre de 2026. Código: repositorio `thenseler-gmail/dmeyf2026`, rama `tp3-pipeline`. Este proyecto es independiente de `Tp_experimentos`.

Construimos sobre el trabajo de Clara: conservamos su referencia en `referencias/clara_v1/`, reutilizamos la receta B0 y sus pesos BASE_EQ, e incorporamos MAIN de Experimentos. La estructura de esta entrega —guía, checklist y devolución— también toma como referencia su entrega de validación. Los resultados de nuestra prueba pertenecen a este pipeline; no se trasladan los tiempos ni la aceptación de Clara.

## Qué leer y en qué orden

1. [Estado y resultados de enero–junio](RESULTADO_SEIS_MESES_20261201.md): qué está verificado y qué falta.
2. [Tutorial de instalación en una VM propia](GUIA_INSTALACION_VM.md): código, dependencias, datos privados, DuckDB, modelos y ejecución desatendida.
3. [Acceso a la VM compartida](ACCESO_VM_EQUIPO.md): alternativa a instalar una VM propia.
4. [Manual de operación](MANUAL_OPERACION.md): carga mensual, archivos para marketing, fallos, backup y apagado.
5. [Dashboard y métricas](DASHBOARDS_Y_METRICAS.md): selectores de mes/modelo, ganancias, AUC y rezago de etiquetas.
6. [Deploy de un modelo nuevo](MODELOS_DEPLOY.md): entrenamiento offline, instalación, activación y rollback.
7. [Checklist de validación](01_CHECKLIST_VALIDACION.md) y [ficha de devolución](02_DEVOLUCION_RESULTADOS.txt): completar en cada instalación independiente.
8. [DAG vigente y pendientes](DAG_VIGENTE.md), [decisiones](DECISIONES.md) y [consigna original](CONSIGNA_ORIGINAL.md).

## Qué hay que conseguir antes de instalar

El repositorio contiene código, SQL, contratos, pruebas y documentación. **No contiene datos ni modelos entrenados.** El responsable de la entrega debe proporcionar por canal privado:

- Release MAIN `main-opt27-2019-20261130-v1` (manifest y 20 pesos).
- Release BASE_EQ `clara-base-eq-2019-import-v1` (manifest y tres pesos).
- Fotos completas de abril a diciembre de 2019 para historia, sin target.
- CSV completos de enero a junio de 2020 para el ensayo, sin target.
- Huellas SHA-256 de los archivos transferidos y procedencia de los datos.

El respaldo autorizado del MAIN existe en un bucket privado. No hay todavía un paquete único de distribución de este pipeline ni enlaces nuevos de descarga para todo el equipo. Los enlaces de la entrega de Clara corresponden a su entrega y no sustituyen estos insumos.

## Estado resumido

La secuencia real enero–junio terminó con dos modelos, seis CSV oficiales y dashboards completos. Febrero–junio: 347–358 segundos por mes; enero: cota conservadora de 333,35 s. Ganancia/AUC disponibles hasta abril por el rezago t+2. Se verificaron hashes, replay, persistencia y cálculo independiente de métricas. 236 pruebas locales y CI del código ensayado aprobados; VM apagada.

Todavía falta una instalación independiente, definir imputación y política final de envíos, resolver procedencia BASE_EQ y recuperación ante cortes. Febrero dejó un warning de limpieza de procesos documentado. Los 4.500 envíos son provisionales. No aprobar producción hasta completar el checklist.
