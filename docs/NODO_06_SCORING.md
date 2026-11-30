# Nodo06 — Scoring, contrato propuesto

Estado: implementación parcial de inferencia por release explícito mediante puntuar, sin estrategias activas ni campaña. La combinación autorizada para adaptar es MAIN/Optuna27 + BASE_EQ de Clara; artefactos y reglas de envío aún pendientes. Origen: siguiente nodo solicitado por Tomás, incluyendo último MAIN de TP_Experimentos como alternativa.

## Entrada

Mes, población exacta, matriz aprobada por nodo05 con historia suficiente y manifiesto de release. Al menos dos estrategias, una recomendación oficial definida antes de mirar resultados de producción. No aceptar model_contract_status=PENDING como compatibilidad comprobada.

Cada estrategia debe declarar:

- ID/versionado y rol; artefactos LightGBM privados y SHA256, versión de librería y forma de ensamblado.
- Lista completa de features ordenadas, dtype y fingerprint de receta/preprocesamiento, no solo cantidad o nombre de familia.
- Ventana/historia, máscaras, manejo de faltantes y conversiones; semántica de percentiles/ranks cuando aplique.
- Target, pesos, train_months y procedencia verificable dentro de201901–201912. Diciembre no aporta target; no inferir etiquetas futuras en producción.
- Qué representa el score y, si aplica, calibrador versionado con evidencia de2019.
- Política de enviar propia y versionada, sin cantidad fija de contactos; validación económica solo con2019.
- Límites de tiempo/memoria e hilos, compatibles con900segundos del mes completo.

Importar pesos verificados por canal privado; no publicar modelos ni usar pickle arbitrario como formato de intercambio. Preferir exportación nativa y metadatos reproducibles. Instalación y ejecución mensual no deben iniciar entrenamientos ni Optuna.

## Validaciones y salida

Antes de inferir: integridad del artefacto, lista y orden de columnas, contrato de receta, versión, faltantes y temporalidad. Después: un score por cliente/estrategia, finito y dentro del rango declarado; cobertura exacta y estado de estrategia. No fabricar scores constantes o envíos cero para ocultar fallos. Acordar fallback/degradación y cuándo la ausencia de una estrategia bloquea la campaña.

Salida por cliente: mes, numero_de_cliente, strategy_id/version, model_release, score, score_target, probabilidad si está definida, enviar y versión de política. Persistencia en DuckDB corresponde al siguiente contrato; el nodo no publica directamente campañas ni dashboards. Mantener resultados de todas las estrategias y seleccionar una recomendación oficial por cliente mediante política explícita.

Los fallos de scoring y controles de scores deberán alimentar el historial de observabilidad por un nodo nuevo; actualmente QualityStore solo admite nodos02/05. Extenderlo deliberadamente con su migración/contrato, no reutilizar un código de nodo incorrecto.

## Pasos de implementación

1. Elegir candidatos a partir de la [revisión](REVISION_CANDIDATOS_SCORING.md).
2. Completar receta necesaria: B0 ya disponible, RED y PAQ pendientes.
3. Recuperar/exportar o preparar offline modelos con sus manifiestos, sin alterar los experimentos originales. Cualquier entrenamiento se acuerda explícitamente.
4. Implementar validador de manifiesto y adaptador de inferencia, pruebas sintéticas y prueba real contra predicciones de referencia autorizadas.
5. Definir enviar, persistencia y publicación; ensayar la secuencia completa con recursos de nube y volumen real.

## Avance de recetas

PAQ MAIN y B0 disponibles en DuckDB, con planes separados, paridad sintética y validación/observabilidad compartidas. Ver [adaptación](PAQ_MAIN_ADAPTACION.md). Esto no activa modelos ni transforma un score ponderado en probabilidad calibrada. Próximo paso: manifiestos, pesos y política de enviar para el release offline.

## Implementación parcial: inferencia de release explícito

Disponible `puntuar` (DuckDB) y `src/churn_pipeline/scoring.py`. Recibe un release completo ya verificado, sin buscar el último ni activar candidatos automáticamente. `releases.py` concentra verificación/instalación reutilizada por tools/model_release.py. El adaptador inicial acepta el target binario ponderado de MAIN; no inventa el contrato aún faltante de BASE_EQ.

```powershell
.\.venv\Scripts\python.exe -m pip install ".[duckdb,models]"
.\.venv\Scripts\python.exe -m churn_pipeline puntuar 202001 --root runs/mi_pipeline --release artifacts/models/releases/main-opt27-2019-20261130-v1 --plan config/features_paq_main.json --batch-size 4096 --threads 8
```

Requiere BD inicializada y todos los meses de historia cargados. No ejecutar con la carpeta de entrenamiento mientras aún falte manifest final. El código vuelve a validar hash/versión nativa, columnas, árboles, receta y target. Conserva FLOAT32 y NULL como NaN; promedio aritmético en float64 de todos los modelos, verificando rango/forma/finitud de cada integrante antes de promediar. Lee por lotes de4096 (configurable) y usa8hilos (configurable). La matriz y su población esperada se leen en un único snapshot, con validación estructural/población exacta y sin permitir historia parcial.

Salida intermedia inmutable por intento: `artifacts/scores/<release-id>/<yyyymm>/<run-id>.csv`, columnas `numero_de_cliente,score`. CSV temporal y rename solo tras validar cobertura completa; un error elimina el temporal. No se trata de `output/churn_<mes>.csv`: no hay probabilidad calibrada ni enviar definidos. No cambia el estado mensual a publicado ni vuelve a ingerir datos. Un reintento crea otro intento de scoring para diagnóstico; la futura composición mensual decidirá cuándo omitir meses ya publicados.

Reporte agregado en `reports/scoring/<mes>_<run-id>.json`: release/manifest/plan, fuentes de ingesta, número de modelos, cobertura, perfil de score, hash de CSV, tiempo de lectura/inferencia y validación. Ese tiempo excluye carga del ensemble/lock/registro, por lo que no certifica el SLA integral. El dictamen de matriz cambia a model_contract_status=VERIFIED solo después de inferencia completa con el adaptador compatible.

QualityStore reutiliza tablas/vistas existentes con nodo `06_SCORING` y contrato hash(plan+manifest), sin migración nueva. Registra errores sanitizados y warnings de score constante/score ponderado no calibrado; mantiene historia e intentos separados por release. Si el release no puede validarse, el intento usa hash(plan+ruta de release) para poder registrar el rechazo. Un fallo de BD impide garantizar su registro en esa misma BD. Una caída entre archivo y registro puede dejar un artefacto huérfano; no equivale a publicación comercial y requerirá reconciliación en la composición final.

Probado localmente con dependencias de inferencia: matriz por lotes, cobertura/orden, errores tardíos conservan artefactos previos, scores inválidos y semántica. Prueba LightGBM real con árboles sintéticos de una hoja definidos manualmente verifica NULL/float32 y promedio de dos modelos; no hubo entrenamiento local ni se usaron pesos parciales cloud. Release MAIN real y ensayo integrado con datos reales pendientes. BASE_EQ, selección de dos estrategias, enviar/calibración, inserción de scores y publicación aún pendientes.

## Encadenamiento con nodo07

puntuar ahora persiste automáticamente el CSV aprobado en DuckDB y devuelve persistence con STORED/ALREADY_STORED e ID de lote. Requiere catálogo009. El reporte06 sigue inmutable; evento/reporte07 separado permite recuperar si falla después. [Contrato](NODO_07_PERSISTENCIA_SCORES.md). No publica campaña ni decide enviar.
