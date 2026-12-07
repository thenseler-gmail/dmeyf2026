# 27 · Modelo de comparación entrenado con columnas rotas a propósito

**Qué cambia.** La consigna pide que el pipeline corra al menos dos modelos o estrategias, y que las alternativas se comparen en el reporte. Hasta ahora la alternativa era `control_sin90`: el mismo modelo que la oficial (MAIN, receta de 1.653 columnas), entrenado una sola vez con 201903–201910 y con un bloque de 90 columnas vacío. Era una versión muy parecida a la oficial.

Esta etapa la reemplaza por **`modelo_roturas`**: un modelo fijo entrenado con datos rotos a propósito, de las mismas formas en que la cátedra va a romper 202007–202009. Así las dos estrategias responden de forma distinta a un mes roto:

| | Oficial (`tp_main_optuna27`) | Alternativa (`modelo_roturas`) |
| --- | --- | --- |
| Cómo responde a un mes roto | Repara los datos: la guardia detecta las columnas rotas y las reemplaza por el último valor sano del cliente | Usa un modelo que aprendió a no depender de una sola columna, porque al entrenar le faltaban o le llegaban rotas |
| Modelo | Se reentrena cada mes con los últimos 4 meses con clase | Fijo, entrenado una vez con 201903–201910 |
| Qué decide | La lista de envíos | Nada: se compara en el reporte y es el último respaldo si la oficial no puede puntuar |

**La lista de envíos no cambia.** La alternativa puntúa la misma tabla de columnas del mes que la oficial (ya reparada por la guardia), en 0 segundos extra.

## Cómo se rompen los datos de entrenamiento

Fijado antes de medir, en `entrenamiento.json`:
- en cada mes de 2019 que se usa (de 201901 en adelante, también los que solo dan historia), **5 columnas rotas, una de cada tipo**: en cero, media columna vacía, valores mezclados entre clientes, ruido y cambio de escala;
- las columnas se sortean entre las **60 variables que más pesan en MAIN** (96 % del peso del modelo);
- la fuerza de cada rotura también se sortea dentro de un rango: media columna, del 30 al 70 % de las filas vacías; mezcla, del 50 al 100 % de las filas; ruido, de 0,25 a 1 desvío de la columna; escala, de ×0,5 a ×2, sin los factores cercanos a 1;
- no se rompen las columnas que el plan de MAIN ya tapa en meses rotos de verdad;
- semilla fija, y un manifiesto con cada rotura (mes, columna, tipo, fuerza, filas tocadas).

Se rompe el **CSV crudo**, antes de armar las columnas de historia: los rezagos y deltas de los meses siguientes ven la rotura, como en clase. Los CSV rotos se cargan en una base propia y las columnas se arman con el código del pipeline. Las roturas las hace la herramienta de meses rotos de la etapa 04 (`04_meses_rotos/roturas.py`). Como en `control_sin90`, el bloque de 90 columnas de toda la historia queda vacío: la única diferencia con la alternativa anterior son las roturas.

## Cómo se mide

En el banco de 2019 (la simulación de producción con 201908–201910 como meses nuevos), contra `control_sin90`, con el escenario roto de la etapa 04 y el limpio, pesados 75 % y 25 %.

**Para que la medición no quede inflada,** el número oficial sale de un modelo del banco que **nunca vio romperse las 25 columnas que rompe el escenario del banco**. Un segundo modelo, sorteado entre las 60 sin excluir nada, se informa como cota alta.

**Sin volver a correr el banco:** la oficial no cambia, así que alcanza con puntuar la alternativa. Se rearman las columnas de cada mes desde las corridas del banco de la etapa 26 y se controla que `control_sin90` reproduzca exactamente lo que publicó. Los dos modelos se comparan con los mismos envíos.

## Archivos

| Archivo | Qué hace | Dónde |
| --- | --- | --- |
| `entrenamiento.json` | El diseño de las roturas y los cuatro juegos: control (sin roturas), banco sin solapamiento, banco libre, producción | — |
| `01_romper_entrenamiento.py` | Sortea y escribe los CSV rotos de un juego, con sus controles y su manifiesto | VM |
| `02_armar_columnas.py` | Base nueva, carga de los CSV y columnas de entrenamiento con el código del pipeline. En el juego control, compara con los bloques de MAIN | VM |
| `../../tools/train_roturas_2019.py` | Entrena las 3 semillas desde esas columnas; si faltan, corre los dos pasos anteriores | VM |
| `03_medir.py` | Ganancia contra `control_sin90` por escenario, y la combinación 75/25 | Mac |
| `04_identidad.py` | Prepara una base con `control_sin90` o con `modelo_roturas`, y controla que la oficial salga idéntica y el mes dentro de los 900 s | VM y Mac |
| `05_muestra.sh` | La misma identidad con una muestra de 202001–03 | Mac |
| `correr_vm.sh` | Todo lo largo en una sesión de VM | VM |

**Controles:**
- con los CSV limpios, el camino nuevo tiene que dar las mismas columnas que los bloques de MAIN y los mismos modelos que el paquete `sin90-estatico` del banco;
- el 202007 sintético y la muestra de 202001–03 tienen que dar la oficial idéntica byte a byte.

**En el pipeline:**
- `config/e2e_trial.json`: la comparación pasa a `modelo_roturas` (`artifacts/models/releases/roturas-estatico-201903-10-v1`, con su manifiesto);
- `duckdb_tests/test_refresh.py`: el id de la comparación;
- `16_modelos_repo/rearmar_modelos.sh`: sabe rearmar el modelo nuevo; necesita `runs/banco_2019_csv`.

## Resultado

**Controles (VM `c2d-highmem-8`):**
- con los CSV limpios, las columnas armadas desde el CSV son idénticas a los bloques de MAIN (0 celdas distintas en 201903–06), y los 3 modelos salen idénticos byte a byte al paquete `sin90-estatico` del banco;
- las tres suites pasan (159, 144 y 12 pruebas).

**Ganancia en el banco**, contra `control_sin90`, con los mismos envíos (`resultados/ganancia_esperada.json`), en M por mes:

| Modelo del banco | Esperada (75 % roto, 25 % limpio) | Roto | Limpio | Semillas a favor |
| --- | --- | --- | --- | --- |
| Sin las columnas del banco (número oficial) | **+0,55** [−2,45 ; 3,55] | +0,37 | +1,10 | 2 de 3 roto, 3 de 3 limpio |
| Libre (cota alta) | +0,09 [−4,42 ; 4,61] | +0,37 | −0,73 | 2 de 3 roto, 0 de 3 limpio |

Es un empate dentro del ruido: las diferencias son de 2 a 6 bajas estimuladas por mes entre unos 4.500 envíos. Entrenar con roturas no le costó dinero al modelo fijo en los meses sanos. En los meses rotos tampoco ganó más, porque la guardia ya repara antes casi todo lo que el modelo robusto podría aprovechar. El modelo libre no supera al que nunca vio las columnas del banco: no hay señal de que la medición esté inflada.

**La oficial no cambia:** en el 202007 sintético (VM), los puntajes, la campaña oficial y el CSV para marketing salen idénticos byte a byte a la configuración anterior. El mes tardó 629,4 s, contra 624,0 s; la diferencia es ruido de la máquina: la alternativa puntúa en 20,3 s, contra 20,8 s de `control_sin90`. En la Mac, una muestra de 202001–03 (1 de cada 20 clientes) también da la oficial idéntica en los tres meses (`resultados/identidad_muestra_mac.json`).

**Veredicto:** cumple el criterio de merge. `modelo_roturas` reemplaza a `control_sin90`: el pipeline queda con dos estrategias que responden distinto a un mes roto, sin costo de tiempo y sin pérdida medible de dinero.
