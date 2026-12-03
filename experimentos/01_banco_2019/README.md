# 01 · Banco de 2019

**Qué es.** Una simulación de producción con meses de 2019, que se usa para decidir si una estrategia gana dinero antes de integrarla a `tp3-pipeline`. El pipeline real procesa meses de 2019 como si fueran nuevos, con un modelo entrenado antes de esos meses. Cada estrategia se compara contra la **línea de base**: lo que hace hoy `tp3-pipeline` (MAIN estático y 4.500 envíos), en los mismos meses y con las mismas semillas.

**Por qué un modelo estático.** En clase, MAIN llega a 202007–09 con 9 a 11 meses de atraso. Un banco que reentrena el modelo para cada mes evaluado ya tiene incorporado el refresco y no puede medir cuánto vale reentrenar. Por eso este banco entrena MAIN una sola vez y lo deja envejecer.

## Diseño

| Pieza | Valor |
| --- | --- |
| Historia cargada antes de empezar | 201901–201907 |
| MAIN estático | Receta, hiperparámetros, peso 3 de `BAJA+2` y semillas de producción, entrenado **una vez** con 201903–201906 |
| Meses que se procesan como nuevos | 201908, 201909, 201910, en orden |
| Atraso del modelo | 2, 3 y 4 meses |
| Clase para evaluar | Reconstruida con la secuencia de clientes de 2019, hasta 201910 |
| Línea de base | MAIN estático, 4.500 envíos (`config/send_main_legacy_trial.json`) |

**Dos adaptaciones**, solo en la base del banco. `src/` no cambia; las dos quedan registradas en la tabla `banco.adaptaciones`.

1. **Historia en el borde del dataset.** MAIN usa 9 meses previos, y 201908 y 201909 piden meses de 2018, que no existen. El banco acepta solo esos faltantes: las columnas quedan nulas, igual que en las filas con las que se entrenó. Si falta un mes de 2019, el proceso se frena igual que en producción.
2. **Sin máscaras en los meses nuevos.** El plan de MAIN tiene escritas las máscaras de los meses rotos de 2019. Para 201910 son 14 columnas en cero (rentabilidad, márgenes, comisiones, descuentos, homebanking). Para un mes nuevo de 2020 no hay máscara, así que el banco la quita en los meses evaluados y la deja en los de historia. Así 201910 entra roto, como va a entrar un mes modificado en clase.

## Cómo correrlo

Desde `dmeyf2026/`, con el `.venv` del repo (Python ≥ 3.11, `pip install -e '.[duckdb,models,training]'`). Las rutas están en `parametros.json`; cada integrante las ajusta a su máquina. Todo lo pesado va a `runs/`, que está ignorada por git.

```bash
# 1. CSV de 2019 tal como llegarían al pipeline (sin clase). Unos segundos.
.venv/bin/python experimentos/01_banco_2019/01_preparar_csv.py

# 2. MAIN estático del banco: 20 semillas, 201903–06.
#    Necesita los bloques de columnas de Experimentos Colaborativos (fuente_bloques).
.venv/bin/python experimentos/01_banco_2019/02_entrenar_main.py --release-id banco-estatico-201903-06-v1

# 3. Base del banco + historia, y los meses nuevos de a uno.
.venv/bin/python experimentos/01_banco_2019/03_banco.py preparar \
    --oficial runs/banco_2019_releases/banco-estatico-201903-06-v1 \
    --control runs/banco_2019_releases/<paquete de comparación>
.venv/bin/python experimentos/01_banco_2019/03_banco.py procesar 201908
.venv/bin/python experimentos/01_banco_2019/03_banco.py procesar 201909
.venv/bin/python experimentos/01_banco_2019/03_banco.py procesar 201910
```

El pipeline exige dos estrategias por mes, y la segunda (`--control`) sale como comparación en el reporte. Para empezar de cero se borra la carpeta `runs/banco_2019`.

## Archivos

| Archivo | Qué hace |
| --- | --- |
| `parametros.json` | Rutas, meses, semillas e hilos. Es lo único que se edita entre corridas |
| `comun.py` | Lectura de parámetros y controles: el estático solo puede usar clase hasta t−2 del primer mes nuevo, y no se evalúan meses sin clase |
| `01_preparar_csv.py` | Copia las líneas de cada mes del dataset crudo sin modificarlas y controla las filas por mes |
| `02_entrenar_main.py` | Copia parametrizada de `tools/train_main_2019.py`: mismas verificaciones de la fuente y misma receta; cambian los meses y las semillas. Guarda `tiempos.json` |
| `03_banco.py` | `preparar` y `procesar`, con las dos adaptaciones |
| `verificar_columnas.py` | Control: compara las 1.653 columnas que arma el banco en un mes con las de los bloques de entrenamiento. Tienen que ser idénticas en 201908 y 201909; en 201910 solo pueden diferir las que dependen de las 14 variables sin máscara |

## Resultado y veredicto

Pendiente: ganancia de la línea de base por mes, tiempos por mes y por ventana de entrenamiento.
