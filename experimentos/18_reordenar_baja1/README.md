# 18 · Reordenar con un segundo modelo, `BAJA+2` contra `BAJA+1`

**La pregunta.** Entre los 4.500 clientes que hoy reciben el estímulo hay más `BAJA+1` que `BAJA+2` (en el escenario limpio, 472 / 385 / 415 contra 308 / 358 / 388 en agosto, septiembre y octubre de 2019). Cada `BAJA+1` estimulado cuesta 27.500 y no deja nada. ¿Gana más dinero reordenar el puntaje con un segundo modelo que distingue a los que se van en dos meses de los que se van el mes que viene?

- **Por qué pasa.** El modelo oficial entrena `BAJA+1` y `BAJA+2` como positivos, con peso 1 y 3: aprende a poner arriba a los que se van pronto, sin distinguir el mes.
- **Por qué no se los saca de la lista.** Sacar un `BAJA+2` por error cuesta 39 veces lo que ahorra sacar un `BAJA+1`. Por eso se reordena: un `BAJA+2` dudoso baja unos puestos, no queda afuera.

## Cómo se mide (fijado antes de medir)

- **Segundo modelo.** Para cada mes t, se entrena solo con los clientes que se fueron (`BAJA+2` = 1, `BAJA+1` = 0) de los mismos meses que el refresco del modelo oficial, t−5 a t−2. Son unas 5.000 filas.
  - **Columnas:** las 152 crudas del mes y su cambio contra el mes anterior.
  - **Hiperparámetros fijos, sin buscar:** 15 hojas, al menos 50 clientes por hoja, tasa de aprendizaje 0,05, 300 árboles, 50 % de columnas y 80 % de filas por árbol.
  - **Semillas:** las tres primeras de producción, promediadas.
- **Cómo se combinan.** Si `s` es el puntaje oficial y `q` la probabilidad de `BAJA+2` entre los que se van, el puntaje combinado es `s / (1 − s) × q / (1 + 2q)`. Como el oficial entrena con pesos 1 y 3, este producto ordena por `BAJA+2` contra el resto. No tiene ningún número para elegir.
- **Envíos.** Los mismos 4.500, los de mayor puntaje combinado.
- **Datos.** Las corridas del experimento 12: el pipeline actual con la guardia de datos, en la simulación de producción con 2019, meses 201908–10, escenario roto (como los meses de la clase) y limpio. El modelo oficial no se reentrena: se usan los puntajes que publicó.
- **Ganancia esperada.** Diferencia contra los 4.500 publicados, promedio de los 3 meses, 75 % escenario roto y 25 % limpio (el peso de los experimentos 09 a 13 y 17). Se adopta si es mayor que 0.
- **Se informa además:** cuántos `BAJA+1`, `BAJA+2` y `CONTINUA` reciben el estímulo antes y después, cuántos envíos cambian, y qué tan bien separa el segundo modelo `BAJA+2` de `BAJA+1` (AUC entre los que se van, en el mes que se envía).
- **Controles.** La oficial recalculada da lo publicado en el experimento 12. La clase que arma el pipeline coincide con la de la simulación en los meses de entrenamiento. Con `q` constante, los envíos son los 4.500 publicados. Ningún mes de entrenamiento pasa de t−2.

```bash
# desde la raíz del repo; --runs es la carpeta runs/ con las corridas del experimento 12 y fuente_main/
.venv/bin/python experimentos/18_reordenar_baja1/01_reordenar.py --runs runs
```

Tarda unos 35 segundos en la Mac (unos 3,5 s por mes para el segundo modelo) y usa unos 3,4 GB de memoria. Escribe `resultados/reordenar.json`. Dos corridas seguidas dan el mismo resultado.

## Resultado

**Ganancia esperada: −0,46 M por mes** (intervalo del 95 %: −4,40 a +3,74). No gana: **no se adopta ni queda como alternativa.**

| Escenario | 201908 | 201909 | 201910 | Promedio por mes |
| --- | --- | --- | --- | --- |
| Roto (75 %) | +4,40 M | −9,90 M | +4,40 M | −0,37 M (−5,39 a +4,98) |
| Limpio (25 %) | −1,10 M | +1,10 M | −2,20 M | −0,73 M (−4,57 a +2,92) |

- **El segundo modelo separa poco.** Su AUC para distinguir `BAJA+2` de `BAJA+1` entre los que se van va de 0,66 a 0,70.
- **Saca pocos `BAJA+1` y entran `CONTINUA`.** Cambian entre 198 y 280 de los 4.500 envíos por mes. Los `BAJA+1` estimulados bajan solo entre 3 y 15 por mes (en el limpio de agosto, de 472 a 466), y su lugar lo ocupan casi siempre clientes `CONTINUA`.
- **La asimetría manda.** Sacar 15 `BAJA+1` ahorra 0,41 M; perder un `BAJA+2` cuesta 1,07 M. En septiembre del escenario roto se perdieron 9 `BAJA+2` estimulados: −9,90 M.
- **Lo que se aprende:** cambiar `BAJA+1` por los clientes siguientes del ranking tiene poco techo, porque esos clientes son casi todos `CONTINUA`. El dinero está en encontrar más `BAJA+2` cerca del envío 4.500.
- **Tiempo:** el segundo modelo tarda unos 3,4 s por mes.
- **Controles:** la oficial recalculada da lo publicado en el experimento 12; la clase del pipeline coincide con la de la simulación en 201903–08; con `q` constante, los envíos son los 4.500 publicados; ningún mes de entrenamiento pasa de t−2.
- **Precisión:** los intervalos salen de remuestrear clientes dentro de cada mes. No incluyen la variación de un mes a otro, que con 3 meses no se puede estimar.
