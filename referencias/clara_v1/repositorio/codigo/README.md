# Pipeline mensual con respaldo — candidato v1

Tres estrategias: PAQ principal, RED respaldo técnico y BASE_EQ comparación. Cada una combina tres semillas. Entrenamiento offline marzo–octubre de 2019; la operación no entrena. Campaña de hasta 3.750 clientes, desempate por número de cliente. RED se utiliza si PAQ no produce scores válidos; deben terminar al menos dos estrategias. No se elige estrategia usando resultados de 2020.

RED no utiliza históricos ni los campos de detalle Visa_/Master_, pero conserva agregados de tarjetas. No es independiente de toda esa fuente. Un fallback técnico no garantiza conservar la ganancia del principal.

## Estado y límites

Es una versión candidata para aceptación técnica. La evidencia distingue pruebas realizadas de condiciones pendientes. Los resultados de ganancia son retrospectivos de 2019 reutilizado; no prueban una rentabilidad futura ni superioridad de la receta final reentrenada. Los scores corresponden al objetivo de entrenamiento y no son probabilidades calibradas de BAJA+2.

El detector de ceros/faltantes usa 95% actual y 50% previo. Son umbrales experimentales. Conserva el original y convierte valores marcados en faltantes antes de los históricos. No puede diferenciar por sí solo un defecto de origen de un cambio real. Las 18 alertas de junio necesitan confirmación de origen. No aprobar automáticamente este tratamiento por el solo hecho de que una corrida termine. Una política distinta requiere nueva versión, reconstrucción de historial y nuevas pruebas; no editar una instancia publicada.

## Requisitos

Linux x86_64, Python 3.14.4 y libgomp. La validación local usa una máquina con 30 GiB de RAM; otra máquina debe ejecutar su propia aceptación. Los modelos son privados. Mantener las instancias y entradas fuera del repositorio. El paquete de código no contiene datos ni modelos. Reservar espacio para los originales de cada intento y las generaciones mensuales.

## Instalación

Desde esta carpeta:

```sh
python3.14 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements-linux-py314.lock
.venv/bin/python -m pip check
.venv/bin/python -m unittest discover -v
```

Para instalar sin conexión, agregar `--no-index --find-links /ruta/wheelhouse` al comando de instalación, usando las ruedas verificadas de esta entrega. Python y libgomp deben estar instalados previamente. No se inicia entrenamiento durante instalación.

## Restaurar el paquete privado

El responsable entrega por un canal privado el directorio snapshot_201912 para ensayo y snapshot_202006 para continuar. Verificar las huellas contra el manifiesto que acompaña el paquete; no usar un paquete de procedencia desconocida. El comando restaurar exige una carpeta destino nueva, copia los datos y verifica código, modelos, históricos y campañas:

```sh
.venv/bin/python operar.py restaurar --snapshot /ruta/privada/snapshot_201912 --instance /ruta/privada/ensayo
.venv/bin/python operar.py verificar --instance /ruta/privada/ensayo
```

READY_TECHNICAL_CANDIDATE significa integridad técnica, no aprobación económica ni validación de todas las correcciones del detector.

## Procesar un mes

Copiar el CSV con nombre `yyyymm.csv` a `input/` de la instancia. Separador coma, encabezado, sin target; número de cliente obligatorio. Si falta foto_mes se toma el mes solicitado y se registra la incidencia.

```sh
.venv/bin/python operar.py procesar --instance /ruta/privada/ensayo --input /ruta/privada/ensayo/input/202001.csv --month 202001
```

Salida: `output/churn_202001.csv`, columnas numero_de_cliente, probabilidad, enviar. Reporte: `reporte.html`. Los originales, alertas y recibos quedan en attempts/ y generations/. El reporte muestra scores y comparación de estrategias; la ganancia queda pendiente mientras no haya etiquetas. No inferir bajas por clientes ausentes.

Opcional: `--metadata /ruta/metadata.json`, por ejemplo `{"source_months":{"Visa":202001},"complete_population":true}`. Solo informar verificaciones reales de la fuente. Sin metadatos, actualidad y completitud no se certifican. Una fuente informada como atrasada se marca faltante.

## Recuperar una corrida

- Mismo archivo y metadatos de un mes publicado: ALREADY_COMMITTED, no duplica ni sobrescribe.
- Archivo o metadatos distintos para ese mes: rechaza; hace falta una revisión versionada explícita.
- Mes fallido: conservar el intento, corregir la entrada y reintentar. La campaña anterior mantiene su fecha.
- PAQ falla: RED genera la campaña si otra estrategia también terminó. Ver el motivo en el reporte.
- Menos de dos estrategias válidas, IDs ambiguos, scores constantes sin capacidad de ordenar o ninguna variable observable: no publica; revisar el fallo y reparar. No inventa una campaña.
- Una estrategia se atasca: su proceso termina a 180 segundos; el motor continúa y puede usar RED si hay dos resultados válidos.
- Tiempo total agotado: el supervisor termina el proceso a 850 segundos. Revisar current/state.json y el recibo: si ya publicó, el reintento será idempotente. El límite evita bloqueo, pero no garantiza una salida para cualquier entrada.
- No cambiar modelos, código, spec ni histórico de una instancia. Si cambian, preparar una nueva versión y validarla. No editar los manifiestos para ocultar cambios.

## Aceptación en otro equipo

Usar un entorno nuevo y restaurar diciembre. Procesar, en orden, 202001 a 202006 con las entradas privadas del ensayo. Medir cada mes desde el inicio de la copia hasta tener salida y reporte actualizado, menos de 900 segundos. Comparar las huellas de campañas con evidencia/aceptacion_local.json. Si hay diferencias, investigarlas antes de aprobar; no reemplazar la referencia automáticamente.

Ejecutar `python aceptar_destino.py --snapshot /ruta/snapshot_201912 --inputs /ruta/entradas --instance /ruta/ensayo_nuevo --expected /ruta/aceptacion_local.json --result /ruta/aceptacion_destino.json`. El resultado prueba ese equipo y esa ejecución; no sustituye la práctica de otro integrante siguiendo esta guía.

El flujo de CI incluido corre solo pruebas sintéticas. No despliega ni accede a datos privados. Su ejecución en GitHub no se declara realizada por estar presente el archivo de configuración.
