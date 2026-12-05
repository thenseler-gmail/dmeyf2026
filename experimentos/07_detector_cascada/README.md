# 07 · La cascada del detector: rangos por distancia

**La pregunta.** ¿El detector de columnas rotas (experimento 06) deja de marcar para siempre columnas que ya se arreglaron si, al compararlas con un mes lejano, usa rangos normales sacados a esa misma distancia?

**El problema.** Cuando una columna está rota en el mes anterior, el detector la compara con su último mes sano, que puede estar 2, 3 o 4 meses atrás. Pero lo normal de cada columna se había medido solo entre meses consecutivos. Entre meses más separados, los clientes cambian más y los días de mora crecen. Entonces la columna sale de su rango, queda marcada, y el mes siguiente se compara con un mes todavía más lejano: es la **cascada**.

En el experimento 06, la cascada dejaba marcadas `Master_status` y `Visa_Finiciomora`, dos columnas que pesan en el modelo principal (MAIN). En clase, junio llega con 49 columnas en cero, así que julio, agosto y septiembre se van a comparar con mayo en esas columnas.

**El cambio (uno solo).** Para cada columna hay rangos normales a 1, 2, 3 y 4 meses de distancia, sacados de los mismos meses sanos de 2019 (201901–07). Hay 6, 5, 4 y 3 pares de meses para cada distancia. Si la referencia está a k meses, se usa el rango de k meses.

Todo lo demás es igual al experimento 06: las señales, los márgenes, los escenarios y la forma de contar. El rango a 1 mes es el mismo, y el detector del experimento 06 no se modifica.

**Criterio, fijado antes de medir.** La versión por distancia se adopta si se cumplen las dos condiciones:
- sumando las pruebas A, B y C, las falsas alarmas bajan;
- las roturas encontradas (simuladas y reales, en A, B y D) no bajan.

## Cómo correrlo

En la Mac, desde `dmeyf2026/` (menos de un minuto). Necesita los resultados del experimento 06 y sus CSV en `runs/`: los limpios, los del escenario de la clase y los del escenario de confirmación.

```bash
.venv/bin/python experimentos/07_detector_cascada/01_rangos_por_distancia.py
.venv/bin/python experimentos/07_detector_cascada/02_medir.py
```

## Archivos

| Archivo | Qué hace |
| --- | --- |
| `cascada.py` | El detector del experimento 06, con el rango de la distancia de cada referencia |
| `01_rangos_por_distancia.py` | Rangos a 1–4 meses → `resultados/rangos_por_distancia.csv` |
| `02_medir.py` | Las pruebas A–D con las dos versiones, el criterio y los controles → `resultados/medicion_cascada.json` y `resultados/marcas_*.csv` |

## Resultado

**Se adopta la versión por distancia: la cascada en las columnas que pesan desaparece, sin perder detección.** Corrida en una Mac: menos de un minuto en total y 0,6 s de detector por mes.

**Controles OK:**
- el rango a 1 mes es idéntico al del experimento 06;
- toda celda comparada con el mes anterior da la misma marca en las dos versiones (solo cambian las de referencia lejana: 3 en el escenario de la clase, 2 en el de confirmación);
- la lectura de los CSV y la regla, igual que en el 06.

| Prueba | Falsas alarmas: 06 → por distancia | Roturas encontradas |
| --- | --- | --- |
| A. Escenario de la clase | 21 → **16** | iguales: 23/25 simuladas, 10/16 reales |
| B. Confirmación | 16 → **18** | iguales: 18/25 simuladas, 10/16 reales |
| C. Meses sanos 201908–10 | 16 → 16 | — |
| D. Ceros reales de 201910 | — | iguales: 8/14 |
| **Criterio** | **A+B+C: 53 → 50** | **A+B+D: 69 → 69** |

**Qué cambia:**
- **Desaparecen las 5 falsas alarmas de la cascada en columnas que pesan:** `Master_status` (4,8 % de MAIN) en 201909–10 y `Visa_Finiciomora` (4,3 %) en 201908–10.
- **Aparecen 2 falsas alarmas nuevas,** en el escenario de confirmación: `mrentabilidad` (1,2 %) en 201908 y 201909, comparada con 201906. Esa columna tiene una rotura real en 201905, así que su rango a 2 meses sale de solo 3 pares y queda angosto. Es el riesgo anotado antes de medir.
- **Quedan 3 cascadas en columnas que casi no pesan** (`minversion1_pesos` y `cinversion1`, menos de 0,05 %). Empiezan con falsas alarmas a 1 mes, que este cambio no toca.

Pesando por la importancia en MAIN, la mejora es mayor de lo que dice el conteo: salen 5 falsas alarmas de columnas del 4 % al 5 %, y entran 2 de una del 1,2 %.

**Reproducibilidad:** las marcas y las pruebas salen idénticas en dos corridas. En algunas correlaciones de los rangos lejanos cambia el decimal 15, por el orden de las sumas en paralelo de DuckDB, sin efecto en ninguna marca.

**Veredicto:** por el criterio fijado antes de medir, el detector sigue con rangos por distancia. Como el del experimento 06, queda en su branch hasta comparar con el detector de Clara.
