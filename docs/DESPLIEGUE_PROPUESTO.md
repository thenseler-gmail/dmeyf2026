# Despliegue en nube — propuesta para validar

> Actualización 2026-11-29: DuckDB es el motor elegido por Tomás. Ver [instalación DuckDB y rutinas SQL](INSTALACION_DUCKDB.md). Las instrucciones SQLite de este documento describen el prototipo actual; no se aplican a DuckDB. La migración del ejecutor está pendiente.

Fecha: 2026-11-29. Estado: propuesta, sin infraestructura creada ni despliegue ejecutado.

## Arquitectura inicial propuesta

Una VM Linux de Google Compute Engine, ejecución manual por CLI y disco persistente para estado y datos. Separar la instalación del código de la carpeta de operación. Acceso del equipo mediante cuentas individuales, OS Login e IAP. No se requiere un servidor HTTP para procesar el mes.

El nodo 01 usa SQLite como registro operativo en disco local. Base final de clientes/features/scores pendiente: PostgreSQL es una opción a validar; no se despliega por este documento. Si se eligen reportes HTML, pueden generarse como archivos y descargarse; una aplicación de dashboards en vivo requiere decidir acceso y alojamiento.

## Procedimiento previsto

1. Confirmar proyecto GCP, zona, permisos, presupuesto, VM y disco. Reutilizar el plan de Clara como referencia y adaptarlo; no ejecutar su instalador antiguo sobre el proyecto nuevo.
2. Preparar Linux y un entorno virtual de Python compatible. El nodo actual requiere >=3.11; fijar versión exacta antes de aceptar el entorno completo con modelos y dependencias.
3. Instalar una versión identificada del código, idealmente un wheel de un commit probado. Para el primer ensayo, clonar rama tp3-pipeline, fijar SHA e instalar con pip install . dentro del venv. No reutilizar el venv de Windows.
4. Crear un directorio persistente de operación con permisos del usuario operativo. Contendrá inbox/, input/, raw/, state/ y, más adelante, output/, reports/ y artefactos privados. No subir datos a GitHub.
5. Ejecutar pruebas unitarias Linux. Probar el nodo actual separadamente en un entorno de ensayo; dejar claro que RECEIVED no es un mes procesado.
6. Cuando estén todos los nodos, ejecutar aceptación 202001–202006 con tiempo desde copia, recuperación y restauración. Solo después declarar el pipeline completo operativo.

Comando disponible hoy, instalado el paquete y con archivo completo transferido a inbox:

```sh
/ruta/venv/bin/churn-pipeline recibir /srv/churn-data/inbox/202001.csv --root /srv/churn-data
```

/ruta/venv y /srv/churn-data son ejemplos a configurar. El comando solo recibe: no valida contenido, no ejecuta modelos ni genera campañas. Deja RECEIVED; no repetir sin resolver el intento. Todavía no existe un comando de ejecución del DAG completo.

## Qué falta automatizar

Instalador del proyecto nuevo, versión de entorno fijada, preparación de carpetas/permisos, transferencia de activos privados, prueba Linux de destino, backup consistente del registro y restauración. La arquitectura final añadirá base de clientes/scores y entrega de reportes según las decisiones del equipo. Los snapshots de disco no sustituyen por sí solos el procedimiento de backup y restauración consistente de la BD.

## Decisiones para validar

| ID | Propuesta | Motivo | Estado técnico | Validación equipo/docentes |
|---|---|---|---|---|
| DEP-01 | Una VM Linux GCP para el ejecutor inicial | Compatible con la referencia y operación mensual secuencial | No desplegada | Pendiente |
| DEP-02 | Código versionado y directorio de operación separado en disco persistente | Actualizar código sin sobrescribir estado o datos | No automatizada | Pendiente |
| DEP-03 | Venv e instalación de versión identificada; sin contenedor inicialmente | Evitar añadir herramientas sin necesidad; contenedor es alternativa futura | Packaging y CLI disponibles; instalación destino pendiente | Pendiente |
| DEP-04 | Acceso por IAP y OS Login; usuarios individuales | Reutilizar el esquema de acceso propuesto por Clara | Referencia disponible; permisos no configurados | Pendiente |
| DEP-05 | Dimensionar la VM con mediciones del pipeline completo | 8 vCPU/32 GiB de Clara es referencia, no requisito demostrado del código nuevo | Sin benchmark en nube | Pendiente |

## Referencias oficiales consultadas

- https://docs.cloud.google.com/compute/docs/instances/create-start-instance
- https://docs.cloud.google.com/iap/docs/using-tcp-forwarding
- https://docs.cloud.google.com/compute/docs/disks/snapshots
## Alternativa evaluada: Google Workflows (2026-11-29)

Estado: alternativa, no adoptada ni desplegada.

DEP-06: mantener por ahora ejecutor Python en una VM; evaluar Workflows si el DAG se distribuye entre jobs y servicios. Workflows aporta orden, condiciones, reintentos y observabilidad, pero no ejecuta directamente nuestras funciones Python ni reemplaza la base o la idempotencia. Si solo invoca un único proceso mensual, su visibilidad sobre nodos internos es limitada.

Alternativa: Workflows -> Cloud Run Jobs (pocas etapas gruesas) -> BD y almacenamiento persistentes. Requiere empaquetado en contenedor, permisos IAM y adaptar el almacenamiento y el bloqueo: el SQLite y el lock local actuales no coordinan jobs en máquinas distintas. No compartir matrices o CSV por variables del workflow; transmitir run_id, mes y rutas/versiones de artefactos. Límite documentado de datos acumulados del workflow: 512 KB.

Los 15 minutos incluyen arranques, transferencias, consultas, cómputo, publicación y reintentos desde la llegada a input; definir y propagar un deadline único. No habilitar reintentos de efectos no idempotentes sin protección en BD. Una nueva ejecución de Workflows no debe implicar una nueva campaña del mismo mes.

Ventaja principal esperada: operación observable entre servicios; costo principal para el equipo: complejidad y adaptación, no pasos YAML. Workflows tiene cobro por pasos y franquicia gratuita publicada; cómputo, almacenamiento y BD se pagan aparte. Mantener validación de docentes/equipo pendiente.

Referencias oficiales:
- https://docs.cloud.google.com/workflows/docs/overview
- https://docs.cloud.google.com/workflows/docs/tutorials/execute-cloud-run-jobs-stored-events
- https://docs.cloud.google.com/workflows/quotas
- https://cloud.google.com/workflows/pricing

## Decisión posterior — DEP-07 (2026-11-29)

Tomás eligió un ejecutor Python único por CLI para la primera versión. Workflows queda fuera del alcance inicial y solo como mejora posterior opcional. Se mantiene la propuesta de una VM Linux con módulos Python y persistencia; no se elimina el requisito de base de datos ni se define aún su motor final. Validación de docentes y resto del equipo pendiente. No se desplegó infraestructura.

## Guía operativa inicial disponible

Ver [INSTALACION_NUBE.md](INSTALACION_NUBE.md) para instalación y operación de nodos 01–03. Actualiza el alcance inicial: SQLite también almacena clientes_mes como adaptador provisional. Incluye creación explícita de base vacía. No se ha ejecutado la instalación ni creado una VM desde esta sesión.
