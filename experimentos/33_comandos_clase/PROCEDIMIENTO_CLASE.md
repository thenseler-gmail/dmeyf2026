# Procedimiento de la clase

- **Hoy, para practicar:** [Guía 1 — Ensayo](#guía-1--ensayo).
- **El día del examen:** [Guía 2 — Examen](#guía-2--examen).

Los profesores entregan los archivos **de a uno**: primero `202007.csv`, después `202008.csv` y al final `202009.csv`. Por eso cada guía tiene una sección por archivo. Un archivo se procesa entero (subir, procesar, tablero) antes de pasar al siguiente.

**Las dos terminales:**
- **Terminal 1:** se abre en la Mac y entra a la VM en el primer paso. Lo que se corre ahí después, corre en la VM.
- **Terminal 2:** se queda en la Mac.

Cada bloque se pega entero en la terminal que dice el paso.

---

# Guía 1 — Ensayo

En el ensayo no se toca la base de la clase (`runs/ensayo_2020`): se aparta al empezar, se trabaja sobre una copia con el mismo nombre y se devuelve al final. Los tres archivos de prueba ya están en la Mac, en la bandeja del simulacro. Igual se procesan de a uno, como en el examen.

## Antes de empezar

### 1 · Terminal 1 · prender la VM y entrar
```bash
VM=c2-integrar-guardia; ZONA=northamerica-northeast2-b
gcloud compute instances start "$VM" --zone="$ZONA"
until gcloud compute ssh "$VM" --zone="$ZONA" --command=true --ssh-flag="-o ConnectTimeout=5" >/dev/null 2>&1; do echo "$(date +%T) la VM todavía arranca…"; sleep 10; done
gcloud compute ssh "$VM" --zone="$ZONA"
```

### 2 · Terminal 1 · apartar la base de la clase y hacer la copia
Tarda unos minutos.
```bash
cd ~/TPs/competencia_2/dmeyf2026
test ! -e runs/ensayo_2020_original &&
test ! -e runs/ensayo_2020/ES_COPIA_DE_ENSAYO &&
! pgrep -f "churn_pipeline|multiprocessing" &&
[ "$(df -Pk . | awk 'NR == 2 {print $4}')" -gt 12582912 ] &&
mkdir -p runs/ensayo_control &&
.venv/bin/python experimentos/15_ensayo_2020/comun_ensayo.py --huella runs/ensayo_2020 > runs/ensayo_control/huella_antes.json &&
mv runs/ensayo_2020 runs/ensayo_2020_original &&
cp -a runs/ensayo_2020_original runs/ensayo_2020 &&
touch runs/ensayo_2020/ES_COPIA_DE_ENSAYO &&
echo "COPIA LISTA: $(ls runs/ensayo_2020/output/*.ready.json | tail -1)" ||
echo "NO SE PREPARÓ: no seguir y consultar"
```
Tiene que decir `COPIA LISTA: runs/ensayo_2020/output/churn_202006.ready.json`.

### 3 · Terminal 1 · controlar el punto de partida
```bash
cd ~/TPs/competencia_2/dmeyf2026
test -f runs/ensayo_2020/ES_COPIA_DE_ENSAYO && echo "ENSAYO: se trabaja sobre la copia" || echo "OJO: no es la copia del ensayo, no seguir y consultar"
cd ~/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
./clase_mes.sh 202006
```
Tiene que decir `ENSAYO`, después «202006 ya está publicado», y terminar en `TODO OK`.

## Archivo 202007

### 1 · Terminal 2 · subir el archivo
```bash
cd ~/code/MDM/Especializacion/DMEyF/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
./subir.sh 202007 ~/code/MDM/Especializacion/DMEyF/TPs/competencia_2/dmeyf2026/runs/simulacro_csv/bandeja/202007.csv
```
Tiene que terminar en `SUBIDO Y VERIFICADO`.

### 2 · Terminal 1 · procesar (el tiempo empieza acá)
```bash
cd ~/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
./clase_mes.sh 202007
```
Tiene que terminar en `TODO OK`, entre 10 y 11 minutos después. Mientras tanto, muestra una línea cada 20 s:

| Cuándo | Qué se ve |
|---|---|
| ~1 min | `hecho: guardia` |
| durante ~6 min | nada cambia: es el reentrenamiento, no un cuelgue |
| ~7,5 min | marcador `PROVISIONAL` |
| ~10 min | marcador `OFFICIAL_NOT_VERIFIED` (puede no verse: a veces dura menos de 20 s y pasa directo a `PUBLICADO`) |
| 10–11 min | `PUBLICADO` y después el control |

### 3 · Terminal 2 · abrir el tablero
```bash
cd ~/code/MDM/Especializacion/DMEyF/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
./tablero.sh 202007
```
Se abren Negocio y Data Science en el navegador. **202007 terminado.**

## Archivo 202008

### 1 · Terminal 2 · subir el archivo
```bash
cd ~/code/MDM/Especializacion/DMEyF/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
./subir.sh 202008 ~/code/MDM/Especializacion/DMEyF/TPs/competencia_2/dmeyf2026/runs/simulacro_csv/bandeja/202008.csv
```
Tiene que terminar en `SUBIDO Y VERIFICADO`.

### 2 · Terminal 1 · procesar (el tiempo empieza acá)
```bash
cd ~/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
./clase_mes.sh 202008
```
Tiene que terminar en `TODO OK`, entre 10 y 11 minutos después.

### 3 · Terminal 2 · abrir el tablero
```bash
cd ~/code/MDM/Especializacion/DMEyF/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
./tablero.sh 202008
```
**202008 terminado.**

## Archivo 202009

### 1 · Terminal 2 · subir el archivo
```bash
cd ~/code/MDM/Especializacion/DMEyF/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
./subir.sh 202009 ~/code/MDM/Especializacion/DMEyF/TPs/competencia_2/dmeyf2026/runs/simulacro_csv/bandeja/202009.csv
```
Tiene que terminar en `SUBIDO Y VERIFICADO`.

### 2 · Terminal 1 · procesar (el tiempo empieza acá)
```bash
cd ~/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
./clase_mes.sh 202009
```
Tiene que terminar en `TODO OK`, entre 10 y 11 minutos después.

### 3 · Terminal 2 · abrir el tablero
```bash
cd ~/code/MDM/Especializacion/DMEyF/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
./tablero.sh 202009
```
**202009 terminado.**

## Al terminar el ensayo

### 1 · Terminal 1 · devolver la base de la clase
Borra la copia, devuelve la base de la clase a su nombre y controla que quedó igual que antes del ensayo.
```bash
cd ~/TPs/competencia_2/dmeyf2026
test -f runs/ensayo_2020/ES_COPIA_DE_ENSAYO &&
test -d runs/ensayo_2020_original &&
! pgrep -f "churn_pipeline|multiprocessing" &&
rm -rf runs/ensayo_2020 &&
mv runs/ensayo_2020_original runs/ensayo_2020 &&
.venv/bin/python experimentos/15_ensayo_2020/comun_ensayo.py --huella runs/ensayo_2020 > runs/ensayo_control/huella_despues.json &&
cmp runs/ensayo_control/huella_antes.json runs/ensayo_control/huella_despues.json &&
echo "BASE DE LA CLASE DEVUELTA E INTACTA: $(ls runs/ensayo_2020/output/*.ready.json | tail -1)" ||
echo "NO SE DEVOLVIÓ BIEN: no seguir y consultar"
rm -f ~/clase/202007.csv ~/clase/202008.csv ~/clase/202009.csv
```
Tiene que decir `BASE DE LA CLASE DEVUELTA E INTACTA: runs/ensayo_2020/output/churn_202006.ready.json`.

### 2 · Terminal 2 · apagar la VM
```bash
gcloud compute instances stop c2-integrar-guardia --zone=northamerica-northeast2-b
```
La terminal 1 muestra «Connection … closed by remote host» y `ERROR: (gcloud.compute.ssh) … [255]`: es normal, se cortó la conexión porque la VM se apagó.

**Fin del ensayo.**

Si algo falla durante el ensayo: igual que en el examen, ver «Si algo falla» al final de la Guía 2.

---

# Guía 2 — Examen

Cada archivo tiene 15 minutos desde que se lo procesa, y tarda entre 10 y 11.

## Antes de la clase (una hora antes)

### 1 · Terminal 1 · prender la VM y entrar
Si la VM no arranca, por ejemplo porque la zona no tiene máquinas libres, queda tiempo para resolverlo.
```bash
VM=c2-integrar-guardia; ZONA=northamerica-northeast2-b
gcloud compute instances start "$VM" --zone="$ZONA"
until gcloud compute ssh "$VM" --zone="$ZONA" --command=true --ssh-flag="-o ConnectTimeout=5" >/dev/null 2>&1; do echo "$(date +%T) la VM todavía arranca…"; sleep 10; done
gcloud compute ssh "$VM" --zone="$ZONA"
```

### 2 · Terminal 1 · controlar el punto de partida
```bash
cd ~/TPs/competencia_2/dmeyf2026
test -e runs/ensayo_2020_original -o -e runs/ensayo_2020/ES_COPIA_DE_ENSAYO && echo "OJO: quedó un ensayo sin devolver, no seguir y consultar" || echo "EXAMEN: base de la clase en su lugar"
cd ~/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
./clase_mes.sh 202006
```
Tiene que decir `EXAMEN`, después «202006 ya está publicado», y terminar en `TODO OK`.

## Archivo 202007 (cuando los profesores lo entregan)

### 1 · Terminal 2 · subir el archivo (todavía no cuenta en el tiempo)
Escribir `./subir.sh 202007` y un espacio, y arrastrar el archivo desde el Finder; o escribir su ruta, como abajo. El archivo puede venir con cualquier nombre.
```bash
cd ~/code/MDM/Especializacion/DMEyF/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
./subir.sh 202007 ~/Downloads/202007.csv
```
Tiene que terminar en `SUBIDO Y VERIFICADO`.

### 2 · Terminal 1 · procesar (el tiempo empieza acá)
```bash
cd ~/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
./clase_mes.sh 202007
```
Tiene que terminar en `TODO OK`, entre 10 y 11 minutos después. Mientras tanto, muestra una línea cada 20 s:

| Cuándo | Qué se ve |
|---|---|
| ~1 min | `hecho: guardia` |
| durante ~6 min | nada cambia: es el reentrenamiento, no un cuelgue |
| ~7,5 min | marcador `PROVISIONAL` |
| ~10 min | marcador `OFFICIAL_NOT_VERIFIED` (puede no verse: a veces dura menos de 20 s y pasa directo a `PUBLICADO`) |
| 10–11 min | `PUBLICADO` y después el control |

### 3 · Terminal 2 · abrir el tablero
```bash
cd ~/code/MDM/Especializacion/DMEyF/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
./tablero.sh 202007
```
Se abren Negocio y Data Science en el navegador. **202007 terminado: esperar el archivo de 202008.**

## Archivo 202008 (cuando los profesores lo entregan)

### 1 · Terminal 2 · subir el archivo (todavía no cuenta en el tiempo)
```bash
cd ~/code/MDM/Especializacion/DMEyF/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
./subir.sh 202008 ~/Downloads/202008.csv
```
Tiene que terminar en `SUBIDO Y VERIFICADO`.

### 2 · Terminal 1 · procesar (el tiempo empieza acá)
```bash
cd ~/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
./clase_mes.sh 202008
```
Tiene que terminar en `TODO OK`, entre 10 y 11 minutos después.

### 3 · Terminal 2 · abrir el tablero
```bash
cd ~/code/MDM/Especializacion/DMEyF/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
./tablero.sh 202008
```
**202008 terminado: esperar el archivo de 202009.**

## Archivo 202009 (cuando los profesores lo entregan)

### 1 · Terminal 2 · subir el archivo (todavía no cuenta en el tiempo)
```bash
cd ~/code/MDM/Especializacion/DMEyF/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
./subir.sh 202009 ~/Downloads/202009.csv
```
Tiene que terminar en `SUBIDO Y VERIFICADO`.

### 2 · Terminal 1 · procesar (el tiempo empieza acá)
```bash
cd ~/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
./clase_mes.sh 202009
```
Tiene que terminar en `TODO OK`, entre 10 y 11 minutos después.

### 3 · Terminal 2 · abrir el tablero
```bash
cd ~/code/MDM/Especializacion/DMEyF/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
./tablero.sh 202009
```
**202009 terminado.**

## Al terminar el examen

### 1 · Terminal 2 · apagar la VM
Prendida sin uso, cobra.
```bash
gcloud compute instances stop c2-integrar-guardia --zone=northamerica-northeast2-b
```
La terminal 1 muestra «Connection … closed by remote host» y `ERROR: (gcloud.compute.ssh) … [255]`: es normal, se cortó la conexión porque la VM se apagó.

**Fin del examen.**

## Si algo falla

**Leer el mensaje: dice qué pasó y qué hacer.** Si da un comando, se pega tal cual. Si `clase_mes.sh` dice `NO ARRANCA`, no se copió nada y el reloj no arrancó.

| Lo que pasa | Qué hacer |
|---|---|
| «no está el archivo …» (llegó con otro nombre, o el tutor lo copió en la VM) | Pasar la ruta que muestra: `./clase_mes.sh 202007 "$HOME/clase/julio.csv"` |
| «el que sigue es 202008, no 202009» | Procesar primero el mes que dice. Nunca saltear un mes |
| «trae otro mes en foto_mes» o «no tiene numero_de_cliente» | Pedir el archivo correcto, subirlo y volver a correr el comando |
| Se cortó el `ssh` | El mes sigue corriendo. Volver a entrar (el bloque de «prender la VM y entrar») y correr **el mismo** `./clase_mes.sh` del mes: muestra el avance sin lanzar otro |
| El control dice «relanzar» | `./clase_mes.sh 202007 --relanzar` (con el mes que corresponda) |
| El control dice «NO relanzar» | No relanzar. Si muestra un comando `cp …`, pegarlo (vuelve a poner la lista oficial). Presentar la lista de `output/` y explicar que el reporte de ese mes no se actualizó |

**Nunca:** usar `vigilar`, cambiar código o configuración durante la clase, ni mover la base.

Si los comandos no se pueden usar: [PLAN_B_A_MANO.md](PLAN_B_A_MANO.md).

## Palabras, por si pregunta el tutor

- **base:** la carpeta del pipeline en la VM (`runs/ensayo_2020`): base de datos, modelos, `input/`, `output/` y tablero.
- **marcador:** `output/churn_<mes>.provisorio.json`. Existe mientras el mes no terminó y dice qué lista hay en `output/`. Al terminar bien, lo reemplaza `churn_<mes>.ready.json`.
- **guardia:** revisa cada columna contra los meses anteriores. Repara las columnas que llegan en cero o que faltan, y marca las demás roturas.
- **control:** `controlar_mes.py`, la lista de control del mes. Revisa la lista (una fila por cliente, 4.500 envíos), el tablero, el tiempo y el disco.
