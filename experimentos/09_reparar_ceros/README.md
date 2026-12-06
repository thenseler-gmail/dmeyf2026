# 09 · Reparar las columnas en cero con el último valor sano

**La pregunta.** ¿Cuánto dinero recupera el pipeline si, cuando una columna llega en cero, la reemplaza por el último valor sano de cada cliente?

- **El problema.** En el escenario roto del experimento 04, los meses rotos le cuestan al pipeline 34,83 M por mes (experimento 05). Una columna en cero le dice al modelo que todos los clientes "cayeron" en esa variable, y eso se parece a una baja. En 201907 del escenario quedan en cero, entre otras, `ctrx_quarter` (13,8 % de la importancia de MAIN, el modelo oficial) y `mcaja_ahorro` (12,4 %).
- **Quién encuentra las columnas en cero.** El detector de los experimentos 06 y 07 compara cada mes con el anterior, columna por columna. Sus avisos de "columna en cero" no tuvieron ninguna falsa alarma en las pruebas.
- **La reparación.** En cada columna marcada, cada cliente recibe su valor del mes con el que la comparó el detector: el anterior, o el último en que esa columna estaba sana. Si el cliente no estaba en ese mes, el valor queda vacío. Así el cliente queda "sin cambio" en esa variable, que es lo más neutro que se puede suponer. El resto de cada fila queda igual, byte a byte.

## Cómo se mide

Antes del pipeline, `01_reparar_csv.py` escribe CSV reparados, y el banco de 2019 (experimento 01) corre sobre ellos sin cambios en el código. Si gana dinero, la reparación se integra después como un paso del pipeline.

| Escenario | CSV | Se compara con |
| --- | --- | --- |
| **Roto** | los rotos del experimento 04, reparados | la corrida rota del experimento 05 |
| **Limpio** | los de 2019 sin tocar, reparados | la corrida limpia del experimento 03 (fase B) |

Las dos corridas usan la configuración de la fase B: la estrategia oficial es MAIN reentrenado cada mes (4 meses, 3 semillas), y la de comparación es un estático que no se reentrena. Lo único que cambia son los CSV.

- **Ganancia esperada por mes** de la oficial = 0,75 × (roto reparado − roto) + 0,25 × (limpio reparado − limpio). El peso se fijó antes de medir: los meses de la clase vienen modificados seguro, pero el escenario roto es una suposición; el limpio castiga una reparación que dañe meses sanos.
- **Regla:** se integra si la ganancia esperada, promedio de 201908–10, es mayor que 0, cada mes entra en 900 s y las pruebas pasan.
- **Precisión:** el bootstrap pareado de clientes del evaluador del banco, por escenario, sin contar la variación de un mes a otro. El intervalo de la ganancia esperada combina los dos como si fueran independientes: es aproximado.

**Sin mirar el futuro.** El detector revisa cada mes con lo que tendría el pipeline al recibirlo. Sus rangos normales salen de 201901–07 limpios, así que 201907 (que en el banco es un mes de historia) se revisa con rangos recalculados sin 201907, con 201901–06; 201908–10 se revisan con los rangos de siempre, que son de meses anteriores. En clase no hace falta: los rangos son de 2019 y los meses, de 2020.

**Qué se repara** (lo mismo en la Mac y en la VM):

| Escenario | Mes | Columnas |
| --- | --- | --- |
| Roto | 201907 | 13: 9 de las 10 en cero del escenario, `Master_fultimo_cierre` y `Visa_fultimo_cierre` (vacías por diseño en el pipeline) y las dos de la app (abajo) |
| | 201908 | `mcomisiones` |
| | 201909 | `ctarjeta_visa_transacciones` |
| | 201910 | `Master_Finiciomora` y las 8 en cero reales de 201910 |
| Limpio | 201907 | `Master_fultimo_cierre`, `Visa_fultimo_cierre` y las dos de la app |
| | 201910 | las 8 en cero reales de 201910 |

**La que se escapa:** `Visa_status` (5,0 % de MAIN). Sana ya tiene un 96 % de ceros, así que ponerla toda en cero no sale de lo normal y el detector no la ve (ya pasaba en los experimentos 06 y 07). Queda sin reparar.

**Las dos columnas de la app** (`cmobile_app_trx` y `tmobile_app`) están vacías en todos los clientes en 201901–06 y aparecen en 201907, con un 47 % de ceros. Para el detector, pasar de 0 % a 47 % de ceros es una columna que se rompió, y la "repara" dejándola vacía como antes. Pesan 0 % en MAIN, que se entrenó con ellas vacías, así que no deberían mover la ganancia. En clase puede pasar lo mismo con una columna que empieza a tener datos: el detector la tomaría como rota hasta que entre en sus rangos.

**Controles fijados antes de correr** (si falla alguno, la comparación no vale):
1. Los CSV reparados de la VM son idénticos a los de la Mac, con las mismas reparaciones (`esperado.json`).
2. Las bases son las correctas: la rota publicó 172,15 / 237,05 / 271,15 M y la limpia 215,05 / 268,95 / 300,85 M.
3. El modelo reentrenado para 201908 usa 201903–06, que no se reparan: tiene que ser idéntico, semilla por semilla, al de la fase A.

## Cómo correrlo

En una VM (`c2d-highmem-8`, unas 2 horas), desde `dmeyf2026/`:

```bash
nohup setsid experimentos/09_reparar_ceros/correr_vm.sh > corrida_reparar.log 2>&1 < /dev/null &
```

El guion corre las pruebas del repo, rehace los CSV rotos del experimento 04, escribe los CSV reparados de los dos escenarios, corre un banco por escenario, los controles y la comparación, y apaga la VM al terminar. Necesita en `runs/`: los CSV limpios (`banco_2019_csv/`), el estático (`banco_2019_releases/`), los paquetes de la fase A (`refresco_2019_releases/`), la corrida limpia de la fase B en `base_limpia_fase_b/` y la corrida rota del experimento 05 en `base_rota_etapa_05/`.

Los pasos sueltos (desde `dmeyf2026/`):

```bash
.venv/bin/python experimentos/09_reparar_ceros/01_reparar_csv.py --escenario rota      # unos 25 s
.venv/bin/python experimentos/09_reparar_ceros/01_reparar_csv.py --escenario limpia
.venv/bin/python experimentos/09_reparar_ceros/02_verificar.py --escenario rota       # después del banco
.venv/bin/python experimentos/09_reparar_ceros/02_verificar.py --escenario limpia
.venv/bin/python experimentos/09_reparar_ceros/03_comparar.py
```

## Archivos

| Archivo | Qué hace |
| --- | --- |
| `reparar.py` | El detector del experimento 07 mes por mes y la reparación de los CSV |
| `01_reparar_csv.py` | Escribe los CSV reparados de un escenario y su manifiesto (mes, columna, mes de referencia, celdas cambiadas y celdas que quedan vacías) |
| `parametros_rota.json`, `parametros_limpia.json` | Los parámetros de la fase B, apuntando a los CSV reparados y a corridas propias |
| `esperado.json` | Lo fijado antes: sha256 de los CSV reparados, las reparaciones, las ganancias de las bases y el peso |
| `02_verificar.py` | Los tres controles. Informa también meses sin publicar, de dónde salió el modelo de cada mes, tiempos y avisos de la validación del CSV |
| `03_comparar.py` | Diferencia por mes, escenario y estrategia, y la ganancia esperada |
| `correr_vm.sh` | La corrida completa en la VM |
| `resultados/` | Tablas de reparaciones, controles, comparaciones y ganancia esperada |

## Resultado

**Reparar las columnas en cero gana +6,33 M por mes de ganancia esperada** (IC 95 % aproximado: [1,79 ; 10,87]). En el escenario roto recupera 8,07 M de los 34,83 M por mes que cuestan los meses rotos (un 23 %), y en el limpio no daña.

Corrida en una VM `c2d-highmem-8`: 1 h 46 min, con las pruebas del repo. **Los tres controles salieron bien en los dos escenarios:**
- los CSV reparados y las reparaciones son idénticos a los de la Mac;
- las bases son las correctas (rota: 172,15 / 237,05 / 271,15 M; limpia: 215,05 / 268,95 / 300,85 M);
- el modelo reentrenado para 201908 es idéntico al de la fase A en las 3 semillas.

**Estrategia oficial, reparada menos base, en millones:**

| | 201908 | 201909 | 201910 | Promedio por mes | IC 95 % |
| --- | --- | --- | --- | --- | --- |
| Escenario roto | +5,50 | +15,40 | +3,30 | **+8,07** | [2,09 ; 14,03] |
| Escenario limpio | 0,00 | +1,10 | +2,20 | **+1,10** | [−1,84 ; 4,28] |
| **Ganancia esperada (75 % / 25 %)** | +4,12 | +11,83 | +3,02 | **+6,33** | [1,79 ; 10,87] |

- En el escenario roto, el modelo estimula más bajas reales en los tres meses (269 → 274, 328 → 342 y 359 → 362) y su AUC sube.
- En el limpio, 201910 gana 2,20 M al reparar sus 8 columnas en cero reales. 201909 gana 1,10 M porque 201907 reparado entra en el reentrenamiento de ese mes; es una diferencia chica, dentro del ruido.
- La estrategia de comparación (el estático) también gana: +3,12 M por mes esperados.
- **Tiempo:** cada mes tardó lo mismo que sin reparar (el más largo, 819 s). La reparación corrió antes del pipeline; el detector tarda unos 1,4 s por mes.

**Veredicto: gana según la regla de merge.** El paso siguiente es integrar la reparación al pipeline como un nodo, en este mismo branch. Esa versión tiene que reproducir los puntajes de esta corrida.
