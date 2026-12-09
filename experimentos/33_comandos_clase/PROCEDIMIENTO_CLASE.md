# Procedimiento de la clase

**Qué pasa en el examen.** La cátedra entrega 202007, 202008 y 202009, y se procesan **de a uno**, en ese orden. Cada mes tiene **15 minutos (900 s)** desde que se copia el archivo a `input/` hasta que están la lista y el reporte. El proceso de un mes tarda entre 10 y 11 minutos (en el simulacro, 604, 640 y 655 s). Mientras corre, el tutor revisa el código y el tablero, y pregunta.

**Dónde corre.** Todo corre en la VM de Google Cloud, sobre la base que terminó en junio (202001–06 ya procesados). En la Mac se usan dos terminales: la **terminal 1** con `ssh` a la VM y la **terminal 2** para subir el archivo y traer el tablero.

**Tres comandos por mes:**

| Dónde | Comando | Qué hace |
|---|---|---|
| Terminal 2 (Mac) | `./subir.sh 202007 <archivo>` | Sube el archivo de la cátedra a la VM como `~/clase/202007.csv` y controla que llegó entero |
| Terminal 1 (VM) | `./clase_mes.sh 202007` | Controla todo antes de copiar. Si algo no cumple, no arranca y dice por qué. Si todo cumple, copia a `input/`, lanza el mes, muestra el seguimiento y al final el control |
| Terminal 2 (Mac) | `./tablero.sh 202007` | Trae las páginas del tablero de ese mes y las abre en el navegador |

**Palabras que aparecen abajo:**
- **base:** la carpeta donde vive el pipeline: base de datos, modelos, `input/`, `output/` y tablero. En la VM es `runs/ensayo_2020`, y los comandos la usan sin que haya que escribirla.
- **marcador:** el archivo `output/churn_<mes>.provisorio.json`. Existe solo mientras el mes no terminó, y dice qué lista hay en `output/` en ese momento. Cuando el mes termina bien, desaparece y aparece `output/churn_<mes>.ready.json`.
- **guardia:** el paso que revisa cada columna contra los meses anteriores. Repara las columnas que llegan en cero o que faltan, y marca las demás roturas (media columna vacía, mezcla, ruido, escala).
- **control:** `controlar_mes.py`, la lista de control del mes. Solo lee. Termina en `TODO OK` o dice qué falta y qué hacer.

**Los bloques de comandos no llevan comentarios (`#`):** en la terminal de la Mac (zsh) un comentario hace fallar la línea. Lo que hay que mirar va debajo de cada bloque.

---

## 1. Antes de empezar (una vez)

**Terminal 1 (Mac):** prender la VM, esperar a que acepte la conexión y entrar.
```bash
VM=c2-integrar-guardia; ZONA=northamerica-northeast2-b
gcloud compute instances start "$VM" --zone="$ZONA"
until gcloud compute ssh "$VM" --zone="$ZONA" --command=true --ssh-flag="-o ConnectTimeout=5" >/dev/null 2>&1; do echo "$(date +%T) la VM todavía arranca…"; sleep 10; done
gcloud compute ssh "$VM" --zone="$ZONA"
```

**Terminal 1, ya en la VM:** ir a la carpeta de los comandos y mirar el último mes publicado.
```bash
cd ~/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
./clase_mes.sh 202006
```
Tiene que decir «202006 ya está publicado» y mostrar el control de junio, que termina en `TODO OK`. El control también muestra el disco libre: tiene que haber más de 10 GB. Si en cambio dice «NO ARRANCA: hay otro proceso del pipeline corriendo», hay algo colgado: ver la sección 3.

**Terminal 2 (Mac):** ir a la carpeta de los comandos en la Mac. El repo de la Mac tiene que estar en `tp3-pipeline`.
```bash
cd ~/code/MDM/Especializacion/DMEyF/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
```

---

## 2. Por cada mes (202007, 202008 y 202009, en ese orden)

**a. Subir el archivo** (terminal 2, Mac). Esto todavía no cuenta en el tiempo del mes.
```bash
./subir.sh 202007 ~/Downloads/202007.csv
```
- El primer número es el mes; después va el archivo tal como vino, aunque se llame `julio.csv` o `202007 (1).csv`. En la VM queda siempre como `~/clase/202007.csv`.
- Para no escribir la ruta: escribir `./subir.sh 202007 `, con un espacio al final, y arrastrar el archivo desde el Finder a la terminal. La ruta queda pegada, con los espacios ya resueltos.
- Si la VM tarda en responder, el comando repite «la VM todavía no responde…» hasta que conecta.
- Tiene que terminar con **`SUBIDO Y VERIFICADO`**: el archivo llegó entero (el sha256 de la VM es el mismo de la Mac). Si dice `NO COINCIDE`, volver a correr el mismo comando.
- Si el tutor copia el archivo directamente en la VM, este paso se saltea: en el paso b se agrega la ruta (ver la sección 3).

**b. Procesar el mes** (terminal 1, VM). El tiempo empieza a correr acá, **solo si todos los controles pasan**.
```bash
./clase_mes.sh 202007
```
Lo que aparece en pantalla, en orden:
1. **Los controles**, una línea `ok` por cada uno:
   - el mes es el siguiente al último publicado;
   - el archivo, con su tamaño, su fecha y el comienzo de su sha256;
   - el encabezado tiene `numero_de_cliente`, y el `foto_mes` de las primeras filas es el del mes;
   - el disco.

   Si algún control no pasa, aparece **`NO ARRANCA:`** con el motivo y qué hacer, y al final «No se copió nada a input/ y no se lanzó nada: el reloj del mes no arrancó» (sección 3).
2. **`LANZADO procesar 202007`**. El mes corre suelto de la terminal: si se corta el `ssh` o se aprieta `Ctrl+C`, el mes sigue.
3. **El seguimiento**, una línea cada 20 s, con los segundos desde la copia, los pasos hechos y el marcador. Así se ve en un mes normal:

   | Cuándo | Qué se ve |
   |---|---|
   | a los 40–60 s | `hecho: guardia` |
   | durante unos 6 minutos | las líneas no cambian: es el reentrenamiento, no un cuelgue |
   | a los 7,5 minutos | marcador `PROVISIONAL`: ya hay una lista en `output/` |
   | cerca de los 10 minutos | marcador `OFFICIAL_NOT_VERIFIED`: ya está la lista oficial |
   | entre 10 y 11 minutos | `PUBLICADO (.ready.json)` y «procesar terminó bien» |
4. **El control del mes.** Tiene que terminar en **`TODO OK`**:
   - lista con una fila por cliente y 4.500 envíos;
   - mes cerrado y tablero del mes;
   - tiempo dentro de los 900 s;
   - disco libre.

   También dice qué modelo publicó, qué arregló el saneado de la entrada y cuántas columnas marcó y reparó la guardia.

Todo lo que muestra el comando queda también en `runs/ensayo_2020/logs/clase_202007.txt`.

**c. Traer y abrir el tablero** (terminal 2, Mac), después del `TODO OK`:
```bash
./tablero.sh 202007
```
- Antes de traer nada, controla que el tablero de la VM sea el de ese mes. Si dice «el tablero de la VM es de 202006», el mes todavía no publicó.
- Las páginas quedan en `~/tablero_clase/202007/` y se abren solas en el navegador. Son archivos completos: no necesitan servidor ni internet. A veces `scp` no muestra la barra de progreso de un archivo, pero lo copia igual.
- **Negocio:** la campaña del mes, para marketing.
- **Data Science:** modelos, avisos de la guardia y del saneado, tiempos, y la pestaña Mantenimiento.

Después se pasa al mes siguiente (vuelta al paso a).

---

## 3. Si algo falla

**Lo primero siempre:** leer lo que dijo `clase_mes.sh` o el control. Cada mensaje dice qué hacer.

### Cuando `clase_mes.sh` dice `NO ARRANCA`
En todos estos casos no se copió nada y no se lanzó nada: **el reloj del mes no arrancó.**

| Lo que dice | Qué pasó | Qué hacer |
|---|---|---|
| «no está el archivo …/clase/202007.csv; en … hay: julio.csv» | El archivo vino con otro nombre o lo copió el tutor directamente en la VM | Pasar la ruta como segundo argumento, entre comillas si tiene espacios: `./clase_mes.sh 202007 "$HOME/clase/julio.csv"`. El comando lo copia a `input/` con el nombre correcto |
| «el último publicado es 202007: el que sigue es 202008, no 202009» | Se pidió un mes salteado | Procesar primero el mes que dice. Nunca saltear un mes: el posterior no puede publicar sin la historia del anterior, y después sale fuera de los 15 minutos |
| «el archivo trae otro mes en foto_mes: 202007 …» | El archivo es de otro mes (por ejemplo, el de julio con nombre de agosto) | Revisar qué mes es y pedir el archivo correcto. Si en realidad es el de otro mes, procesarlo con su mes |
| «la primera línea no tiene numero_de_cliente» | No es el archivo del mes, o está dañado | Pedir el archivo de nuevo |
| «está comprimido (zip o gz)» | Llegó comprimido | Descomprimir en la VM (`unzip` o `gunzip`) y pasar la ruta del `.csv` |
| «está vacío» o «tiene el encabezado pero ninguna fila» | Llegó incompleto | Pedirlo de nuevo y volver a subirlo |
| «hay otro proceso del pipeline corriendo (no es 202007 en esta base)» | Otro mes sigue corriendo | No lanzar otro. Seguir ese mes con `./clase_mes.sh <ese mes>` |
| «quedaron procesos hijos del pipeline (multiprocessing)» | Quedaron restos de un proceso cortado | Pegar los comandos que muestra (`pkill`, `pgrep`) hasta que diga «nada corriendo». Después, volver a correr el comando |
| «la base está tomada por otro proceso» o «no se pudo leer el último mes publicado» | Algo tiene la base abierta | `pgrep -fa "churn_pipeline\|multiprocessing"` muestra qué. No lanzar nada hasta que no quede nada |
| «quedan X GB de disco» | Cada mes suma unos 0,5 GB a la base | Liberar antes del mes siguiente, borrando por nombre, nunca con comodín |
| «202007 ya está publicado» | El mes ya terminó (por ejemplo, mientras se reconectaba) | Nada: el comando muestra el control del mes. No se reprocesa |
| «202007 ya tuvo 1 intento(s): FAILED …» y después el control | El mes ya se lanzó una vez y no publicó | Leer el control: dice si hay que relanzar o no (abajo) |

### Volver a ver un mes que está corriendo
Si se cortó el `ssh` o se apretó `Ctrl+C`, el mes **sigue corriendo**. Para volver a verlo, se entra de nuevo (primer bloque de la sección 1, con el `cd` a la carpeta de los comandos) y se corre **el mismo comando**:
```bash
./clase_mes.sh 202007
```
Dice «El mes 202007 YA ESTÁ CORRIENDO: no se relanza» y sigue con el seguimiento y el control. Nunca lanza un segundo proceso.

### Cuando el mes terminó sin publicar
El control dice qué hacer. **`clase_mes.sh` nunca relanza solo:** relanzar es una decisión de una persona, y solo cuando el control lo dice.

| Lo que dice el control | Qué pasó | Qué hacer |
|---|---|---|
| Marcador `PROVISIONAL`, o «marcador: no está» con el proceso muerto: «relanzar el mismo comando» | El proceso murió antes de tener la lista oficial | `./clase_mes.sh 202007 --relanzar`. Usa el mismo archivo. El reloj del mes sigue contando desde el primer intento: puede publicar fuera de los 900 s, con aviso. En el tablero, la guardia de ese mes figura sin avisos, porque ya había corrido en el primer intento y los datos quedaron reparados: hay que explicarlo |
| «la lista OFICIAL del mes ya está registrada: NO relanzar» y «en output/ está la lista oficial» | La lista oficial ya está; falló el reporte | **No relanzar** (`--relanzar` se niega). Presentar esa lista y explicar que el reporte de ese mes no se actualizó |
| «la lista OFICIAL … ya está registrada» y «en output/ quedó OTRA lista», con un comando `cp …` | Alguien relanzó a mano un mes con la lista oficial registrada: falló, pero dejó otra lista en `output/` | Pegar el `cp …` que muestra, que vuelve a poner la lista oficial, y volver a controlar con `./clase_mes.sh 202007`. Tiene que decir «en output/ está la lista oficial». El marcador queda desactualizado: manda lo que dice el control |
| «el mes quedó TRABADO», con un comando `destrabar_mes.py … --si` | El proceso murió en los primeros segundos, mientras cargaba el archivo. Así, todo relanzamiento se rechaza (`ReconciliationRequired`) | Pegar el comando `destrabar_mes.py … --si` que muestra (si hay un proceso corriendo, no toca nada). Después, `./clase_mes.sh 202007 --relanzar` |
| «la base está tomada por otro proceso: el mes sigue corriendo» | El mes no terminó | Esperar: `./clase_mes.sh 202007` lo vuelve a mostrar |
| `WRONG_MONTH` o `OTHER_MONTH_FILE` en el registro | El archivo trae otro mes más allá de las primeras filas | Pedir el archivo correcto, subirlo y `./clase_mes.sh 202007 --relanzar`. El reloj ya empezó con el intento rechazado |
| `IngestionConflict` | Se relanzó con un archivo distinto de uno que ya se había cargado, o se cambió código o configuración entre intentos | **Nunca cambiar código ni configuración durante la clase.** Relanzar con el archivo del primer intento |

**Cortar un proceso colgado** (solo si hace falta, y nunca con la lista oficial ya registrada): el mes corre en varios procesos, el principal (`churn_pipeline procesar`) y sus hijos (reentrenamiento y armado de columnas), que figuran como `multiprocessing`.
```bash
pkill -f "churn_pipeline procesar"; pkill -f multiprocessing; sleep 2
pgrep -fa "churn_pipeline|multiprocessing" || echo "nada corriendo"
```
Recién con «nada corriendo», `./clase_mes.sh 202007` muestra el control y dice qué hacer.

**Nunca:**
- usar `vigilar`: reintenta en bucle y se cae con un archivo de otro nombre. Siempre `procesar` (es lo que lanza `clase_mes.sh`);
- instalar con `docs/GUIA_INSTALACION_VM.md`: está desactualizada;
- mover la base de carpeta.

El respaldo de la base es un snapshot del disco, con la VM apagada.

---

## 4. Plan B: los pasos a mano

Si los comandos de la sección 2 no se pueden usar, se sigue el procedimiento con el que se hizo el simulacro (etapa 32), tal cual. Usa los mismos controles, pero escritos a mano. La tabla de la sección 3 vale igual: donde dice `./clase_mes.sh <mes> --relanzar`, acá se relanza con el paso c.

**Cada bloque de la Mac define `VM` y `ZONA`:** así funciona aunque se pegue en una terminal nueva. El texto que sigue es el del simulacro, sin cambios.

### B1. Antes de empezar (una vez)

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

### B2. Por cada mes (se repite con 202007, 202008 y 202009, en ese orden)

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
