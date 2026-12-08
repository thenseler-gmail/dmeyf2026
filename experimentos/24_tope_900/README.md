# Etapa 24 — El mes nunca pasa los 15 minutos

## Qué se busca
La consigna da 15 minutos (900 s) por mes, desde que se copia el archivo hasta que están la lista y el reporte. El tutor aclaró que se mide el total: un mes de más de 900 s es una falla, aunque la lista provisoria ya esté escrita.

Hasta esta etapa nada lo garantizaba:
- el reentrenamiento tenía un tope fijo de 700 s, que contaba desde que arrancaba él y no desde que arrancaba el mes;
- si el archivo tardaba en cargarse, el reentrenamiento se cortaba igual a los 700 s, y el mes podía pasar los 900;
- si Quarto fallaba, el mes terminaba sin reporte;
- si el armado de columnas tardaba más que el reentrenamiento, el pipeline lo esperaba hasta los 900 s y el mes fallaba.

**Con un mes normal, el pipeline publica exactamente lo mismo que antes.**

## Cómo funciona
**Un solo reloj para todo el mes.** Arranca con el mes. Los últimos 90 s quedan reservados para el cierre: puntuar con el modelo elegido, guardar las campañas, armar el reporte y publicar. El cierre medido en la VM tarda unos 24 s, Quarto incluido.

| Paso | Antes | Ahora |
|---|---|---|
| Reentrenamiento | Tope fijo de 700 s desde que arranca | Puede correr hasta que al mes le queden 90 s (unos 770 s en un mes normal: corta menos que antes) |
| Armado de columnas y comparación | Se esperaban hasta los 900 s | Se esperan hasta que al mes le queden 90 s; si el reentrenamiento del mes ya terminó, 14 s antes, para que entre puntuarlo. El armado manda la tabla y la lista provisoria apenas las tiene, así que si la comparación no termina, se publica la oficial igual, con el modelo reentrenado del mes |
| Comparación | Siempre | Si quedan menos de 15 s, no se guarda (la oficial ya está) |
| Quarto | Hasta 60 s; si fallaba, el mes fallaba | Usa lo que queda menos 10 s; si no entra, falla o se pasa, se publican las mismas páginas sin el diseño de Quarto |
| Mes de más de 900 s | Fallaba sin reporte | Publica lista y reporte, y avisa que pasó el tiempo |

El reloj de los cortes cuenta desde que arranca `procesar`. Entre el arranque del programa y ese reloj hay 0,4 s (medido en la VM). En clase conviene copiar el archivo y lanzar `procesar` en la misma línea:

```bash
cp <archivo>/202008.csv input/ && .venv/bin/python -m churn_pipeline procesar input/202008.csv --root <root> --config <root>/workflow.json
```

## Qué ve el reporte
Avisos nuevos, con texto en la página de warnings:
- `REFRESH_CUT_MONTH_TIME`: el reentrenamiento se cortó para no pasar los 15 minutos, y se usó el modelo de respaldo;
- `COMPARISON_SKIPPED_NO_TIME`: no quedaba tiempo para el modelo de comparación;
- `PRESENTATION_PLAIN_PAGES`: el reporte salió sin el diseño de Quarto, con el mismo contenido;
- `MONTH_OVER_TIME`: el mes pasó los 15 minutos y se publicó igual.

Los dos últimos quedan en un nodo nuevo, `09C_CIERRE`, que solo aparece si el cierre tuvo que recortar algo.

## Configuración
`config/e2e_trial.json`: `refresh.max_seconds` pasa de 700 a 900. El tope que de verdad corre es el menor entre ese valor y lo que le queda al mes antes de su cierre. Las constantes del cierre están en `src/churn_pipeline/workflow.py` (`CLOSING_RESERVE_SECONDS` = 90 y las que siguen).

## Cómo se prueba
**Demoras de prueba.** La variable de entorno `CHURN_DEMORA_PRUEBA` inyecta demoras en cuatro puntos (`src/churn_pipeline/demoras_prueba.py`). En producción no existe y no hace nada.
- `reentrenamiento=S`: el reentrenamiento espera S segundos antes de entrenar.
- `armado=S`: el armado espera S segundos después de la lista provisoria, antes de la comparación.
- `quarto=S`: Quarto tarda S segundos, con el mismo tope que el real.
- `ingesta=S`: S segundos de más antes del reentrenamiento, como si el archivo tardara en cargarse.

**En la Mac:**
- `tests/test_tiempo_del_mes.py` cubre las demoras, el salteo de la comparación y Quarto con el tiempo que queda.
- `duckdb_tests/test_refresh.py` cubre el reentrenamiento cortado por el reloj del mes, y cuatro meses enteros con 120 s de mes y una demora cada uno (reentrenamiento; armado; armado con un reentrenamiento del mes que terminó bien, que se tiene que publicar; e ingesta con reentrenamiento).
- `duckdb_tests/test_workflow.py` cubre el resultado parcial del armado (si se demora, si muere, si llega el final, o si el parcial es grande y nadie lo lee todavía), Quarto que falla o no tiene tiempo, y el mes publicado fuera de tiempo.

**En la VM** (`correr_vm.sh`, sobre copias de la base de junio del ensayo):
1. el 202007 sintético con el código de `tp3-pipeline` (tope de 700 s) y con el de esta etapa: puntajes, campañas y CSV para marketing idénticos byte a byte, y el reentrenamiento del mes (`01_controlar.py identidad`);
2. el mismo mes con cada demora (`reentrenamiento=900`, `armado=900`, `quarto=900` e `ingesta=300`): cada uno tiene que terminar en 900 s o menos, con lista, reporte y su aviso (`01_controlar.py forzado`). En el del armado, además, se tiene que publicar el reentrenado del mes (`--publica REFRESHED`);
3. el peor mes de las seis corridas (`01_controlar.py resumen`).

**El ensayo final** (`experimentos/15_ensayo_2020/correr_vm.sh`, paso 8) suma, en otra copia de la base de junio, el 202007 sintético con el reentrenamiento demorado.

## Resultado
**Cumple el criterio de merge.** VM (c2d-highmem-8), 202007 sintético:

| Corrida | Mes | Qué publicó | Aviso |
|---|---|---|---|
| Código de antes (tope de 700 s) | 626,9 s | reentrenado del mes | — |
| Esta etapa, sin demoras | 628,4 s | reentrenado del mes, idéntico byte a byte | — |
| Reentrenamiento que no termina | 827,2 s | reentrenado del mes anterior (cortado a los 731 s) | `REFRESH_CUT_MONTH_TIME` |
| Comparación que no termina | 815,3 s | reentrenado del mes | `COMPARISON_SKIPPED_NO_TIME` |
| Quarto que no termina | **890,9 s** (el peor) | reentrenado del mes, páginas sin Quarto | `PRESENTATION_PLAIN_PAGES` |
| Archivo que tarda 300 s en cargarse | 829,0 s | reentrenado del mes anterior (cortado a los 461 s) | `REFRESH_CUT_MONTH_TIME` |

- **Sin demoras:** puntajes, campañas y CSV para marketing idénticos byte a byte. El reentrenamiento terminó a los 604,6 s, con un tope de 771,7 s (antes, 700): corta menos que antes.
- **Con demoras:** las cuatro publican lista y reporte en 900 s o menos, con su aviso.
- **Suites:** 195, 163 y 12 pruebas OK.
- **Corregido en la VM:** en la primera corrida, con la comparación demorada, el pipeline esperaba la comparación hasta el cierre y después ya no le quedaba tiempo para puntuar el reentrenado del mes, que estaba listo: publicaba el del mes anterior. Ahora la espera deja lugar para puntuarlo (14 s). Se repitieron el mes sin demoras y el de la comparación demorada. Los otros tres escenarios no pasan por ese cambio (en dos se cortó el reentrenamiento y en el de Quarto el armado ya había terminado) y quedan de la primera corrida.
- **Ganancia:** sin demoras, la misma lista: igual por construcción. Con demoras, una lista y un reporte a tiempo en lugar de un mes fallido.

Los resultados están en `resultados/` (`identidad_vm.json`, un JSON por demora y `peor_mes_vm.json`).
