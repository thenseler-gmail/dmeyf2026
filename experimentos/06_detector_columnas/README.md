# 06 · Detector de columnas rotas

**La pregunta.** ¿El pipeline puede darse cuenta solo de qué columnas llegan rotas, comparando a cada cliente con su propio mes anterior?

**Por qué hace falta.** En clase, julio, agosto y septiembre de 2020 llegan con columnas rotas a propósito, y junio ya viene roto. En la simulación con 2019, los meses rotos le cuestan al pipeline 34,83 M por mes (experimento 05), y la validación del CSV de hoy no avisó nada. Para defenderse, primero hay que saber qué columnas están rotas.

**Qué no hace.** No repara nada y no cambia el modelo ni la lista de envíos. No toca `src/`, `config/` ni las pruebas. Es un paso previo: qué hacer con las columnas marcadas, y cuánto dinero recupera eso, es otra etapa.

## Cómo detecta

El pipeline guarda cada mes en DuckDB, así que cuando llega un mes nuevo, el valor del mes anterior de cada cliente está disponible. Para cada columna se calculan cinco señales, cliente por cliente:

| Señal | Qué rotura delata |
| --- | --- |
| Fracción de ceros | columna en cero |
| Fracción de vacíos | media columna sin datos |
| Correlación de cada cliente con su mes anterior | columna mezclada entre clientes (la columna completa se ve normal, pero ya no corresponde a cada cliente) |
| Fracción de clientes con el mismo valor exacto que el mes anterior, y ceros que desaparecen | ruido |
| Cociente típico entre este mes y el anterior | cambio de escala |

Cada columna tiene su **rango normal**, sacado de cómo cambia entre meses sanos de 2019 (de 201902 a 201907). Una columna queda marcada si alguna señal sale de su rango:
- ceros o vacíos: más que el máximo normal + 0,10;
- correlación, valores iguales o ceros a la baja: menos que la mitad del mínimo normal;
- cociente: fuera del rango normal estirado un 20 % para cada lado.

Los márgenes se fijaron antes de medir y no se ajustaron después.

Si una columna estaba rota el mes anterior, se compara con el último mes en que estaba sana. En clase, julio se compara con mayo en las columnas que vienen en cero en junio.

## Cómo se mide

La respuesta correcta es el registro de la herramienta del experimento 04, que dice qué columna se rompió, en qué mes y de qué tipo. A eso se suman las 14 columnas que ya vienen en cero en el 201910 real.

| Prueba | Qué se cuenta |
| --- | --- |
| A. Escenario de la clase (el del experimento 04) | Roturas encontradas en 201907–10 |
| B. Escenario de confirmación: otra semilla y roturas más suaves (30 % de vacíos, mezcla en la mitad de las filas, ruido de 0,25 desvíos, ×1,2) | Lo mismo. **Es la prueba que vale:** las señales se eligieron mirando el escenario A, y el B no lo miró nadie |
| C. Meses sanos 201908–10 | Falsas alarmas |
| D. Las 14 columnas en cero del 201910 real | Cuántas marca |

La misma medición sirve para **cualquier otro detector**: basta con producir la lista de columnas marcadas por mes y cruzarla con la misma respuesta correcta.

## Cómo correrlo

En la Mac, desde `dmeyf2026/` (unos 2 minutos en total). Necesita en `runs/` los CSV limpios (`banco_2019_csv/`) y los del escenario de la clase (`banco_2019_csv_roto/`, experimento 04).

```bash
.venv/bin/python experimentos/06_detector_columnas/00_escenario_confirmacion.py
.venv/bin/python experimentos/06_detector_columnas/01_rangos_normales.py
.venv/bin/python experimentos/06_detector_columnas/02_medir_detector.py
```

## Archivos

| Archivo | Qué hace |
| --- | --- |
| `detector.py` | Las cinco señales (una consulta de DuckDB por mes), los rangos y la regla |
| `escenario_confirmacion.json`, `parametros_confirmacion.json` | El escenario B, para la herramienta del experimento 04 |
| `00_escenario_confirmacion.py` | Escribe los CSV del escenario B y corre los controles del experimento 04 sobre ellos |
| `01_rangos_normales.py` | Rango normal de cada señal y columna → `resultados/rangos_normales.csv` |
| `02_medir_detector.py` | Las pruebas A–D, más dos controles: los CSV leídos coinciden con la base del pipeline, y la regla no marca nada en los meses de los rangos → `resultados/medicion_detector.json` y `resultados/marcas_*.csv` |

## Resultado

**Detecta bien las roturas fuertes, se le escapan varias de las suaves y tiene un punto débil: la comparación con el último mes sano.** Corrido en una Mac: menos de un segundo de detector por mes. Los controles salieron bien: 99 de 99 en el escenario B, los CSV leídos coinciden con la base del pipeline y la regla no marca nada en los meses de los rangos. Dos corridas dieron el mismo resultado.

| Prueba | Roturas encontradas | Falsas alarmas |
| --- | --- | --- |
| A. Escenario de la clase | **23 de 25** (ceros 12/13, media columna 3/3, mezcla 3/3, ruido 3/3, escala 2/3), con el tipo bien en todas | 21 de 567 columnas sanas |
| B. Confirmación, roturas suaves | **18 de 25** (ceros 13/13, media columna 2/3, mezcla 1/3, ruido 2/3, escala 0/3), con el tipo bien en todas | 16 de 567 |
| C. Meses sanos 201908–10 | — | **16 de 442 (3,6 %)** |
| D. Las 14 columnas en cero del 201910 real | **8 de 14** | — |

Si se mira el peso de cada columna en el modelo principal (MAIN), lo que queda sin detectar en los tres meses que hacen de julio a septiembre es:
- **escenario de la clase:** el 6 % del peso de las columnas rotas (14 de 15 roturas encontradas);
- **escenario de confirmación:** el 42 % (8 de 15).

**Qué se aprende:**
- **Las columnas en cero se detectan casi siempre:** 25 de 26 entre A y B. Las 10 columnas en cero de 201907 (el mes que hace de junio de 2020) se detectaron en los dos escenarios. Solo se escapan las columnas que ya eran casi todo ceros: `Visa_status` y las 6 de descuentos del 201910 real. Para el modelo, que esas columnas pasen a cero cambia muy pocos clientes.
- **Las roturas suaves quedan por debajo del umbral.** Una escala ×1,2 cae dentro del rango normal estirado un 20 %, así que nunca se detecta. Una mezcla de solo la mitad de las filas baja la correlación a la mitad, justo en el borde de la regla.
- **Las falsas alarmas en meses sanos casi no pesan.** Son columnas que cuentan cosas chicas (operaciones en cajas, inversiones), donde el cociente entre un mes y el anterior salta de 1 a 2. La de más peso en el modelo tiene 0,33 %.
- **El efecto cascada es el punto débil.** Cuando una columna se marca, en los meses siguientes se compara con un mes cada vez más lejano. Las columnas que cambian solas con el tiempo (los días de mora) o que se parecen poco de un mes a otro quedan marcadas para siempre. En el escenario A, `Master_status` (4,8 % del modelo) y `Visa_Finiciomora` (4,3 %) siguen marcadas después de su rotura: 8 de las 21 falsas alarmas vienen de ahí. En clase, junio llega con 49 columnas en cero, así que julio, agosto y septiembre se compararían con mayo en esas columnas.

**Veredicto:** es un paso previo, no decide dinero. El detector y su vara de medición quedan en este branch. Se mergea después de comparar con el detector de Clara, con la misma medición. Para que sirva de base a una reparación, falta resolver la cascada: si no, la reparación tocaría columnas sanas e importantes.
