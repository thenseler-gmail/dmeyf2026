# Plan B: los pasos a mano

Solo si los comandos de [PROCEDIMIENTO_CLASE.md](PROCEDIMIENTO_CLASE.md) no se pueden usar. Es el procedimiento con el que se hizo el simulacro (experimento 32), sin cambios. Si algo falla, vale lo que dice el control (paso e).

**Los bloques de comandos no llevan comentarios (`#`):** en la terminal de la Mac (zsh) un comentario hace fallar la línea. **Cada bloque de la Mac define `VM` y `ZONA`:** así funciona aunque se pegue en una terminal nueva.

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
