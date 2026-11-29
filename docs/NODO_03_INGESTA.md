# Nodo 03 — Ingesta mensual en base de datos

Estado: adaptador SQLite inicial implementado, con pruebas unitarias y CLI integrada de nodos 01–03. Elección provisional para una sola VM; validación del equipo/docentes pendiente. No ejecuta features, modelos ni publicación.

## Contrato

Entrada: recepción registrada, original conservado y reporte aprobado del mismo mes, hash, metadatos y contrato. Solo se carga el original archivado, no la copia mutable de input. Se verifican sus hashes antes y después de la lectura.

Salida: INGESTED o ALREADY_INGESTED, mes, filas y referencia al intento que originó la carga. Estado de intento INGESTED separado de PUBLISHED. Una transacción abarca filas, metadatos de ingesta y cambio de estado; ante fallo se revierte completa.

## Ejecución

Desde la raíz en PowerShell:

```powershell
$env:PYTHONPATH = "$PWD/src"
python -m churn_pipeline cargar .\inbox\202001.csv --root .
```

Opciones: --schema (por defecto config/validation.json), --metadata y --reference. El comando coordina recepción, validación e ingesta bajo el mismo lock. Genera original y reporte por intento, carga la base y termina ahí. No es todavía el comando del pipeline completo.

Código 0: carga nueva/reutilizada o mes ya publicado. Código 6: validación rechazada; 4: conflicto con una carga previa; restantes códigos operativos heredados de recepción. Nunca genera una campaña.

Si antes se ejecutó solo recibir o la composición 01+02, puede existir un intento inconcluso RECEIVED. El comando no lo ignora: requiere revisión/reconciliación. No borrar estado para saltar ese control. Una carga terminada INGESTED sí admite reintento idempotente.

## Base y tablas

Se usa la misma base local `state/registry.sqlite3` del registro operativo para no dividir la transacción entre dos bases:

| Tabla | Contenido |
|---|---|
| attempts y publications | Registro previo; se añade estado INGESTED |
| ingestion_schema | Orden y nombres del esquema físico de datos |
| ingestions | Una carga por mes, hash original/metadatos/contrato, código/configuración, filas e intento de origen |
| clientes_mes | Clave primaria (foto_mes, numero_de_cliente) y columnas numéricas del contrato |

Foto y cliente se guardan como INTEGER; features como REAL nullable (precisión float64). Los faltantes declarados pasan a SQL NULL y cero permanece cero. Si foto_mes no viene en el archivo, se materializa desde el contexto validado al insertar. El archivo original no se altera. Columnas extra advertidas se conservan en el original pero no se incorporan como features.

Índice por cliente/mes para consultas históricas, además de clave por mes/cliente. No se calcularon features SQL todavía. El esquema ancho y tipado permite construir esas consultas en el próximo nodo.

## Atomicidad e idempotencia

- BEGIN IMMEDIATE protege chequeo de existencia e inserción. Los registros se envían por lotes; solo se confirma al completar todo y comprobar el conteo y hash final.
- No se usa INSERT OR REPLACE para datos mensuales.
- Una carga existente solo se reutiliza si coinciden archivo, metadatos, contrato, código y configuración. Se verifica su cantidad persistida de filas.
- Una versión de código/configuración distinta exige revisión explícita aunque el archivo sea el mismo; una nueva versión no reemplaza datos silenciosamente.
- Cambiar columnas u orden del esquema físico exige migración. No hay migrador automático.
- Si un paso posterior falla después de haber confirmado ingesta, las filas válidas pueden permanecer: una repetición idéntica puede reutilizarlas. No equivale a rollback del DAG entero ni a campaña publicada.
- Los datos y su estado de ingesta comparten transacción; los originales y reportes siguen siendo archivos con sus hashes. No existe transacción distribuida con el filesystem.

## Implementación y reutilización

`ingestion/rows.py` hace conversión explícita. `ingestion/sqlite.py` implementa tablas, controles y carga. `pipeline.py` compone los tres nodos; el futuro DAG debe continuar dentro de la misma sesión si añade features/modelos.

Se reutilizan el contrato, parseo de IDs y tokens del nodo 02 y el registro/locks/originales del nodo 01, derivados del trabajo de Clara. Clara no tenía este almacén persistente; esta parte es nueva. No se copiaron activos privados ni se adoptaron modelos.

## Pruebas y límites

Pruebas unitarias: tipos y nulos, guards de carga, rechazo de versiones, esquema, transacción, duplicados, rollback tras un lote insertado y CLI con dobles. Integración real por CLI: dos meses, reintento idéntico, conflicto y rechazo sin filas.

SQLite es suficiente para probar esta primera versión en una VM con un escritor. No es una decisión definitiva para toda la arquitectura; PostgreSQL sigue como alternativa si la concurrencia, el volumen o el acceso a dashboards lo requieren. No se midió el volumen mensual real, tiempo de carga ni rendimiento de históricos SQL. Respaldos, restauración, bootstrap histórico 2019 y cambios de esquema/correcciones siguen pendientes.

Ver [decisiones del nodo](decisiones/03-ingesta.md).
