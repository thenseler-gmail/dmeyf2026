# Ensayo MAIN con/sin Ridge — validación temporal 2019

Contrato confirmado por Tomás el 1/12/2026. Comparación principal: **mismos pesos de MAIN, entradas con y sin imputación**. No se entrena MAIN entre esos dos tratamientos. La ampliación a 30 semillas queda separada.

## Por qué se entrenan modelos temporales

El release de producción se entrenó con marzo–octubre de 2019 y no sirve como evaluación fuera de entrenamiento de esos meses. El ensayo construye dos ensambles temporales con los parámetros, target, peso BAJA+2=3 y 20 semillas originales:

| Evaluación | Entrenamiento de MAIN y fit de Ridge | Etiquetas de evaluación |
|---|---|---|
| Septiembre 2019 | Marzo–julio de 2019 | Presencias hasta noviembre de 2019 |
| Octubre 2019 | Marzo–agosto de 2019 | Presencias hasta diciembre de 2019 |

Son 40 modelos temporales, no dos nuevos entrenamientos por tratamiento. Cada ensamble se usa dos veces, sin modificar pesos. Los meses de 2019 ya se exploraron: el resultado debe presentarse como exploratorio, no como test nuevo e intacto. 2020 no se usa para elegir estrategia.

## Nodo 03B implementado

`src/churn_pipeline/ridge.py` separa fit offline y apply mensual. Usa hasta 60.000 filas de entrenamiento, selección determinista por hash de mes/cliente/semilla 100003 sin target, StandardScaler e IterativeImputer(BayesianRidge), mediana inicial, 25 vecinas y máximo 10 rondas. El conjunto real se guarda en el artefacto.

Se aplica la limpieza/máscaras raw original MAIN, luego la imputación, y después las features. La macro temporal nueva reutiliza las 1.653 expresiones de la 012, con entradas ya tratadas. Mantiene calendario exacto y las reglas de features derivadas; estas pueden conservar NULL legítimos. No se editan migraciones anteriores ni raw.

El cálculo interno de Ridge usa Float64 para evitar overflow observado con valores extremos del fixture; entrada observada y salida para MAIN se preservan en Float32. Es una adaptación numérica explícita respecto al script de compañeros, no un resultado de performance todavía demostrado. Sin redondeo ni límites de dominio inventados. Columnas vacías en fit conservan el tratamiento de cero estandarizado de E5.

El artefacto contiene escalador+imputador, manifest de columnas/orden, períodos, muestra y hashes, versión scikit-learn, rondas reales y warnings. El payload se verifica antes de cargarlo. Solo cargar artefactos privados de procedencia confiable. Se fijó scikit-learn 1.9.1/joblib 1.5.2 en el extra opcional `imputation`.

## Indicadores y fallback

Se guardan por variable `__was_missing` y `__imputed`, junto con los datos derivados en un cache DuckDB aislado por SHA del imputador. **No entran a este MAIN**: sus pesos esperan 1.653 features. Usarlos como features necesita otro ensayo con reentrenamiento, tal como se explicó a Tomás tras su elección de mismos pesos.

Un fallo de carga, transform o salida inválida produce `IMPUTATION_SKIPPED_FALLBACK_NATIVE` (WARNING). Se ignora el cache parcial y se calcula la ruta nativa con el mismo modelo. También hay fallback si la lectura/cálculo de la ruta imputada falla al puntuar. Las validaciones habituales permanecen. El dashboard expone aplicación/fallback, tiempos, valores imputados y warnings; los reportes registran el tratamiento de entrada. El cache no sustituye a raw ni crea clientes/meses ausentes.

## Medición y curva

Registrar separados:

- `fit_seconds`: ajuste offline del imputador.
- `transform_seconds`: solo aplicar escalado, Ridge, inversión de escala y preservación de observados del mes evaluado.
- `imputation_node_seconds`: carga, lectura, transform, flags y persistencia del nodo.
- Tiempo de features+scoring por tratamiento. El ensayo offline no incluye recepción/marketing; no acredita el SLA completo por sí solo.

La historia anterior se transforma como bootstrap del artefacto y se mide aparte. La aplicación del mes evaluado utiliza el imputador congelado y un cache distinto por partición. Un cache hit informa cero transform en esa llamada, conservando la medición original.

El script verifica SHA del parquet 2019 y los ocho bloques originales, y exige paridad exacta SQL/cache para las 1.653 features reales de septiembre/octubre **antes de entrenar**. Después produce AUC BAJA+2, ganancia a 4.500, ganancia media en banda 3.000–6.000 y curvas comparativas. El corte de 4.500 es la misma referencia provisional, no una estrategia elegida con el mes evaluado. También prueba un fallo deliberado y exige scores idénticos a la ruta nativa con el mismo modelo.

Salidas: `FINAL_RESULT.json`, `CURVES.json`, `curves.csv` y `comparacion_main_ridge.html`, más modelos/artefactos/scores privados y evidencia por partición. El HTML permite ver septiembre, octubre o la suma de sus curvas. Los ejes comparan ganancia con cantidad de contactos; no usar su máximo retrospectivo como regla operativa.

## Ejecución Linux en un entorno aislado

```bash
python3 -m venv .venv
.venv/bin/python -m pip install '.[duckdb,models,training,imputation]'
.venv/bin/python tools/render_ridge_sql.py --check
.venv/bin/python tools/compare_main_ridge_2019.py \
  --source /ruta/optuna_paq_p3_20261113 \
  --reference-release /ruta/main-opt27-2019-20261130-v1 \
  --plan config/features_paq_main.json --output /ruta/ensayo_ridge_2019 \
  --threads 8
```

`--preflight-only` ejecuta las verificaciones de fuente/paridad sin entrenar ni ajustar Ridge. El runner conserva checkpoints por semilla; no reutilizar su output con otra firma de configuración/código. El ajuste independiente del imputador también está disponible en `tools/fit_main_imputer.py --help`.

La VM del ensayo utiliza un directorio y entorno propios; originales y pipeline validado se conservan. Backups de los artefactos entrenados en el prefijo privado autorizado, nunca Git. La instalación completa y la recuperación se documentan junto al resultado real cuando concluya. No afirmar mejora ni tiempos de aplicación reales hasta contar con ese resultado.

## Activación mensual posterior

La configuración vigente permanece sin imputación. Para habilitarla en un runtime de ensayo nuevo, agregar un objeto opcional `imputation` con `strategy`, ruta `artifact` y SHA256 de su `manifest.json`. El nodo actúa solo sobre esa estrategia; BASE_EQ conserva su ruta. Hay 13 migraciones como antes y 34 archivos SQL empaquetados: se agregó una macro temporal opcional, no una migración del catálogo.

Estado inicial: código implementado y validación en curso. No existe aún un resultado real de comparación Ridge ni se promovió un candidato.


## Precisi?n num?rica y revisi?n del 3/12/2026

La limpieza original de MAIN devuelve valores redondeados a Float32 dentro de columnas SQL DOUBLE. El cache de imputaci?n almacena FLOAT. La macro opcional ahora convierte expl?citamente cada base del cache a DOUBLE antes de calcular combinaciones y cambios, reproduciendo la precisi?n intermedia de MAIN. No se modifican las migraciones originales, el esquema de 1.653 features ni los pesos. La estimaci?n BayesianRidge ya utiliza Float64 internamente; la matriz final conserva el contrato Float32 del release.

La prueba de tratamiento identidad conserva valores y faltantes, recorre el cache y exige igualdad exacta de las 1.653 features frente al lector nativo. Pas? el 3/12 (266,759 s). Los resultados originales de nube se conservan como primera ejecuci?n; su reevaluaci?n reutiliza los mismos modelos, imputadores y cache sin entrenamiento adicional y registra identidades de c?digo separadas. Los n?meros definitivos se publican solo despu?s de esa revisi?n.

Tambi?n se corrigi? la observabilidad del fallback posterior al c?lculo: si falla el lector imputado, los valores efectivos imputados son cero; los intentados se guardan por separado. Se vuelve a puntuar con los mismos pesos y se mantiene el warning.


Resultado concluido: ver [comparaci?n final](RESULTADO_RIDGE_2019.md). La reevaluaci?n Float64 conserva la conclusi?n: no activar imputaci?n con los pesos actuales.
