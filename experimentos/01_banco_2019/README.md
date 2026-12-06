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
#    Necesita los bloques de columnas de MAIN en runs/fuente_main/ (fuente_bloques; ver experimentos/14_datos_locales).
.venv/bin/python experimentos/01_banco_2019/02_entrenar_main.py --release-id banco-estatico-201903-06-v1

# 3. Base del banco + historia, y los meses nuevos de a uno.
.venv/bin/python experimentos/01_banco_2019/03_banco.py preparar \
    --oficial runs/banco_2019_releases/banco-estatico-201903-06-v1 \
    --control runs/banco_2019_releases/<paquete de comparación>
.venv/bin/python experimentos/01_banco_2019/03_banco.py procesar 201908
.venv/bin/python experimentos/01_banco_2019/03_banco.py procesar 201909
.venv/bin/python experimentos/01_banco_2019/03_banco.py procesar 201910
```

Después, la evaluación:

```bash
.venv/bin/python experimentos/01_banco_2019/evaluar_banco.py --por-semilla
.venv/bin/python experimentos/01_banco_2019/evaluar_banco.py --por-semilla \
    --base runs/banco_2019 --candidata runs/<corrida de la estrategia>
```

El pipeline exige dos estrategias por mes, y la segunda (`--control`) sale como comparación en el reporte. Para empezar de cero se borra la carpeta `runs/banco_2019`.

**Cómo leer la comparación.**
- Se exigen los 3 meses nuevos en las dos corridas. Si una estrategia frena el pipeline en un mes, ese mes cuenta como ganancia 0.
- La precisión de la diferencia es `bootstrap_clientes`: se remuestrean clientes dentro de cada mes, los mismos para las dos estrategias, y se recalcula la diferencia del ensamble. No incluye la variación de un mes a otro, que con 3 meses no se puede estimar.
- `variacion_por_semilla` mide solo el azar de la semilla. No es la precisión de la diferencia, y emparejar por semilla ayuda solo si las dos estrategias usan los mismos modelos.
- Con `--por-semilla`, el evaluador corta si el promedio de las semillas no reproduce lo publicado. Pasa con una estrategia que cambia las columnas (imputa o repara la historia): para ella, la puntuación por semilla no sirve y se corre sin `--por-semilla`.
- `segundos_agregados_por_mes` es el proceso completo del mes con las estrategias en serie, e incluye la estrategia de comparación.

## Archivos

| Archivo | Qué hace |
| --- | --- |
| `parametros.json` | Rutas, meses, semillas e hilos. Es lo único que se edita entre corridas |
| `comun.py` | Lectura de parámetros y controles: el estático solo puede usar clase hasta t−2 del primer mes nuevo (resta de meses de verdad), y no se evalúan meses sin clase |
| `01_preparar_csv.py` | Copia las líneas de cada mes del dataset crudo sin modificarlas y controla las filas por mes |
| `02_entrenar_main.py` | Copia parametrizada de `tools/train_main_2019.py`: mismas verificaciones de la fuente y misma receta; cambian los meses y las semillas. Controla t−2 contra el primer mes que va a puntuar (`--puntua-desde`). Guarda `tiempos.json` |
| `03_banco.py` | `preparar` y `procesar`, con las dos adaptaciones |
| `evaluar_banco.py` | Ganancia, AUC y curva por mes y estrategia, con la clase de 2019. Con `--por-semilla`, cada semilla por separado. Con `--base` y `--candidata`, la diferencia candidata − base: por mes en M, promedio por mes, bootstrap pareado de clientes, variación por semilla y segundos agregados por mes |
| `06_revisar_202006.py` | Paso 6: columnas que llegan vacías en 202006, si el nodo 02 las avisa y cuánto de MAIN depende de ellas. Sin clase; no mira 202007 en adelante |
| `verificar_columnas.py` | Control: compara las 1.653 columnas que arma el banco en un mes con las de los bloques de entrenamiento. Tienen que ser idénticas en 201908 y 201909 y en los meses de entrenamiento (201906); en 201910 solo pueden diferir las que dependen de las 14 variables sin máscara. `--runtime` elige la base |

## Resultado y veredicto

Línea de base, medida en una VM de 8 vCPU (`c2d-highmem-8`). Tablas en `resultados/`.

| Mes | Atraso del modelo | Ganancia | `BAJA+2` estimulados / total | AUC |
| --- | --- | --- | --- | --- |
| 201908 | 2 meses | 216,15 M | 309 / 543 | 0,9135 |
| 201909 | 3 meses | 252,45 M | 342 / 615 | 0,9173 |
| 201910 | 4 meses, mes roto | 292,05 M | 378 / 632 | 0,9276 |
| Promedio | | **253,55 M por mes** | | |

- **Variación por semilla:** una semilla sola varía ±1,75 M por mes en el promedio de los 3 meses. Mide solo el azar de la semilla, con estos meses y estos clientes; no es la precisión de una diferencia entre estrategias.
- **Semillerío:** a 4.500 envíos, el ensamble de 20 semillas rinde 1,34 M por mes menos que la semilla media, y la semilla sola del control le gana por 1,47 M (bootstrap pareado de clientes: de −2,81 a +5,75 M). Pero su AUC es mayor en los 3 meses y en la banda de 3.000 a 6.000 envíos empatan. Es un efecto del punto de corte, no una prueba de que el semillerío no sirva.
- **Columnas** del banco contra las de entrenamiento: idénticas en 201906 (un mes de entrenamiento: 0 celdas distintas), 201908 y 201909; en 201910 difieren solo las 140 que dependen de las variables sin máscara.
- **Tiempo por mes:** de 468 a 484 s con las dos estrategias en serie: ingesta 24 s, estrategia oficial 232–239 s, control 206–213 s. El camino oficial solo tarda unos 260–265 s en esa VM; ese es el número para el presupuesto del refresco. No es el tiempo de producción, que corre las estrategias en paralelo y con otra máquina.
- **Advertencia para el refresco:** las 90 columnas de toda la historia (`relmaxT`, `relmediaT`, `desdemaxT`; 9,1 % de la importancia) se calculan con 3 a 6 meses en las filas de entrenamiento y con 8 a 10 en los meses nuevos. Una estrategia que suma meses recientes gana en parte solo por achicar esa diferencia: conviene medirla también sin esas 90 columnas.

### 202006: columnas rotas (sin clase)

`06_revisar_202006.py` compara 202006 con 202003–05. La tabla por columna está en `resultados/revision_202006.csv`.

- **49 columnas** pasan a estar en cero o vacías en 202006 (≥ 99,9 %), y tenían valores en los tres meses anteriores. 47 están exactamente en cero; las otras 2 (`cpayroll2_trx`, `mpayroll2`) quedan al borde del umbral.
- **En el pipeline mensual, el nodo 02 no avisa nada:** `process_month` lo llama sin mes de referencia y sale `NO_REFERENCE`. Pasó en los 3 meses del banco, incluido 201910, que trae 14 columnas en cero.
- **Con referencia, el nodo 02 avisaría 18,** con `MASS_ZERO`, y las otras 31 pasarían sin aviso (corrida manual de `churn_pipeline validar --reference`). Su regla exige que la columna haya tenido como mucho 50 % de ceros antes, así que no ve las columnas dispersas que se apagan del todo: consumo de Master, cajeros, extracciones, cheques y cajas. Además, el aviso no repara: los ceros llegan a las columnas de MAIN y quedan guardados como historia.
- **Las 14 columnas que estaban rotas en 201910** (rentabilidad, márgenes, comisiones, homebanking, descuentos) **se vuelven a romper** en 202006.
- **Peso en MAIN:** 359 de sus 1.653 columnas cambian en 202006, y 408 llevan el cero como historia a 202007–202009. En total suman el 19,8 % de la importancia. Es una aproximación: ganancia de los cortes de los 20 modelos del estático del banco, no del MAIN de producción, y dependencias deducidas por nombre de columna (coinciden con las del SQL en este caso). Las que más pesan: `mcuentas_saldo` (3,85 %), `ctarjeta_visa_transacciones` (3,04 %), `mtarjeta_visa_consumo` (2,58 %).
- **Consecuencia para los meses de la clase:** aunque 202007 llegue limpio, sus deltas y tendencias comparan contra los ceros de 202006. Reparar el mes que entra no alcanza: también hay que reparar la historia guardada.

Pendientes: paridad con el ensamble 201903–07 (268,95 M en 201909); primer número de la guardia (ensamble 201903–08 en 201910, con y sin máscara); tiempos de entrenamiento por ventana en la máquina de la clase.
