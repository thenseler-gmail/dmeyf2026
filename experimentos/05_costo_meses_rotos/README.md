# 05 · Cuánto cuestan los meses rotos

**La pregunta.** ¿Cuánto dinero pierde el pipeline actual de `tp3-pipeline` (el modelo oficial, MAIN, reentrenado cada mes) cuando le llegan meses rotos como los de la clase?

- **El banco de 2019** (experimento 01) es una simulación de producción: el pipeline real procesa 201908, 201909 y 201910 como si fueran meses nuevos, y la ganancia se mide con la clase de 2019.
- **Los meses rotos** son los del experimento 04: 201907 con 10 columnas en cero (hace de junio de 2020) y 201908, 201909 y 201910 con una rotura de cada tipo (hacen de julio, agosto y septiembre de 2020).

**Para qué sirve.** Es una medición, no una estrategia. Da cuánto dinero hay en juego con los meses rotos y en qué meses. Cualquier defensa (detectar y reparar columnas, un modelo más resistente, una regla para elegir modelo) se va a comparar contra este número.

## Cómo se mide

| | Corrida limpia (ya hecha) | Corrida rota (esta) |
| --- | --- | --- |
| Pipeline | `tp3-pipeline` con el reentrenamiento mensual (experimento 03, fase B) | lo mismo |
| CSV | los de 2019 sin tocar | los rotos del experimento 04 |
| Estrategia oficial | MAIN reentrenado cada mes (4 meses, 3 semillas) | lo mismo |
| Estrategia de comparación | un estático, que no se reentrena (sin las 90 columnas de toda la historia) | lo mismo |

Lo único que cambia son los CSV. La diferencia de ganancia, rota menos limpia, mes por mes y para las dos estrategias, es lo que cuestan los meses rotos. La precisión es la del evaluador del banco: se remuestrean clientes dentro de cada mes, sin contar la variación de un mes a otro. Un mes que el pipeline no llegue a publicar cuenta como ganancia 0.

**Controles fijados antes de correr** (si falla alguno, la comparación no vale):
1. Los CSV rotos que se rehacen en la VM son idénticos a los de la Mac (`esperado.json`).
2. La corrida limpia es la correcta: la oficial publicó 215,05 / 268,95 / 300,85 M.
3. El modelo reentrenado para 201908 usa 201903–06, que no están rotos: tiene que ser idéntico, semilla por semilla, al de la fase A. Así se comprueba que el código actual de `tp3-pipeline` (que suma los tableros nuevos) entrena igual que el de la corrida limpia.

## Cómo correrlo

En una VM (`c2d-highmem-8`, unos 60 minutos), desde `dmeyf2026/`:

```bash
nohup setsid experimentos/05_costo_meses_rotos/correr_vm.sh > corrida_costo.log 2>&1 < /dev/null &
```

El guion corre las pruebas del repo, rehace los CSV rotos, corre el banco con `../04_meses_rotos/parametros_roto.json`, los controles y la comparación, y apaga la VM al terminar. Necesita en `runs/`: los CSV limpios (`banco_2019_csv/`), el estático (`banco_2019_releases/`), los paquetes de la fase A (`refresco_2019_releases/`) y la corrida limpia de la fase B en `base_limpia_fase_b/`.

Los dos pasos finales también se pueden correr solos (tardan segundos):

```bash
.venv/bin/python experimentos/05_costo_meses_rotos/01_verificar_corrida.py
.venv/bin/python experimentos/05_costo_meses_rotos/02_comparar.py
```

## Archivos

| Archivo | Qué hace |
| --- | --- |
| `esperado.json` | Lo fijado antes: sha256 de los CSV rotos, ganancia limpia de la oficial, estrategias, paquete de control |
| `correr_vm.sh` | La corrida completa en la VM |
| `01_verificar_corrida.py` | Los tres controles. Informa también meses sin publicar, de dónde salió el modelo de cada mes (reentrenado o respaldo), tiempos y avisos de la validación del CSV |
| `02_comparar.py` | Pérdida por mes y estrategia, con el evaluador del banco |
| `resultados/` | `corrida.json`, `costo_meses_rotos.json` y la salida completa del evaluador |

## Resultado

**Los meses rotos del escenario le cuestan al pipeline actual 34,83 M por mes** (IC 95 %: [−44,59 ; −25,86]), un 13 % de su ganancia limpia. En los tres meses de la clase son unos 105 M.

Corrida en una VM `c2d-highmem-8`: 58 minutos. **Los tres controles salieron bien:**
- los 10 CSV rotos son idénticos a los de la Mac;
- la corrida limpia es la de la fase B (215,05 / 268,95 / 300,85 M);
- el modelo reentrenado para 201908 es idéntico al de la fase A en las 3 semillas.

Las pruebas del repo pasaron (157, 98 y 12). Todo está en `resultados/`.

**Estrategia oficial: MAIN reentrenado cada mes**

| Mes | Limpia (M) | Rota (M) | Diferencia (M) | IC 95 % (M) | AUC limpia | AUC rota |
| --- | ---: | ---: | ---: | --- | ---: | ---: |
| 201908 | 215,05 | 172,15 | −42,90 | [−59,79 ; −24,48] | 0,9134 | 0,9009 |
| 201909 | 268,95 | 237,05 | −31,90 | [−48,33 ; −16,31] | 0,9198 | 0,9076 |
| 201910 | 300,85 | 271,15 | −29,70 | [−42,57 ; −15,23] | 0,9270 | 0,9231 |
| **Promedio** | | | **−34,83** | **[−44,59 ; −25,86]** | | |

**Estrategia de comparación: estático sin las 90 columnas de toda la historia**

| Mes | Limpia (M) | Rota (M) | Diferencia (M) | IC 95 % (M) | AUC limpia | AUC rota |
| --- | ---: | ---: | ---: | --- | ---: | ---: |
| 201908 | 216,15 | 174,35 | −41,80 | [−59,22 ; −23,21] | 0,9127 | 0,8987 |
| 201909 | 251,35 | 241,45 | −9,90 | [−26,51 ; +6,08] | 0,9153 | 0,9065 |
| 201910 | 296,45 | 255,75 | −40,70 | [−58,52 ; −23,46] | 0,9256 | 0,9164 |
| **Promedio** | | | **−30,80** | **[−40,45 ; −20,28]** | | |

**Qué se aprende:**
- **El pipeline no se frena.** Publica los tres meses, y los tres entran en los 15 minutos: 805, 786 y 626 s, casi lo mismo que en la corrida limpia (830, 832 y 626 s). El reentrenamiento corre en los tres meses.
- **La mayor parte de la pérdida está al puntuar, no al reentrenar.** En 201908 el modelo reentrenado es idéntico al de la corrida limpia, porque se entrena con 201903–06, que no están rotos. Aun así se pierden 42,90 M: el modelo está bien, pero recibe columnas rotas en el mes que puntúa (y en 201907, que entra como historia).
- **Reentrenar con un mes roto no tiene un costo claro.** Las ventanas de 201909 y 201910 incluyen 201907 (10 columnas en cero). En 201909 la oficial perdió 22 M más que el estático, y en 201910 perdió 11 M menos. Con intervalos de ±15 M por mes, no hay un patrón.
- **El nodo 02 (validación del CSV) no avisó nada.** En el pipeline mensual corre sin un mes de referencia contra el cual comparar. Por eso solo informa `NO_REFERENCE` y `SOURCE_FRESHNESS_UNKNOWN`, igual que con los meses limpios.
- **El reentrenamiento le sigue ganando al estático, pero por menos:** +2,93 M por mes con los meses rotos, contra +6,97 M por mes con los limpios.

**Qué precisión tiene:** el intervalo viene de remuestrear clientes dentro de cada mes, con las decisiones de envío fijas. No incluye la variación de un mes a otro. Además, el número vale para este escenario: 25 roturas, de intensidad media, entre las 30 columnas que más pesan en MAIN, con las dos más importantes en cero en 201907. Los meses de la clase pueden venir más o menos rotos. Como en cada mes hay cinco roturas a la vez, no se puede separar cuánto cuesta cada tipo.

**Para qué sirve:** cualquier defensa contra los meses rotos se compara con este número. Puede ser detectar y reparar columnas, un modelo más resistente o una regla para elegir modelo. Lo máximo que puede recuperar en este escenario son 34,83 M por mes.
