# Adaptación MAIN/Optuna27 + BASE_EQ de Clara

Fecha: 2026-11-30. Tomás autorizó adaptar el último MAIN de Experimentos junto a un modelo de Clara. Combinación de trabajo: MAIN/trial27 como candidato principal y BASE_EQ como comparación. Las recetas están disponibles; los modelos no están activados y todavía no se generan campañas.

## Qué se reutiliza

- MAIN del grupo, commit4c661f5: bloques AC, CURADA, ACH_V/Q/T/Z, MVH y R, con1653 columnas. Fuente y metadatos de selección congelados.
- Clara: B0 de634 columnas, cuya paridad ya estaba probada y coincide con los tres BASE_EQ verificados en su paquete privado.
- Se conserva el código original y sus hashes en referencias. No se cambian TP_Experimentos ni la entrega de Clara; se adapta la receta a SQL dentro de nuestro pipeline.

## Implementación

`config/features_paq_main.json` fija las152 raw,30 curadas, columnas/orden, máscaras de2019, máscara adicional de Visa para MVH, mínimo2 fotos y9 lags. `008_features_paq_main.sql` instala la macro persistente `features.paq_main_v1`. La operación solo consulta esa macro; no importa NumPy, Pandas ni código de entrenamiento.

Las máscaras afectan únicamente la receta PAQ. Raw no cambia y B0 conserva sus propias reglas. Los joins usan mes calendario exacto; no arrastran la última observación disponible de un cliente. Se convierten entradas/salidas a float32 en los puntos equivalentes al original. Los percentiles se calculan sobre la población mensual completa, con empates promedio; ceros y signos se tratan como en cero_fijo. La receta preserva las diferencias entre suma con faltantes, min/max, ratios y propagación de NULL del original.

El generador de desarrollo `tools/render_paq_sql.py` compila fórmulas y nombres al .sql versionado. No se ejecuta al instalar ni durante el mes. Si cambia una receta ya instalada, crear versión/migración nueva; no editar el checksum aplicado. SQL compilado no elimina la necesidad de revisar su generador y paridad.

## Ejecución

Actualizar el paquete, inicializar un root nuevo o migrar uno existente mediante inicializar-bd. Catálogo con8 migraciones y paquete con27 SQL.

```powershell
.\.venv\Scripts\python.exe -m pip install ".[duckdb]"
.\.venv\Scripts\python.exe -m churn_pipeline inicializar-bd --root runs\mi_ensayo
# Cargar previamente los meses históricos sin target con cargar --engine duckdb.
.\.venv\Scripts\python.exe -m churn_pipeline features 202001 --root runs\mi_ensayo --engine duckdb --plan config\features_paq_main.json --export-csv
.\.venv\Scripts\python.exe -m churn_pipeline features 202001 --root runs\mi_ensayo --engine duckdb --plan config\features_b0.json --export-csv
```

Para enero2020, PAQ exige abril–diciembre2019 y la foto actual. B0 solo exige noviembre/diciembre. Ausencia de cliente en un mes produce NULL; ausencia de un mes entero bloquea salvo override diagnóstico. Los bordes de2019 del entrenamiento original se prueban como historia parcial explícita y no aprueban scoring productivo. PAQ solo se soporta en DuckDB; SQLite rechaza la receta.

Ambas recetas reutilizan validación de matriz, exportación atómica y observabilidad. Los reportes de nodo05 se distinguen por contrato/hash de plan, sin sobrescribir B0 con PAQ. `model_contract_status=PENDING` sigue siendo correcto hasta tener artefactos y contrato de modelo verificados.

## Paridad y ensayo

Referencia de funciones puras seleccionadas en `referencias/experimentos_main_4c661f5/features_original.py`, sin código de entrenamiento, acceso cloud ni carga de datos reales. PROCEDENCIA registra commit, hashes de fuente, parámetros, curadas y máscaras. `tools/generate_paq_golden.py` requiere NumPy/Pandas solo para desarrollo y genera el fixture sintético; no regenerar esperados para ocultar regresiones.

Golden generado con NumPy2.5.5/Pandas3.1.1, ejecutando esas funciones. Enero2020:5 clientes×1653 columnas; junio2019:3×1653. Coincidencia exacta, incluidos NULL, nombres y orden. El segundo caso comprueba máscaras abril/mayo y borde de historia. Incluye ceros, negativos, empates, faltantes, clientes nuevos, mes ausente por cliente y precisión de1e9. Las pruebas obligatorias no necesitan NumPy/Pandas: comparan SQL con el golden congelado y verifican su procedencia.

`tools/smoke_main_baseeq.py --root runs/otro_ensayo` prueba desde el paquete instalado ambas recetas de enero a junio sintéticos, con bootstrap completo y evidencia en reports/main_baseeq_smoke.json. No entrena, no ejecuta modelos ni publica campañas. Rendimiento y equivalencia con volumen real siguen pendientes.

## Próximo paso: modelos offline

MAIN reciente aporta configuración y predicciones; todavía no se localizó un Booster exportado en el árbol revisado. Hay que recuperar modelos si existen o exportar un nuevo release offline, manteniendo parámetros trial27, features/orden y procedencia. El notebook de producción original usa20 semillas; número final, ventana y regla de envío se cerrarán en el protocolo de release.

Propuesta para preparar ese protocolo: datos201901–201912; entrenamiento etiquetado201903–201910; objetivo BAJA+1/+2 con peso3 para BAJA+2;451 árboles y parámetros trial27. Diciembre solo aporta historia/etiquetado permitido, nunca target inventado. La ventana final debe acordarse y documentarse como release nuevo, distinto del banco de evaluación de2019. No iniciar entrenamiento durante instalación ni operación.

Para BASE_EQ no se necesitan hiperparámetros de MAIN: se reutilizan sus tres pesos privados de52 hojas/297 árboles con manifiesto propio. Deben completarse target/pesos y pruebas de inferencia antes de aprobar su contrato. Faltan en ambos la regla de enviar sin cupo, significado/calibración del score, persistencia de resultados y publicación. No usar los3750/4500 heredados ni presentar el score ponderado como probabilidad calibrada de BAJA+2.
