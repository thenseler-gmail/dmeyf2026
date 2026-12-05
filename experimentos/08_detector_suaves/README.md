# 08 · Roturas suaves: márgenes según la estabilidad de cada columna

**La pregunta.** ¿El detector de columnas rotas ve más roturas suaves si el margen de cada columna depende de cuánto varía esa columna estando sana, sin sumar falsas alarmas que pesen más que lo que gana?

**El problema.** El detector (experimentos 06 y 07) estira lo normal de cada columna con márgenes parejos: +0,10 en ceros y vacíos, la mitad del mínimo en la correlación y un 20 % en el cociente. Hay columnas muy estables: su cociente sano varía menos de 10 %, y en varias da 1,0 todos los meses. En esas, una escala ×1,2 cae dentro del margen y nunca se ve. En el escenario suave del experimento 06 se escapaban las 3 escalas y 2 de 3 mezclas.

**El cambio (uno solo).** El margen de cada columna es lo que varió estando sana (máximo − mínimo de sus meses sanos), con un piso chico: 0,02 en fracciones y correlación, y 3 % en el cociente. Las columnas estables quedan con márgenes finos y las volátiles, con márgenes anchos. Lo demás es igual al experimento 07: señales, rangos por distancia y referencia al último mes sano.

**Criterio, fijado antes de medir.** Cada celda pesa la importancia de su columna en el modelo principal (MAIN). Se adopta la versión nueva si G > L:
- **G:** el peso de las roturas que pasa a encontrar en un escenario nuevo (E: otra semilla, roturas suaves, nadie lo miró);
- **L:** el peso de las falsas alarmas que agrega en los meses sanos.

Se informan también las pruebas de siempre (A–D).

## Cómo correrlo

En la Mac, desde `dmeyf2026/` (unos 2 minutos). Necesita los resultados y los CSV de los experimentos 04, 06 y 07.

```bash
.venv/bin/python experimentos/08_detector_suaves/00_escenario_e.py
.venv/bin/python experimentos/08_detector_suaves/01_medir.py
```

## Archivos

| Archivo | Qué hace |
| --- | --- |
| `escenario_e.json`, `parametros_e.json` | El escenario E, para la herramienta del experimento 04 |
| `00_escenario_e.py` | Escribe los CSV de E y corre los controles del experimento 04 (reusa el paso del experimento 06) |
| `suaves.py` | La regla nueva, sobre el detector del experimento 07 |
| `01_medir.py` | Las dos versiones sobre A–E, el criterio y los controles → `resultados/medicion_suaves.json` y `resultados/marcas_*.csv` |

## Resultado

**No se adopta: ve más roturas suaves, pero triplica las falsas alarmas, y esas pesan más en el modelo que lo que gana.** El detector sigue con la versión del experimento 07.

Corrido en una Mac, en unos 2 minutos. Los controles salieron bien: 100 de 100 en el escenario E, la lectura de los CSV y la regla. Dos corridas dieron el mismo resultado.

| Prueba | Encontradas: 07 → nueva | Falsas alarmas: 07 → nueva |
| --- | --- | --- |
| **E. Escenario nuevo, suave** | **18/25 → 21/25** (mezcla 0/3 → 3/3); reales 10/16 → 13/16 | 17 → 52 |
| **C. Meses sanos 201908–10** | — | **16 → 51** |
| A. Escenario de la clase | 23/25 → 24/25 | 16 → 51 |
| B. Confirmación (ya mirado) | 18/25 → 22/25 (escala 0/3 → 2/3) | 18 → 54 |
| D. Ceros reales de 201910 | 8/14 → 11/14 | 6 → 20 |

**Criterio:** G = 8,23 % de MAIN, contra L = 15,91 %. G < L, así que se queda la versión 07.
- **G:** pasa a encontrar `Visa_status` (5,0 %), `Visa_msaldopesos` (1,8 %), `cproductos` (1,5 %), `Master_mpagominimo` (1,1 %) y 3 columnas de descuentos. Deja de encontrar `Visa_mfinanciacion_limite` (1,2 %).
- **L:** 41 falsas alarmas nuevas en meses sanos, entre ellas `mcuentas_saldo` (3,9 %) en dos meses, `Master_msaldopesos` (1,1 %) y `Master_mpagominimo` (1,1 %).

**Por qué falla:**
- **Seis meses sanos no alcanzan para medir cuánto varía de verdad cada columna.** Con el margen igual al ancho observado, el rango queda angosto. Una columna sana se sale de un mes a otro, sobre todo en la correlación: 28 de las 51 falsas alarmas.
- **Vuelve la cascada.** 22 de las 51 falsas alarmas comparan con un mes lejano, porque los rangos a 3 y 4 meses salen de 3 o 4 pares.

**Qué queda:** el escenario E ya se miró, así que no sirve para ajustar los pisos. Otro intento con las roturas suaves necesitaría otra idea y un escenario nuevo.
