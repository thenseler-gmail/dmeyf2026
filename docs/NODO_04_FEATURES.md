# Nodo 04 — Historia y features: primera parte B0

Estado: receta BASE_EQ/B0 de Clara adaptada a consulta SQL, sin modelos ni datos privados. Son 634 features con nombres y orden originales. PAQ y las demás familias todavía no están migradas; no se ha elegido qué modelos usará el equipo.

## Contrato y semántica

Entrada: un mes ya cargado en clientes_mes, plan versionado y meses históricos requeridos. Salida: lector SQL ordenado por cliente, resumen de cobertura y, opcionalmente, CSV de features. Ningún cálculo escribe sobre clientes_mes ni cambia INGESTED a PUBLISHED.

Las claves temporales son meses calendario exactos. Si un cliente no estaba en el mes requerido, su lag es NULL; no se usa su observación anterior disponible. Solo aparecen clientes presentes en el mes actual. Los meses futuros almacenados no intervienen.

Clara cuantiza la historia limpia a float32 antes de construir la matriz B0. Aquí se conserva la base raw REAL/float64, se cuantiza con una función SQLite Python basada en struct y se calculan deltas en doble precisión, con salida float32. Esto reproduce el orden de redondeo de su función matrix sobre la historia cuantizada. No equivale a aceptar todo su tratamiento de calidad: no aplicamos el saneamiento dinámico ni las reglas de fallback de Clara.

Se conservan en el plan las máscaras conocidas de abril/mayo de 2019 del spec original, aplicadas solo a las expresiones de features. No borran valores de la base. Son parte explícita de esta receta, pendientes de validación grupal. No se detectan ni enmascaran automáticamente anomalías nuevas.

Transformaciones soportadas: actuales, lag1/lag2, delta1/delta2 y rango W6 si se solicita expresamente en un plan. El rango requiere las seis fotos y propaga NULL si falta una; no se reemplaza por max/min sobre las observaciones disponibles. El plan B0 actual solo necesita dos meses previos. Overflow/no finitos en float32 bloquean el cálculo; no se convierten silenciosamente en faltantes.

## Historia inicial de 2019

Para enero de 2020, B0 requiere noviembre y diciembre de 2019. Deben prepararse archivos mensuales con el mismo contrato y **sin target**, conservar procedencia y cargarlos antes del primer mes operativo. El pipeline no elimina columnas de clase automáticamente. Entrenamiento y etiquetas permanecen fuera de esta ruta de features.

Se reutiliza cargar, no se crea una segunda implementación de ingesta histórica:

```powershell
$env:PYTHONPATH = "$PWD/src"
python -m churn_pipeline cargar .\historia_sin_target\201911.csv --root .
python -m churn_pipeline cargar .\historia_sin_target\201912.csv --root .
python -m churn_pipeline cargar .\inbox\202001.csv --root .
python -m churn_pipeline features 202001 --root .
```

No se cargó ninguna historia real en esta sesión. PAQ requiere otra ventana más larga; se definirá al adaptar su receta. Preparar únicamente dos meses no resuelve el bootstrap de todos los modelos futuros.

## CLI y artefactos

`features` toma el mismo lock local que cargar, abre un snapshot SQLite de solo lectura y recorre los resultados sin construir la matriz completa en memoria. Resumen en stdout y reports/features/<mes>_<plan_sha>.json: filas, cantidad de features, nulos, meses requeridos/faltantes, hashes de ingestas origen, plan y código.

Opciones: --plan (por defecto config/features_b0.json), --root, --export-csv y --allow-missing-history. La última permite un ensayo explícito con meses ausentes; no aprueba una matriz para modelos. Código 7 si falta historia obligatoria; 0 si se terminó el cálculo. Los otros errores siguen los códigos de CLI. Los nulos por cliente pueden ser legítimos aun con todos los meses cargados; la suficiencia por modelo corresponde al próximo nodo de validación de features.

Sin --export-csv no se materializa la matriz en disco. Con esa opción, se escribe atómicamente artifacts/features/<plan_sha>/<mes>.csv. No usar este CSV como salida de marketing. Los reportes/exports del mismo mes/plan se actualizan; los hashes identifican el contenido, pero el archivo y su reporte no comparten transacción. Si falla la escritura del reporte después del CSV, verificar y recalcular; no interpretar ese artefacto parcial como campaña publicada.

Para el futuro ejecutor, FeatureReader.rows entrega cursor y metadatos dentro de un contexto: se puede consumir fetchmany por lotes. Los modelos deben ejecutarse dentro de esa sesión y el lock global del DAG. El comando actual se ejecuta después de cargar; todavía no es el DAG mensual completo.

## Paridad y pruebas

El fixture tests/fixtures/features_b0_golden.json se generó con la función original preparacion_catalogo.matrix, sobre datos totalmente sintéticos cuantizados a float32. Registra hash de fuente y versiones NumPy 2.5.5/Pandas 3.1.1 usadas para generarlo. Contiene tres clientes de enero, incluidos clientes sin historia y un caso de redondeo donde delta64 y delta tras cuantizar difieren.

La prueba obligatoria verifica las 634 columnas y valores/nulos exactamente, sin tolerancia. Corre en CI sin NumPy/Pandas porque el resultado original está congelado. También se compara el CSV producido por la CLI tras recepción/validación/ingesta reales con ese resultado. Esto prueba ese fixture y los casos unitarios; no certifica igualdad en todos los meses ni compatibilidad con artefactos entrenados que no se han cargado.

El generador tools/generate_features_golden.py requiere NumPy/Pandas solo para desarrollo. No regenerar esperados para ocultar un fallo: revisar referencia, motivo y diff. Producción y pruebas obligatorias siguen usando solo biblioteca estándar.

Pendientes: prueba con historia real y volumen, tiempos, recuperación, adaptación PAQ, validación de matrices por estrategia, lectura de modelos y aceptación Linux/cloud. Ver [decisiones](decisiones/04-features.md).

## Consultas versionadas

Las fórmulas y consultas ahora viven en src/churn_pipeline/sql/sqlite/. B0 ejecuta features_b0.sql directamente, con :month y churn_f32 registrada por conexión. Ver SQL_FEATURES.md para ejecución, plantillas y empaquetado. La semántica y la paridad permanecen iguales.

## Actualización 2026-11-30 — DuckDB y validación de matriz

DuckDB ya soportado mediante --engine duckdb, con macros persistentes en SQL y carga transaccional; las instrucciones SQLite anteriores documentan el adaptador inicial. `features` ahora ejecuta la [validación estructural del nodo 05](NODO_05_VALIDACION_FEATURES.md) antes de reemplazar un CSV. Perfiles y dictamen en validation dentro del reporte. Error 8 si la matriz falla; no implica compatibilidad aprobada con ningún modelo.
