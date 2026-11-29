# Consultas SQL de features — SQLite

Las consultas están en `src/churn_pipeline/sql/sqlite/` y se incluyen en el paquete instalado.

| Archivo | Uso |
|---|---|
| features_b0.sql | SELECT completo de las 634 features; consulta concreta lista para ejecutar con :month |
| schema.sql | Lectura del contrato de columnas; no crea el esquema de la BD |
| history.sql | Lectura del linaje de ingestas anteriores o iguales al mes |
| count.sql | Conteo del mes actual |
| templates/*.sql | Fórmulas y estructura reutilizables para planes compatibles; requieren expansión |

`features_b0.sql` es el archivo que ejecuta el lector cuando el hash del plan coincide con su cabecera. No contiene marcadores de plantilla. Solo recibe el parámetro :month (entero yyyymm), calcula meses calendario con funciones de fecha de SQLite y hace joins por cliente/mes. Para otros planes compatibles, Python enlaza identificadores autorizados a las plantillas; las fórmulas permanecen en .sql.

## Cuándo se ejecutan

Instalar el paquete copia las consultas, no calcula las features de todos los meses. Se ejecutan en cada procesamiento, después de crear la base y cargar el mes y su historia. El comando operativo sigue siendo:

```powershell
$env:PYTHONPATH = "$PWD/src"
python -m churn_pipeline features 202001 --root .
```

El pipeline abre la BD, registra la función auxiliar, verifica historia/contrato y ejecuta el SELECT con parámetros. No hay que pegar manualmente 634 expresiones en un editor para operar el mes. No se crean procedimientos almacenados ni una tabla de features permanente en este paso.

## Particularidad de SQLite: churn_f32

La aritmética histórica, calendario, máscaras y deltas están en SQL. Para conservar la precisión de Clara, `churn_f32` se registra desde Python en **cada conexión**. No queda instalada dentro del archivo .sqlite3. Abrir features_b0.sql en un cliente SQL distinto sin esa función dará un error de función inexistente. No sustituirla por CAST AS REAL sin repetir las pruebas de paridad.

Ejemplo técnico de ejecución directa, suponiendo BD e historia ya verificadas:

```python
from contextlib import closing
from pathlib import Path
import sqlite3
from churn_pipeline.features.sql import float32, read_sql

path = Path('/srv/churn/ensayo/state/registry.sqlite3').resolve()
with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
    db.create_function('churn_f32', 1, float32, deterministic=True)
    cursor = db.execute(read_sql('features_b0.sql'), {'month': 202001})
    # Consumir por lotes sin cargar la matriz entera.
    batch = cursor.fetchmany(1000)
```

Este ejemplo ejecuta la consulta, pero omite controles y lock del CLI; para operación usar el comando features. Con PostgreSQL u otro motor habrá que adaptar dialecto y precisión; estos archivos son explícitamente SQLite.

## Versionado, empaquetado y pruebas

- pyproject.toml incluye los .sql como datos del paquete; no depende de encontrar el checkout desde la VM.
- La identidad del código ahora incluye fuentes .py y .sql. Cambiar una fórmula cambia la versión registrada.
- `tools/render_features_sql.py` regenera explícitamente el archivo concreto desde plan y plantillas. Ejecutar desde la raíz con PYTHONPATH=src. Revisar el diff, no actualizar consultas/esperados para ocultar fallos.
- Una prueba exige que el SQL concreto coincida con plan/plantillas. Otra ejecuta directamente ese archivo contra SQLite, con mes y función registrados.
- Se mantienen la paridad exacta con el fixture de Clara y las pruebas de integración de carga y features.
- CI instala el paquete y comprueba sus 11 archivos SQL sin PYTHONPATH=src antes de ejecutar las suites. La verificación de CI debe consultarse para acreditar el paquete instalado; no confundirla con un despliegue GCP.

Las sentencias DDL del adaptador de ingesta aún están en su módulo Python; esta separación cubre las consultas y fórmulas del nodo de features.