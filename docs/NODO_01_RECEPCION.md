# Nodo 01 — Recepción y registro

Implementación en `src/churn_pipeline/reception/`. Adaptación de las ideas de Clara: SHA256 por bloques, original por intento, copia temporal, exclusividad y detección de duplicados/conflictos. La referencia original permanece intacta.

## Componentes

| Módulo | Responsabilidad |
|---|---|
| domain.py | Contratos, identidad de metadatos, mes y decisiones de duplicado/conflicto |
| files.py | Original por intento y exposición atómica del input completo |
| locking.py | Bloqueo local exclusivo en Linux y Windows |
| registry.py | Registro operativo SQLite de intentos y publicaciones |
| service.py | Coordinación de recepción con dependencias inyectables |

Solo usa biblioteca estándar de Python >=3.11. SQLite es el adaptador inicial del registro operativo, no una elección definitiva de la base de clientes y scores. No guarda datos de clientes en sus tablas. El ejecutor se diseña para una única VM con disco local persistente; no usar esta solución como bloqueo distribuido entre máquinas ni alojar su base activa en almacenamiento de red.

## Uso desde el futuro ejecutor

```python
from pathlib import Path
from churn_pipeline.reception import FileLock, FileStore, Reception, SQLiteRegistry
from churn_pipeline.reception.domain import Status

root = Path("/ruta/persistente/churn")
reception = Reception(
    FileStore(root),
    SQLiteRegistry(root / "state" / "registry.sqlite3"),
    FileLock(root / "state" / "operation.lock"),
    code_version="SHA-del-commit-ejecutado",
    config_version="hash-de-configuracion",
)

with reception.session(root / "inbox" / "202001.csv") as receipt:
    if receipt.status == Status.ALREADY_PUBLISHED:
        print(receipt.publication.reference)
    else:
        # Aquí irán validación, features, modelos y publicación.
        # Mantener el contexto abierto durante todo el DAG para retener el lock.
        print(receipt.input_path)
```

El ejemplo solo recibe: no procesa ni publica una campaña. Al salir normalmente queda RECEIVED. Repetirlo requiere reconciliar ese intento antes de crear otro; no marcarlo como completado por haber recibido el archivo.

## Reglas implementadas

- Archivo recibido desde inbox u otra ubicación fuera de input. El productor debe haber terminado de escribirlo antes de invocar la recepción.
- Nombre exacto y mes calendario válido. Los controles de columnas y contenido corresponden al nodo 02.
- Original completo por intento bajo raw/, hash y tamaño. Detecta cambios observables de tamaño, fecha de modificación o identidad durante la copia. No garantiza consistencia ante un productor que viole el contrato y altere arbitrariamente el archivo conservando metadatos.
- Exposición en input por renombre atómico, solo después de verificar copia y hash. Conflictos y replays publicados no reemplazan input.
- Estado RECEIVED separado de PUBLISHED. La recepción nunca registra una publicación de campaña.
- Reintento idéntico publicado retorna su referencia y timestamps originales; contenido o metadatos distintos generan CONFLICT.
- Se conserva la política de meses de Clara: un mes nuevo debe ser posterior al último publicado. No se impone aún continuidad mensual.
- El primer instante de llegada se conserva por mes, aun si se corrige la entrada. El reintento no reinicia el presupuesto temporal.
- Una recepción inconclusa requiere revisión explícita. No hay todavía una interfaz de recuperación automática. Debe comprobarse si hubo publicación antes de marcar el intento fallido y reintentar.
- Un error de un paso posterior se registra como fallo del intento si todavía no hay campaña publicada. Una publicación existente no se degrada por un error al escribir el recibo posterior.

## Persistencia y límites

Tablas attempts y publications; claves únicas y foreign keys. El registro de publicación y la transición del intento son una sola transacción SQLite. `record_publication` es un contrato para el futuro nodo publicador: debe invocarse únicamente después de verificar CSV y reportes. No genera ni valida esas entregas por sí mismo.

La BD y los archivos no comparten transacción. Se bloquea la recuperación ambigua; todavía falta diseñar y probar la reconciliación completa al implementar publicación. Ante fallo de la propia base o pérdida del disco no se garantiza que se pueda escribir un registro del error. Pendientes respaldo y restauración.

El reloj UTC se guarda antes de copiar el original y exponer input; esta medición conservadora incluye ambas copias. El límite completo de 900 segundos y el supervisor corresponden al ejecutor mensual futuro, todavía no implementado.

## Pruebas unitarias

Desde la raíz del proyecto, sin instalar dependencias:

```powershell
$env:PYTHONPATH = "$PWD/src"
python -B -m unittest discover -s tests -v
```

En Linux:

```sh
PYTHONPATH=src python -B -m unittest discover -s tests -v
```

Los tests del servicio sustituyen almacenamiento, registro y bloqueo por dobles. Los adaptadores de archivos, SQLite y bloqueo se prueban por separado en directorios temporales. No hay tests de integración entre componentes ni datos privados. El workflow raíz programa estas pruebas para Windows/Linux y Python 3.11/3.14; su existencia no demuestra que GitHub Actions ya las haya ejecutado.

## Política futura de envíos acordada con Tomás

No se impondrá un cupo fijo/top K de contactos. Cada modelo o estrategia tendrá su propia regla para decidir enviar; guardaremos scores y decisiones por estrategia para medir desempeño y cantidad de contactos. La regla concreta aún está por definir con evidencia permitida. Los 3.750 de Clara permanecen exclusivamente en la referencia; no se copiaron al código activo.

## Registro para revisión del equipo

Decisiones, motivos, alternativas y preguntas abiertas: [registro del nodo 01](decisiones/01-recepcion.md). Implementado no significa validado por docentes ni por el resto del equipo.

## Ejecución por línea de comando

Desde la raíz del proyecto, en PowerShell:

```powershell
$env:PYTHONPATH = "$PWD/src"
python -m churn_pipeline --help
python -m churn_pipeline recibir --help
python -m churn_pipeline recibir .\inbox\202001.csv --root .
```

El archivo debe existir y estar completo en inbox u otra ubicación fuera de input. El nombre es yyyymm.csv. `--root` indica dónde crear raw/, input/ y state/registry.sqlite3. Por defecto se usa el directorio actual. Para separar código y operación se puede indicar otra carpeta persistente.

Opcional: `--metadata ruta/al/metadata.json` (objeto JSON UTF-8). La CLI registra un hash del código fuente ejecutado y de su configuración efectiva; no interpreta todavía config/pipeline.toml como configuración operativa.

Salida JSON por stdout con RECEIVED, rutas, hash y estado de recepción. Los errores se escriben en stderr. Códigos: 0 recepción terminada o entrega ya publicada; 1 fallo operativo; 2 entrada/argumentos inválidos; 3 otra ejecución activa; 4 conflicto con mes publicado; 5 requiere reconciliación; 130 interrupción del usuario.

**RECEIVED no es una campaña terminada.** El comando actual solo ejecuta el nodo 01. Deja el intento recibido para los próximos pasos; volver a recibir ese mes sin completar o reconciliar el intento devuelve código 5. No borrar la BD ni marcar publicaciones para eludir ese control. Todavía falta implementar la continuación y recuperación del DAG.

No se necesita instalación para `python -m` con PYTHONPATH. Alternativamente, instalado el proyecto con `python -m pip install -e .`, el mismo comando está disponible como `churn-pipeline recibir ...`.

Actualización 2026-11-29: seis pruebas de integración local con nodo 02 aprobadas; ver INTEGRACION_01_02.md. No sustituyen aceptación completa ni nube.
