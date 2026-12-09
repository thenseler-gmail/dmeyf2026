# 33 · Comandos de la clase

**Qué es.** Tres comandos por mes para operar el examen, en lugar de seis pasos con variables escritas a mano. El procedimiento de la clase está en [PROCEDIMIENTO_CLASE.md](PROCEDIMIENTO_CLASE.md). Los pasos a mano del simulacro (experimento 32) quedan ahí mismo como «Plan B».

| Dónde | Comando | Qué hace |
|---|---|---|
| Mac | `./subir.sh <mes> <archivo>` | Sube el archivo de la cátedra a la VM, siempre como `~/clase/<mes>.csv`, venga con el nombre que venga. Espera a que la VM responda y compara el sha256 de los dos lados |
| VM | `./clase_mes.sh <mes> [archivo]` | Controla todo **antes** de copiar el archivo a `input/`. Si algo no cumple, no arranca y dice por qué y qué hacer. Si todo cumple, copia, lanza el mes suelto de la terminal, muestra el seguimiento y al final el control |
| Mac | `./tablero.sh <mes>` | Controla que el tablero de la VM sea el de ese mes, trae `negocio.html` y `data_science.html` y los abre |

**Por qué.** El simulacro (experimento 32) mostró dos cosas:
- el reloj del mes arranca con el primer intento de `procesar`, aunque se rechace;
- un mes salteado obliga a relanzar el posterior, que después sale fuera de los 15 minutos.

Con los controles antes de copiar, un archivo que no pasa nunca llega a `procesar`, y el reloj no arranca. Además hay menos para escribir en un momento de estrés, y menos intervención humana: la cátedra pidió que fuera «mínima o nula» (clase del 16/11).

**Qué no es.** No cambia el pipeline: `src/` queda igual y la huella del código es la del ensayo final (`source-sha256:4c8168b3…`). Por eso la base de junio sirve tal cual. Ningún comando relanza solo: cuando un mes falla, decide una persona, con lo que dice el control.

## Qué controla `clase_mes.sh` antes de copiar

1. **Procesos:**
   - si el mismo mes ya está corriendo (por ejemplo, porque se cortó el `ssh`), no lanza nada y vuelve a mostrar el seguimiento;
   - si corre otro mes, o quedaron procesos hijos sueltos, no arranca.
2. **El mes:** tiene que ser el siguiente al último publicado.
   - Si ya está publicado, muestra su control.
   - Si se saltea uno, no arranca y dice cuál falta.
3. **El archivo:** existe, no está vacío, no está comprimido y tiene filas. Si no está, muestra qué hay en la carpeta.
4. **El encabezado:**
   - tiene que tener `numero_de_cliente`, sin distinguir mayúsculas y con `,`, `;` o tabulador, como lo lee el pipeline;
   - si trae `foto_mes`, más de la mitad de las primeras 1.000 filas tiene que ser del mes pedido: es la misma regla con la que el pipeline rechaza el archivo de otro mes;
   - si no trae `foto_mes`, avisa y sigue, porque el pipeline toma el mes del nombre.

   El archivo se lee con las mismas funciones del saneado del pipeline (`validation/sanitize.py`).
5. **Intentos anteriores del mes:** si los hay, no relanza; muestra el control, que dice qué hacer. Con `--relanzar` relanza, salvo en dos casos:
   - la lista oficial del mes ya está registrada (relanzar falla y deja otra lista en `output/`);
   - el mes quedó trabado: da el comando para destrabarlo.
6. **Disco:** al menos 4 GB libres.

Después copia a `input/<mes>.csv` con `cp` (sin `-p`, así el seguimiento cuenta desde la copia) y lanza el mismo comando que el procedimiento a mano: `nohup setsid … procesar … < /dev/null &`. Si se corta el `ssh` o se aprieta `Ctrl+C`, el mes sigue. Todo lo que muestra queda en `<base>/logs/clase_<mes>.txt`.

Reutiliza sin cambios las herramientas del experimento 32: `seguir_mes.sh`, `controlar_mes.py` y `destrabar_mes.py`.

## Cómo se probó

**En la Mac**, con bases falsas armadas con el catálogo real del pipeline:
- 34 casos de los controles previos: mes mal escrito, salteado o ya publicado; base tomada o sin publicaciones; archivo que falta, vacío, comprimido, sin filas, sin `numero_de_cliente` o de otro mes; encabezado con BOM, comillas, mayúsculas, latin-1, tabulador o `;` con coma decimal; intentos anteriores con y sin `--relanzar`, con la lista oficial registrada y con el mes trabado; disco;
- además, los CSV de prueba del simulacro (el de 202009 trae `;` con coma decimal y las columnas en otro orden).

Para `clase_mes.sh`, con procesos falsos se probaron cinco casos:
- el mismo mes corriendo: solo seguimiento;
- otro mes corriendo: no arranca;
- hijos sueltos: no arranca;
- un `Ctrl+C` durante el seguimiento: corta solo el seguimiento;
- la copia y el lanzamiento, incluido el relanzamiento con el mismo archivo y con otro.

**En la VM**, con la muestra (un cliente de cada 20) sobre una copia de su base:
- los tres meses con `clase_mes.sh`;
- las fallas del operador: mes salteado, archivo con otro nombre, archivo de otro mes y otro mes corriendo;
- un `Ctrl+C` durante el seguimiento;
- un corte a propósito y su relanzamiento con `--relanzar`;
- `subir.sh` y `tablero.sh` de punta a punta.

## Cómo correr el ensayo en la VM

Sobre una copia de la base de la muestra (`runs/sim_c33`), con el tope de 420 s de la muestra. Unos 25–30 minutos. La función `E` agrega siempre `--root runs/sim_c33`: así ningún comando del ensayo puede tocar la base de la clase. Los archivos de prueba se suben con `subir.sh` y enseguida se mueven de `~/clase` a `~/ensayo33`, porque en la clase llegan ahí los de la cátedra, con los mismos nombres.

**Mac**, desde `dmeyf2026/`, con el branch ya commiteado: armar y subir el código, prender la VM y subir los tres CSV de prueba con `subir.sh`.
```bash
mkdir -p runs/subida_vm
git archive --format=tar HEAD | zstd -q -T0 -3 > runs/subida_vm/codigo_33.tar.zst
VM=c2-integrar-guardia; ZONA=northamerica-northeast2-b
gcloud compute instances start "$VM" --zone="$ZONA"
until gcloud compute ssh "$VM" --zone="$ZONA" --command=true --ssh-flag="-o ConnectTimeout=5" >/dev/null 2>&1; do echo "$(date +%T) la VM todavía arranca…"; sleep 10; done
gcloud compute scp runs/subida_vm/codigo_33.tar.zst "$VM":~/TPs/competencia_2/dmeyf2026/ --zone="$ZONA"
cd experimentos/33_comandos_clase
./subir.sh 202007 ../../runs/simulacro_csv_muestra/bandeja/202007.csv
./subir.sh 202008 ../../runs/simulacro_csv_muestra/bandeja/202008.csv
./subir.sh 202009 ../../runs/simulacro_csv_muestra/bandeja/202009.csv
gcloud compute ssh "$VM" --zone="$ZONA"
```
Cada `subir.sh` tiene que terminar en `SUBIDO Y VERIFICADO`, con sha256 `6a382e1c`, `16559e59` y `0eb81986`.

**VM:** desempacar, controlar y preparar la copia. Antes de empezar se guarda la huella de la base de la clase, que al final tiene que dar igual.
```bash
cd ~/TPs/competencia_2/dmeyf2026
zstd -dc codigo_33.tar.zst | tar -xf -
.venv/bin/python -c 'from churn_pipeline.cli import code_identity; print(code_identity())'
sha256sum experimentos/33_comandos_clase/*.sh experimentos/33_comandos_clase/*.py | cut -c1-16,65-
mkdir -p ~/ensayo33 && mv ~/clase/202007.csv ~/clase/202008.csv ~/clase/202009.csv ~/ensayo33/ && ls -la ~/clase ~/ensayo33
mkdir -p runs/simulacro_control && .venv/bin/python experimentos/15_ensayo_2020/comun_ensayo.py --huella runs/ensayo_2020 > runs/simulacro_control/huella_ensayo_2020_antes_33.json
experimentos/32_simulacro/simulacro.sh copiar runs/muestra_2020 runs/sim_c33 experimentos/15_ensayo_2020/parametros_muestra.json
cd experimentos/33_comandos_clase
E() { ./clase_mes.sh "$@" --root runs/sim_c33; }
```
- La huella del código tiene que ser `source-sha256:4c8168b3e637…`. Los `sha256sum` se comparan con los de la Mac.
- `~/clase` tiene que quedar vacía.

**1. Último publicado, mes salteado, y 202007 con un `Ctrl+C`:**
```bash
E 202006
E 202009 ~/ensayo33/202009.csv
E 202007 ~/ensayo33/202007.csv
```
- `E 202006`: «ya está publicado» y el control de junio, con `TODO OK`.
- `E 202009`: `NO ARRANCA`, porque el siguiente es 202007.
- `E 202007`: lanza. **Después de 2 o 3 líneas de seguimiento, `Ctrl+C`.** Tiene que decir «el mes 202007 SIGUE CORRIENDO».

**2. Con 202007 corriendo:**
```bash
pgrep -fa "churn_pipeline|multiprocessing" | cut -c1-150
E 202008 ~/ensayo33/202008.csv
E 202007
```
- `pgrep`: el proceso de 202007 sigue vivo.
- `E 202008`: `NO ARRANCA`, porque corre 202007.
- `E 202007`, sin archivo: «YA ESTÁ CORRIENDO», el seguimiento y al final `TODO OK`.

**Mac** (otra terminal, desde `experimentos/33_comandos_clase/`): `./tablero.sh 202007 runs/sim_c33`. Abre las dos páginas de 202007.

**3. Ya publicado, otro nombre y otro mes:**
```bash
E 202007
mv ~/ensayo33/202008.csv ~/ensayo33/agosto.csv
E 202008 ~/ensayo33/202008.csv
E 202008 ~/ensayo33/202009.csv
E 202008 ~/ensayo33/agosto.csv
```
- `E 202007`: «ya está publicado» y su control, sin lanzar.
- Los dos primeros `E 202008`: `NO ARRANCA`. El primero porque no está el archivo (lista `agosto.csv`); el segundo porque el archivo trae 202009, con `;`.
- El último lanza 202008 y termina en `TODO OK`.

**4. 202009 cortado a propósito y relanzado.** El reentrenamiento se demora 120 s para tener tiempo de cortar. **Después de la primera línea de seguimiento, `Ctrl+C`**, y enseguida el segundo bloque, que espera la lista provisoria y corta el proceso con sus hijos:
```bash
CHURN_DEMORA_PRUEBA=reentrenamiento=120 E 202009 ~/ensayo33/202009.csv
```
```bash
until grep -q '"PROVISIONAL"' ../../runs/sim_c33/output/churn_202009.provisorio.json 2> /dev/null; do sleep 1; done; pkill -f "churn_pipeline procesar"; pkill -f multiprocessing; sleep 3
pgrep -fa "churn_pipeline|multiprocessing" || echo "nada corriendo"
E 202009 ~/ensayo33/202009.csv
E 202009 ~/ensayo33/202009.csv --relanzar
```
- `E 202009` sin `--relanzar`: «ya tuvo 1 intento(s)», el control con «Relanzar el mismo comando» y la línea con `--relanzar`. No lanza.
- Con `--relanzar`: «relanzamiento con el mismo archivo: no se copia», lanza y publica. Puede salir fuera del tope de 420 s, con aviso: es lo esperado.

**Mac:** `./tablero.sh 202009 runs/sim_c33`.

**5. Al terminar (VM):** los intentos de cada mes, las dos bases y la evidencia.
```bash
cd ~/TPs/competencia_2/dmeyf2026
.venv/bin/python -c "import duckdb; db=duckdb.connect('runs/sim_c33/state/churn.duckdb', read_only=True); [print(r) for r in db.execute('SELECT month,attempt_order,status FROM ops.attempts WHERE month>=202007 ORDER BY attempt_order').fetchall()]"
experimentos/32_simulacro/simulacro.sh comprobar runs/muestra_2020 runs/sim_c33
.venv/bin/python experimentos/15_ensayo_2020/comun_ensayo.py --huella runs/ensayo_2020 > runs/simulacro_control/huella_ensayo_2020_despues_33.json
cmp runs/simulacro_control/huella_ensayo_2020_antes_33.json runs/simulacro_control/huella_ensayo_2020_despues_33.json && echo "base de la clase intacta"
experimentos/32_simulacro/evidencia.sh && mv resultados_32.tar.zst resultados_33.tar.zst
exit
```
- Intentos: uno por mes en 202007 y 202008, y dos en 202009 (el cortado y el que publicó). Ninguno por las fallas de los pasos 1 a 3.
- Tiene que decir «base intacta» para la muestra y «base de la clase intacta».

**Mac:** traer la evidencia, borrar por nombre la copia y los archivos de prueba, y apagar la VM.
```bash
VM=c2-integrar-guardia; ZONA=northamerica-northeast2-b
mkdir -p runs/vm_c2-comandos-clase
gcloud compute scp "$VM":~/TPs/competencia_2/dmeyf2026/resultados_33.tar.zst runs/vm_c2-comandos-clase/ --zone="$ZONA"
(cd runs/vm_c2-comandos-clase && zstd -dc resultados_33.tar.zst | tar -xf - && ls runs/sim_c33/logs)
gcloud compute ssh "$VM" --zone="$ZONA" --command="cd ~/TPs/competencia_2/dmeyf2026 && rm -r runs/sim_c33 && rm ~/ensayo33/202007.csv ~/ensayo33/agosto.csv ~/ensayo33/202009.csv && rmdir ~/ensayo33 && ls ~/clase runs && df -h ."
gcloud compute instances stop "$VM" --zone="$ZONA"
```

## Resultado

*Se completa después del ensayo en la VM.*

## Archivos

| Archivo | Qué hace |
|---|---|
| `PROCEDIMIENTO_CLASE.md` | El procedimiento del examen, con el Plan B a mano |
| `clase_mes.sh` | El mes entero en la VM: controles, copia, lanzamiento, seguimiento y control |
| `antes_de_lanzar.py` | Los controles previos. Solo lee. Códigos: 0 se puede lanzar, 1 no arranca, 3 ya publicado, 4 ya tuvo un intento |
| `subir.sh` | Mac: sube el archivo como `~/clase/<mes>.csv` y lo verifica |
| `tablero.sh` | Mac: trae y abre el tablero del mes, después de controlar que sea el de ese mes |
