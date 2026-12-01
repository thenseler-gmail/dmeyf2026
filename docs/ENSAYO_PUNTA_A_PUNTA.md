# Ensayo punta a punta — MAIN + BASE_EQ

> **Actualización:** completada y verificada la secuencia real enero–junio. Ver [resultado completo](RESULTADO_SEIS_MESES_20261201.md); las referencias a una secuencia pendiente que siguen describen el estado anterior.

> **Estado vigente — 1/12/2026:** El ensayo de enero ya finalizó. Consultar [resultado y métricas](RESULTADO_ENSAYO_20261201.md), [operación](MANUAL_OPERACION.md) y [dashboards](DASHBOARDS_Y_METRICAS.md). Las secciones de ejecución en progreso que siguen registran la cronología previa.

2026-12-01. Implementación de ensayo, no aceptación productiva. Configuración: config/e2e_trial.json.

## Flujo

CSV completo → recepción/archivo original → validación → ingesta DuckDB → nodo explícito de imputación pendiente/preservar faltantes → SQL de features y validación de matriz → MAIN y BASE_EQ → scores DuckDB → estrategia de envío por modelo → CSV oficial marketing y dos dashboards → recibo/publicación del ensayo.

Un único operation.lock cubre el recorrido. MAIN usa20pesos/1653features; BASE_EQ trespesos/634features. Scoring en dos procesos con4hilos cada uno, consultas DuckDB acotadas a4hilos y96GBporworker. Solo leen BD y escriben sus CSV privados; el coordinador hace todas las escrituras/decisiones/publicación. Si falla una estrategia no se publica una campaña con datos simulados o resultados de un único modelo. Presupuesto del scoring se limita al remanente de900s; terminar fuera de tiempo se informa como incumplimiento, nunca se oculta.

BASE_EQ se importó selectivamente del snapshot privado201912, con hashes/columnas/período declarado201903–201910 verificados y roundtrip nativo. Su metadata no demuestra target/pesos completos: comparación explícita, warningTARGET_PROVENANCE_UNKNOWN y contrato VERIFIED_ARTIFACTS_COMPARISON_ONLY. No se inventa esa procedencia ni se permite usarlo como oficial. MAIN conserva contrato de entrenamiento verificado.

Imputación: Tomás indicó método aún indefinido y autorizó conservar faltantes para el ensayo. preserve-native-missing-trial-v1 registra métodoNULL,0valores modificados y warningIMPUTATION_NOT_DEFINED_PRESERVE_MISSING. Mantiene compatibilidad con modelos existentes; no se imputan medianas/cero ni se usan datos futuros. Revisar método y ubicación final con el grupo antes de cambiar entrenamiento/preprocesamiento.

## Operación

Instalar paquete con extra[duckdb,models] e inicializar-bd. Bootstrap de MAIN: abril–diciembre2019 sin target. BASE_EQ usa historia menor pero recibe la misma BD. first_production_month=202001 impide que el watcher convierta bootstrap en campañas.

```powershell
.\.venv\Scripts\python.exe -m churn_pipeline inicializar-bd --root runs/mi_pipeline
.\.venv\Scripts\python.exe -m churn_pipeline vigilar --root runs/mi_pipeline --config config/e2e_trial.json
```

Copiar cada archivo a input/<mes>.csv.part y renombrar atómicamente a <mes>.csv cuando termine la transferencia. El watcher ignora .part y procesa CSV finales en orden; no puede deducir que terminó una copia si el emisor escribe directamente sobre .csv. El equipo debe respetar el protocolo de entrega. --once procesa un solo mes y sale, útil en el ensayo. Sin --once espera nuevos meses. El servicio de nube debe supervisarlo con systemd; detenerse tras un error conserva evidencia para revisión y recuperación.

Ejecución directa de un archivo completo: `python -m churn_pipeline procesar <archivo> --root <runtime> --config config/e2e_trial.json`. No requiere lanzar comandos por nodo. Para recuperar persistencia aislada siguen disponibles los comandos de diagnóstico.

## Entregables

- output/churn_<mes>.csv: lista oficial MAIN, un cliente por fila con probabilidad(score nativo) y enviar.
- dashboards/negocio.html: ambas estrategias, seleccionados y scores, distribuciones, coincidencias de listas y evolución acumulada. Ganancia/precision/recall pendientes si no hay etiquetas; no se inventan resultados.
- dashboards/data_science.html: versiones/semántica/hashes, tiempos, calidad acumulativa y warnings. Drift frente a entrenamiento marcado pendiente hasta tener referencia versionada.
- artifacts/publications/<runid>/: copias inmutables de CSV y dashboards más receipt.json con hashes.
- output/churn_<mes>.ready.json: referencia/hash del recibo final. Consumir marketing cuando exista ese marcador, no durante publicación parcial.

Los HTML son autónomos: abrir localmente o servir con HTTP; no requieren JavaScript externo ni una plataforma de hosting. No exponen IDs individuales en el dashboard; el CSV de marketing y la BD sí contienen datos privados y no van a GitHub.

El coordinador verifica todos los artefactos antes de registrar publicación. El replay compara hash de entrada y verifica el bundle, devuelve ALREADY_PUBLISHED y evita recalcular. No retrocede dashboards acumulativos al repetir un mes antiguo. No hay transacción distribuida entre filesystem y DuckDB: una caída en publicación puede dejar aliases parciales sin ready; revisar el recibo/bundle antes de consumir. La reconciliación completa de todas las ventanas de caída sigue siendo un límite del ensayo.

## Prueba en nube

Directorio aislado ~/tp3_e2e_20261201, entorno propio, datos fuente existentes sin modificar. CSV enero2020 exportado de competencia02 crudo excluyendo targets;142.929clientes. Historia2019 desde parquet del experimento (float32), exportada sin clase y cargada por nodos reales. Bootstrap separado de la medición mensual. MAIN y BASE_EQ reales, sin entrenamiento ni selección con2020.

El ensayo inicia watcher, copia enero como.part→.csv, mide desde antes de copiar hasta cierre completo, consulta resultados y repite el CSV para comprobar replay. Evidencia en E2E_RESULT.json o fallo en E2E_FAILURE.json; no declarar éxito/900s hasta verificar. Supervisión systemd, timer de seguridad3h y apagado programado+10min para recuperar resultados.

## Hallazgo de la prueba real y ajuste de SQL

Primer intento con008 y segundo con011 se detuvieron sin publicar:MAIN acercaba90GBdeRAM y generaba~18GBde temporales, dejando~5–6GBlibres. BASE_EQ completó en ambos; conservaron sus CSV intermedios y bases para diagnóstico. No se afirma éxito ni SLA para esos intentos.

Materializar CTEs no alcanzó. La012 separa90features de ranking/percentiles para ordenar solo cliente+valor, y luego une sus resultados al resto de lasfeatures. Conserva expresiones, población del mes, empates, signo,ceros,NULL yFloat32; tests de1653columnas/valores exactos y máscaras deenero/junio aprobados, sin alterar modelo ni contrato de receta.

Tercer intento:runtime_final,clona solo bootstrap201904–201912 ysu trazabilidad desde el primer runtime. No reutilizaenero, scores ni decisiones: elCSV202001 atraviesa otra vez elDAG completo. Solo se limpiaron directorios temporales propios deDuckDB de procesos ya detenidos; se conservaron datos originales, pesos y evidencia. Al registrar el ajuste,MAIN ya escribía scores con~8GBRAM observados y disco estable; resultado/SLA final se registra por separado.
