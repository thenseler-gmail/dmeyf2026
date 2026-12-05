# 03 — Refresco mensual de MAIN: últimos 4 meses, 3 semillas

**La pregunta.** ¿Gana más dinero reentrenar MAIN cada mes con los últimos 4 meses con clase madura y 3 semillas que dejar MAIN estático con 20 semillas?

- **MAIN** es el modelo oficial de `tp3-pipeline`: 1.653 columnas, 451 árboles, `BAJA+2` con peso 3. Hoy se entrena una sola vez.
- **Clase madura:** cuando entra el mes t ya se sabe quién se fue en t−2. Es la clase más nueva que se puede usar.
- **El refresco** reentrena MAIN cada mes, con la misma receta y los mismos hiperparámetros, usando los meses de t−5 a t−2.

**Por qué podría ganar dinero.** En el examen, MAIN puntúa 202007–09 con clase hasta 201910: llega con 9 a 11 meses de atraso y con la pandemia en el medio. En Experimentos Colaborativos, no usar los meses recientes costó 5,79 M por mes. La ventana de 4 meses rindió lo mismo que la ventana completa (+0,02 M). Con 127 s por semilla (experimento 02), entran 3 semillas en el tiempo libre del mes.

## Cómo se mide

En el banco de 2019 (experimento 01), en una sola corrida del pipeline real:
- **estrategia oficial: el refresco**, con un paquete de modelos distinto en cada mes;
- **estrategia de comparación: MAIN estático** con 20 semillas, el mismo paquete de la línea de base.

| Mes | Clase madura hasta | El refresco entrena con | Filas |
| --- | --- | --- | --- |
| 201908 | 201906 | 201903–06 (los mismos meses que el estático: solo cambia de 20 a 3 semillas) | 506.871 |
| 201909 | 201907 | 201904–07 | 511.102 |
| 201910 | 201908 | 201905–08 | 516.761 |

Semillas: las 3 primeras de producción (294103, 342929, 161093). La ventana, las semillas y los 4.500 envíos se fijaron antes de medir.

**Decide:** la diferencia de ganancia a 4.500 envíos, promedio de los 3 meses. Si es mayor que 0, el refresco se integra al pipeline (segunda fase, en este mismo branch).

**Dos controles, que no deciden:**
- **Las 90 columnas de toda la historia** (`relmaxT`, `relmediaT`, `desdemaxT`). En el banco, las filas de entrenamiento las calculan con menos meses que los meses nuevos, y eso puede inflar la ganancia del refresco. Se mide el refresco contra el estático con esas columnas vacías en los dos. Si la diferencia se parece a la principal, la ganancia no viene de esas columnas.
  - Vaciar columnas no es lo mismo que sacarlas: LightGBM sortea las columnas de cada árbol entre todas, también las vacías. Por eso las dos puntas se entrenan igual.
- **Los 268,95 M:** el ensamble de 20 semillas entrenado con 201903–07 tiene que reproducir los 268,95 M de 201909 del ensayo de imputación (`docs/RESULTADO_RIDGE_2019.md`).

**Verificaciones automáticas** (los scripts cortan si fallan):
- las semillas del refresco de 201908 son archivos idénticos a las del estático (el entrenamiento es determinista; se comprobó también entre la Mac y la VM);
- ningún paquete usa clase posterior a t−2 del mes que puntúa;
- los modelos sin las 90 columnas no las usan (importancia 0);
- puntuar fuera del pipeline reproduce exactamente lo que publicó el pipeline.

## Cambios en el código

Todo dentro de `experimentos/`; `src/` no cambia en esta fase.
- `01_banco_2019/02_entrenar_main.py`: opción `--vaciar-bloque` (sin la opción, entrena igual que antes).
- `01_banco_2019/03_banco.py`: `procesar <mes> --paquete <estrategia>=<carpeta>` cambia el paquete de una estrategia desde ese mes. En cada mes controla t−2 para todas las estrategias.
- `01_banco_2019/evaluar_banco.py`: lee el paquete de cada mes (antes, uno por estrategia).

## Cómo correrlo

Desde `dmeyf2026/`, con el `.venv` del repo. Las rutas están en `parametros.json`. Corre en una VM `c2d-highmem-8` (unas 2 h 20 min); el guion completo es `correr_vm.sh`:

```bash
.venv/bin/python experimentos/03_refresco/01_entrenar_paquetes.py
.venv/bin/python experimentos/01_banco_2019/03_banco.py --parametros experimentos/03_refresco/parametros.json preparar \
    --oficial runs/refresco_2019_releases/refresco-4m-201908 --control runs/banco_2019_releases/banco-estatico-201903-06-v1
.venv/bin/python experimentos/01_banco_2019/03_banco.py --parametros experimentos/03_refresco/parametros.json procesar 201908
.venv/bin/python experimentos/01_banco_2019/03_banco.py --parametros experimentos/03_refresco/parametros.json procesar 201909 \
    --paquete refresco_4m=runs/refresco_2019_releases/refresco-4m-201909
.venv/bin/python experimentos/01_banco_2019/03_banco.py --parametros experimentos/03_refresco/parametros.json procesar 201910 \
    --paquete refresco_4m=runs/refresco_2019_releases/refresco-4m-201910
.venv/bin/python experimentos/01_banco_2019/evaluar_banco.py --parametros experimentos/03_refresco/parametros.json \
    --base runs/refresco_2019 --candidata runs/refresco_2019 \
    --estrategia-base tp_main_optuna27 --estrategia-candidata refresco_4m --por-semilla \
    --salida experimentos/03_refresco/resultados/comparacion.json
.venv/bin/python experimentos/03_refresco/02_puntuar_paquete.py
```

## Lo que el banco no mide

- **Meses rotos dentro de la ventana.** En clase, el refresco entrenaría con 202006 (49 columnas en cero) para 202008 y 202009, y con 202007 (modificado por la cátedra) para 202009. En el banco, los meses rotos de entrenamiento llevan máscara. El refresco podría aprender la rotura como si fuera abandono: hace falta la guardia de datos o una regla propia del refresco.
- **La pandemia:** 2019 no tiene un cambio de régimen.

## Resultado

**Gana dinero: +8,07 M por mes contra MAIN estático.** Pasa a la segunda fase: la integración al pipeline, en este mismo branch.

Corrida en una VM `c2d-highmem-8`: 1 h 59 min, con una memoria máxima de 14,8 GB. Las tablas están en `resultados/`.

| Mes | Refresco (3 semillas) | Estático (20 semillas) | Diferencia (M) | Bootstrap 95 % (M) |
| --- | ---: | ---: | ---: | --- |
| 201908 | 215,05 | 216,15 | −1,10 | [−6,63 ; +4,32] |
| 201909 | 268,95 | 252,45 | +16,50 | [+5,94 ; +27,56] |
| 201910 | 300,85 | 292,05 | +8,80 | [−1,60 ; +19,55] |
| **Promedio** | | | **+8,07** | **[+2,77 ; +13,56]** |

- **201908** entrena con los mismos meses que el estático: solo mide el costo de pasar de 20 semillas a 3 (−1,1 M). La ganancia aparece cuando la ventana se mueve.
- **Semillas:** las 3 a favor, con +3,30 M de media.
- **Bootstrap:** el 99,9 % de las réplicas sale a favor. No incluye la variación de un mes a otro.
- **Tiempo:** cada semilla tarda entre 111 y 125 s, así que 3 semillas suman unos 6 minutos por mes.
- **Verificaciones automáticas:** pasaron todas. El control de los 268,95 M dio exacto.

**Control de las 90 columnas de toda la historia:** sin esas columnas en las dos puntas, el refresco gana +1,47 M por mes (0 / +13,2 / −8,8). Buena parte de la ganancia parece pasar por esas columnas.

El estático las aprendió con filas que tenían de 2 a 5 meses de historia. El refresco aprende con filas más nuevas, más parecidas a los meses que puntúa. En clase esa distancia es mayor (18 meses de historia en 202007), así que en producción ese efecto debería jugar más a favor del refresco. Es una lectura, no una medición, y el control es ruidoso: 3 semillas por punta.

**Lo que tiene que resolver la segunda fase:** el tiempo. Un mes del banco tardó unos 470 s con las dos estrategias. Con 3 semillas, son unos 835 s de 900, siempre que el pipeline guarde las columnas de cada mes y no tenga que recalcular las de los 4 meses de entrenamiento.

## Segunda fase: el refresco dentro del pipeline

**Qué hace.** Cuando entra el mes t, el pipeline entrena MAIN con los meses t−5 a t−2 y su clase, que sale de qué clientes siguen en los dos meses siguientes. Usa 3 semillas, la misma receta y los mismos hiperparámetros. MAIN puntúa el mes con ese paquete. Las columnas de cada mes no se recalculan: el pipeline las guarda mientras puntúa MAIN (unos 0,9 GB por mes) y borra las que ya no entran en ninguna ventana.

**Respaldo.** El entrenamiento corre en un proceso aparte, con un tope de 450 s. Si falla o no termina a tiempo, MAIN puntúa con el paquete refrescado más reciente, y si no hay ninguno, con el estático. El mes nunca se frena. El paso queda registrado como `04_REFRESCO`, con el paquete usado y el motivo, y el dashboard de Data Science lo muestra en la tabla de calidad.

**Cambios en el código:**
- `src/churn_pipeline/refresh.py` (nuevo): clase, columnas guardadas, entrenamiento, paquete y respaldo;
- `releases.py`: acepta paquetes del refresco con clase hasta t−2 del mes que puntúan;
- `scoring.py`: entrega las columnas que puntúa para guardarlas (los puntajes no cambian);
- `workflow.py`: el paso del refresco antes de puntuar;
- `cli.py`: la orden `guardar-columnas`;
- `config/e2e_trial.json`: el bloque `refresh`;
- `duckdb_tests/test_refresh.py`: 10 pruebas nuevas.

**Cómo se pone en marcha.** Después de cargar la historia y antes del primer mes, se guardan una vez las columnas de los meses que van a entrar en alguna ventana:
```bash
.venv/bin/python -m churn_pipeline guardar-columnas 201908 201909 201910 201911 201912 --root <runtime> --config config/e2e_trial.json
```
En un runtime donde ya se procesaron meses con el pipeline anterior, hay que guardar también esos meses (por ejemplo, 202002 a 202006 antes de procesar 202007). Si no, el refresco usa el respaldo.

**Verificación en el banco** (VM `c2d-highmem-8`; `resultados/fase_b.json`):

| Mes | Paquete del refresco | Modelos iguales a la primera fase | Ganancia (M) | Segundos del mes | Refresco (s) |
| --- | --- | --- | ---: | ---: | ---: |
| 201908 | entrenado con 201903–06 | 3 de 3 | 215,05 | 830 (en serie) | 384 |
| 201909 | entrenado con 201904–07 | 3 de 3 | 268,95 | 832 (en serie) | 382 |
| 201910 | entrenado con 201905–08 | 3 de 3 | 300,85 | 626 (en paralelo, como producción) | 369 |

- El pipeline reproduce exactamente la primera fase: los mismos archivos de modelo y la misma ganancia.
- Cada mes entra en 900 s. En paralelo, como en producción, quedan 274 s libres. En el banco, la comparación usa las columnas de MAIN; en producción, el modelo de Clara es más liviano.
- Tiempo del refresco: 0,4 s para leer las columnas, 14 s para armar el dataset y 117 a 123 s por semilla.
- Guardar las columnas de un mes de historia tarda unos 64 s; las del mes que se puntúa, unos 5,5 s.
- Pruebas del repo: 257 en verde en la Mac. En la VM pasaron todas menos 9, que se saltearon porque `scikit-learn` (la imputación) no estaba instalado.

**Lo que no está medido:**
- el modelo de Clara junto con el refresco, en paralelo, en la máquina de la clase (va en el ensayo completo);
- si el paquete refrescado del mes anterior rinde más que el estático (el respaldo);
- los meses rotos dentro de la ventana (202006, 202007).

