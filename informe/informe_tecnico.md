# Informe técnico — Pipeline mensual de bajas (competencia 2)

**Materia:** Data Mining en Economía y Finanzas, UBA, comisión de los lunes.
**Grupo:** Tomás Henseler, Clara M. Rodríguez, Ezequiel Abregú. **Tutor:** Alejandro Bolaños.
**Repositorio:** `thenseler-gmail/dmeyf2026`, rama `tp3-pipeline`.
**Estado del registro:** 2026-12-08. Etapas 01 a 30 cerradas.

## Estado

- El pipeline corre en la rama `tp3-pipeline`. Un solo reloj cuida el mes: termina siempre dentro de 900 s, con lista y reporte (etapa 24).
- Sin demoras, el 202007 sintético tarda 628,4 s en una VM `c2d-highmem-8`. Con demoras forzadas, el peor mes tardó 890,9 s (sección 7).
- En el escenario roto del banco de 2019, la guardia sube la ganancia de la oficial de 226,78 a 252,08 M por mes (sección 6.3).
- Un archivo con clientes de menos ya no llena de bajas falsas el reentrenamiento (etapa 30, sección 5.5).
- La alternativa es un modelo distinto: aprende con columnas rotas a propósito. Empata con la comparación anterior (+0,55 M por mes).
- **Fuentes:** cada número cita su archivo en este repositorio: el `README.md` de cada experimento, `config/exploracion.json` o `experimentos/NN_<nombre>/resultados/*.json`. Las figuras salen de esos archivos con los scripts de `informe/scripts/`.
- **Pendiente — ensayo final:** 202001–06 desde cero sobre `bc04573`, más el 202007 sintético y un 202007 con el reentrenamiento demorado. El verificador lo revisa en una sesión nueva. De ahí salen los tiempos por mes, la etapa 30 en la VM y las suites completas con las etapas 24 y 30 juntas. `[COMPLETAR]`

## Parte I · Para el oral

Esta parte se lee en unos diez minutos. Sigue el orden en que conviene contar el trabajo. Cada tabla dice dónde está el detalle, en la parte II. Los términos se explican donde aparecen; la lista completa está en el anexo de términos.

### I.1 El problema y la nota

Cada mes llega un CSV con todos los clientes del banco y 152 columnas, sin la clase. En menos de 15 minutos (900 s), el pipeline entrega la lista de 4.500 clientes que reciben el **estímulo**, una oferta para que no se vayan. También actualiza un reporte acumulativo.

**La cuenta del dinero.** Un cliente que se va en dos meses (`BAJA+2`) y recibe el estímulo gana 1.072.500 $. Cualquier otro cliente con estímulo cuesta 27.500 $. Un acierto paga 39 errores. Por eso conviene enviar el estímulo a todo cliente con una probabilidad de `BAJA+2` de 2,5 % o más: es el **punto de equilibrio**.

**Lo que hace difícil la clase:**

- 202007, 202008 y 202009 llegan rotos a propósito: columnas en cero, media columna vacía, valores mezclados entre clientes, ruido y cambios de escala.
- **MAIN**, el modelo del grupo, aprendió con 2019. En clase puntúa con 9 a 11 meses de atraso, con la pandemia en el medio.
- Un mes sin lista pierde unos 250 M (M = millones de pesos).

**Los cuatro criterios de la nota y la respuesta del grupo:**

| Criterio | Qué evalúa | Respuesta del grupo | Detalle |
|--------------------|----------------------|----------------------------------------------------|---------|
| Calidad de los scores | Curvas de ganancia y estabilidad | MAIN se entrena otra vez cada mes: +8,07 M por mes. El corte fijo de 4.500 envíos cae en la zona plana de la curva (3.000 a 6.000) | 2.4, 6.1 |
| Exploración | Originalidad y justificación | Dos estrategias opuestas: la oficial repara el dato; la alternativa aprende a vivir sin él. 30 etapas, cada una con su veredicto, también las que perdieron | 5, 6.2 |
| Medición | Reporte y métricas, sin fuga de información | Cada decisión sale de una simulación de producción con 2019 (el banco), con su intervalo del 95 %. Un tablero con dos páginas: Negocio y Mantenimiento | 4, 9 |
| Industrialización | Proceso claro, partes reemplazables, todo el equipo lo opera | Un solo reloj de 900 s, dos tareas en paralelo, una cadena de respaldo y 370 pruebas automáticas | 2, 7, 8 |

### I.2 Las dos estrategias y cuándo se usa cada una

El tutor pidió dos estrategias que no se parezcan. Las dos responden al mismo problema, un mes roto, desde lados opuestos:

| | Oficial | Alternativa (`modelo_roturas`) |
|----------------|-----------------------------------------|-----------------------------------------|
| Idea | Arreglar el dato | Aprender a vivir sin el dato |
| Ante una columna rota | La **guardia** la detecta y pone a cada cliente su último valor sano | Usa un modelo que vio columnas rotas al entrenar y no depende de una sola |
| Modelo | MAIN, entrenado otra vez cada mes con los 4 meses más recientes con clase ya conocida (t−5 a t−2), 3 semillas | Fijo: entrenado una vez con 201903–201910, 3 semillas, los hiperparámetros de MAIN |
| Qué decide | La lista de envíos | Nada: se compara en el reporte y es el último respaldo |
| Tiempo en el mes | 566 s: entrena y después puntúa | 20,3 s: solo puntúa, en paralelo con el reentrenamiento |
| Evidencia en el banco | Reentrenar: +8,07 M por mes. La guardia sube el escenario roto de 226,78 a 252,08 M por mes | +0,55 M por mes [−2,45 ; 3,55]: un empate. Puntúa la misma tabla ya reparada, y la guardia ya arregla casi todo |

El detalle está en la sección 5.

**Cuándo publica cada una.** La regla se escribió antes de medir (etapas 19 y 23). La oficial publica siempre. Si algo falla, entra el escalón siguiente de una cadena fija. Son tres modelos para dos estrategias: MAIN reentrenado, MAIN fijo y `modelo_roturas`.

![Figura 7. La cadena de respaldo](figuras/07_cadena_respaldo.png)

**Por qué no cambiar de modelo cuando el mes viene roto:** se midió en la etapa 19. Con la guardia, pasar a la comparación perdía 8,80 M en 201910.

### I.3 La evidencia: el banco de 2019

**Por qué existe.** La consigna obliga a decidir solo con 2019, y la clase de 2019 se conoce hasta 201910. Casi nada de lo que se decidió es otro modelo. Reentrenar, reparar columnas, la cadena y el reloj existen solo dentro del pipeline, mes a mes. Por eso el **banco** simula producción: le pasa al pipeline real 201908, 201909 y 201910 como meses nuevos, de a uno. Su modelo se entrena una vez con 201903–06 y envejece, como en clase (sección 4.1).

**La regla de merge.** Un cambio entra a `tp3-pipeline`, la rama de producción, si cumple tres condiciones: gana más dinero esperado que lo vigente, el mes sigue debajo de 900 s y pasan las pruebas. La ganancia esperada combina un escenario con columnas rotas a propósito (75 %) y el limpio (25 %). El peso se fijó antes de medir (secciones 4.2 y 4.3).

![Figura 5. Cuánto cuestan los meses rotos y cuánto recupera la guardia](figuras/05_meses_rotos_guardia.png)

Sin defensa, los meses rotos costaban 34,83 M por mes. Con las tres reparaciones de la guardia, la distancia entre roto y limpio baja a 9,17 M.

**Qué se probó y qué dio** (banco de 2019, M por mes, contra lo vigente en cada etapa):

| Etapa | Cambio | M | Intervalo 95 % | Decisión | Lección |
|------|-------------------|------:|----------------|----------|-------------------------|
| 03 | Reentrenar MAIN cada mes | +8,07 | [2,77 ; 13,56] | mergeada | Gana cuando la ventana avanza: +16,50 M en 201909 y +8,80 M en 201910 |
| 05 | Costo de los meses rotos, sin defensa | −34,83 | [−44,59 ; −25,86] | medición | Es lo que está en juego. Casi todo se pierde al puntuar |
| 09 | Reparar las columnas en cero | +6,33 | [1,79 ; 10,87] | mergeada | Un cero en todos los clientes parece abandono |
| 21 | Reparar la columna que se movió sola en su familia | +11,46 | [4,93 ; 17,99] | mergeada | +15,77 M en el roto; −1,47 M en el limpio, por el aguinaldo |
| 26 | Límite de antigüedad del valor de reemplazo | +1,10 | [−0,53 ; 2,73] | mergeada | La columna no queda congelada en un valor viejo |
| 27 | Alternativa: modelo con columnas rotas | +0,55 | [−2,45 ; 3,55] | alternativa | Distinta de la oficial, sin costo de tiempo |
| 10 | Ver las columnas que ya eran casi todo ceros | −1,93 | [−4,56 ; 0,70] | no se adopta | La señal funciona, pero reparar esa columna no paga |
| 11 | Llenar la media columna vacía | 0,00 | [−3,18 ; 3,18] | no se adopta | Se estimulan las mismas bajas: el modelo ya tolera los vacíos |
| 13 | Promediar los puntajes de los dos modelos | −0,27 | [−3,88 ; 3,62] | no se adopta | Con los datos reparados, la oficial ya es mejor |
| 17 | Enviar si la probabilidad calibrada pasa 2,5 % | −7,99 | [−14,11 ; −2,15] | no se adopta | La calibración de un mes no sirve para el siguiente |
| 18 | Reordenar con un modelo `BAJA+2` contra `BAJA+1` | −0,46 | [−4,40 ; 3,74] | no se adopta | Entran clientes que no se iban a ir |
| 19 | Cambiar de modelo según una regla | −0,73 | — | no se adopta | Con la guardia, la oficial sigue siendo mejor |

Desde la etapa 09, el número es la ganancia esperada (75 % roto, 25 % limpio). La lista completa, con las etapas que no miden dinero, está en la sección 6.2.

### I.4 Los 15 minutos

**El mes en seis bloques** (sección 2.2):

- **1 Recepción e ingesta y 2 Guardia e imputación** (0 a 38 s): huella del archivo, saneado, carga en la base, guardia e imputación.
- **3a Reentrenamiento y 3b Features SQL, a la vez**, desde el segundo 38. 3a reentrena MAIN (566 s). 3b arma las 1.653 columnas, deja una lista provisoria a los 431 s y puntúa la alternativa.
- **4 Scoring oficial y envíos:** la cadena de respaldo elige el modelo y se publican los 4.500 envíos.
- **5 Cierre:** se evalúa la campaña de t−2, cuya clase ya se conoce. Se arma el tablero y se escriben el recibo y la marca de mes terminado.

**Un solo reloj** (etapa 24). Arranca con `procesar` y reserva los últimos 90 s para cerrar. Si un paso se demora, el reloj lo recorta. El mes publica igual lista y reporte, con un aviso.

- Un mes normal tarda 628,4 s y deja 271,6 s de margen (VM `c2d-highmem-8`, 202007 sintético).
- Con cuatro demoras forzadas, el mes terminó entre 815,3 y 890,9 s.

![Figura 11. Etapa 24: el mes termina dentro de 900 s aunque algo se demore](figuras/11_etapa24_demoras.png)

### I.5 Lo que sí afirmamos y lo que no

| Lo que sí afirmamos, con evidencia | Lo que no podemos afirmar |
|----------------------------------------------|----------------------------------------------|
| Reentrenar cada mes gana +8,07 M por mes, con un intervalo que no toca el cero | Que valga lo mismo en 2020: el banco tiene 3 meses, sin pandemia, y su modelo envejece 2 a 4 meses, no 9 a 11 |
| La guardia sube el escenario roto de 226,78 a 252,08 M por mes | Que la guardia vea todo: casi no detecta los cambios suaves de escala, y en un mes sano la regla de familias pierde 1,47 M |
| MAIN completo gana +9,00 M por mes contra el modelo base (Experimentos Colaborativos) | Cuánto aporta cada pieza de MAIN: se decidió con meses ya mirados |
| El mes termina dentro de 900 s aun con cuatro demoras forzadas | Que 4.500 envíos sea el mejor corte: es el centro de la zona plana, y el mejor corte cambia cada mes |
| Cada regla se fijó antes de medir, y ninguna decisión usa clase posterior a 201910 (sección 3) | Que reentrenar gane igual sin las 90 columnas de toda la historia: sin ellas gana +1,47 M |
| La alternativa no le cuesta tiempo ni dinero al mes | Que 5 roturas por mes sea la mejor cantidad para la alternativa: no se probaron otras |

### I.6 Las preguntas más probables

| Pregunta | Respuesta corta | Detalle |
|------------------------------|----------------------------------------------------|--------|
| ¿`probabilidad` es una probabilidad? | No: es el puntaje de MAIN y sirve para ordenar. Calibrarlo perdió 7,99 M por mes | 11.1 |
| ¿Por qué 4.500 envíos fijos? | La curva es plana entre 3.000 y 6.000, y el mejor corte cambia cada mes | 11.1 |
| ¿Por qué no cambian de modelo con un mes roto? | Pierde dinero: −8,80 M en 201910 (etapa 19) | 11.2 |
| ¿La guardia puede dañar un mes sano? | Sí, un poco: −1,47 M en el limpio, contra +15,77 M en el roto | 11.2 |
| ¿De dónde sale el 75/25? | Se fijó antes de medir: la cátedra avisó que los meses vienen rotos, pero las roturas del banco son una suposición | 11.3 |
| ¿Qué pasa si el reentrenamiento no termina? | El reloj lo corta y publica el reentrenado del mes anterior, que ya es la lista provisoria | 11.4 |
| ¿Cómo se lee el tablero? | Negocio: cuánto ganó cada estrategia, con dos meses de atraso. Mantenimiento: qué pasó en cada paso del mes, sus avisos y la exploración | 9 |

---

## Parte II · Detalle técnico

Las secciones siguen el mapa del pipeline. Cada una cita su fuente en el repositorio.

## 1. El problema y la consigna

### 1.1 Qué pide la consigna

Fuente: `docs/CONSIGNA.md`.

- Las estrategias y los modelos se definen solo con 201901–201912. El último mes con clase es 201910.
- El pipeline puede reentrenar cada mes, dentro del límite de tiempo.
- **Entrada:** `input/<yyyymm>.csv`, separador coma, con encabezado y sin clase. Cada archivo se procesa una vez.
- **Salida:** `output/churn_<yyyymm>.csv` con `numero_de_cliente`, `probabilidad` y `enviar`. La columna `probabilidad` es el puntaje de la oficial, sin calibrar (`campaign.py`). El release de MAIN lo declara en `training.json`: `weighted_binary_score_not_calibrated_baja2_probability`.
- **Al menos dos estrategias.** Una sola recomendación por cliente. Las demás se comparan en el reporte.
- **15 minutos** desde que se copia el archivo hasta que están la salida y el reporte.
- **Reporte acumulativo** para negocio y para Data Science.
- En clase entran 202007, 202008 y 202009, de a uno, modificados a propósito.

### 1.2 Cómo se evalúa

El 40 % de la nota de la competencia sale de cuatro criterios. Un criterio fuerte compensa uno flojo.

| Criterio | Qué mira | Dónde responde este informe |
|---|---|---|
| Calidad de los scores | Curvas de ganancia y estabilidad | Secciones 6.1 y 6.4 |
| Exploración | Originalidad y justificación | Secciones 5 y 6.2 |
| Medición | Calidad del reporte y de sus métricas | Secciones 4.3 y 9 |
| Industrialización | Proceso claro, partes reemplazables, todo el equipo lo opera | Secciones 2, 7 y 8 |

### 1.3 Respuestas del tutor (2026-12-07)

Fuente: la consulta al tutor del 2026-12-07.

1. Las dos estrategias **no tienen que ser parecidas**. Hay que mostrar que se exploró el problema.
2. **Cuándo se usa cada estrategia lo decide el grupo.** Es una pregunta del oral.
3. Las columnas rotas se reparan **dentro de los 15 minutos** y solo con el código del pipeline.
4. **Se mide el tiempo total del mes.**

Cada respuesta cambió el plan. La 1 llevó a la etapa 27. La 2 está en la cadena de respaldo (sección 5.4). La 3 está en la guardia. La 4 llevó a las etapas 22, 23 y 24.

---

## 2. El mapa completo

![Figura 1. El mapa completo del pipeline del grupo](figuras/01_mapa_completo.png)

La figura 1 sigue el mapa de la presentación de la cátedra ("El mapa completo"). Tiene las mismas cuatro zonas:

- **A la izquierda, los datos guardados.** Una base DuckDB (`state/churn.duckdb`) guarda la historia cruda, las columnas armadas, los puntajes, las campañas y la evaluación.
- **Arriba, el entrenamiento.** Corre fuera del mes, solo con 2019, en horas de VM.
- **Abajo, la producción.** Corre un mes por vez, en menos de 900 s.
- **A la derecha, lo que sale.** El CSV para marketing, el tablero y el marcador `.ready.json` ("mes terminado").

Un borde grueso con una etiqueta indica una pieza que agregó el grupo. La etiqueta da el número de etapa. En el PDF, la figura va sola en una página apaisada.

**Colores y nombres dentro de la producción:**

- El verde es lo común del mes.
- El violeta es 3a, el reentrenamiento. El frambuesa es 3b, Features SQL. Son los dos procesos que corren a la vez.
- La esquina izquierda de cada caja dice su bloque del mes (sección 2.2).
- Los títulos de las cajas usan los nombres del tablero.

### 2.1 Entrenamiento (antes de la clase, fuera del mes)

| Pieza | Qué hace | Archivo | Etapa |
|----------------|----------------------------------|----------------------------------------|----------|
| Rangos y familias de la guardia | Guarda el rango normal de cada columna, según la distancia entre meses. Agrupa las columnas en 19 familias | `config/guard_ranges.csv`, `config/guard_families.json` | 06, 07, 21 |
| MAIN | El modelo de Experimentos Colaborativos, entrenado con 201903–201910 | `artifacts/models/releases/main-opt27-2019-rearmado-v1/` | Exp. Colab., 16 |
| `modelo_roturas` | El modelo de la alternativa | `artifacts/models/releases/roturas-estatico-201903-10-v1/` | 27 |
| Banco de 2019 | Simula producción en 201908–10 con el pipeline real | `experimentos/01_banco_2019/` | 01, 04 |
| Veredicto | Aplica la regla de merge | `experimentos/NN_*/README.md` | 05 a 30 |

Los modelos de producción están en git, con su manifiesto y su huella (etapa 20). Un clon nuevo los verifica sin entrenar nada.

### 2.2 Producción: un mes, en orden

Fuente: `src/churn_pipeline/workflow.py` (`process_month`).

**Las seis etapas mayores del mes.** El mes tiene seis bloques. Los pasos llevan los nombres del tablero (sección 9.3). En la figura 1, la esquina izquierda de cada caja dice su bloque.

- **1 Recepción e ingesta.** El pipeline registra el archivo, lo valida y lo carga en la base de una sola vez. Un archivo ya publicado no se procesa otra vez.
- **2 Guardia e imputación.** La guardia compara cada columna con el último mes sano. Repara una rotura aislada. Solo avisa cuando se mueve toda una familia de columnas, porque puede ser un cambio real. Los vacíos quedan como vacíos.
- **3a Reentrenamiento y 3b Features SQL, a la vez.** Un proceso reentrena MAIN (3a). Otro arma las columnas del mes, escribe una lista provisoria y puntúa la alternativa (3b). Así ninguna tarea espera a la otra.
- **4 Scoring oficial y envíos.** La oficial puntúa con el primer modelo de la cadena de respaldo que entra en el tiempo. La lista de 4.500 envíos se publica apenas está.
- **5 Cierre.** Con la lista ya publicada, el pipeline evalúa la campaña de t−2, arma el tablero y escribe el recibo y el marcador `.ready.json`.

| Bloque | Pasos del tablero | Qué deja hecho |
|------------------|------------------------------------------|------------------------------------------|
| 1 Recepción e ingesta | 01 Recepción, 02 Validación raw, 03 Ingesta | El mes en la base. Si el CSV llegó con formato roto, una copia saneada |
| 2 Guardia e imputación | `03A_GUARDIA`, 03B Imputación | Las columnas rotas, reparadas con el último valor sano. Los vacíos, sin tocar |
| 3a Reentrenamiento | `04_REFRESCO` | MAIN entrenado otra vez con t−5 a t−2 |
| 3b Features SQL | 04 Features SQL, 05 Validación matriz, `06P_PROVISORIO`, 06 Scoring de la alternativa | Las 1.653 columnas del mes, la lista provisoria en `output/` y el puntaje de la alternativa |
| 4 Scoring oficial y envíos | 06 Scoring de MAIN, 07 Persistir scores, 08 Estrategia de envío | La lista oficial de 4.500 envíos en `output/churn_<mes>.csv` |
| 5 Cierre | EVAL Evaluación t+2, 09 CSV y reportes, PUB Publicación, `09C_CIERRE` | La ganancia de la campaña de t−2, el tablero, el recibo y `churn_<mes>.ready.json` |

**Cómo leer los nombres:**

- **3a y 3b van en minúscula**, para no confundirlos con los pasos 03A (guardia) y 03B (imputación).
- **Los pasos con guion bajo** (`03A_GUARDIA`, `04_REFRESCO`, `06P_PROVISORIO`, `09C_CIERRE`) no tienen casilla en el diagrama del tablero. Aparecen con ese código en «Estado de los nodos» (sección 9.3).
- **«EVAL Evaluación t+2» evalúa la campaña de t−2.** El tablero mira desde el mes de la campaña, cuya clase se conoce dos meses después. El informe mira desde el mes que entra.
- **La cadena de respaldo** está dentro de 06 Scoring de MAIN (sección 5.4). En este informe, «cascada» nombra otra cosa: el detector de la etapa 07.

El reloj del mes arranca con `procesar`, antes de la recepción. El límite es de 900 s, y los últimos 90 s quedan para el cierre (etapa 24).

| Bloque | Paso del tablero | Qué hace | Si falla |
|------|------------------------|----------------------------------------|----------------------------------|
| 1 | 01 Recepción | Calcula la huella sha256 del archivo, guarda una copia del original por intento y toma un bloqueo exclusivo | Archivo ya publicado: devuelve la publicación anterior, sin recalcular. Otro archivo para el mes u otro proceso activo: se detiene (sección 8.4) |
| 1 | 02 Validación raw | Revisa columnas, tipos y mes contra el contrato. Un CSV con formato roto se carga como copia saneada. Una fila cortada con el cliente legible se conserva (etapas 25 y 30) | Si no se puede sanear, se detiene (`INVALID`) |
| 1 | 03 Ingesta | Carga el mes en DuckDB en una sola transacción. Repetirla no duplica filas | Revierte la transacción y se detiene |
| 2 | `03A_GUARDIA` (guardia) | Detecta columnas rotas con cinco señales y las repara con el último valor sano del cliente (sección 5.2) | Sigue con el mes como llegó, con un aviso |
| 2 | 03B Imputación | Deja los vacíos: LightGBM los trata como dato ausente. La imputación está apagada | — |
| 3a | `04_REFRESCO` (reentrenamiento), a la vez que 3b | Entrena MAIN con t−5 a t−2 y 3 semillas, en un proceso aparte. Controla la tasa de positivos de cada mes (etapa 30). Corre hasta el cierre | El reloj lo corta (`REFRESH_CUT_MONTH_TIME`) o falla: la cadena baja al escalón siguiente |
| 3b | 04 Features SQL, 05 Validación matriz, `06P_PROVISORIO` y 06 Scoring de la alternativa, a la vez que 3a | En otro proceso, con prioridad de cómputo más baja (`nice 10`) y 2 hilos (sección 7.1), arma las 1.653 columnas una vez y las valida (05). Con esa tabla escribe el provisorio en `output/` (06P). Después puntúa la alternativa (06) | Sin tabla, la oficial arma sus propias columnas si entran antes del cierre (unos 300 s). Si la alternativa no termina, el mes sigue sin ella (`COMPARISON_SKIPPED_NO_TIME`) |
| 4 | 06 Scoring de MAIN | Prueba la cadena de respaldo (sección 5.4): reentrenado del mes, del mes anterior, MAIN fijo y alternativa. Cada escalón entra solo si termina antes del cierre | Si ningún escalón puntúa, el mes falla. En `output/` queda la mejor lista ya escrita |
| 4 | 07 Persistir scores y 08 Estrategia de envío | Guarda los puntajes en una transacción, sin pisar lotes anteriores. Marca los 4.500 de mayor puntaje; los empates se resuelven por `numero_de_cliente` | Revierte la transacción; el mes falla y queda el provisorio |
| 4 | Publicación de la lista (sin casilla) | Copia la lista oficial a `output/churn_<mes>.csv`. Desde acá, marketing ya tiene su lista | — |
| 5 | EVAL Evaluación t+2 | Calcula la ganancia y la AUC de la campaña de t−2, cuya clase ya se conoce | — |
| 5 | 09 CSV y reportes | Arma el tablero: las páginas Negocio y Mantenimiento (sección 9). Quarto usa lo que queda del mes | Sin tiempo o con error de Quarto: las mismas vistas sin diseño, en tres páginas (`PRESENTATION_PLAIN_PAGES`) |
| 5 | `09C_CIERRE` y PUB Publicación | Escribe el recibo con la huella de cada archivo, publica el tablero y deja `churn_<mes>.ready.json` | Mes de más de 900 s: publica igual, con `MONTH_OVER_TIME` |

Mientras el mes corre, `output/churn_<mes>.provisorio.json` dice qué lista hay en `output/`: la provisoria, la oficial sin verificar o la que quedó si el mes falló.

**Dónde está cada paso en el código.** Las rutas son desde `src/churn_pipeline/`. Entre paréntesis va la función o la clase principal.

| Bloque | Paso | Código | Etapa |
|------|------------------------|------------------------------------------------|----------|
| 1 | 01 Recepción | `reception/service.py` (`Reception.session`) | — |
| 1 | 02 Validación raw y saneado | `pipeline.py` (`validate_received`), `validation/sanitize.py` (`sanitize_csv`, `kept_client`) | 25, 30 |
| 1 | 03 Ingesta | `ingestion/duckdb.py` (`DuckDBIngestor.load`) | — |
| 2 | `03A_GUARDIA` | `guard.py` (`run_guard`) | 09, 12, 21, 26 |
| 2 | 03B Imputación | `preprocessing.py` (`preserve_missing`) | — |
| 3a | `04_REFRESCO` | `refresh.py` (`run_refresh`, `train_package`, `check_labels`) | 03, 22, 24, 30 |
| 3b | 04 Features SQL y 05 Validación matriz | `workflow.py` (`build_worker`), `features/duckdb.py` (`DuckDBFeatureReader`), `sql/duckdb/008_features_paq_main.sql`, `scoring.py` (`build_matrix`) | 22 |
| 3b | `06P_PROVISORIO` | `workflow.py` (`write_provisional`) | 23 |
| 3b | 06 Scoring de la alternativa | `workflow.py` (`score_columns`), `scoring.py` (`NativeEnsemble`) | 27 |
| 4 | 06 Scoring de MAIN, con la cadena | `workflow.py` (`official_with_backup`), `refresh.py` (`latest_refresh`) | 23, 24 |
| 4 | 07 Persistir scores y 08 Estrategia de envío | `score_store.py` (`ScoreStore`), `campaign.py` (`CampaignStore`) | — |
| 4 | Publicación de la lista | `workflow.py` (`publish_list`) | 23 |
| 5 | EVAL Evaluación t+2 | `evaluation.py` (`evaluate_matured`) | — |
| 5 | 09 CSV y reportes | `dashboard_interactive.py` (`render`), `workflow.py` (`presentation_or_plain`) | 24, 28, 29 |
| 5 | `09C_CIERRE` y PUB Publicación | `workflow.py` (`closing_report`), `dashboard_publication.py` (`publish_web`) | 24 |

El paso entero lo coordina `workflow.py` (`process_month`). Los pasos sin etapa vienen del pipeline inicial del repositorio.

### 2.3 Las cinco preguntas de la cátedra

La presentación de la cátedra cierra con cinco preguntas. Estas son las respuestas del pipeline.

| Pregunta | Respuesta |
|---|---|
| **1. ¿Dónde se guarda la historia?** | En una sola base DuckDB que crece mes a mes. Guarda el crudo y, además, las columnas armadas de los meses que entran en la ventana del reentrenamiento. Así el mes nuevo no recalcula el pasado |
| **2. ¿Cómo se construyen las columnas?** | Con el mismo SQL versionado en entrenamiento y en producción (`sql/duckdb/`). La etapa 16 comprobó que el modelo rearmado da los mismos puntajes byte a byte |
| **3. ¿Qué se hace en el entrenamiento?** | Todo lo caro: las columnas de MAIN, sus hiperparámetros, los rangos de la guardia y el modelo de la alternativa. Todo con 2019 |
| **4. ¿Qué se hace en producción?** | Reparar el mes, reentrenar MAIN con la clase ya conocida y puntuar dos modelos. No se cambian hiperparámetros ni columnas |
| **5. ¿Qué muestra el reporte?** | Ganancia por mes cuando se conoce la clase (dos meses después), comparación de las dos estrategias, alertas de datos y la exploración (sección 9) |

### 2.4 El modelo MAIN: cómo se construyó

Fuentes: cómo está armado, en `artifacts/models/releases/main-opt27-2019-rearmado-v1/training.json`. Las cifras de ganancia, fuera de este repositorio: el informe de Experimentos Colaborativos (`feature_historico`) y, para los hiperparámetros, la rama `feat/optuna-paq-p3` de ese repositorio (`resultados/optuna/`).

**Cómo está armado.** MAIN es un LightGBM con 1.653 columnas, armadas con el mismo SQL en entrenamiento y en producción. Todas salen de las 152 columnas del archivo:

| Bloque | Qué agrega | Columnas |
|--------|------------------------------------------------------------|---------:|
| AC | Las 152 columnas del mes, con su valor de 1 y 2 meses antes y su diferencia con cada uno | 760 |
| CURADA | Para las 30 variables de más peso: el mes contra su promedio de 3 meses, la distancia a lo normal del cliente, la caída desde su máximo y su puesto en el mes | 120 |
| ACH_V | Cuánto saltan los valores del cliente de un mes a otro | 60 |
| ACH_Q | Si los 2 últimos meses se separan de los 2 anteriores | 90 |
| ACH_T | Cuánto se aleja el cliente de toda su historia | 90 |
| ACH_Z | Cómo cambió el cliente comparado con los demás del mes | 60 |
| MVH | Las tarjetas Visa y Master combinadas, con su historia | 215 |
| R | Cuánto cambió cada monto contra 1 y 2 meses antes, en una escala de −1 a 1 | 258 |

Los meses rotos de 2019 (201904, 201905, 201907 y 201910) pasan a vacío antes de armar la historia.

**Las 30 curadas y las 30 que más pesan.** El informe nombra dos listas distintas. Comparten 22 variables.

- **Las 30 curadas** forman el bloque CURADA (`config/features_paq_main.json`, campo `curated`). Se eligieron en Experimentos Colaborativos, antes de que existiera MAIN, con el ranking de importancia del modelo base y filas de 201903–06. Solo entraron los 129 montos y conteos del archivo: los estados y las fechas, no.
- **Las 30 o 60 que más pesan en MAIN** (`experimentos/04_meses_rotos/resultados/importancia_variables.csv`). Con ellas se sortean las columnas que se rompen: las 30 primeras en el escenario roto del banco (etapa 04) y las 60 primeras al entrenar la alternativa (etapa 27).

**Cómo se mide el peso.** Cada corte de un árbol mejora el modelo en una cantidad: la ganancia del corte. Se suma la ganancia de los cortes de los 20 modelos de MAIN que se entrenaron para el banco, con 201903–06. Después se agrupa por variable del archivo: todas las columnas que salen de `mcaja_ahorro` suman en `mcaja_ahorro`. La tabla da el peso en % del total. El peso sale del modelo del banco y no del de producción. Así, la elección de qué romper no usa meses que el banco todavía no conoce.

| # | Variable | % | Curada | # | Variable | % | Curada |
|-|-----------------------|----:|-------|-|-----------------------|----:|-------|
| 1 | ctrx\_quarter | 13,79 | sí | 16 | Visa\_mpagominimo | 2,13 | sí |
| 2 | mcaja\_ahorro | 12,43 | sí | 17 | Visa\_msaldopesos | 1,78 | sí |
| 3 | Visa\_mpagospesos | 5,36 | sí | 18 | cpayroll\_trx | 1,65 | sí |
| 4 | Visa\_status | 5,00 | **no** | 19 | Visa\_msaldototal | 1,59 | sí |
| 5 | Master\_status | 4,81 | **no** | 20 | mpasivos\_margen | 1,54 | sí |
| 6 | Visa\_Finiciomora | 4,27 | **no** | 21 | cproductos | 1,51 | sí |
| 7 | mprestamos\_personales | 4,25 | sí | 22 | mrentabilidad\_annual | 1,43 | sí |
| 8 | mcuenta\_corriente | 4,01 | sí | 23 | mactivos\_margen | 1,40 | sí |
| 9 | mcuentas\_saldo | 3,85 | sí | 24 | Visa\_mfinanciacion\_limite | 1,22 | sí |
| 10 | Master\_mpagospesos | 3,63 | sí | 25 | mrentabilidad | 1,21 | sí |
| 11 | ctarjeta\_visa\_transacciones | 3,04 | sí | 26 | mcomisiones | 1,15 | sí |
| 12 | cdescubierto\_preacordado | 2,95 | **no** | 27 | Master\_msaldopesos | 1,12 | **no** |
| 13 | Master\_Finiciomora | 2,92 | **no** | 28 | Master\_mpagominimo | 1,10 | **no** |
| 14 | mtarjeta\_visa\_consumo | 2,58 | sí | 29 | Visa\_cconsumos | 1,06 | sí |
| 15 | mpayroll | 2,19 | sí | 30 | Master\_msaldototal | 0,92 | **no** |

Las 8 curadas fuera del top 30, con su puesto: mautoservicio (31), mcomisiones\_mantenimiento (32), mttarjeta\_visa\_debitos\_automaticos (34), mcuenta\_debitos\_automaticos (35), ctarjeta\_visa (40), ccaja\_ahorro (42), ccaja\_seguridad (50) y cprestamos\_personales (64).

- **Los pesos suman 115,9 %, no 100 %.** Algunas columnas combinan Visa y Master, y su peso cuenta en las dos variables. Normalizado, el top 30 tiene el 82,8 % del peso y el top 60, el 95,7 %.
- **Por qué difieren las listas.** Tres de las 6 variables que más pesan en MAIN son estados o fechas de las tarjetas (`Visa_status`, `Master_status` y `Visa_Finiciomora`, la fecha en que empezó la mora). Las curadas no podían incluirlas. Además, las curadas salieron del modelo base y no de MAIN: por eso el orden cambia.

**Cómo aprende.**

- Clase: `BAJA+1` y `BAJA+2` son positivos. Los `BAJA+2` tienen peso 3.
- Entrenamiento: 201903–201910, 1.037.551 filas. 201901–02 y 201911–12 dan solo historia.
- 20 semillas. El puntaje es el promedio de los 20 modelos.
- Hiperparámetros (prueba 27 de Optuna): 113 hojas, 1.852 clientes por hoja como mínimo, tasa de aprendizaje 0,0139, 30 % de las columnas y 76 % de las filas por árbol, 451 árboles, 31 intervalos por columna.

**De dónde sale cada pieza** (banco temporal de Experimentos Colaborativos: 201906–10, 5 semillas, ganancia media entre 3.000 y 6.000 envíos, salvo donde se indica):

| Paso | M por mes | Intervalo 95 % |
|------------------------------------------|---------:|----------------|
| Lags y diferencias de 1 y 2 meses, contra el mes solo (banco de pruebas por clientes, 201903–08) | +16,94 | 12,47 a 21,63 |
| Historia curada (CURADA) | +4,09 | 1,03 a 7,15 |
| Los cuatro bloques ACH | +1,61 | −0,92 a 4,13 |
| Peso 3 a los `BAJA+2` | +1,10 | −1,12 a 3,33 |
| Visa y Master combinadas, y los cambios relativos (MVH y R) | +2,20 | −0,10 a 4,50 |
| **MAIN completo contra el modelo base (AC)** | **+9,00** | **5,18 a 12,82** |
| Hiperparámetros de la prueba 27 (201909–10, 10 semillas) | +0,57 | −2,57 a 3,70 |

- **Lo firme:** la historia corta y la historia curada. Sus intervalos no tocan el cero.
- **Lo que no está demostrado:** cada pieza posterior por separado. Sus intervalos tocan el cero.
- **Una advertencia:** casi todo se decidió con meses de 2019 ya mirados, entre más de 40 versiones. La cifra total probablemente está inflada.
- **Diferencia con el banco de 2019 de este trabajo:** aquel banco mide la ganancia media entre 3.000 y 6.000 envíos. Este mide a 4.500 envíos con el pipeline real (sección 4).

**Código:** las 1.653 columnas salen de la macro SQL `features.paq_main_v1` (`src/churn_pipeline/sql/duckdb/008_features_paq_main.sql`), con el plan `config/features_paq_main.json`. Las lee `features/duckdb.py` (`DuckDBFeatureReader`). El modelo se carga con `scoring.py` (`NativeEnsemble`). `releases.py` (`verify`) controla la huella de sus archivos.

---

## 3. Qué mes se usa para qué

![Figura 2. Qué mes se usa para qué](figuras/02_meses.png)

- **Decidir:** solo 201901–201910 tienen clase. 201911 y 201912 entran solo como historia.
- **El banco de 2019:** MAIN del banco aprende con 201903–06. El pipeline procesa 201908, 201909 y 201910 como meses nuevos.
- **Producción:** el pipeline procesa 202001–06 antes de la clase. En clase procesa 202007–09.
- **Reentrenamiento:** al entrar 202007, la ventana es 202002–05. 202006 todavía no tiene clase.

**Cómo se arma la clase.** El archivo no trae la clase. El pipeline la deduce por presencia, para un cliente que aparece en el mes L:

| ¿Aparece en L+1? | ¿Aparece en L+2? | Clase |
|------------------------|------------------------|------------------------|
| No | — | `BAJA+1` |
| Sí | No | `BAJA+2` |
| Sí | Sí | `CONTINUA` |

Por eso la clase de un mes se conoce dos meses después. También por eso un cliente que falta en el archivo parece una baja (sección 5.5).

**Controles contra la fuga de información:**

- Ninguna decisión usa la clase de 201911 o posterior.
- Las reglas se fijan antes de medir. El peso 75/25 y el límite k = 2 de la guardia se fijaron sin mirar 2020.
- La ganancia de 2020 es seguimiento. No elige ni ajusta estrategias (figura 9).
- El reentrenamiento en producción usa solo clase ya conocida: hasta t−2.
- Los umbrales de la etapa 30 salen de 2019: el aviso es 1,5 veces la tasa de positivos más alta de 201901–08.

---

## 4. Cómo se decide: el banco de 2019

### 4.1 Por qué existe el banco y cómo funciona

Fuente: `experimentos/01_banco_2019/README.md`, `experimentos/04_meses_rotos/README.md`.

**El problema.** La consigna pide definir las estrategias y los modelos solo con 201901–201912. Los meses de 2020 son seguimiento, no criterio. Además, la clase de 2019 se conoce solo hasta 201910: la de 201911 y 201912 depende de 2020. Para cada idea hace falta responder, solo con 2019: ¿gana más dinero que lo que hay hoy?

**Por qué una simulación y no un test común.** Un test común entrena con unos meses, puntúa otro y mide. Sirve para comparar modelos. Pero casi nada de lo que se decidió en este trabajo es otro modelo:

- reentrenar cada mes necesita que los meses lleguen de a uno;
- la guardia necesita la historia guardada en la base, para comparar cada mes con el anterior;
- la cadena de respaldo y el reloj necesitan el mes corriendo de verdad, con su tiempo;
- un mes roto contamina los siguientes: los lags de 201909 arrastran lo que llegó roto en 201908.

Por eso el banco simula producción. Carga la historia de 2019 en una base y le pasa al pipeline 201908, 201909 y 201910 como archivos nuevos, en orden y de a uno.

**Las piezas y por qué:**

| Pieza | Valor | Por qué |
|----------------|------------------------------|----------------------------------------------|
| Modelo | MAIN entrenado una sola vez, con 201903–06 y 20 semillas | En clase, MAIN llega con 9 a 11 meses de atraso. Si el banco reentrenara para cada mes, no podría medir cuánto vale reentrenar. El modelo envejece 2, 3 y 4 meses |
| Meses que se evalúan | 201908, 201909 y 201910 | 201910 es el último con clase. Para puntuar 201908, la clase más nueva es la de 201906 (t−2): ahí termina el entrenamiento |
| Historia cargada antes | 201901–201907 | Lo que el pipeline tendría guardado al llegar 201908 |
| Código | El pipeline real, no una copia aparte | Mide el dinero y el tiempo con el código que corre en clase. Lo que gana en el banco es lo que se mergea |
| Evaluación | Clase de 2019, 4.500 envíos, la ganancia de la consigna | La misma vara para todas las etapas |

**La línea de tiempo:**

| Mes | Papel en el banco |
|--------------|----------------------------------------------------------------|
| 201901–02 | Solo historia |
| 201903–06 | Entrenan el MAIN del banco |
| 201907 | Historia. En el escenario roto, llega con 10 columnas en cero |
| 201908 | Primer mes nuevo: el modelo tiene 2 meses de atraso |
| 201909 | Segundo mes nuevo: 3 meses de atraso |
| 201910 | Tercer mes nuevo: 4 meses de atraso |

**Dos adaptaciones**, solo en la base del banco (`src/` no cambia):

1. **El borde de 2018.** MAIN usa 9 meses previos, y 201908 y 201909 piden meses de 2018, que no existen. El banco los deja vacíos, igual que en las filas con las que se entrenó.
2. **Sin parches en los meses nuevos.** MAIN tiene escritas las columnas rotas de 2019 para taparlas. Un mes nuevo de 2020 no tiene parche. El banco lo saca en los meses que evalúa: 201910 entra roto, como un mes de la clase.

**Línea de base:** 216,15 / 252,45 / 292,05 M en 201908–10, un promedio de 253,55 M por mes. Un mes tardó de 468 a 484 s en la VM.

**El escenario roto** copia lo que anunció la cátedra:

- 201907 con 10 columnas en cero. Hace de 202006.
- 201908, 201909 y 201910 con una rotura de cada tipo: cero, media columna vacía, mezcla, ruido y escala.
- Las columnas salen por sorteo, con semilla fija, entre las 30 variables que más pesan en MAIN (tabla de la sección 2.4; no son las 30 curadas).

**Cómo lo usa cada etapa:**

1. La base es lo que hace hoy `tp3-pipeline`. La candidata es el branch de la etapa.
2. Las dos corren con los mismos meses y las mismas semillas, y se evalúan con los mismos clientes.
3. Se informa la diferencia por mes, con su intervalo (sección 4.3).
4. La base se mueve: después de cada merge, la etapa siguiente compara contra el `tp3-pipeline` nuevo.

**Qué le dio al pipeline:**

- Cada merge se decidió por dinero, con la misma vara.
- Frenó ideas que parecían buenas y perdían: calibrar la probabilidad (−7,99 M por mes, etapa 17), cambiar de modelo con un mes roto (−8,80 M en 201910, etapa 19) y reordenar con un modelo `BAJA+2` contra `BAJA+1` (−0,46 M, etapa 18).
- Hizo medibles las estrategias de seguro. Sin el escenario roto, la guardia no tenía un valor medible. Con él, sube la oficial de 226,78 a 252,08 M por mes.
- Midió el tiempo junto con la ganancia, porque corre el pipeline real.

**Sus límites:**

- Son 3 meses. El intervalo mide el azar de los clientes, no el de un mes a otro.
- El modelo envejece 2 a 4 meses, no 9 a 11. En clase, reentrenar probablemente valga más.
- 2019 no tiene pandemia.
- El escenario roto lo diseñó el grupo. La cátedra puede romper otras columnas, o con otra fuerza.
- Muchas etapas decidieron con los mismos 3 meses. Cada una fijó su regla antes de medir, pero el conjunto puede quedar algo ajustado a esos meses.

### 4.2 La regla de merge

Una estrategia entra a `tp3-pipeline` si cumple tres condiciones:

1. La ganancia esperada es mayor que la de `tp3-pipeline` en el banco.
2. El mes sigue debajo de 900 s en la VM.
3. Las pruebas del repositorio pasan.

No se pide significancia ni una mayoría de semillas a favor. Una estrategia que no gana dinero pero es original y barata puede quedar como alternativa.

**Las herramientas** (lo que no cambia el pipeline) tienen su propio criterio. Entran si no tocan `src/`, si alguien las va a usar y si su control salió bien.

### 4.3 Cómo se lee un número

Fuente: `experimentos/01_banco_2019/evaluar_banco.py` y `experimentos/21_familias_guardia/README.md`.

Cada resultado del banco se informa igual. El ejemplo es la etapa 21, la reparación por familias:

| Parte | Ejemplo | Qué quiere decir |
|------------------------|--------------------------|--------------------------------------------------|
| Diferencia por mes, escenario roto | +15,77 M | Cuánto más gana por mes la versión nueva que la vigente, con columnas rotas a propósito. Promedio de 201908–10 |
| Diferencia por mes, escenario limpio | −1,47 M | Lo mismo, con los datos tal como vienen. En este escenario la regla repara de más y pierde |
| Ganancia esperada | 0,75 × 15,77 + 0,25 × (−1,47) = +11,46 M | El número que decide el merge. El 75/25 se fijó antes de medir: la cátedra avisó que los meses de la clase vienen rotos |
| Intervalo del 95 % | [4,93 ; 17,99] | Dónde cae la ganancia esperada si se sortean otros clientes. Como no toca el cero, la ganancia no es casualidad |

**Cómo sale el intervalo (remuestreo de clientes).** Dentro de cada mes se sortean clientes con reposición, tantos como hay: algunos salen dos veces y otros ninguna. Con esa muestra se calcula la diferencia entre las dos versiones, con los mismos clientes para las dos. Se repite 1.000 veces. El intervalo deja afuera el 2,5 % de resultados más bajos y el 2,5 % más altos.

**Lo que el intervalo no mide:**

- Otros meses: el banco tiene 3. Un mes más o menos cambia mucho el promedio.
- El efecto de elegir: probar muchas configuraciones y quedarse con la mejor infla el resultado. Por eso cada etapa fija su regla antes de medir.

![Figura 10. Cómo entra un cambio al pipeline](figuras/10_flujo_de_trabajo.png)

---

## 5. Las dos estrategias y cuándo se usa cada una

### 5.1 La oficial: reparar los datos y reentrenar

La oficial responde a los dos problemas principales con dos piezas:

- **Contra el modelo viejo:** reentrena MAIN cada mes con los 4 meses más recientes con clase (etapa 03). Mismas columnas, mismos hiperparámetros, 3 semillas.
- **Contra las columnas rotas:** la guardia repara el mes antes de armar las columnas (etapas 09, 12, 21 y 26).
- **Contra la clase sucia:** el reentrenamiento controla la tasa de positivos de cada mes de la ventana (etapa 30, sección 5.5).

El reentrenamiento gana porque el modelo aprende con meses más cercanos al que puntúa. En 201908 pierde 1,10 M: los meses son los mismos, con 3 semillas contra 20. Gana cuando la ventana avanza: +16,50 M en 201909 y +8,80 M en 201910.

**Código:** `refresh.py` (`run_refresh` lanza el proceso y `train_package` entrena) y `scoring.py` (`NativeEnsemble` puntúa). Prueba: `duckdb_tests/test_refresh.py`.

### 5.2 La guardia por dentro

![Figura 8a. La guardia por dentro](figuras/08a_guardia.png)

Fuente: `src/churn_pipeline/guard.py`.

**Detectar.** Para cada una de las 152 columnas, la guardia compara el mes que entra con su **mes de referencia**: el mes anterior o, si ahí la columna estaba rota, el último mes en que estaba sana. Mira solo a los clientes que están en los dos meses y calcula cinco señales:

| Señal | Qué mide | Qué rotura suele delatar |
|-----------------|----------------------------------------------|----------------------------------|
| Ceros | Qué parte de los clientes tiene 0 en la columna | Si sube: la columna llegó en cero. Si baja: ruido, que cambia los ceros por otros valores |
| Vacíos | Qué parte de los clientes no tiene dato | La media columna vacía |
| Correlación | Si los clientes con valores altos el mes anterior siguen altos ahora | Si cae: los valores se mezclaron entre clientes o tienen ruido |
| Valores iguales | Qué parte de los clientes tiene exactamente el mismo valor que en la referencia | Si cae: la columna cambió para casi todos (mezcla, ruido o escala) |
| Cociente | La mediana del mes dividida por la de la referencia | Si sale de rango: cambió la escala, por ejemplo todo multiplicado por 1,5 |

Cada señal tiene un **rango normal**, sacado de 2019. El rango depende de cuántos meses separan al mes de su referencia, porque en dos meses una columna cambia más que en uno. Una señal fuera de su rango marca la columna.

**Decidir y reparar:**

| Qué ve | Qué hace | Por qué | Etapa |
|---------------------------------|----------------------------------|----------------------------------|---------|
| Una columna en cero | Pone a cada cliente su valor del mes de referencia | Un cero en todos parece una caída de actividad, y el modelo la lee como abandono | 09, 12 |
| Una columna que falta en el CSV | Lo mismo que con una columna en cero | El saneado la agrega vacía; sin reparar, sería una columna en cero | 25 |
| Mezcla, ruido o escala en una columna sola de su familia | Repara igual | Las roturas de la cátedra tocan columnas sueltas | 21 |
| Mezcla, ruido o escala en varias columnas de la misma familia | No toca nada y avisa | Si se mueve toda la familia (por ejemplo, todo Visa), puede ser un cambio real del banco | 21 |
| Una marca con la referencia a más de 2 meses | Acepta el mes como está y lo usa de nueva referencia | Así la columna no queda congelada en un valor viejo, como pasaba con el aguinaldo de junio | 26 |
| Media columna vacía | No repara | Repararla ganó 0,00 M | 11 |

Una **familia** es un grupo de columnas del mismo producto, por ejemplo todas las de la tarjeta Visa. Hay 19 (`config/guard_families.json`).

**Cómo se armaron las 19 familias** (fuentes: `config/guard_families.json` y `experimentos/21_familias_guardia/README.md`):

- **Criterio: el producto del banco.** Se armaron por nombre, con el orden y las secciones del diccionario de datos de la cátedra. Se fijaron una sola vez, antes de medir, sin mirar 2020 ni los resultados del banco.
- **Para qué sirven:** para separar una rotura de un cambio real. Una mezcla, un ruido o un cambio de escala pueden ser cualquiera de los dos.
  - Un cambio real del banco, como una política nueva, el aguinaldo o la pandemia, mueve a todo un producto: sus cantidades, sus montos y sus fechas a la vez.
  - La cátedra anunció roturas en columnas sueltas: una en cero, otra mezclada, ruido en otra.
  - Por eso, una columna que se mueve sola en su familia se repara. Si se mueven varias de la misma familia, no se toca nada y queda el aviso `GUARD_FAMILY_MOVED_NOT_REPAIRED`.

| Familia | Columnas | Familia | Columnas |
|----------------------------|--------|----------------------------|--------|
| Perfil | 5 | Débitos automáticos | 6 |
| Rentabilidad | 6 | Pagos | 4 |
| Cuentas | 10 | Descuentos | 6 |
| Débito | 3 | Comisiones | 4 |
| Visa | 25 | Moneda extranjera | 5 |
| Master | 25 | Transferencias | 4 |
| Préstamos | 6 | Cajeros | 6 |
| Plazo fijo e inversiones | 8 | Cheques | 8 |
| Seguros | 5 | Canales | 12 |
| Haberes | 4 | **Total** | **152** |

`ctrx_quarter`, la variable que más pesa en MAIN, está en «canales»: cuenta los movimientos del cliente por todos los canales.

- **Resultado (etapa 21):** +11,46 M por mes de ganancia esperada, con un intervalo de 4,93 a 17,99. En el escenario roto suma +15,77 M. En el limpio pierde −1,47 M, porque repara cambios reales, sobre todo `mpayroll` con el aguinaldo. De las 9 roturas de mezcla, ruido o escala del escenario roto, repara 7.
- **El costo de una familia grande.** Cuantas más columnas tiene una familia, más fácil es que una falsa alarma en una de ellas bloquee la reparación de otra. Pasó en el banco: en 201908 no se reparó `mcuenta_corriente`, porque `mcaja_ahorro_dolares`, de la misma familia («cuentas»), tuvo una falsa alarma ese mes.
- **Lo que no se probó:** otras formas de agrupar, como por correlación entre columnas o con familias más chicas.

La guardia tarda unos 1,5 s por mes. Si falla, el mes sigue como llegó y deja un aviso.

**Código** (`src/churn_pipeline/guard.py`):

- `signals` calcula las cinco señales y `detect` marca las columnas.
- `repair` repara las columnas en cero. `repair_alone` repara la columna que se movió sola en su familia.
- `load_families` y `family_choice` aplican las familias (etapa 21). `stale_marks` aplica el límite de antigüedad (etapa 26).
- `run_guard` corre el paso entero. Prueba: `duckdb_tests/test_guard.py`.

![Figura 8b. Qué ve el detector de la guardia](figuras/08b_detector.png)

El detector encuentra 23 de 25 roturas en el escenario de la clase y 18 de 25 en uno más suave. Da 16 falsas alarmas en 442 columnas sanas, todas en columnas de poco peso. Su punto débil son las roturas suaves de escala.

### 5.3 La alternativa: un modelo preparado para que falten datos

Fuentes: `experimentos/27_modelo_roturas/README.md` y `experimentos/27_modelo_roturas/entrenamiento.json`.

**Qué es.** `modelo_roturas` es un modelo fijo. Aprende una sola vez con 201903–201910, con 3 semillas, las 1.653 columnas y los hiperparámetros de MAIN. La diferencia: en cada mes de entrenamiento, algunas columnas llegan rotas a propósito.

**Por qué es distinta de la oficial.** La oficial arregla el dato. La alternativa aprende a no depender de un dato que puede faltar. Es la respuesta a la pregunta 1 del tutor.

**Cómo se rompen los datos de entrenamiento.** El diseño se fijó antes de medir, con la semilla 20262727:

- **5 roturas por mes, una de cada tipo:** en cero, media columna vacía, valores mezclados entre clientes, ruido y cambio de escala. Son los cinco tipos que anunció la cátedra para 202007–09. Es el mismo diseño del escenario roto del banco.
- **Las columnas se sortean entre las 60 variables que más pesan en MAIN** (95,7 % del peso; tabla en la sección 2.4). Entre las 152, casi todas las roturas caerían en variables que el modelo casi no usa. Entre las 30 primeras, el banco ya rompe 25: quedaban 5 para sortear, y la medición quedaba inflada.
- **La fuerza de cada rotura también se sortea**, en un rango que contiene la fuerza del banco. Una fuerza fija, igual a la del banco, inflaba la medición, y la cátedra puede romper con otra fuerza:

| Rotura | Fuerza sorteada |
|------------------------|----------------------------------------------------------|
| Media columna vacía | Del 30 al 70 % de las filas |
| Mezcla | Del 50 al 100 % de las filas |
| Ruido | De 0,25 a 1 desvío de la columna |
| Escala | De ×0,5 a ×2, sin el tramo de ×0,8 a ×1,25, que casi no cambia nada |

- **La cantidad es moderada a propósito.** Con 8 meses de entrenamiento salen 40 roturas entre 60 variables: cada variable se rompe, en promedio, menos de una vez. El modelo ve roturas, pero aprende sobre todo con datos sanos.
- **No se probaron otras cantidades** (3, 10 o 20 roturas por mes). Las 5 copian lo que anunció la cátedra; no salen de una búsqueda.
- **Se rompe el CSV crudo, desde 201901**, también en los meses que solo dan historia. Así los lags y deltas de los meses siguientes arrastran la rotura, como en clase. Romper la tabla ya armada costaba segundos, pero solo permitía dejar columnas vacías: la mezcla, el ruido y la escala no se pueden imitar en las columnas derivadas.
- Un manifiesto guarda cada rotura: mes, columna, tipo, fuerza y filas tocadas.

**El efecto que se busca.** Es la misma idea que entrenar con ejemplos alterados:

- que el modelo no dependa de una sola columna: si una variable importante a veces llega rota, el modelo reparte la decisión entre varias;
- que lea un vacío como vacío: si vio media columna sin datos, no confunde "falta el dato" con "el cliente dejó de operar".

**Las 90 columnas de toda la historia quedan vacías** (bloque `ACH_T`), igual que en la comparación anterior, `control_sin90`. Un modelo fijo de 2019 calcula esas columnas con 3 a 6 meses de historia, y en clase las ve con 18 (`experimentos/01_banco_2019/README.md`). Lo que aprendió con ellas no se traslada bien. Así, la única diferencia con `control_sin90` son las roturas.

**Cómo se midió sin inflar el resultado.** Contra `control_sin90`, en el banco, con 75 % roto y 25 % limpio y los mismos envíos. Se entrenaron dos modelos del banco, los dos fijados antes de medir:

| Modelo del banco | Ganancia esperada | Roto | Limpio |
|----------------------------------------------|----------------------|-------:|-------:|
| Nunca vio romperse las 25 columnas del escenario roto (número oficial, cota baja) | +0,55 [−2,45 ; 3,55] | +0,37 | +1,10 |
| Sorteo libre entre las 60 (cota alta) | +0,09 [−4,42 ; 4,61] | +0,37 | −0,73 |

El modelo libre no gana más que el otro: no hay señal de que la medición esté inflada. Las dos cifras son un empate: de 2 a 6 bajas estimuladas por mes entre unos 4.500 envíos.

**Por qué empata.** La alternativa puntúa la misma tabla de columnas que la oficial, ya reparada por la guardia (`workflow.py`, armado de columnas). Su resistencia a las roturas solo puede notarse en lo que la guardia no repara, y la guardia ya arregla casi todo antes.

**Tiempo.** La alternativa no entrena en el mes: solo puntúa, en 20,3 s. Lo hace dentro del armado de columnas, en otro proceso, mientras corre el reentrenamiento (566 s). Por eso no alarga el mes: tardó 629,4 s, contra 624,0 s con `control_sin90`, una diferencia de ruido. Si al mes le quedan menos de 15 s, la comparación no se guarda; la oficial ya está (etapa 24).

**Su papel en el pipeline.** No decide la lista. Se compara en el reporte y es el último escalón de la cadena de respaldo (sección 5.4). El pipeline usa tres modelos para dos estrategias: MAIN reentrenado y MAIN fijo, de la oficial, y `modelo_roturas`, de la alternativa.

**Código:** `experimentos/27_modelo_roturas/01_romper_entrenamiento.py` rompe los CSV de 2019. `02_armar_columnas.py` arma sus columnas con el código del pipeline. `tools/train_roturas_2019.py` entrena el modelo. El pipeline mensual no entrena: en 3b, `workflow.py` lo puntúa con `score_columns`, dentro de `build_worker`.

### 5.4 Cuándo se usa cada una: la cadena de respaldo

La figura 7 (la cadena de respaldo) está en la sección I.2.

La regla se escribió antes de medir (etapas 19 y 23). La oficial publica siempre, salvo que algo falle. Cada escalón entra solo si el anterior no puede y si termina antes del cierre del mes:

| Escalón | Modelo | Cuándo publica | En el recibo |
|---------|----------------------------|------------------------------------------|---------------------------|
| 1 | MAIN reentrenado este mes | Siempre que el reentrenamiento termina a tiempo | `REFRESHED` |
| 2 | MAIN reentrenado el mes anterior | El reentrenamiento del mes falló o el reloj lo cortó. Es el mismo modelo del provisorio, ya escrito en `output/` | `PREVIOUS_REFRESH` |
| 3 | MAIN fijo, entrenado con 2019 | No hay ningún reentrenado anterior | `STATIC` |
| 4 | `modelo_roturas` (la alternativa) | Ningún MAIN pudo puntuar | `COMPARISON` |

El recibo del mes y la página Mantenimiento del tablero dicen qué escalón publicó, con un aviso en palabras comunes (sección 9.5). Lo que se publica se registra como la campaña oficial y se evalúa a t+2.

**El reloj del mes también activa la cadena** (etapa 24). El reentrenamiento corre hasta que al mes le quedan 90 s. Si no terminó, el reloj lo corta y publica el escalón 2, con el aviso `REFRESH_CUT_MONTH_TIME`. Si al lanzarlo ya no queda tiempo, no se lanza.

**Una regla para cambiar de modelo según los datos no se adoptó** (etapa 19). Con la guardia, pasar a la comparación perdía 8,80 M en 201910 en los dos escenarios.

**Código:** `workflow.py` (`official_with_backup`) prueba los escalones. Si un escalón es el modelo del provisorio o la alternativa, reusa los puntajes que 3b ya hizo. `refresh.py` (`latest_refresh`) busca el reentrenado anterior. Prueba: `duckdb_tests/test_workflow.py`.

### 5.5 La clase del reentrenamiento: un cliente que falta no es una baja

Fuente: `experimentos/30_clientes_faltantes/README.md` y `resultados/`. El problema salió de una auditoría del pipeline contra el código, punto por punto. Fue el único hallazgo con riesgo de dinero en clase.

![Figura 12. Etapa 30: un cliente que falta no es una baja](figuras/12_etapa30_clientes_faltantes.png)

**El problema.** La clase se arma por presencia: un cliente que no aparece en m+1 o en m+2 cuenta como baja. Si al archivo de un mes le faltan clientes, esos clientes aparecen como bajas falsas en los dos meses anteriores. Son `BAJA+2` en t−2 y `BAJA+1` en t−1, y las dos son positivas en el reentrenamiento. Un 202007 con clientes de menos ensucia la clase de 202005 y 202006. Esos meses entran en los reentrenamientos de 202007, 202008 y 202009.

**Qué cambió:**

1. **Control de la clase** (`refresh.py`, `check_labels`). Para cada mes de la ventana, el reentrenamiento calcula la tasa de positivos.
   - Desde 1,76 % deja el aviso `REFRESH_MONTH_LABELS_SUSPECT` y entrena igual. El umbral es 1,5 veces el máximo de 2019 (1,17 %, en 201903). Detecta un faltante de alrededor del 0,6 % de los clientes.
   - Desde 16,5 % el mes además sale del entrenamiento, con el aviso `REFRESH_MONTH_LABELS_EXCLUDED`.
   - Si no queda ningún mes, el reentrenamiento falla y entra la cadena de respaldo.
2. **Saneado de la entrada** (`validation/sanitize.py`, `kept_client`). Una fila con otra cantidad de campos ya no se descarta si se leen el cliente y el mes. El cliente queda con los valores vacíos, sigue presente y no se convierte en baja falsa. Deja el aviso `INPUT_ROWS_KEPT_EMPTY`.

**Medición** (escenario de 2019 en la Mac, 1 semilla). Se puntúa 201910 con la ventana 201905–08. A 201909 se le quita una parte de sus clientes, que aparecen como bajas falsas en 201907 y 201908. Tres modelos armados como en producción, con 4.500 envíos:

| Faltante | Clase verdadera | Con las bajas falsas | Sin los meses sospechosos | Sacarlos contra entrenar igual |
|---|---:|---:|---:|---:|
| 5 % | 295,35 M | 290,95 M | 282,15 M | −8,8 M |
| 25 % | 295,35 M | 274,45 M | 282,15 M | +7,7 M |

Con un faltante chico conviene entrenar igual. Con uno grande conviene sacar el mes. El cruce estimado, por interpolación, es 16,5 % de positivos: de ahí el umbral. Es aproximado (1 semilla, 1 mes, dos puntos). Por eso el control saca el mes solo donde en 2019 ganó dinero, y en el resto solo avisa.

En un mes normal el control no se activa y el modelo reentrenado sale idéntico byte a byte. La configuración está en `config/e2e_trial.json`: `refresh.max_positive_rate` = 0,0176 y `refresh.exclude_positive_rate` = 0,165. Pruebas: `duckdb_tests/test_refresh.py` y `tests/test_validation_sanitize.py`.

---

## 6. Resultados

### 6.1 La curva de ganancia

![Figura 3. Curva de ganancia en el banco de 2019](figuras/03_curva_ganancia.png)

- La figura usa los puntajes guardados en el banco de la etapa 26. El script comprueba que a 4.500 envíos reproduce lo publicado.
- La oficial en el escenario limpio da 211,75 / 267,85 / 304,15 M en 201908–10. En el roto da 201,85 / 259,05 / 295,35 M.
- Las curvas son casi planas entre unos 3.000 y 6.000 envíos. Por eso el punto de corte fijo de 4.500 pierde poco.
- El mejor corte de cada mes cambia: 3.771, 3.546 y 3.737 envíos en el limpio. No se puede saber de antemano (etapa 17).
- La curva de la alternativa actual no está: el banco no guardó sus puntajes por cliente. La línea punteada es la comparación anterior, `control_sin90`.

### 6.2 Qué se probó y cuánto dio

![Figura 4. Qué se probó y cuánto dio](figuras/04_ideas_por_etapa.png)

La tabla sigue el orden de los problemas. Los veredictos salen de cada etapa. El texto completo está en `config/exploracion.json` y en el `README.md` de cada experimento.

| Problema | Etapa | Idea | M por mes | Veredicto |
|--------------|-------|------------------------------------|---------:|---------------------------------|
| Modelo viejo | 03 | Reentrenar MAIN cada mes con los últimos 4 meses | +8,07 | gana dinero, pasa a la fase B; cumple la regla de merge |
| Modelo viejo | 30 | Que un cliente que falta en el archivo no cuente como baja | — | cumple el criterio de merge en la Mac: en un mes normal el modelo reentrenado es el mismo byte a byte; desde 1,76 % de positivos avisa; desde 16,5 % saca el mes, el cruce estimado entre perder y ganar; 1 semilla y un mes: el cruce es aproximado; el 202007 sintético y las suites completas se comprueban en el ensayo final |
| Columnas rotas | 05 | Cuánto cuestan los meses rotos | −34,83 | es una medición, no decide un merge |
| Columnas rotas | 06 | Detector: cada cliente contra su mes anterior | — | paso previo, no decide dinero |
| Columnas rotas | 07 | Detector sin cascada: rangos según la distancia | — | se adopta la versión por distancia |
| Columnas rotas | 08 | Detector más fino para roturas suaves | — | no se adopta |
| Columnas rotas | 09 | Reparar las columnas en cero | +6,33 | gana según la regla |
| Columnas rotas | 10 | Ver las columnas que ya eran casi todo ceros | −1,93 | no se adopta |
| Columnas rotas | 11 | Llenar la media columna vacía | 0,00 | no se adopta |
| Columnas rotas | 12 | La guardia como paso del pipeline | — | reproduce exactamente la etapa 09; cumple la regla de merge |
| Columnas rotas | 21 | Reparar la columna que se movió sola en su familia | +11,46 | cumple la regla de merge |
| Columnas rotas | 26 | Límite de antigüedad del valor de reemplazo | +1,10 | cumple la regla de merge |
| Columnas rotas | 27 | Modelo fijo entrenado con columnas rotas | +0,55 | cumple el criterio de merge; reemplaza a `control_sin90` |
| A quién enviar | 13 | Promediar los puntajes de los dos modelos | −0,27 | no gana dinero; no se adopta como oficial |
| A quién enviar | 17 | Enviar si la probabilidad calibrada pasa 2,5 % | −7,99 | no se adopta |
| A quién enviar | 18 | Reordenar con un modelo `BAJA+2` contra `BAJA+1` | −0,46 | no se adopta |
| Entregar siempre | 19 | Cambiar de modelo según una regla escrita antes | −0,73 | se cierra como cambio de modelo |
| Entregar siempre | 22 | Armar las columnas una sola vez | — | cumple el criterio de merge (616,0 s contra 726,7 s) |
| Entregar siempre | 23 | Lista provisoria temprana y cadena de respaldo | — | cumple el criterio de merge |
| Entregar siempre | 24 | El mes nunca pasa los 15 minutos | — | cumple el criterio de merge: sin demoras, idéntico byte a byte, con el reentrenamiento del mes; las cuatro demoras forzadas publican lista y reporte, con su aviso, en 815,3 a 890,9 s; un mes normal no corta el reentrenamiento: su tope sube de 700 a 771,7 s; suites OK |
| Entregar siempre | 25 | Arreglar el CSV con formato inválido | — | cumple el criterio de merge |

**Lecciones de lo que no se adoptó:**

- **Etapa 17:** la calibración de un mes no sirve para otro. El error va de −29 % a +30 %, y los envíos de 2.319 a 7.074.
- **Etapa 18:** entre los 4.500 enviados hay más `BAJA+1` que `BAJA+2`. Pero los clientes que entran en su lugar son casi todos `CONTINUA`.
- **Etapa 13:** con la guardia, los dos modelos dejan de fallar en meses distintos. El promedio no suma.

### 6.3 Cuánto cuestan los meses rotos y cuánto recupera la guardia

La figura 5 está en la sección I.3.

- Sin defensa, el escenario roto pierde 34,83 M por mes contra el limpio (etapa 05).
- Casi toda la pérdida está al puntuar. 201908 pierde 42,90 M aunque el reentrenamiento sale idéntico.
- Con las tres reparaciones, la distancia entre roto y limpio baja de 34,83 a 9,17 M por mes.
- La distancia se calcula con la oficial de cada etapa. El valor del limpio cambia apenas entre etapas.

### 6.4 Seguimiento en 2020

![Figura 9. Seguimiento 2020](figuras/09_seguimiento_2020.png)

- Esta figura **no decide nada**. Muestra el ensayo de la etapa 15, anterior a las etapas 21 a 27.
- En 202001–02, MAIN no se reentrena: en ese ensayo el reentrenamiento arranca en 202003 (etapa 15, decisión 2).
- En 202003 y 202004, el reentrenado da −5,50 y −3,30 M contra MAIN sin reentrenar en un ensayo anterior.
- En el banco de 2019, el reentrenamiento ganaba +8,07 M por mes. La diferencia puede venir de la pandemia. No se corrige con 2020.

---

## 7. El tiempo: los 15 minutos

![Figura 6. El reloj del mes](figuras/06_reloj_del_mes.png)

### 7.1 Dónde va el tiempo

**Un mes normal, segundo a segundo** (VM `c2d-highmem-8`, 202007 sintético, etapa 24 sin demoras; fuente: `experimentos/24_tope_900/resultados/identidad_vm.json`):

| Segundo | Qué pasa |
|-------------|----------------------------------------------------------------|
| 0 | Arranca `procesar` y empieza el reloj del mes |
| 0 a 38 | Bloques 1 y 2: recepción, validación, ingesta, guardia e imputación |
| 38 | Arrancan a la vez 3a Reentrenamiento y 3b Features SQL |
| unos 403 | 3b termina la tabla de columnas (364 s) |
| 431 | El provisorio queda escrito en `output/` |
| 605 | Termina 3a, el reentrenamiento (566 s) |
| 605 a 628 | Bloques 4 y 5: scoring oficial, envíos, publicación de la lista, evaluación de t−2, tablero y cierre |
| 628,4 | Fin del mes: quedan 271,6 s hasta el límite |
| 810 | Empezaría la reserva de cierre |
| 900 | Límite del mes |

El reentrenamiento ocupa casi todo el mes. Por eso las demás tareas corren a su lado y no después.

**Cómo se llegó a esto:**

- En el ensayo de la etapa 15, el reentrenamiento tardaba unos 400 s. Después venían los dos puntajes en paralelo, unos 240 s.
- **Etapa 22:** las columnas del mes se arman una sola vez, mientras corre el reentrenamiento. El mes pasó de 726,7 a 616,0 s, con los mismos puntajes byte a byte. Cómo comparten la máquina los dos procesos: abajo.
- **Etapa 23:** en su medición, el provisorio quedó escrito a los 415 s, unos 174 s antes del fin del reentrenamiento. Código: `workflow.py` (`write_provisional`).
- **Etapa 25:** un CSV con formato roto suma 10,4 s. Uno válido no suma nada. Código: `validation/sanitize.py` (`sanitize_csv`).
- **Etapa 27:** la alternativa puntúa en 20,3 s dentro del armado de columnas, en paralelo con el reentrenamiento. No suma tiempo al mes (629,4 contra 624,0 s, ruido). Código: `workflow.py` (`score_columns`, dentro de `build_worker`).

**Cómo comparten la máquina 3a y 3b (etapa 22).** Los dos procesos corren a la vez en los 8 vCPU de la VM. «Menor prioridad» quiere decir dos cosas: menos prioridad de cómputo y menos hilos. Un tercer ajuste cambia cómo esperan los hilos de 3a:

| Ajuste | Qué hace | Código |
|----------------|------------------------------------------------|----------------------------------|
| Prioridad de cómputo | El proceso de 3b arranca con `nice 10`. Cuando 3a y 3b piden el mismo núcleo, 3b recibe cerca del 10 % del tiempo y 3a, el 90 %. Si sobra un núcleo, 3b lo usa igual | `workflow.py`: `SHARED_BUILDER_NICE` y `os.nice` en `build_worker` |
| Menos hilos | 3b usa 2 hilos, para DuckDB y para LightGBM. Sin 3a al lado, usaría 4. 3a usa 8 | `workflow.py`: `SHARED_BUILDER_THREADS` |
| Espera pasiva | Cuando un hilo de LightGBM de 3a termina su parte, duerme y no gira. Así no le quita núcleos a 3b | `refresh.py`: `OMP_WAIT_POLICY=PASSIVE` en `_child` |

- 3b arranca como un proceso nuevo (`spawn`) y baja su prioridad antes de crear hilos. Todos sus hilos la heredan.
- Los tres ajustes valen solo cuando los dos procesos corren a la vez (`parallel: true` en `config/e2e_trial.json`).

| Corrida (VM, 202007 sintético) | Reentrenamiento | Mes completo |
|------------------------------------------------|-----------:|-----------:|
| Antes de la etapa 22: todo en serie | 416,8 s | 726,7 s |
| A la vez, sin ajustes | 695,2 s | 749,1 s |
| A la vez, con los tres ajustes | 560,2 s | 616,0 s |

- Sin ajustes, los hilos del reentrenamiento se esperaban unos a otros. El mes tardó más que en serie.
- Con los ajustes, los puntajes salieron idénticos byte a byte. Una prueba lo controla: `duckdb_tests/test_refresh.py` (`test_passive_waiting_trains_the_same_package`).
- **Límite:** los tres ajustes se midieron juntos. No se sabe cuánto aporta cada uno.
- Fuente: `experimentos/22_columnas_una_vez/README.md`, corridas 1 y 2 en la VM.

### 7.2 Un solo reloj para el mes (etapa 24)

Fuente: `experimentos/24_tope_900/README.md` y `resultados/`.

**El problema.** El tutor aclaró que se mide el tiempo total del mes. Un mes de más de 900 s es una falla, aunque la lista provisoria ya esté escrita. Antes, cada paso tenía su propio tope. El reentrenamiento cortaba a los 700 s contados desde que arrancaba él, no desde que arrancaba el mes. Nada garantizaba el total: en el peor caso medido, el margen era de unos 144 s.

**Qué cambió.** Un solo reloj arranca cuando empieza `procesar`. Los últimos 90 s quedan reservados para el cierre. El cierre medido en la VM tarda entre 17 y 24 s, con Quarto incluido.

- **Reentrenamiento:** corre hasta que al mes le quedan 90 s. En un mes normal, el tope es unos 770 s en lugar de 700, así que corta menos que antes. `refresh.max_seconds` pasó de 700 a 900 y el tope efectivo lo pone el reloj. Si ya no queda tiempo, no se lanza.
- **Armado de columnas (3b) y comparación:** se esperan hasta que al mes le quedan 90 s. Si el reentrenamiento ya terminó, la espera se corta 14 s antes, para que entre su puntaje. El armado entrega la tabla y la lista provisoria apenas las tiene.
- **Comparación:** si quedan menos de 15 s, no se guarda. La oficial ya está.
- **Quarto:** usa lo que queda menos 10 s. Si no entra o falla, se publican las mismas páginas sin el diseño de Quarto. Antes, un fallo de Quarto hacía fallar el mes.
- **Mes de más de 900 s:** se publican igual la lista y el reporte, con un aviso. Antes fallaba sin reporte.

**Código:** `workflow.py`: `CLOSING_RESERVE_SECONDS` (la reserva de 90 s), `build_wait_until` (la espera de 3b), `skip_comparison` y `presentation_or_plain`. `refresh.py`: `refresh_limit` (el tope del reentrenamiento). Pruebas: `tests/test_tiempo_del_mes.py` y `duckdb_tests/test_workflow.py`.

**Medición** (VM `c2d-highmem-8`; 202007 sintético roto, sobre la base de junio del ensayo):

La figura 11 está en la sección I.4.

| Corrida | Mes | Qué publicó | Aviso |
|---|---:|---|---|
| Código anterior (tope de 700 s) | 626,9 s | reentrenado del mes | — |
| Etapa 24, sin demoras | 628,4 s | reentrenado del mes; puntajes, campañas y CSV idénticos byte a byte | — |
| Reentrenamiento demorado | 827,2 s | reentrenado anterior (el reloj lo cortó a los 731 s) | `REFRESH_CUT_MONTH_TIME` |
| Armado y comparación demorados | 815,3 s | reentrenado del mes | `COMPARISON_SKIPPED_NO_TIME` |
| Quarto colgado | 890,9 s | reentrenado del mes, páginas sin Quarto | `PRESENTATION_PLAIN_PAGES` |
| Ingesta demorada 300 s | 829,0 s | reentrenado anterior (cortado a los 461 s) | `REFRESH_CUT_MONTH_TIME` |

- Todas las corridas publicaron lista y reporte dentro de los 900 s.
- **Ganancia:** sin presión de tiempo, la lista es la misma de antes. Con demoras, el mes entrega lista y reporte a tiempo en lugar de fallar. Un mes sin entrega pierde unos 250 M.
- **Corrección durante la medición:** en la primera corrida con la comparación demorada, el pipeline la esperó hasta el cierre. No le quedó tiempo para puntuar el reentrenado del mes, que ya estaba listo, y publicó el del mes anterior. Se agregó la espera más corta (14 s antes) y se repitieron esa corrida y la de sin demoras.
- Las demoras se inyectan con la variable de entorno `CHURN_DEMORA_PRUEBA` (`demoras_prueba.py`). En producción no hace nada.

### 7.3 Lo que todavía falta medir

- **La reserva de 90 s se midió en un solo mes** (202007). En 202009 la página del reporte crece con dos meses más de historia: unos segundos más.
- **Los tiempos de 202001–06 sobre `bc04573`** salen del ensayo final. `[COMPLETAR]`

---

## 8. Industrialización

### 8.1 El repositorio

- **Una rama de producción:** `tp3-pipeline`. Cada cambio llega por un branch propio y un merge (figura 10).
- **Código:** `src/churn_pipeline/`, un módulo por nodo. El SQL de las columnas está versionado en `src/churn_pipeline/sql/duckdb/`.
- **Configuración:** un solo archivo, `config/e2e_trial.json`. Define estrategias, envíos, reentrenamiento, guardia y exploración.
- **Modelos:** en git, con manifiesto y huella sha256 (etapa 20). `experimentos/16_modelos_repo/rearmar_modelos.sh` los verifica.
- **Experimentos:** `experimentos/NN_<nombre>/`, con su README, scripts y resultados chicos.

### 8.2 Las pruebas

Cuántas pruebas pasaron en la VM, en la etapa 24:

| Suite | Qué prueba | Pruebas OK | Dónde corre |
|-----------------|------------------------------------------------|----------:|------------|
| `tests` | Cada pieza por separado, sin la base: recepción, validación y saneado, columnas contra un resultado fijo, puntaje, tableros, exploración y el reloj del mes | 195 | Mac y VM |
| `integration_tests` | Varios pasos encadenados: recepción, validación e ingesta, y el armado de columnas | 12 | VM |
| `duckdb_tests` | Con la base DuckDB: guardia, reentrenamiento, puntajes, campaña, evaluación y el mes completo, con sus demoras y fallas | 163 | VM |

- Con las etapas 24 y 30 juntas, en la Mac: `tests` 198 OK y `duckdb_tests.test_refresh` 38 OK. Las suites completas en la VM salen del ensayo final. `[COMPLETAR]`
- `experimentos/28_contenido_exploracion/verificar_exploracion.py` controla los números de la sección Exploración contra sus resultados: 81 números, 0 errores.

### 8.3 Cambiar una parte

| Qué se cambia | Dónde | Qué más hace falta |
|------------------------------|----------------------------------------|------------------------------|
| El modelo oficial | `release` de la estrategia en `config/e2e_trial.json` | Un release en `artifacts/models/releases/` con su manifiesto |
| La alternativa | La estrategia con `comparison_only: true` | Lo mismo |
| La ventana o las semillas del reentrenamiento | Bloque `refresh` | Nada |
| Los umbrales de la clase (etapa 30) | `refresh.max_positive_rate` y `refresh.exclude_positive_rate` | Nada |
| La guardia | Bloque `guard`. Sin el bloque, la guardia se apaga | Nada |
| La cantidad de envíos | Bloque `policy` | Nada |

### 8.4 Operar en clase

```bash
# en la VM, con el entorno instalado y la base cargada con 202001–06
cp <carpeta>/202008.csv input/ && \
  .venv/bin/python -m churn_pipeline procesar input/202008.csv \
  --root <root> --config <root>/workflow.json
```

- **Copiar y lanzar `procesar` en la misma línea.** Los cortes del reloj cuentan desde que arranca `procesar`. El reporte mide desde la llegada del archivo (`first_arrival_at`). En `procesar` las dos marcas coinciden: 0,4 s de diferencia en la VM.
- **En clase se usa `procesar`, no `vigilar`.** `vigilar` reintenta un mes que falló por tiempo.
- **No mover la carpeta del pipeline.** La base guarda rutas absolutas.
- **Después del ensayo final,** respaldar con un snapshot del disco de la VM apagada.
- El pipeline nunca se frena por un problema de datos. Siempre deja CSV, reporte y avisos.
- **La máquina de la clase** es una VM de Google Cloud. Todos los tiempos de este informe son de una `c2d-highmem-8`.

**Si `procesar` termina con error** (`cli.py`). El estado sale en la salida de error:

| Estado | Código | Qué quiere decir | Qué hacer |
|------------------|-------:|----------------------------------|----------------------------------|
| `REJECTED` | 2 | El archivo es inválido o su mes no es posterior al último publicado | Revisar el archivo y el orden de los meses |
| `BUSY` | 3 | Otro proceso tiene el bloqueo | Esperar. Nunca borrar el bloqueo |
| `CONFLICT` | 4 | El mes ya tiene otro archivo, con otra huella | No reemplazar el archivo. Revisar el intento anterior |
| `RECONCILIATION_REQUIRED` | 5 | Un intento anterior quedó a medias | Revisar el intento antes de reintentar |
| `INVALID` | 6 | El archivo no cumple el contrato y no se pudo sanear | Leer el reporte de calidad |
| `HISTORY_MISSING` | 7 | Falta un mes anterior en la base | Revisar la carga de la historia |
| `INVALID_FEATURES` | 8 | La tabla de columnas no pasó su control | Leer el reporte de calidad |
| `FAILED` | 1 | Error de disco, de la base, de datos o de tiempo | Leer el log |

En todos los casos, no se reintenta a ciegas ni se borran intentos, bloqueos o registros.

---

## 9. Medición: el tablero y cómo se lee

Fuentes: `tools/build_quarto_dashboards.py`, `tools/quarto_maintenance.js`, `src/churn_pipeline/dashboard_interactive.py` y `src/churn_pipeline/dashboard_issues.py`. Las figuras 13 y 14 son el tablero de 202006 del ensayo de 202001–06 (etapa 15).

### 9.1 Qué se publica y cómo se abre

- Cada mes, el cierre publica un **tablero** en HTML con dos páginas: **Negocio**, para marketing, y **Mantenimiento**, para el equipo de Data Science.
- Si Quarto no entra en el tiempo del mes o falla, salen las mismas vistas sin diseño, en tres páginas: Negocio, Data Science y Avisos (`PRESENTATION_PLAIN_PAGES`).
- Cada página es un archivo completo: se abre en el navegador, sin servidor ni internet. En clase, `experimentos/33_comandos_clase/tablero.sh <mes>` trae las dos páginas de la VM y las abre.
- **Es acumulativo:** el tablero de un mes tiene todos los meses procesados hasta ese mes.
- Arriba, en las dos páginas, hay dos filtros, **Mes** y **Modelo**, y un contador de warnings y errores del mes. Los filtros cambian lo que se ve, no la estrategia oficial.

**Qué se puede medir en cada momento:**

- **Al entrar t:** las alertas de la guardia, el escalón de la cadena que publicó y el tiempo de cada paso.
- **Al entrar t+2:** la ganancia real y el AUC de la campaña de t, para las dos estrategias.

### 9.2 La página Negocio

![Figura 13. Página Negocio del tablero de 202006 (ensayo)](figuras/13_tablero_negocio.png)

De arriba abajo:

| Parte | Qué muestra | Cómo se lee |
|----------------|------------------------------|------------------------------------------|
| Cinco recuadros | Ganancia del mes, ganancia acumulada, AUC de `BAJA+2`, clientes y envíos del modelo elegido en el filtro | La ganancia y el AUC de un mes se conocen dos meses después. Hasta entonces dicen «Pendiente» |
| Ganancia por mes y acumulada | Los dos modelos en el mismo gráfico | Cada modelo tiene su color; uno va con línea continua y el otro punteada. El elegido en el filtro va más grueso. Un mes sin clase no se dibuja: no es un cero |
| Comparación del mes | Una fila por modelo: clientes, envíos, ganancia, AUC y rol (Oficial o Alternativa) | Compara las dos estrategias en el mismo mes |
| Ver detalle mensual | El histórico del modelo elegido, con la columna «Etiquetas hasta» | Dice hasta qué mes se conoce la clase de cada campaña |

**Ejemplo (figura 13), el tablero de 202006 del ensayo:**

- 202005 y 202006 dicen «Pendiente»: su clase se conoce cuando entran 202007 y 202008.
- La ganancia acumulada de MAIN, 640,20 M, suma solo 202001–04.
- En 202001, MAIN ganó 263,45 M y la alternativa 261,25 M.
- Es seguimiento: 2020 no se usó para decidir nada (sección 3).

### 9.3 La página Mantenimiento

![Figura 14. Página Mantenimiento del tablero de 202006 (ensayo): los pasos del mes y las alertas](figuras/14_tablero_mantenimiento.png)

De arriba abajo:

| Parte | Qué muestra | Cómo se lee |
|----------------|------------------------------|------------------------------------------|
| Pasos del mes (en inglés, *DAG*) | 01 Recepción, 02 Validación raw, 03 Ingesta y 03B Imputación. Después, una rama por modelo: 04 Features SQL, 05 Validación matriz y 06 Scoring. Al final, 07 Persistir scores, 08 Estrategia de envío, EVAL Evaluación t+2, 09 CSV y reportes y PUB Publicación | El color sale de los controles registrados: verde, validado; amarillo, con warnings; rojo, error; verde claro con borde punteado, sin registro. «Sin registro» no es ni éxito ni fallo. Un clic en un paso filtra sus alertas |
| Detalle de alertas | Cada alerta del mes: paso, código, columna, qué significa, qué revisar y cuántas filas o columnas toca | Se filtra por severidad o se busca un código, un paso o una columna. Por ejemplo, `GUARD` muestra lo que hizo la guardia |
| Estado de los nodos | Cada paso con su estado y sus segundos | Muestra dónde se fue el tiempo. En 202006, el reentrenamiento (`04_REFRESCO`) tardó 567,3 s |
| Imputación | Si se completaron vacíos | MAIN no imputa: trabaja con los vacíos |
| Exploración | Las dos estrategias y las ideas probadas, con su resultado y su veredicto (etapas 28 y 29) | Sale de `config/exploracion.json` (`dashboard_interactive.py`, `exploration_section`). Si el archivo falta, dice «Exploración no disponible» y el mes sigue |
| Detalle técnico | El modelo que puntuó (su release), los faltantes por columna y el puntaje medio | El release dice qué escalón de la cadena publicó (sección 9.5) |

**Los bloques del mes en el diagrama** (sección 2.2):

- 01 a 03 son el bloque 1, y 03B es el 2.
- En cada rama, 04 y 05 son 3b. El 06 de la alternativa es 3b, y el de MAIN, el 4.
- 07 y 08 son el 4. EVAL, 09 y PUB son el 5.

**Dos cosas que el diagrama de pasos no muestra bien:**

- **La guardia (`03A_GUARDIA`) no tiene casilla.** Sus alertas están en el detalle de alertas y en el estado de los nodos. En la figura 14, «03 Ingesta» dice «sin registro» aunque la guardia reparó 35 columnas: 32 en cero y 3 por familia.
- **El reentrenamiento (`04_REFRESCO`) pinta la casilla «04 Features SQL»** de la rama de MAIN.

### 9.4 Las warnings de un mes y qué quieren decir

La mayoría de las warnings no son fallas. En 202006, el contador marca 252 warnings y 0 errores:

| Alerta | En 202006 | Qué quiere decir |
|----------------------------|------|----------------------------------------------------|
| `CONSTANT_COLUMN` | 206 | Una columna tiene el mismo valor en todos los clientes. Son 103 columnas, contadas una vez por modelo. 88 son cambios contra el mes anterior: sobre todo de las columnas que reparó la guardia (al poner el valor del mes anterior, el cambio da 0 para todos) y algunas que cambian igual para todos, como la antigüedad del cliente. Las otras 15 son productos sin uso ese mes, como cheques y descuentos |
| `GUARD_ZERO_COLUMN_REPAIRED` | 32 | La guardia reparó una columna en cero con el último valor sano de cada cliente |
| `GUARD_FAMILY_COLUMN_REPAIRED`, `GUARD_FAMILY_MOVED_NOT_REPAIRED` | 3 y 3 | Reparó una columna que se movió sola en su familia, o no tocó una familia que se movió entera (sección 5.2) |
| `GUARD_STALE_REFERENCE_ACCEPTED` | 2 | Una columna marcada cuyo último mes sano es demasiado viejo: la guardia toma el mes como nueva referencia (etapa 26) |
| `UNCALIBRATED_WEIGHTED_SCORE` | 2 | El puntaje ordena a los clientes; no es una probabilidad calibrada. Una por modelo |
| `PROVISIONAL_MAIN_TOP_K_POLICY` | 1 | Los envíos son fijos: 4.500 por mes |
| `IMPUTATION_NOT_DEFINED_PRESERVE_MISSING` | 1 | No se completaron vacíos: MAIN trabaja con ellos |
| `NO_REFERENCE`, `SOURCE_FRESHNESS_UNKNOWN` | 1 y 1 | No hay una distribución guardada para comparar el archivo, y el archivo no trae su fecha de actualización. La comparación con el mes anterior la hace la guardia |

En un mes sin columnas reparadas hay muchas menos. En 202001 fueron 33 warnings.

### 9.5 Dónde se ve cada cosa que se puede preguntar en el oral

| Pregunta | Dónde se ve |
|----------------------------------------|----------------------------------------------------|
| ¿Cuánto se ganó y cuánto ganó cada estrategia? | Negocio: recuadros, gráficos y comparación del mes. Con dos meses de atraso |
| ¿Qué escalón de la cadena publicó? | Mantenimiento, detalle técnico: el release. `refresco-<mes>-…` es el reentrenado del mes; `main-opt27-2019-rearmado-v1`, el MAIN fijo. Si no fue el escalón 1, hay además un aviso de la cadena |
| ¿Qué reparó la guardia? | Mantenimiento, detalle de alertas: buscar `GUARD`. Cada alerta dice la columna y el mes de referencia |
| ¿Cuánto tardó cada paso? | Mantenimiento, estado de los nodos |
| ¿Qué se probó para armar el pipeline? | Mantenimiento, exploración |

**Ejemplo del escalón:** en el ensayo, 202001 y 202002 dicen `main-opt27-2019-rearmado-v1`, porque ahí el reentrenamiento todavía no arrancaba (sección 6.4). En 202001 aparece además el aviso `REFRESH_FAILED_FALLBACK_STATIC`. Desde 202003 dicen `refresco-<mes>-…`.

**Cada aviso tiene un texto en palabras comunes** (`dashboard_issues.py`). Por ejemplo, la guardia avisa qué columna reparó y con qué mes de referencia.

**Avisos nuevos de las etapas 24 y 30:**

| Aviso | Qué dice |
|---|---|
| `REFRESH_CUT_MONTH_TIME` | El reloj del mes cortó el reentrenamiento y se publicó el respaldo |
| `COMPARISON_SKIPPED_NO_TIME` | No quedó tiempo para guardar la comparación. La oficial se publicó |
| `PRESENTATION_PLAIN_PAGES` | Las páginas salieron sin el diseño de Quarto |
| `MONTH_OVER_TIME` | El mes pasó los 900 s. Se publicaron igual la lista y el reporte |
| `REFRESH_MONTH_LABELS_SUSPECT` | Un mes del reentrenamiento tiene más bajas de las creíbles |
| `REFRESH_MONTH_LABELS_EXCLUDED` | Ese mes, además, salió del reentrenamiento |
| `INPUT_ROWS_KEPT_EMPTY` | Filas cortadas que se conservaron con valores vacíos |

El nodo `09C_CIERRE` aparece en el control de calidad solo si el cierre recortó algo. El reporte del reentrenamiento guarda el control de la clase mes por mes (`label_check`).

---

## 10. Limitaciones y riesgos

- **El banco tiene 3 meses.** Los intervalos son anchos. Las etapas 26 y 27 tienen intervalos que cruzan el cero.
- **En el banco, el modelo envejece 2 a 4 meses; en clase, 9 a 11.** En clase, reentrenar puede valer más que en el banco.
- **Muchas etapas decidieron con los mismos 3 meses del banco.** Cada una fijó su regla antes de medir, pero el conjunto puede quedar algo ajustado a esos meses.
- **La alternativa no se comparó con otras cantidades de roturas.** Las 5 por mes copian lo que anunció la cátedra (sección 5.3).
- **El escenario roto es una suposición.** Copia lo que anunció la cátedra, pero las roturas reales pueden ser otras. Por eso el peso es 75 % roto y no 100 %.
- **2019 no es 2020.** La pandemia cambia el nivel de bajas y el valor de algunas columnas. En el ensayo, el reentrenamiento perdió en 202003–04 (sección 6.4).
- **Una rotura que la guardia no ve llega entera al modelo.** El punto débil son las roturas suaves de escala (figura 8b).
- **La guardia puede confundir un cambio real con una rotura.** La regla de familias protege de eso solo si la familia entera se mueve.
- **Las 19 familias no se compararon con otras agrupaciones.** Las grandes, como Visa y Master con 25 columnas cada una, bloquean más reparaciones por una falsa alarma (sección 5.2).
- **El tiempo depende de la VM.** El mismo código tardó entre 555 y 596 s en reentrenar. El reloj del mes garantiza los 900 s, pero un reentrenamiento lento cae al respaldo.
- **La reserva de 90 s se midió en un solo mes** (202007). El reporte de 202009 tarda unos segundos más.
- **Parte de la ganancia del reentrenamiento pasa por 90 columnas.** Sin las columnas de toda la historia (`relmaxT`, `relmediaT`, `desdemaxT`), reentrenar gana +1,47 M por mes en lugar de +8,07 M (`experimentos/03_refresco/README.md`). En el banco, las filas de entrenamiento calculan esas columnas con menos meses que los meses nuevos.
- **MAIN se decidió con meses ya mirados.** Las cifras de su construcción probablemente están infladas (sección 2.4).
- **Los envíos son fijos.** 4.500 por mes, haya muchas o pocas bajas. La única alternativa medida perdió dinero (etapa 17).
- **Si el armado de columnas falla antes de entregar la tabla, no hay provisorio.** La oficial arma sus propias columnas solo si le quedan unos 300 s antes del cierre. Si no, el mes queda sin lista. Si el armado falla después, la oficial se publica igual (etapa 24).
- **Un mes de 2020 con más bajas reales** (por ejemplo, por la pandemia) dispara el aviso de la etapa 30 sin necesidad. Sacar el mes solo pasa desde 16,5 %, lejos de cualquier tasa real observada.
- **El umbral de 16,5 % es aproximado:** 1 semilla, 1 mes y dos puntos.
- **Los tres ajustes de la etapa 22 se midieron juntos.** No se sabe cuánto aporta cada uno a los 110,7 s que ganó el mes (sección 7.1).

---

## 11. Preguntas probables del oral

Agrupadas por los cuatro criterios de la nota (sección 1.2). Cada respuesta empieza con la frase corta.

### 11.1 Calidad de los puntajes

**¿La columna `probabilidad` es una probabilidad?**
No: es el puntaje de MAIN y sirve para ordenar. Calibrarlo para enviar desde el 2,5 % perdió 7,99 M por mes, porque la calibración de un mes no sirve para el siguiente (etapa 17).

**¿Por qué 4.500 envíos fijos?**
Porque la curva de ganancia es plana alrededor de 4.500. El mejor corte cambia cada mes y no se puede saber de antemano. Enviar según una probabilidad calibrada perdió 7,99 M por mes.

**¿Por qué MAIN aprende también con `BAJA+1`, si solo paga `BAJA+2`?**
Para tener el doble de ejemplos de clientes que se van; los dos grupos se parecen. El peso 3 le da prioridad a `BAJA+2`: +1,10 M por mes, dentro del ruido. Entrenar solo con `BAJA+2` no se midió. Reordenar los 4.500 con un modelo `BAJA+2` contra `BAJA+1` perdió 0,46 M (etapa 18).

**¿Por qué reentrenar con 4 meses y 3 semillas?**
Porque es lo que entra en el tiempo: 127 s por semilla con 4 meses (etapa 02). En Experimentos Colaborativos, 4 meses empataron con la ventana completa.

**¿No sobreajustaron a 2019?**
No se puede descartar del todo. MAIN se decidió con meses ya mirados. Por eso se afirma MAIN completo (+9,00 M contra el modelo base) y no cada pieza (sección 2.4). En este trabajo, cada regla se fijó antes de medir.

### 11.2 Exploración

**¿Por qué dos estrategias tan distintas?**
Porque son dos respuestas opuestas al mismo problema: la oficial arregla el dato y la alternativa aprende a vivir sin él. El tutor pidió estrategias que no fueran parecidas.

**¿Cuándo usa el pipeline cada estrategia?**
La oficial decide siempre. La alternativa se compara en el reporte y es el último escalón de la cadena (figura 7). La regla se escribió antes de medir.

**¿Por qué no cambian de modelo cuando los datos vienen rotos?**
Porque pierde dinero. Se midió en la etapa 19: con la guardia, cambiar a la comparación perdía 8,80 M en 201910.

**¿Qué pasa si una columna llega en cero?**
La guardia pone a cada cliente su último valor sano. Sin eso, el modelo ve una caída en todos los clientes y la lee como abandono.

**¿La guardia puede dañar un mes sano?**
Sí, un poco. En el escenario limpio, la regla de familias perdió 1,47 M por mes: reparó cambios reales, sobre todo `mpayroll` con el aguinaldo (etapa 21). En el roto ganó +15,77 M.

**¿Con qué criterio se armaron las 19 familias?**
Por producto del banco, con el diccionario de datos de la cátedra, antes de medir. Un cambio real mueve a todo un producto; las roturas de la cátedra tocan columnas sueltas. No se probaron otras agrupaciones (sección 5.2).

**¿Qué pasa si al CSV le faltan clientes?**
Parecerían bajas en los dos meses anteriores. El reentrenamiento controla la tasa de positivos: desde 1,76 % avisa y desde 16,5 % saca el mes. Además, una fila cortada con el cliente legible se conserva (etapa 30).

### 11.3 Medición

**¿Cómo saben que no hay fuga de información?**
Por cómo está armado el trabajo. Las decisiones usan clase solo hasta 201910. El reentrenamiento usa clase hasta t−2. Los rangos de la guardia se fijaron con 2019, sin mirar 2020.

**¿De dónde sale el 75 % roto y 25 % limpio?**
Se fijó antes de medir, porque la cátedra avisó que los meses de la clase vienen modificados. No es 100 % porque las roturas simuladas son una suposición. Las etapas informan también cada escenario por separado (sección 4.3).

**¿Cómo se lee el tablero?**
Tiene dos páginas. Negocio muestra cuánto ganó cada estrategia; la ganancia de un mes aparece dos meses después. Mantenimiento muestra qué pasó en cada paso del mes, cada aviso con qué revisar, el modelo que publicó y la exploración. La mayoría de las warnings no son fallas (sección 9).

### 11.4 Industrialización

**¿Cómo garantizan los 15 minutos?**
Con un solo reloj para todo el mes, con los últimos 90 s reservados para el cierre. Cada paso que se demora se recorta: el reentrenamiento, la comparación o el diseño de Quarto. Con cuatro demoras forzadas, el peor mes tardó 890,9 s (figura 11).

**¿Qué pasa si el reentrenamiento no termina a tiempo?**
El reloj lo corta y se publica el reentrenado del mes anterior. Ese modelo ya está escrito como provisorio, y el reporte deja un aviso. En la VM, con el reentrenamiento demorado, el mes cerró en 827,2 s.

**¿Cuánto tarda un mes y dónde va el tiempo?**
628,4 s en el 202007 sintético, sin demoras. Casi todo es el reentrenamiento, que corre en paralelo con el armado de columnas (sección 7.1 y figura 6).

**¿Cuáles son las etapas mayores del mes?**
Seis bloques: 1 Recepción e ingesta, 2 Guardia e imputación, 3a Reentrenamiento y 3b Features SQL a la vez, 4 Scoring oficial y envíos, y 5 Cierre. Los pasos de cada bloque llevan los nombres del tablero (sección 2.2).

**¿Qué quiere decir que el armado corre con menor prioridad?**
Que el proceso de 3b tiene prioridad de cómputo más baja (`nice 10`) y usa 2 hilos. Además, los hilos de 3a esperan dormidos. Así los dos procesos comparten los 8 vCPU sin frenarse: el mes bajó de 726,7 a 616,0 s (sección 7.1).

**¿Qué pasa si el CSV viene con formato roto?**
El pipeline arma una copia saneada. Por ejemplo, completa una columna que falta y la guardia la repara. Si no se puede arreglar, rechaza el mes, como antes.

**¿Cómo se cambia el modelo oficial?**
Con una línea de configuración. Se agrega un release con su manifiesto y se cambia la estrategia en `config/e2e_trial.json` (sección 8.3).

---

## 12. Ideas abiertas

| Idea | Qué podría ganar | Costo en el mes |
|-----------------------------------|----------------------------------------|-------------------------|
| #28 Promediar el reentrenado con el provisorio | Semillerío de 6 modelos con dos ventanas de meses | 0 s |
| #24 Reparar la escala dividiendo por el cociente medido | Recupera el dato del mes en lugar del viejo | Segundos |
| #26 Guardar cada semilla apenas termina | No pierde las semillas terminadas si se corta el reentrenamiento | 0 s |
| #29 Referencia sin aguinaldo | La guardia no compara contra junio o diciembre | 0 s |
| #30 Lista aunque el CSV no se pueda leer | Publica la lista de t−1 si el archivo es ilegible | Segundos |
| Lista de emergencia sin columnas (idea de la etapa 24) | Cubre el armado que falla antes de entregar la tabla | Segundos |
| #32 Bajas confirmadas en lugar de bajas por ausencia | Un cliente que falta en t y vuelve en t+1 no se dio de baja. Cubre también los faltantes chicos, donde sacar el mes pierde | Un mes de atraso en el reentrenamiento |
| Etapa 31 (opcional): hallazgos menores de la auditoría | `vigilar` que reintenta un mes que falló por tiempo, el `.ready.json` de un reintento y dos guías de instalación desactualizadas | No mueven dinero |

---

## Anexo: términos

| Término | Significado |
|-------------------------|---------------------------------------------------------------------------|
| **M** | Millones de pesos |
| **201908** | Año y mes: agosto de 2019. "201908–10" es agosto a octubre |
| **t, t−2, t+2** | El mes que entra, dos meses antes y dos meses después. El tablero llama «Evaluación t+2» a la evaluación de la campaña de t−2: la mira desde el mes de la campaña |
| **Ganancia** | `1.072.500 × BAJA+2 con estímulo − 27.500 × otros clientes con estímulo` |
| **Punto de equilibrio** | 2,5 % de probabilidad de `BAJA+2`: `27.500 / (1.072.500 + 27.500)`. Desde ahí, enviar el estímulo gana en promedio |
| **Estímulo** | La oferta que el banco envía a un cliente para retenerlo |
| **Envíos** | La cantidad de clientes que reciben el estímulo. El pipeline envía 4.500 por mes |
| **`probabilidad`** | La columna del CSV de salida. Es el puntaje del modelo, sin calibrar: ordena a los clientes, no es una probabilidad de `BAJA+2` |
| **Clase** | Lo que se quiere predecir: `BAJA+1`, `BAJA+2` o `CONTINUA`. El archivo no la trae: se deduce de los meses siguientes (sección 3) |
| **Clase ya conocida** | La clase de un mes que ya se puede calcular. La clase de t se conoce cuando entra t+2 |
| **MAIN** | El modelo de la estrategia final de Experimentos Colaborativos (`PAQ_P3`): LightGBM, 1.653 columnas, 20 semillas, entrenado con 201903–201910 |
| **Reentrenamiento** | MAIN entrenado otra vez cada mes con los 4 meses más recientes con clase ya conocida (t−5 a t−2), 3 semillas. El reloj del mes le pone el tope |
| **Oficial** | La estrategia que decide los envíos: MAIN reentrenado, sobre datos que la guardia reparó |
| **Alternativa** | La segunda estrategia: `modelo_roturas`, un modelo fijo entrenado con columnas rotas a propósito |
| **`control_sin90`** | La comparación anterior a la etapa 27: MAIN fijo con 90 columnas vacías. El banco y el ensayo de 2020 la usaron |
| **Guardia** | El nodo `03A_GUARDIA`. Detecta columnas rotas en el mes que entra y repara las que corresponde |
| **Variables curadas** | Las 30 variables del bloque CURADA de MAIN. No son las 30 que más pesan en MAIN (sección 2.4) |
| **Banco de 2019** | La simulación de producción con meses de 2019. Decide cada merge (sección 4) |
| **Escenario roto** | El banco con columnas rotas a propósito: 201907 con 10 columnas en cero; 201908–10 con una rotura de cada tipo |
| **Escenario limpio** | El banco con los datos tal como vienen |
| **Ganancia esperada** | 75 % de la diferencia en el escenario roto más 25 % de la diferencia en el limpio. El peso se fijó antes de medir |
| **Provisorio** | La lista que el pipeline escribe en `output/` antes de terminar el reentrenamiento, por si algo falla después |
| **Cadena de respaldo** | El orden fijo de modelos que publica el pipeline cuando un paso falla (figura 7) |
| **Reloj del mes** | Un solo cronómetro para todo el mes. Arranca con `procesar` y reserva los últimos 90 s para el cierre (etapa 24) |
| **Bloques del mes** | Las seis etapas mayores de un mes: 1 Recepción e ingesta, 2 Guardia e imputación, 3a Reentrenamiento, 3b Features SQL, 4 Scoring oficial y envíos, 5 Cierre (sección 2.2) |
| **Nodo** | Un paso del mes con su código, por ejemplo `03A_GUARDIA`. El tablero muestra la mayoría como casillas |
| **Features SQL** | El bloque 3b y la casilla 04 del tablero: arma las 1.653 columnas del mes con consultas SQL en DuckDB |
| **Scoring** | Puntuar: darle a cada cliente el puntaje de un modelo. Es la casilla 06 del tablero |
| **`nice`** | La prioridad de cómputo de un proceso en Linux. 0 es la normal. Con 10, el proceso cede el núcleo cuando otro lo pide (sección 7.1) |
| **Cierre** | El bloque 5 del mes: evaluación de t−2, tablero, recibo y `.ready.json`. La **reserva de cierre** son los últimos 90 s del reloj: alcanzan para los bloques 4 y 5 aunque el reentrenamiento use todo el tiempo |
| **Tasa de positivos** | `BAJA+1` y `BAJA+2` sobre las filas de un mes. Controla la clase del reentrenamiento (etapa 30) |
| **Etapa NN** | Un paso del trabajo, con una pregunta, un branch, un `README.md` en `experimentos/NN_<nombre>/` y un veredicto |
| **Merge** | La entrada de un branch a `tp3-pipeline`, la rama de producción |
| **Branch** | Una copia del código donde se prueba un cambio sin tocar la versión de producción |
| **LightGBM** | La librería que entrena los modelos: muchos árboles de decisión chicos, cada uno corrige los errores de los anteriores |
| **DuckDB** | La base de datos del pipeline: un solo archivo, sin servidor, que se consulta con SQL |
| **Quarto** | El programa que le da diseño gráfico a las páginas del reporte |
| **Tablero** | El reporte del mes en HTML (en inglés, *dashboard*). Con Quarto tiene dos páginas, Negocio y Mantenimiento; sin Quarto, tres: Negocio, Data Science y Avisos (sección 9) |
| **Lag y delta** | El valor de una columna uno o dos meses antes (lag) y cuánto cambió desde entonces (delta) |
| **Semilla** | El número que fija el azar de un entrenamiento. Varias semillas son varios modelos que se promedian |
| **AUC** | Qué tan bien ordena un modelo: 1 es un orden perfecto, 0,5 es al azar. Se informa, pero no decide |
| **Intervalo del 95 %** | El rango en el que cae la diferencia de ganancia si se repite el sorteo de clientes. Si no toca el cero, la diferencia no depende de qué clientes tocaron (sección 4.3) |
| **Remuestreo (bootstrap)** | Sortear los clientes de nuevo, con reposición, para ver cuánto cambia un resultado. Se repite 1.000 veces |
| **Fuga de información** | Usar, sin querer, un dato que en la realidad todavía no se tendría. Infla los resultados (sección 3) |
| **Huella sha256** | Un código que se calcula con el contenido de un archivo. Si cambia un solo byte, cambia la huella |
| **Byte a byte** | Dos archivos idénticos en todo su contenido. Se usa para comprobar que un cambio no tocó los puntajes |
| **Release y manifiesto** | La carpeta con los archivos de un modelo y la lista de esos archivos con su huella |
| **Suite de pruebas** | Un grupo de pruebas automáticas del código. Hay tres (sección 8.2) |
| **VM** | Una computadora alquilada en Google Cloud. En clase, el pipeline corre en una |
| **Snapshot** | Una copia completa del disco de la VM, para volver atrás |

## Anexo: reglas de escritura de este informe

Este informe aplica las reglas de ASD-STE100, adaptadas al español:

- Una palabra tiene un solo significado. El anexo de términos define cada palabra técnica.
- Una oración tiene una sola idea y 25 palabras como máximo.
- Un párrafo tiene 6 oraciones como máximo.
- Los verbos están en voz activa y en tiempo simple.
- La información principal va primero.


## Anexo: trazabilidad

Cada etapa tiene su carpeta en `experimentos/`, con un `README.md` (qué se probó, cómo correrlo, resultado y veredicto) y sus resultados.

| Etapa | README del experimento | Resultados |
|--------|----------------------------------------|----------------------------------------------------|
| MAIN | `artifacts/models/releases/main-opt27-2019-rearmado-v1/training.json` (cómo está armado) | Fuera del repositorio: informe de Experimentos Colaborativos (`feature_historico`) y su rama `feat/optuna-paq-p3`, `resultados/optuna/` |
| 01 | `experimentos/01_banco_2019/README.md` | `experimentos/01_banco_2019/resultados/` |
| 02 | `experimentos/02_tiempos_entrenamiento/README.md` | `experimentos/02_tiempos_entrenamiento/resultados/` |
| 03 | `experimentos/03_refresco/README.md` | `experimentos/03_refresco/resultados/comparacion.json` |
| 04–05 | `experimentos/04_meses_rotos/README.md`, `experimentos/05_costo_meses_rotos/README.md` | `experimentos/05_costo_meses_rotos/resultados/costo_meses_rotos.json` |
| 06–08 | `experimentos/06_detector_columnas/README.md`, `experimentos/07_detector_cascada/README.md` (la 08 no tiene carpeta propia) | `experimentos/06_detector_columnas/resultados/medicion_detector.json` y siguientes |
| 09–12 | `experimentos/09_reparar_ceros/README.md` a `experimentos/12_integrar_guardia/README.md` | `experimentos/09_reparar_ceros/resultados/ganancia_esperada.json` y siguientes |
| 13, 17, 18 | `experimentos/13_promedio_puntajes/`, `17_envios_calibrados/`, `18_reordenar_baja1/` | `promedio.json`, `calibracion.json`, `reordenar.json` |
| 15 | `experimentos/15_ensayo_2020/README.md` | `experimentos/15_ensayo_2020/resultados/ensayo.json` |
| 16, 20 | `experimentos/16_modelos_repo/README.md` (la 20 no tiene carpeta propia) | `artifacts/models/releases/` |
| 19 | sin carpeta propia: el resultado está en `config/exploracion.json` | `config/exploracion.json` |
| 21, 26 | `experimentos/21_familias_guardia/README.md`, `experimentos/26_antiguedad_guardia/README.md` | `…/ganancia_esperada.json` |
| 22, 23, 25, 27 | `experimentos/22_columnas_una_vez/` a `experimentos/27_modelo_roturas/` | `…/sintetico_vm*.json`, `…/formato_vm.json` |
| 24 | `experimentos/24_tope_900/README.md` | `experimentos/24_tope_900/resultados/` (`peor_mes_vm.json`, `identidad_vm.json`, un JSON por demora). Commit `f9f6ef0`, merge `86770e6` |
| 28, 29 | `experimentos/28_contenido_exploracion/README.md`, `experimentos/29_exploracion_dashboard/README.md` | `config/exploracion.json` |
| 30 | `experimentos/30_clientes_faltantes/README.md` | `experimentos/30_clientes_faltantes/resultados/` (`tasas_2019.json`, `escenario_2019.json`, `escenario_2019_25.json`). Commit `97e23da`, merge `f5fcb6a`; en la exploración, `8cb198f` (merge `bc04573`) |

**Código en el pipeline de cada etapa.** Las rutas sin carpeta son de `src/churn_pipeline/`. Las pruebas están en `tests/` y `duckdb_tests/`.

| Etapa | Código en el pipeline | Prueba |
|--------|------------------------------------------------|----------------------------------|
| MAIN, 16, 20 | `artifacts/models/releases/main-opt27-2019-rearmado-v1/`; `releases.py` (`verify`); `sql/duckdb/008_features_paq_main.sql` | — |
| 03 | `refresh.py` (`run_refresh`, `train_package`); `scoring.py` (`NativeEnsemble`) | `duckdb_tests/test_refresh.py` |
| 06, 07, 09, 12 | `guard.py` (`signals`, `detect`, `repair`, `run_guard`); `config/guard_ranges.csv` | `duckdb_tests/test_guard.py` |
| 21 | `guard.py` (`load_families`, `family_choice`, `repair_alone`); `config/guard_families.json` | `duckdb_tests/test_guard.py` |
| 22 | `workflow.py` (`build_worker`, `SHARED_BUILDER_THREADS`, `SHARED_BUILDER_NICE`); `refresh.py` (`_child`); `scoring.py` (`score_matrix`) | `duckdb_tests/test_refresh.py`, `tests/test_scoring.py` |
| 23 | `workflow.py` (`write_provisional`, `official_with_backup`, `publish_list`); `refresh.py` (`fallback_release`, `latest_refresh`) | `duckdb_tests/test_workflow.py` |
| 24 | `workflow.py` (`CLOSING_RESERVE_SECONDS`, `build_wait_until`, `skip_comparison`, `presentation_or_plain`); `refresh.py` (`refresh_limit`) | `tests/test_tiempo_del_mes.py`, `duckdb_tests/test_workflow.py` |
| 25 | `validation/sanitize.py` (`sanitize_csv`); `pipeline.py` (`validate_received`) | `tests/test_validation_sanitize.py` |
| 26 | `guard.py` (`check_max_reference_age`, `stale_marks`) | `duckdb_tests/test_guard.py` |
| 27 | `tools/train_roturas_2019.py`; `artifacts/models/releases/roturas-estatico-201903-10-v1/`; `config/e2e_trial.json` | — |
| 28, 29 | `dashboard_interactive.py` (`exploration_section`); `tools/build_quarto_dashboards.py` (`native_page`); `config/exploracion.json` | `tests/test_dashboard.py` |
| 30 | `refresh.py` (`check_labels`, `label_check`); `validation/sanitize.py` (`kept_client`) | `duckdb_tests/test_refresh.py`, `tests/test_validation_sanitize.py` |
| 01, 02, 04, 05, 08, 10, 11, 13, 17, 18, 19 | No entraron al pipeline: solo existe el experimento (la 19, también en `config/exploracion.json`) | — |

Las figuras se regeneran con `informe/scripts/generar_todo.py` (ver `informe/README.md`). Las figuras 13 y 14 son capturas del tablero de 202006 del ensayo, tomadas con Chrome sin ventana.
