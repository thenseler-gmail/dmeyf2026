# Procedimiento de la clase

La cátedra entrega 202007, 202008 y 202009. Se procesan **de a uno, en ese orden**, con tres comandos por mes. Cada mes tiene 15 minutos desde que se copia el archivo, y tarda entre 10 y 11.

| Dónde | Comando |
|---|---|
| Terminal 2 (Mac) | `./subir.sh 202007 <archivo>` |
| Terminal 1 (VM) | `./clase_mes.sh 202007` |
| Terminal 2 (Mac) | `./tablero.sh 202007` |

---

## 1. Antes de empezar (una vez)

**Terminal 1 (Mac → VM):**
```bash
VM=c2-integrar-guardia; ZONA=northamerica-northeast2-b
gcloud compute instances start "$VM" --zone="$ZONA"
until gcloud compute ssh "$VM" --zone="$ZONA" --command=true --ssh-flag="-o ConnectTimeout=5" >/dev/null 2>&1; do echo "$(date +%T) la VM todavía arranca…"; sleep 10; done
gcloud compute ssh "$VM" --zone="$ZONA"
```
Ya en la VM:
```bash
cd ~/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
./clase_mes.sh 202006
```
Tiene que decir «202006 ya está publicado» y terminar en **`TODO OK`**.

**Terminal 2 (Mac):**
```bash
cd ~/code/MDM/Especializacion/DMEyF/TPs/competencia_2/dmeyf2026/experimentos/33_comandos_clase
```

---

## 2. Por cada mes

**a. Terminal 2 (Mac):** subir el archivo. Todavía no cuenta en el tiempo.
```bash
./subir.sh 202007 ~/Downloads/202007.csv
```
Tiene que terminar en **`SUBIDO Y VERIFICADO`**. El archivo puede venir con cualquier nombre. Para no escribir la ruta: escribir `./subir.sh 202007` y un espacio, y arrastrar el archivo desde el Finder.

**b. Terminal 1 (VM):** procesar el mes. El tiempo empieza acá.
```bash
./clase_mes.sh 202007
```
Tiene que terminar en **`TODO OK`**. Mientras tanto, una línea cada 20 s:

| Cuándo | Qué se ve |
|---|---|
| ~1 min | `hecho: guardia` |
| durante ~6 min | nada cambia: es el reentrenamiento, no un cuelgue |
| ~7,5 min | marcador `PROVISIONAL` |
| ~10 min | marcador `OFFICIAL_NOT_VERIFIED` |
| 10–11 min | `PUBLICADO` y después el control |

**c. Terminal 2 (Mac):** abrir el tablero.
```bash
./tablero.sh 202007
```
Se abren Negocio y Data Science en el navegador.

Después, el mes siguiente.

---

## 3. Si algo falla

**Leer el mensaje: dice qué pasó y qué hacer.** Si da un comando, se pega tal cual. Si `clase_mes.sh` dice `NO ARRANCA`, no se copió nada y el reloj no arrancó.

| Lo que pasa | Qué hacer |
|---|---|
| «no está el archivo …» (llegó con otro nombre, o el tutor lo copió en la VM) | Pasar la ruta que muestra: `./clase_mes.sh 202007 "$HOME/clase/julio.csv"` |
| «el que sigue es 202008, no 202009» | Procesar primero el mes que dice. Nunca saltear un mes |
| «trae otro mes en foto_mes» o «no tiene numero_de_cliente» | Pedir el archivo correcto, subirlo y volver a correr el comando |
| Se cortó el `ssh` | El mes sigue corriendo. Volver a entrar (sección 1) y correr **el mismo** `./clase_mes.sh 202007`: muestra el avance sin lanzar otro |
| El control dice «relanzar» | `./clase_mes.sh 202007 --relanzar` |
| El control dice «NO relanzar» | No relanzar. Si muestra un comando `cp …`, pegarlo (vuelve a poner la lista oficial). Presentar la lista de `output/` y explicar que el reporte de ese mes no se actualizó |

**Nunca:** usar `vigilar`, cambiar código o configuración durante la clase, ni mover la base.

Si los comandos no se pueden usar: [PLAN_B_A_MANO.md](PLAN_B_A_MANO.md).

---

## Palabras, por si pregunta el tutor

- **base:** la carpeta del pipeline en la VM (`runs/ensayo_2020`): base de datos, modelos, `input/`, `output/` y tablero.
- **marcador:** `output/churn_<mes>.provisorio.json`. Existe mientras el mes no terminó y dice qué lista hay en `output/`. Al terminar bien, lo reemplaza `churn_<mes>.ready.json`.
- **guardia:** revisa cada columna contra los meses anteriores. Repara las columnas que llegan en cero o que faltan, y marca las demás roturas.
- **control:** `controlar_mes.py`, la lista de control del mes. Revisa la lista (una fila por cliente, 4.500 envíos), el tablero, el tiempo y el disco.
