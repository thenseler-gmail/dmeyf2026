# Procedimiento de la clase

**Los bloques de comandos no llevan comentarios (`#`):** en la terminal de la Mac (zsh) un comentario hace fallar la línea. Lo que hay que mirar va debajo de cada bloque. **Cada bloque de la Mac define `VM` y `ZONA`:** así funciona aunque se pegue en una terminal nueva.

**Qué pasa en el examen.** La cátedra entrega 202007, 202008 y 202009. Se copian **de a uno** en `input/` y se procesa cada mes de punta a punta. Cada mes tiene **15 minutos (900 s) desde que se copia el archivo** hasta que están la lista y el reporte. Son tres meses seguidos: entre 10 y 11 minutos de proceso por mes (en el simulacro, 604, 640 y 655 s), más lo que se mira entre uno y otro. Mientras corre, el tutor revisa el código y el tablero, y pregunta.

**Dónde corre.** Todo corre en la VM de Google Cloud. La base que se lleva a clase es la que terminó en junio (202001–06 ya procesados). En la Mac solo se usan dos terminales: una con `ssh` a la VM y otra para traer el tablero.

**Palabras que aparecen abajo:**
- **base:** la carpeta donde vive el pipeline (base de datos, modelos, `input/`, `output/`, tablero). En la VM, `runs/ensayo_2020`.
- **marcador:** el archivo `output/churn_<mes>.provisorio.json`. Existe solo mientras el mes no terminó y dice qué lista hay en `output/` en ese momento. Cuando el mes termina bien, desaparece y aparece `output/churn_<mes>.ready.json`.
- **guardia:** el paso que revisa cada columna contra los meses anteriores. Repara las que llegan en cero o faltan, y marca las demás roturas (media columna vacía, mezcla, ruido, escala).

---

## 1. Antes de empezar (una vez)

**Terminal 1 (Mac):** prender la VM y entrar.
```bash
VM=c2-integrar-guardia; ZONA=northamerica-northeast2-b
gcloud compute instances start "$VM" --zone="$ZONA"
until gcloud compute ssh "$VM" --zone="$ZONA" --command=true --ssh-flag="-o ConnectTimeout=5" >/dev/null 2>&1; do echo "$(date +%T) la VM todavía arranca…"; sleep 10; done
gcloud compute ssh "$VM" --zone="$ZONA"
```

**En la VM:** dejar definidas la base (`ROOT`, la de junio) y la carpeta donde se reciben los archivos de la cátedra (`BANDEJA`), y mirar que todo esté en orden.
```bash
cd ~/TPs/competencia_2/dmeyf2026
ROOT=runs/ensayo_2020
BANDEJA=~/clase
mkdir -p "$BANDEJA" "$ROOT/logs"
df -h .
pgrep -fa "churn_pipeline|multiprocessing" || echo "ningún proceso del pipeline corriendo"
ls "$ROOT"/output/*.ready.json | tail -1
```
- `df -h .`: más de 10 GB libres.
- `pgrep`: tiene que decir «ningún proceso del pipeline corriendo».
- El último `.ready.json` tiene que ser `churn_202006.ready.json`.

**Terminal 2 (Mac):** una carpeta para el tablero.
```bash
VM=c2-integrar-guardia; ZONA=northamerica-northeast2-b
mkdir -p ~/tablero_clase
```

---

## 2. Por cada mes (se repite con 202007, 202008 y 202009, en ese orden)

**a. Subir el archivo de la cátedra a la VM** (terminal 2, Mac). Esto todavía no cuenta en el tiempo. `ARCHIVO` es donde quedó el archivo en la Mac: la descarga, en el examen; la bandeja de prueba, en el simulacro. Si el tutor copia el archivo directamente en la VM, este paso se saltea.
```bash
VM=c2-integrar-guardia; ZONA=northamerica-northeast2-b
ARCHIVO=~/Downloads/202007.csv
gcloud compute scp "$ARCHIVO" "$VM":~/clase/ --zone="$ZONA"
```

**b. Mirar el archivo antes de copiarlo** (terminal 1, VM):
```bash
M=202007
ls -la "$BANDEJA"
head -c 300 "$BANDEJA/$M.csv"; echo
```
- El nombre tiene que ser exactamente `202007.csv` (año y mes, sin nada más). Si vino con otro nombre (`julio.csv`, `202007 (1).csv`), se copia con el nombre correcto en el paso c, en lugar de `$BANDEJA/$M.csv`.
- Tiene que ser **el mes que sigue** al último publicado. **Nunca procesar un mes salteando otro:** si se procesa 202009 antes que 202008, 202009 no publica (sus columnas necesitan la historia de 202008). Ningún mes se pierde, pero 202009 se tiene que relanzar después de 202008 y queda fuera de los 15 minutos.

**c. Copiar a `input/` y lanzar, en la misma línea.** El tiempo empieza a correr acá:
```bash
cp "$BANDEJA/$M.csv" "$ROOT/input/$M.csv" && nohup setsid .venv/bin/python -m churn_pipeline procesar "$ROOT/input/$M.csv" --root "$ROOT" --config "$ROOT/workflow.json" > "$ROOT/logs/procesar_$M.json" 2> "$ROOT/logs/procesar_$M.err" < /dev/null &
```
- `nohup setsid` suelta el proceso de la terminal: **si se corta el `ssh`, el mes sigue.** Se vuelve a entrar y se continúa en el paso d.
- Al lanzar, la terminal muestra `[1]` y un número. `[1]+ Done` aparece cuando el mes termina (a veces recién al apretar Enter).
- En `logs/procesar_<mes>.err` también escribe Quarto su avance (`[1/2] negocio.qmd`, `Output created`): eso no es un error.

**d. Seguir el mes** (cada 20 s: segundos, pasos hechos y marcador; `Ctrl+C` corta solo el seguimiento, no el mes):
```bash
experimentos/32_simulacro/seguir_mes.sh "$ROOT" "$M"
```
Lo normal (simulacro): la guardia al minuto, el marcador en `PROVISIONAL` a los 7,5 minutos (ya hay una lista en `output/`), `OFFICIAL_NOT_VERIFIED` cerca de los 10 minutos y `PUBLICADO` entre los 10 y 11 minutos. Durante 6 minutos el seguimiento no cambia: es el reentrenamiento, no un cuelgue.

**e. Controlar el mes:**
```bash
.venv/bin/python experimentos/32_simulacro/controlar_mes.py --root "$ROOT" --mes "$M" | tee "$ROOT/logs/control_$M.txt"
```
Tiene que terminar en `TODO OK`: lista con una fila por cliente y 4.500 envíos, mes cerrado, tablero del mes, tiempo dentro de los 900 s y disco libre. También dice qué modelo publicó, qué arregló el saneado de la entrada y cuántas columnas marcó y reparó la guardia.

**f. Traer y abrir el tablero** (terminal 2, Mac). Las páginas son archivos HTML completos: se abren en el navegador sin servidor ni internet.
`BASE` es la misma base del paso 1 (`runs/ensayo_2020` en el examen; `runs/simulacro` en el simulacro).
```bash
VM=c2-integrar-guardia; ZONA=northamerica-northeast2-b
M=202007
BASE=runs/ensayo_2020
mkdir -p ~/tablero_clase/$M
gcloud compute scp "$VM":~/TPs/competencia_2/dmeyf2026/$BASE/dashboards/negocio.html "$VM":~/TPs/competencia_2/dmeyf2026/$BASE/dashboards/data_science.html ~/tablero_clase/$M/ --zone="$ZONA"
open ~/tablero_clase/$M/negocio.html ~/tablero_clase/$M/data_science.html
```
- **Negocio:** la campaña del mes, para marketing.
- **Data Science:** modelos, avisos de la guardia y del saneado, tiempos, y la pestaña Mantenimiento.

Después se pasa al mes siguiente (vuelta al paso a).

---

## 3. Si algo falla

Lo primero siempre es `controlar_mes.py` (paso e): dice qué quedó en `output/` y qué hacer.

| Lo que se ve | Qué pasó | Qué hacer |
|---|---|---|
| `procesar` corta enseguida con «Nombre requerido: yyyymm.csv» | El archivo en `input/` tiene otro nombre | Copiarlo con el nombre correcto y relanzar (paso c) |
| `procesar` corta con «Validation rejected: WRONG_MONTH» | El archivo trae otro mes adentro (por ejemplo, el de julio con nombre de agosto) | Pedir el archivo correcto. **El reloj de ese mes ya empezó** con el intento rechazado: corregir y relanzar enseguida |
| `procesar` corta con «Ningún escalón de la cadena pudo puntuar la oficial», o el control dice «falta procesar …» | Se salteó un mes: falta procesar el anterior, y sin su historia este mes no se puede puntuar | Procesar primero el mes que falta (el que dice el control). Después relanzar este mes con **el mismo comando y el mismo archivo** (paso c). Va a publicar fuera de los 900 s, con aviso, porque el reloj cuenta desde el primer intento, y su guardia va a figurar sin avisos: hay que explicarlo |
| «El mes debe ser posterior al último publicado» | Se copió un mes ya publicado o anterior | Revisar qué mes es. No se reprocesa |
| El mes no cerró y el marcador dice `PROVISIONAL`, o no hay marcador | El proceso murió antes de tener la lista oficial | Primero el control (paso e): si dice «la lista OFICIAL del mes ya está registrada», manda esa línea y **no se relanza**. Si no, revisar que no quede nada corriendo (`pgrep -fa "churn_pipeline\|multiprocessing"`). Relanzar **el mismo comando, con el mismo archivo** (paso c). El reloj del mes sigue contando desde el primer intento: puede publicar fuera de los 900 s, con aviso. En el tablero, la guardia de ese mes figura sin avisos, porque ya había corrido en el primer intento y los datos quedaron reparados: hay que explicarlo |
| El mes no cerró y el marcador dice `OFFICIAL_NOT_VERIFIED` (o `MONTH_FAILED` con esa lista) | La lista oficial ya está en `output/`. Falló el reporte | **No relanzar** (se traba). Presentar esa lista y explicar que el reporte de ese mes no se actualizó |
| Alguien relanzó igual un mes con la lista oficial ya registrada | El relanzamiento falla siempre («La selección publicada no se reemplaza»), pero antes **deja otra lista en `output/`**, y el marcador pasa a decir `MONTH_FAILED` con lista `PROVISIONAL` | No relanzar más. Correr el control (paso e): dice «en output/ quedó OTRA lista» y muestra un comando `cp …` que vuelve a poner la lista oficial, guardada en `artifacts/campaigns/`. Pegar ese comando y volver a correr el control: tiene que decir «en output/ está la lista oficial». El marcador queda desactualizado; manda lo que dice el control |
| El control dice «la base está tomada por otro proceso» | El mes sigue corriendo | No relanzar: esperar (paso d) y volver a controlar |
| «Otra ejecución está activa» | Ya hay un `procesar` corriendo sobre la base | No lanzar otro: seguir el que corre (paso d) |
| El control dice «el mes quedó TRABADO», o `procesar` responde `ReconciliationRequired` | El proceso murió en los primeros segundos, mientras cargaba el archivo, y su intento quedó a medias: así, todo relanzamiento se rechaza y el mes se queda sin lista | Pegar el comando `destrabar_mes.py … --si` que muestra el control: da por abandonado el intento cortado (si hay un proceso corriendo, no toca nada). Después relanzar **el mismo comando, con el mismo archivo** (paso c). El reloj del mes sigue contando desde el primer intento |
| `IngestionConflict` | Se cambió código o `workflow.json` entre intentos | **Nunca cambiar código ni configuración durante la clase** |
| Hay que cortar un proceso colgado | El mes corre en varios procesos: el principal (`churn_pipeline procesar`) y sus hijos (reentrenamiento y armado de columnas), que figuran como `multiprocessing` | `pkill -f "churn_pipeline procesar"; pkill -f multiprocessing`, y después `pgrep -fa "churn_pipeline\|multiprocessing"` hasta que no quede nada. Recién ahí relanzar |
| Disco casi lleno | Cada mes suma unos 0,5 GB a la base | Liberar antes del mes siguiente, borrando por nombre, nunca con comodín |

**Nunca:**
- usar `vigilar`: reintenta en bucle y se cae con un archivo de otro nombre. Siempre `procesar`;
- instalar con `docs/GUIA_INSTALACION_VM.md`: está desactualizada;
- mover la base de carpeta.

El respaldo de la base es un snapshot del disco, con la VM apagada.
