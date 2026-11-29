# Nodo 02 — Validación de datos

Estado: componente y CLI independiente, con composición Python de recepción y validación probada localmente. Ingesta y ejecutor completo pendientes. No modifica datos, no avanza el estado del mes ni genera campañas.

## Contrato

Entrada: CSV completo, mes esperado, contrato de columnas, metadatos de fuente opcionales y, opcionalmente, reporte previo válido del mismo contrato.

Salida: reporte agregado JSON con estado VALID, VALID_WITH_WARNINGS o INVALID, métricas por columna, filas, clientes únicos, hash del archivo, contrato y metadatos. Los errores se agrupan por regla/columna y conservan como máximo cinco números de línea por grupo; no guardan IDs ni valores individuales.

Para el futuro ejecutor, solo un reporte sin errores habilita la ingesta. El comando independiente es diagnóstico y no autoriza ni registra por sí mismo el avance de la ejecución mensual.

## Ejecución

Desde la raíz del proyecto, PowerShell:

```powershell
$env:PYTHONPATH = "$PWD/src"
python -m churn_pipeline validar .\input\202001.csv --report .\reports\validacion_202001.json
```

Con una referencia anterior:

```powershell
python -m churn_pipeline validar .\input\202002.csv --reference .\reports\validacion_202001.json --report .\reports\validacion_202002.json
```

Para una copia archivada llamada original.csv, indicar `--month 202001`. `--schema` permite elegir otro contrato; por defecto usa `config/validation.json` relativo al directorio actual. En despliegue se debe distribuir también el contrato y pasar su ruta; no está embebido en el wheel. `--metadata` recibe el mismo formato JSON de fuente que recepción.

Códigos: 0 validación aprobada, incluso con advertencias; 6 archivo con errores de datos; 2 argumentos, contrato, metadatos JSON o referencia inválidos; 1 fallo operativo. Los resultados de datos, incluidos INVALID, salen por stdout y pueden guardarse; los fallos operativos salen por stderr.

`--report` reemplaza atómicamente un reporte existente en esa ruta. No puede apuntar al archivo de entrada, contrato, metadatos o referencia. Usar rutas por mes/intento para conservar evidencia. El almacenamiento definitivo por ejecución se integrará después con la BD.

## Reglas bloqueantes

- CSV vacío o sin registros, encoding distinto de UTF-8/UTF-8 BOM, comillas mal formadas o cantidades de campos inconsistentes. Separador fijo coma.
- Encabezados vacíos, con espacios externos o repetidos; columnas esperadas ausentes.
- Columnas que comienzan con clase o target, sin distinguir mayúsculas. El contrato de nombres debe revisarse con el equipo.
- IDs no enteros, negativos, ausentes o por encima de 9e12. Se interpreta Decimal para evitar redondear identificadores. Se conserva el límite técnico de Clara, pendiente de validar.
- IDs duplicados, tanto idénticos como contradictorios. No se eliminan filas automáticamente.
- foto_mes diferente del esperado si está presente.
- Texto o valores no finitos en campos numéricos. No se transforman en NaN.
- Fila sin ninguna feature observada. No define todavía mínimos suficientes por modelo o segmento.
- Metadatos con campos/grupos desconocidos, tipos inválidos o fuentes fechadas en el futuro.

## Advertencias y perfiles

- foto_mes ausente: se usa el mes esperado para validar, sin agregar una columna al archivo.
- Columnas adicionales: se informan, sin eliminarlas ni convertirlas automáticamente en features.
- Líneas vacías se omiten en el conteo de registros, con advertencia.
- Fuentes atrasadas, completitud declarada falsa o actualidad no informada. Una declaración no certifica completitud real ni permite inferir bajas.
- Sin referencia: se informa que no se evaluó evolución temporal. Los controles de estructura y contenido sí se ejecutan.
- Con referencia de hasta tres meses previos: aumento a >=95% de ceros/faltantes si la referencia tenía <=50%, o nueva constante no nula cuando antes había al menos cinco valores distintos. Solo se alerta.
- Población: cambio absoluto >=10% contra el mes calendario anterior. Si hay salto, se advierte; no se interpreta una comparación de meses no consecutivos como cambio mensual.

Se usa una referencia explícita para esta versión, no la mediana de los tres meses de Clara. Una referencia actual/futura, rechazada o de otro contrato se rechaza. Los umbrales 95/50/10 son heredados experimentales y están en el contrato JSON.

Perfiles por columna: cantidad observada, fracciones de ceros/faltantes, inválidos, mínimo/máximo y cardinalidad acotada a cinco. No se calcula cardinalidad exacta, cuantiles ni PSI. No se incorpora todavía el detector de escala de Clara ni su saneamiento, máscaras históricas, rellenos o imputaciones.

## Contrato inicial y reutilización

`config/validation.json` toma las 152 raw_columns de `referencias/clara_v1/repositorio/codigo/spec.json`. Esto fija un contrato inicial versionado, no adopta modelos ni hiperparámetros. Todas esas columnas deben estar presentes; sus valores pueden faltar según los tokens declarados: vacío, NA, NaN, nan, NULL y null. Esta política requiere validación grupal.

De Clara se adaptan controles de claves, mes, target y fuentes, agrupación de variables y reglas de advertencia. Se cambia deliberadamente la reparación automática por inspección sin modificación. El original de Clara no se edita ni se importa como dependencia de ejecución.

## Componentes y evidencia

- schema.py: contrato e identidad de configuración.
- profiles.py: estadísticas acotadas y comparación temporal.
- validator.py: lectura streaming y reglas de datos.
- report.py: agregación de errores y escritura atómica de reportes.
- cli.py: comando validar, probado con dependencias sustituidas.

Pruebas unitarias con archivos sintéticos temporales y dobles para CLI. No se probaron archivos privados, integración entre nodos, Linux de destino ni tiempo sobre meses reales. La lectura es streaming, pero detectar IDs duplicados conserva un hash por cliente en memoria: no se garantiza memoria constante ni SLA hasta medir datos reales.

Ver decisiones y preguntas en [02-validacion.md](decisiones/02-validacion.md).

Actualización 2026-11-29: se agregó composición Python con recepción y seis pruebas de integración locales aprobadas; ver INTEGRACION_01_02.md. El comando validar permanece independiente y no modifica el estado mensual.
