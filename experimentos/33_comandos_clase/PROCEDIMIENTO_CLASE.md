# Procedimiento de la clase

La cátedra entrega 202007, 202008 y 202009. Se procesan **de a uno, en ese orden**, con tres comandos por mes. Cada mes tiene 15 minutos desde que se copia el archivo, y tarda entre 10 y 11.

**Dos momentos, los mismos comandos:**

| Momento | Qué partes se siguen |
|---|---|
| **Ensayo** (antes del examen) | A.1 → A.2 → **B** (desde B.1.b) → A.3 para repetir → A.4 al terminar |
| **Examen** | Solo **B**, desde B.1.a |

La parte B se sigue igual en el ensayo y en el examen. En el ensayo, la base de la clase (`runs/ensayo_2020`) se aparta y se trabaja sobre una copia **con el mismo nombre**. Así los comandos son exactamente los del examen, y la base de la clase no se toca.

**Dos terminales:**
- **Terminal 1 (VM):** se abre en la Mac y se entra a la VM con `ssh` (paso A.1 o B.1.a). Ahí corre `clase_mes.sh`.
- **Terminal 2 (Mac):** se queda en la Mac. Ahí corren `subir.sh` y `tablero.sh`.

| Dónde | Comando, por mes |
|---|---|
| Terminal 2 (Mac) | `./subir.sh 202007 <archivo>` |
| Terminal 1 (VM) | `./clase_mes.sh 202007` |
| Terminal 2 (Mac) | `./tablero.sh 202007` |

---

## A. Solo en el ensayo

### A.1 Prender la VM y entrar · Terminal 1 (Mac → VM)
```bash
VM=c2-integrar-guardia; ZONA=northamerica-northeast2-b
gcloud compute instances start "$VM" --zone="$ZONA"
until gcloud compute ssh "$VM" --zone="$ZONA" --command=true --ssh-flag="-o ConnectTimeout=5" >/dev/null 2>&1; do echo "$(date +%T) la VM todavía arranca…"; sleep 10; done
gcloud compute ssh "$VM" --zone="$ZONA"
```

### A.2 Apartar la base de la clase y copiarla · Terminal 1 (VM)
El bloque hace esto, en orden, y se frena si algo falla:
1. controla que no haya un ensayo preparado y que no corra el pipeline;
2. controla que haya al menos 12 GB libres;
3. guarda la huella de la base (tamaño, fecha y sha256 de cada archivo);
4. la renombra a `runs/ensayo_2020_original`;
5. la copia con el nombre de la clase y le pone la marca `ES_COPIA_DE_ENSAYO`.

La copia tarda unos minutos.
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
df -h .
```
- Tiene que terminar en `COPIA LISTA: runs/ensayo_2020/output/churn_202006.ready.json`.
- Si dice `NO SE PREPARÓ`, no seguir. Si ya hay un ensayo preparado, para repetirlo se usa A.3.

Después, la **parte B desde B.1.b**. Hay una sola diferencia con el examen: el archivo de cada mes no está en `~/Downloads` sino en la bandeja de prueba de la Mac:
`~/code/MDM/Especializacion/DMEyF/TPs/competencia_2/dmeyf2026/runs/simulacro_csv/bandeja/`

### A.3 Repetir el ensayo · Terminal 1 (VM)
El bloque borra la copia del ensayo anterior y la vuelve a hacer desde la base apartada. Borra **solo** si la carpeta tiene la marca de copia y si la base de la clase está apartada. También borra los archivos de prueba de `~/clase`.
```bash
cd ~/TPs/competencia_2/dmeyf2026
test -f runs/ensayo_2020/ES_COPIA_DE_ENSAYO &&
test -d runs/ensayo_2020_original &&
! pgrep -f "churn_pipeline|multiprocessing" &&
rm -rf runs/ensayo_2020 &&
cp -a runs/ensayo_2020_original runs/ensayo_2020 &&
touch runs/ensayo_2020/ES_COPIA_DE_ENSAYO &&
rm -f ~/clase/202007.csv ~/clase/202008.csv ~/clase/202009.csv &&
echo "COPIA LISTA: $(ls runs/ensayo_2020/output/*.ready.json | tail -1)" ||
echo "NO SE PREPARÓ: no seguir y consultar"
```
Después, otra vez la parte B desde B.1.b.

### A.4 Terminar el ensayo: devolver la base de la clase
**Terminal 1 (VM).** Mismos seguros que A.3. Borra la copia, devuelve la base a su nombre con `mv`, y compara su huella con la de A.2. Tienen que ser idénticas.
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
df -h .
exit
```
Tiene que decir `BASE DE LA CLASE DEVUELTA E INTACTA: runs/ensayo_2020/output/churn_202006.ready.json`.

**Terminal 2 (Mac).** Borra los tableros del ensayo, para que mañana no se confundan con los del examen, y apaga la VM:
```bash
cd ~/code/MDM/Especializacion/DMEyF/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
rm -rf ~/tablero_clase/202007 ~/tablero_clase/202008 ~/tablero_clase/202009
gcloud compute instances stop c2-integrar-guardia --zone=northamerica-northeast2-b
```

---

## B. El examen (y la parte que se ensaya)

### B.1 Antes de empezar (una vez)

**a. Terminal 1 (Mac → VM)**, solo en el examen, **una hora antes**. Si la VM no arranca (por ejemplo, porque la zona no tiene máquinas libres), queda tiempo para resolverlo.
```bash
VM=c2-integrar-guardia; ZONA=northamerica-northeast2-b
gcloud compute instances start "$VM" --zone="$ZONA"
until gcloud compute ssh "$VM" --zone="$ZONA" --command=true --ssh-flag="-o ConnectTimeout=5" >/dev/null 2>&1; do echo "$(date +%T) la VM todavía arranca…"; sleep 10; done
gcloud compute ssh "$VM" --zone="$ZONA"
```

**b. Terminal 1 (VM):** qué base se va a usar, y el último mes publicado.
```bash
cd ~/TPs/competencia_2/dmeyf2026
if [ -e runs/ensayo_2020/ES_COPIA_DE_ENSAYO ] && [ -d runs/ensayo_2020_original ]; then echo "ENSAYO: se trabaja sobre la copia, la base de la clase está apartada"; elif [ ! -e runs/ensayo_2020/ES_COPIA_DE_ENSAYO ] && [ ! -e runs/ensayo_2020_original ]; then echo "EXAMEN: base de la clase en su lugar"; else echo "OJO: quedó a medias un ensayo, no seguir y consultar"; fi
cd ~/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
./clase_mes.sh 202006
```
- La primera línea tiene que decir **`EXAMEN`** en el examen y **`ENSAYO`** en el ensayo.
- `clase_mes.sh` tiene que decir «202006 ya está publicado» y terminar en **`TODO OK`**. Deja su registro en `logs/` de la base: es normal.

**c. Terminal 2 (Mac):**
```bash
cd ~/code/MDM/Especializacion/DMEyF/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
```

### B.2 Por cada mes

**a. Terminal 2 (Mac):** subir el archivo. Todavía no cuenta en el tiempo.
```bash
cd ~/code/MDM/Especializacion/DMEyF/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
./subir.sh 202007 ~/Downloads/202007.csv
```
- Tiene que terminar en **`SUBIDO Y VERIFICADO`**.
- El archivo puede venir con cualquier nombre. Para no escribir la ruta: escribir `./subir.sh 202007` y un espacio, y arrastrar el archivo desde el Finder.
- En el ensayo, el archivo está en la bandeja de prueba (A.2).

**b. Terminal 1 (VM):** procesar el mes. El tiempo empieza acá.
```bash
cd ~/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
./clase_mes.sh 202007
```
Tiene que terminar en **`TODO OK`**. Mientras tanto, muestra una línea cada 20 s:

| Cuándo | Qué se ve |
|---|---|
| ~1 min | `hecho: guardia` |
| durante ~6 min | nada cambia: es el reentrenamiento, no un cuelgue |
| ~7,5 min | marcador `PROVISIONAL` |
| ~10 min | marcador `OFFICIAL_NOT_VERIFIED` |
| 10–11 min | `PUBLICADO` y después el control |

**c. Terminal 2 (Mac):** abrir el tablero.
```bash
cd ~/code/MDM/Especializacion/DMEyF/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
./tablero.sh 202007
```
Se abren Negocio y Data Science en el navegador.

Después, el mes siguiente: los mismos tres bloques con 202008, y después con 202009.

### B.3 Al terminar el examen · Terminal 2 (Mac)
Apagar la VM: prendida sin uso, cobra.
```bash
gcloud compute instances stop c2-integrar-guardia --zone=northamerica-northeast2-b
```

---

## Si algo falla

**Leer el mensaje: dice qué pasó y qué hacer.** Si da un comando, se pega tal cual. Si `clase_mes.sh` dice `NO ARRANCA`, no se copió nada y el reloj no arrancó.

| Lo que pasa | Qué hacer |
|---|---|
| «no está el archivo …» (llegó con otro nombre, o el tutor lo copió en la VM) | Pasar la ruta que muestra: `./clase_mes.sh 202007 "$HOME/clase/julio.csv"` |
| «el que sigue es 202008, no 202009» | Procesar primero el mes que dice. Nunca saltear un mes |
| «trae otro mes en foto_mes» o «no tiene numero_de_cliente» | Pedir el archivo correcto, subirlo y volver a correr el comando |
| Se cortó el `ssh` | El mes sigue corriendo. Volver a entrar (B.1.a) y correr **el mismo** `./clase_mes.sh 202007`: muestra el avance sin lanzar otro |
| El control dice «relanzar» | `./clase_mes.sh 202007 --relanzar` |
| El control dice «NO relanzar» | No relanzar. Si muestra un comando `cp …`, pegarlo (vuelve a poner la lista oficial). Presentar la lista de `output/` y explicar que el reporte de ese mes no se actualizó |

**Nunca:** usar `vigilar`, cambiar código o configuración durante la clase, ni mover la base. El ensayo la aparta con A.2 y la devuelve con A.4; fuera de eso, no se mueve.

Si los comandos no se pueden usar: [PLAN_B_A_MANO.md](PLAN_B_A_MANO.md).

---

## Palabras, por si pregunta el tutor

- **base:** la carpeta del pipeline en la VM (`runs/ensayo_2020`): base de datos, modelos, `input/`, `output/` y tablero.
- **marcador:** `output/churn_<mes>.provisorio.json`. Existe mientras el mes no terminó y dice qué lista hay en `output/`. Al terminar bien, lo reemplaza `churn_<mes>.ready.json`.
- **guardia:** revisa cada columna contra los meses anteriores. Repara las columnas que llegan en cero o que faltan, y marca las demás roturas.
- **control:** `controlar_mes.py`, la lista de control del mes. Revisa la lista (una fila por cliente, 4.500 envíos), el tablero, el tiempo y el disco.
