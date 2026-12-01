# Manual de operación mensual

Usar después de la [instalación](GUIA_INSTALACION_VM.md). Comandos Bash en la VM, desde `$CODE`, con `$PIPE_ROOT` y `$PRIVATE` definidos. Un único servicio y un único escritor de DuckDB.

En esta documentación, **campaña** es la recomendación mensual de a qué clientes contactar: el archivo para marketing y sus decisiones `enviar`. El pipeline no manda correos, SMS ni mensajes a clientes. Marketing ejecuta la acción comercial por fuera de este sistema.

## Entregar un mes

Con el watcher activo y el archivo fuente completo, por ejemplo enero:

```bash
export MONTH=202001
date -u +%FT%TZ
test ! -e "$PIPE_ROOT/input/$MONTH.csv" || exit 1
test ! -e "$PIPE_ROOT/input/$MONTH.csv.part" || exit 1
cp "$PRIVATE/ensayo/$MONTH.csv" "$PIPE_ROOT/input/$MONTH.csv.part"
mv "$PIPE_ROOT/input/$MONTH.csv.part" "$PIPE_ROOT/input/$MONTH.csv"
sudo journalctl -u tp3-pipeline -f
```

La copia y el rename deben ser en el mismo filesystem de input. El `.part` evita leer una transferencia incompleta. Medir desde antes de copiar, incluyendo transferencia, hasta CSV y dashboards actualizados; no empezar el reloj al iniciar scoring. Si se transfiere por SCP, subir con sufijo `.part` y renombrar dentro de la VM al terminar. No colocar otra vez un archivo diferente para un mes publicado.

## Comprobar la entrega

Esperar `output/churn_<mes>.ready.json` y una ejecución exitosa en logs. Verificar el recibo al que apunta y los SHA-256 de su bundle. Abrir ambos dashboards y seleccionar mes/modelo. La recomendación oficial del ensayo es MAIN; el selector BASE_EQ solo muestra la alternativa.

| Producto | Uso |
|---|---|
| `output/churn_<mes>.csv` | Marketing: `numero_de_cliente,probabilidad,enviar`, una fila por cliente |
| `output/churn_<mes>.ready.json` | Marcador final para consumir el resultado |
| `dashboards/negocio.html` | Mes y modelo, envíos, ganancia, AUC e historia |
| `dashboards/data_science.html` | Calidad, errores/warnings, contratos y perfiles |
| `artifacts/publications/<runid>/receipt.json` | Referencias y hashes de la publicación inmutable |
| `reports/`, `feedback/`, `state/` | Evidencia operativa, evaluación y BD privada |

Comprobación del marcador y del bundle original, en una ventana de mantenimiento con el servicio detenido:

```bash
.venv/bin/python - <<'PY'
import json,os
from pathlib import Path
from churn_pipeline.releases import digest
from churn_pipeline.workflow import verify_publication
root=Path(os.environ['PIPE_ROOT']);month=os.environ['MONTH']
marker=json.loads((root/'output'/f'churn_{month}.ready.json').read_text())
if digest(marker['receipt'])!=marker['sha256']:
    raise ValueError('Recibo alterado')
receipt=verify_publication(marker['receipt'])
print('Bundle íntegro:', marker['receipt'])
PY
```

Esto comprueba las copias inmutables referidas por el recibo. Los HTML convencionales pueden tener una evaluación más reciente; conservar su reporte de evaluación por separado. Comparar también el hash del CSV convencional con el CSV del bundle antes de distribuirlo si se sospecha una modificación manual.

No editar el CSV para cambiar envíos después de publicar. `probabilidad` contiene el score nativo bajo el nombre obligatorio del TP; aún no es una probabilidad calibrada de BAJA+2. El número de envíos actual (4.500 por estrategia) es provisional.

Repetir febrero, marzo, abril, mayo y junio en orden, esperando cada publicación. Con t+2, enero se puede evaluar al disponer de marzo; con datos hasta junio se puede evaluar hasta abril. Mayo y junio quedan pendientes sin julio/agosto. Nunca convertir una etiqueta pendiente en ganancia cero.

## Diagnóstico y reintentos

```bash
sudo systemctl status tp3-pipeline --no-pager
sudo journalctl -u tp3-pipeline -n 100 --no-pager
df -h "$PIPE_ROOT"
free -h
```

| Estado o síntoma | Acción |
|---|---|
| `ALREADY_PUBLISHED` | Replay verificado: no recalculó ni duplicó; conservar recibo original |
| `BUSY` | Otro operador/proceso posee el lock; identificarlo y esperar |
| `INVALID`, `INVALID_FEATURES` | Revisar reporte de calidad, contrato y origen; no imputar ni corregir a ciegas |
| `HISTORY_MISSING` | Revisar bootstrap y meses completos requeridos |
| `CONFLICT`, `RECONCILIATION_REQUIRED` | Detener servicio y revisar intento/estado antes de reintentar |
| Sin ready o aliases parciales | No distribuir marketing; comparar bundle, recibo y registro de publicación |
| Timeout, memoria/disco | Conservar evidencia; revisar SQL/recursos y medir de nuevo |

Hay límite conocido de atomicidad entre filesystem y DuckDB: un corte puede dejar artefactos parciales. No existe todavía reparación automática general de todas esas ventanas. No borrar intentos, locks o registros para forzar el avance. Un lock abandonado exige comprobar primero que no hay procesos activos. No se garantiza ejecución exactamente una vez ante cualquier interrupción: sí se verifica replay de una publicación completa.

Para mantenimiento, `sudo systemctl stop tp3-pipeline`. Restaurar acceso correcto y causa del fallo antes de `sudo systemctl start tp3-pipeline`. No usar `recibir` para preparar un mes que después recorrerá el pipeline. Los comandos por nodo sirven para diagnóstico con el servicio detenido.

## Respaldar y restaurar

1. Detener watcher y confirmar que no quede procesamiento activo ni otra conexión de escritura.
2. Copiar el runtime completo a un destino privado distinto: BD y eventual WAL, originales, configuración, reportes, publicaciones/recibos, feedback y releases. Registrar commit, dependencias y huellas. No copiar solo el `.duckdb` mientras hay una escritura en curso.
3. Verificar copia y espacio antes de reactivar el servicio. Git no es respaldo de datos/modelos.
4. Probar restauración en **otro directorio**, con servicio original detenido. Los recibos contienen rutas absolutas: si cambia la ruta/VM, verificar las referencias y reconstruir el entorno antes de intentar replay. No hay relocación automática general de publicaciones.

Un snapshot del disco sin detener escrituras no sustituye esta prueba de consistencia. No subir datos a un bucket nuevo sin acordar destino/accesos. El respaldo del MAIN ya autorizado no implica que allí exista backup completo del runtime.

## Apagar al finalizar un ensayo

Descargar evidencia y detener servicio antes de apagar. Desde Cloud Shell/equipo personal con los identificadores de **tu VM**:

```bash
gcloud compute instances stop TU_VM --project TU_PROYECTO --zone TU_ZONA
gcloud compute instances describe TU_VM --project TU_PROYECTO --zone TU_ZONA --format='value(status)'
```

Esperar `TERMINATED`; conservar disco. El almacenamiento puede seguir teniendo costo. Al encender, verificar servicio, persistencia y dashboards; no reprocesar meses ya publicados. La VM del ensayo original ya está apagada.
