# 32 · Simulacro del examen

> **El procedimiento de la clase ahora está en [../33_comandos_clase/PROCEDIMIENTO_CLASE.md](../33_comandos_clase/PROCEDIMIENTO_CLASE.md)** (experimento 33: tres comandos por mes). Los pasos a mano con los que se hizo este simulacro quedan como Plan B en [../33_comandos_clase/PLAN_B_A_MANO.md](../33_comandos_clase/PLAN_B_A_MANO.md).

**Qué es.** El examen hecho a mano, antes del examen. En clase la cátedra entrega 202007, 202008 y 202009, de a uno. Cada archivo se copia en `input/` y se procesa en 15 minutos o menos (consigna; clase del 2/11). Acá se hace exactamente eso, con archivos de prueba y siguiendo el procedimiento de la clase (hoy, el [Plan B](../33_comandos_clase/PLAN_B_A_MANO.md)): alguien del grupo copia cada archivo y lanza el proceso, mira la lista y el tablero, y pasa al mes siguiente. También se practican fallas del operador: un archivo mal nombrado, un proceso cortado a mano, el marcador de la lista y un mes salteado.

**Por qué.** El ensayo de 202001–06 (experimento 15) probó que el pipeline aguanta, pero lo corrió un guion. El examen lo opera una persona, con el tutor mirando. Un comando mal copiado, una conexión que se corta o un mes procesado fuera de orden pueden costar un mes entero. Lo que salga del simulacro decide si hay que cambiar el procedimiento.

**Qué no es.** No decide estrategias ni ajusta nada del modelo. La ganancia de 2020 que muestre el tablero es seguimiento (consigna). Del simulacro solo salen arreglos de operación: el procedimiento, un mes que no publica, el tiempo o el tablero. Nunca un umbral de la guardia, un modelo ni la política de envíos.

## Los archivos de prueba

Son los meses reales 202007, 202008 y 202009 del dataset, con las líneas sin tocar, rotos a propósito. Las roturas son de los tipos que anunció la cátedra: columnas en cero, media columna sin datos, columnas mezcladas, ruido y cambios de escala, más errores de formato. Cada mes tiene un nivel de dificultad, de menor a mayor, fijado antes de correr (`escenarios.json`, semilla 20261210):

| | Bajo: 202007 | Medio: 202008 | Alto: 202009 |
|---|---|---|---|
| Columnas rotas | 2: `chomebanking_transacciones` en cero y `ccaja_seguridad` con media columna vacía | 5, una de cada tipo, entre las 30 más importantes del modelo oficial (MAIN): en cero `Visa_msaldopesos`; media columna `mpayroll`; mezclada entre clientes `mactivos_margen`; con ruido `Visa_mfinanciacion_limite`; ×1,5 `Master_msaldototal` | 12: dos de cada tipo más un intercambio. Incluye las 3 más importantes de MAIN (`ctrx_quarter` en cero, `mcaja_ahorro` con media columna vacía, `Visa_mpagospesos` ×1000). Las otras 9, entre las 30 primeras: en cero `mpasivos_margen`; media columna `Master_mpagominimo`; mezcladas `mtarjeta_visa_consumo` y `mprestamos_personales`; con ruido `cpayroll_trx` y `Visa_cconsumos`; ×1,5 `mcomisiones`; y `Master_mpagospesos` y `cdescubierto_preacordado` intercambiadas |
| ¿Importantes para MAIN? | No: puestos 50 y 56 | Sí: puestos 15 a 30 | Sí: puestos 1 a 29 |
| Formato | Válido | Falta `Visa_delinquency`, 10 filas cortadas, 20 clientes repetidos y un `1e39` | Separador `;` con coma decimal, columnas en otro orden, una columna que no existe (`columna_nueva`), falta `Visa_status`, 200 filas cortadas, 500 clientes repetidos y tres `1e39` |

El intercambio de columnas, el otro orden y la columna extra nunca se habían probado. Antes de ir a la VM se pasaron los tres archivos por la validación y el saneado del pipeline: los tres entran y dan los avisos esperados.

## Criterios de aprobación (fijados antes de correr)

En cada mes, `controlar_mes.py --manifiesto` tiene que terminar en `TODO OK`:
1. `output/churn_<mes>.csv` con una fila por cliente y **4.500** envíos;
2. el mes cerrado: está `output/churn_<mes>.ready.json`, no queda el marcador `.provisorio.json`, y las páginas del tablero son las del mes;
3. publicado en 900 s o menos desde que se copió el archivo (420 s con la muestra);
4. los avisos esperados de su nivel (en `manifiesto.json`, clave `esperado`);
5. la guardia reparó las columnas en cero y las que faltan, y marcó o reparó las demás columnas rotas a propósito;
6. nada se traba: cada mes con un solo `procesar`. Al final, la base original está intacta (`simulacro.sh comprobar`).

**Se anota, pero no decide:** qué modelo publicó, el control de la clase de cada mes, lo que la guardia marca y no rompimos nosotros (cambios reales de 2020), los tiempos por paso y la ganancia del tablero.

## Cómo correrlo

Todo el simulacro corre en la VM. En la Mac solo se preparan los archivos. Son unas 1,5–2 h de VM: la parte A, con la muestra, lleva 30–40 min; la parte B, completa, alrededor de 1 h (tres meses de unos 11 minutos más lo que se mira entre uno y otro).

### En la Mac: archivos y subida

Desde `dmeyf2026/`, con el branch ya commiteado:
El primer comando arma los CSV completos (unos 20 s); el segundo, los de la muestra (1 de cada 20 clientes, mismas roturas).
```bash
.venv/bin/python experimentos/32_simulacro/00_preparar_csv.py
.venv/bin/python experimentos/32_simulacro/00_preparar_csv.py --muestra
mkdir -p runs/subida_vm
git archive --format=tar HEAD | zstd -q -T0 -3 > runs/subida_vm/codigo_simulacro.tar.zst
COPYFILE_DISABLE=1 tar --no-xattrs -cf - runs/simulacro_csv runs/simulacro_csv_muestra | zstd -q -T0 -3 > runs/subida_vm/csv_simulacro.tar.zst
VM=c2-integrar-guardia; ZONA=northamerica-northeast2-b
gcloud compute instances start "$VM" --zone="$ZONA"
until gcloud compute ssh "$VM" --zone="$ZONA" --command=true --ssh-flag="-o ConnectTimeout=5" >/dev/null 2>&1; do echo "$(date +%T) la VM todavía arranca…"; sleep 10; done
gcloud compute scp runs/subida_vm/codigo_simulacro.tar.zst runs/subida_vm/csv_simulacro.tar.zst "$VM":~/TPs/competencia_2/dmeyf2026/ --zone="$ZONA"
gcloud compute ssh "$VM" --zone="$ZONA"
```

### En la VM: desempacar y controlar

```bash
cd ~/TPs/competencia_2/dmeyf2026
zstd -dc codigo_simulacro.tar.zst | tar -xf -
zstd -dc csv_simulacro.tar.zst | tar -xf -
.venv/bin/python -c 'from churn_pipeline.cli import code_identity; print(code_identity())'
sha256sum runs/simulacro_csv/bandeja/*.csv runs/simulacro_csv_muestra/bandeja/*.csv | cut -c1-16,65-
du -sh runs/ensayo_2020 runs/muestra_2020; df -h .
```
- La huella del código tiene que ser `source-sha256:4c8168b3e637…`, la misma del ensayo final: las bases se armaron con ese código.
- Los CSV empiezan con `b23ee7d6`, `729cc856` y `be3182ca` (completos) y `6a382e1c`, `16559e59` y `0eb81986` (muestra).
- Tienen que existir `runs/ensayo_2020` (unos 8 GB) y `runs/muestra_2020`. Si falta la muestra, se rearma con la corrida con muestra del experimento 15 (unos 13 min).
- La parte B necesita unos 13 GB libres. Lo que se borre para liberar lugar lo decide el usuario.

### Parte A: con la muestra (30–40 min)

**A1. Los tres meses a mano**, siguiendo los pasos de cada mes del procedimiento de la clase (hoy, el paso 2 del [Plan B](../33_comandos_clase/PLAN_B_A_MANO.md)) con estas variables. El tablero se puede saltear en la muestra:
```bash
experimentos/32_simulacro/simulacro.sh copiar runs/muestra_2020 runs/sim_muestra experimentos/15_ensayo_2020/parametros_muestra.json
ROOT=runs/sim_muestra; BANDEJA=runs/simulacro_csv_muestra/bandeja; MAN=runs/simulacro_csv_muestra/manifiesto.json
```
En el paso e se suma `--manifiesto "$MAN"`.

**A2. Casos de falla.** Cada uno corre en su propia copia de la base de la muestra. `B` es la bandeja de la muestra y `P` el comando que procesa un mes en primer plano (en la muestra tarda un par de minutos):
```bash
B=runs/simulacro_csv_muestra/bandeja; PM=experimentos/15_ensayo_2020/parametros_muestra.json
P() { .venv/bin/python -m churn_pipeline procesar "$R/input/$1" --root "$R" --config "$R/workflow.json" > "$R/logs/$2.json" 2> "$R/logs/$2.err"; echo "código $?"; tail -3 "$R/logs/$2.err"; }
C() { .venv/bin/python experimentos/32_simulacro/controlar_mes.py --root "$R" --mes "$1" | tee "$R/logs/control_$1_$2.txt"; }
```

*F1, archivo mal nombrado y archivo de otro mes.* Lo esperado: `julio.csv` se rechaza («Nombre requerido»), y con el nombre correcto publica. Un `202008.csv` que trae 202007 se rechaza (el saneado ve que es otro mes), y el 202008 verdadero publica después.
```bash
experimentos/32_simulacro/simulacro.sh copiar runs/muestra_2020 runs/sim_f1 "$PM"; R=runs/sim_f1
cp "$B/202007.csv" "$R/input/julio.csv" && P julio.csv f1_julio
cp "$B/202007.csv" "$R/input/202007.csv" && P 202007.csv procesar_202007 && C 202007 f1
cp "$B/202007.csv" "$R/input/202008.csv" && P 202008.csv f1_202008_con_julio
cp "$B/202008.csv" "$R/input/202008.csv" && P 202008.csv procesar_202008 && C 202008 f1
```

*F2, proceso cortado con la lista provisoria.* El reentrenamiento se demora a propósito para tener tiempo de cortar. Lo esperado:
- después de cortar el proceso principal, `pgrep` muestra si quedaron hijos `multiprocessing`;
- `controlar_mes.py` dice «relanzar»;
- el relanzamiento publica, quizás fuera del tope y con aviso.
```bash
experimentos/32_simulacro/simulacro.sh copiar runs/muestra_2020 runs/sim_f2 "$PM"; R=runs/sim_f2; M=202007
cp "$B/$M.csv" "$R/input/$M.csv" && CHURN_DEMORA_PRUEBA=reentrenamiento=120 nohup setsid .venv/bin/python -m churn_pipeline procesar "$R/input/$M.csv" --root "$R" --config "$R/workflow.json" > "$R/logs/procesar_$M.json" 2> "$R/logs/procesar_$M.err" < /dev/null &
until grep -q '"PROVISIONAL"' "$R/output/churn_$M.provisorio.json" 2> /dev/null; do sleep 1; done; pkill -f "churn_pipeline procesar"; sleep 3
pgrep -fa "churn_pipeline|multiprocessing" | tee "$R/logs/f2_procesos_tras_cortar.txt"
pkill -f multiprocessing; sleep 2; pgrep -fa "churn_pipeline|multiprocessing" || echo "nada corriendo"
C "$M" f2_cortado
cp "$B/$M.csv" "$R/input/$M.csv" && P "$M.csv" f2_relanzado && C "$M" f2_relanzado
```

*F3, proceso cortado con la lista oficial ya en `output/`.* Quarto se demora a propósito. Lo esperado: `controlar_mes.py` dice «NO relanzar». Después se relanza igual, solo en esta copia, para confirmar que se traba. Lo que pasó: el relanzamiento falla, pero antes deja otra lista en `output/` y el marcador queda en `MONTH_FAILED` con lista `PROVISIONAL`. Por eso `controlar_mes.py` mira en la base si la lista oficial del mes ya está registrada: en ese caso dice «NO relanzar» y da el `cp` que la vuelve a poner desde `artifacts/campaigns/`.
```bash
experimentos/32_simulacro/simulacro.sh copiar runs/muestra_2020 runs/sim_f3 "$PM"; R=runs/sim_f3; M=202007
cp "$B/$M.csv" "$R/input/$M.csv" && CHURN_DEMORA_PRUEBA=quarto=120 nohup setsid .venv/bin/python -m churn_pipeline procesar "$R/input/$M.csv" --root "$R" --config "$R/workflow.json" > "$R/logs/procesar_$M.json" 2> "$R/logs/procesar_$M.err" < /dev/null &
until grep -q '"OFFICIAL_NOT_VERIFIED"' "$R/output/churn_$M.provisorio.json" 2> /dev/null; do sleep 1; done; pkill -f "churn_pipeline procesar"; pkill -f multiprocessing; sleep 3
sha256sum "$R/output/churn_$M.csv" | tee "$R/logs/f3_lista_antes.txt"
C "$M" f3_cortado
cp "$B/$M.csv" "$R/input/$M.csv" && P "$M.csv" f3_relanzado; sha256sum "$R/output/churn_$M.csv" | tee "$R/logs/f3_lista_despues.txt"
```

*F4, proceso cortado durante la carga.* Se usa el archivo completo de 202007, que tarda más en validarse, y se corta a los 5 s. Lo esperado: el relanzamiento responde `ReconciliationRequired`. Si la carga ya había terminado, publica: queda anotado. Lo que pasó: el corte cayó con el intento en `RECEIVED` y el relanzamiento respondió `ReconciliationRequired`; el mes quedó sin lista y sin arreglo. Por eso `controlar_mes.py` ahora dice «el mes quedó TRABADO» y da el comando de `destrabar_mes.py`, que pasa el intento colgado a fallido; después se relanza el mismo comando.
```bash
experimentos/32_simulacro/simulacro.sh copiar runs/muestra_2020 runs/sim_f4 "$PM"; R=runs/sim_f4; M=202007
cp "runs/simulacro_csv/bandeja/$M.csv" "$R/input/$M.csv" && nohup setsid .venv/bin/python -m churn_pipeline procesar "$R/input/$M.csv" --root "$R" --config "$R/workflow.json" > "$R/logs/procesar_$M.json" 2> "$R/logs/procesar_$M.err" < /dev/null &
sleep 5; pkill -f "churn_pipeline procesar"; pkill -f multiprocessing; sleep 2
P "$M.csv" f4_relanzado
```

*F5, un mes salteado.* Se procesa 202007, después 202009 y después 202008. Lo esperado: si 202009 publica, 202008 queda rechazado («El mes debe ser posterior al último publicado»). Si 202009 falla por faltarle 202008, queda anotado. Lo que pasó: 202009 no publicó (`Ningún escalón de la cadena pudo puntuar la oficial`): el pipeline no puntúa un mes con la historia incompleta, ni con los respaldos ni con el modelo de comparación. Por eso 202008 no quedó rechazado y publicó con `TODO OK`. Relanzado después con el mismo archivo, 202009 publicó con el reentrenamiento de 202004–202007 y la guardia en 0/0, porque ya había corrido en el primer intento. Ningún mes se pierde: se pierde tiempo. `controlar_mes.py` ahora dice qué mes falta procesar antes de relanzar.
```bash
experimentos/32_simulacro/simulacro.sh copiar runs/muestra_2020 runs/sim_f5 "$PM"; R=runs/sim_f5
for M in 202007 202009 202008; do cp "$B/$M.csv" "$R/input/$M.csv" && P "$M.csv" "f5_$M"; done
```

En F2 y F3, si el marcador esperado no aparece en 5 minutos, se corta la espera con `Ctrl+C` y se mira `logs/procesar_202007.err`.

### Parte B: completo (alrededor de 1 h)

El examen tal cual: los tres meses completos sobre una copia de la base de junio, con los pasos de cada mes del procedimiento de la clase (hoy, el paso 2 del [Plan B](../33_comandos_clase/PLAN_B_A_MANO.md)), tablero incluido. Como en el examen, cada archivo se sube desde la Mac antes de su mes: la bandeja de prueba de la Mac hace de «el archivo que nos dio la cátedra».

**Terminal 1 (VM), una vez:**
```bash
experimentos/32_simulacro/simulacro.sh copiar runs/ensayo_2020 runs/simulacro experimentos/15_ensayo_2020/parametros.json
ROOT=runs/simulacro; BANDEJA=~/clase; MAN=runs/simulacro_csv/manifiesto.json
mkdir -p "$BANDEJA" "$ROOT/logs"
```
Después, por cada mes, los pasos b a e del procedimiento. En el paso e se suma `--manifiesto "$MAN"`.

**Terminal 2 (Mac), paso a de cada mes:** se cambia `M` por 202007, 202008 y 202009.
```bash
VM=c2-integrar-guardia; ZONA=northamerica-northeast2-b
M=202007
ARCHIVO=/Users/ezequielabregu/code/MDM/Especializacion/DMEyF/TPs/competencia_2/dmeyf2026/runs/simulacro_csv/bandeja/$M.csv
gcloud compute scp "$ARCHIVO" "$VM":~/clase/ --zone="$ZONA"
```

**Terminal 2 (Mac), paso f de cada mes**, con la base del simulacro:
```bash
VM=c2-integrar-guardia; ZONA=northamerica-northeast2-b
M=202007
BASE=runs/simulacro
mkdir -p ~/tablero_clase/$M
gcloud compute scp "$VM":~/TPs/competencia_2/dmeyf2026/$BASE/dashboards/negocio.html "$VM":~/TPs/competencia_2/dmeyf2026/$BASE/dashboards/data_science.html ~/tablero_clase/$M/ --zone="$ZONA"
open ~/tablero_clase/$M/negocio.html ~/tablero_clase/$M/data_science.html
```

### Al terminar

En la VM:
```bash
experimentos/32_simulacro/simulacro.sh comprobar runs/ensayo_2020 runs/simulacro
experimentos/32_simulacro/simulacro.sh comprobar runs/muestra_2020 runs/sim_muestra
experimentos/32_simulacro/evidencia.sh
exit
```
En la Mac:
```bash
VM=c2-integrar-guardia; ZONA=northamerica-northeast2-b
until gcloud compute ssh "$VM" --zone="$ZONA" --command=true --ssh-flag="-o ConnectTimeout=5" >/dev/null 2>&1; do echo "$(date +%T) la VM todavía no responde…"; sleep 10; done
mkdir -p runs/vm_c2-simulacro
gcloud compute scp "$VM":~/TPs/competencia_2/dmeyf2026/resultados_32.tar.zst runs/vm_c2-simulacro/ --zone="$ZONA"
gcloud compute instances stop "$VM" --zone="$ZONA"
cd runs/vm_c2-simulacro && zstd -dc resultados_32.tar.zst | tar -xf -
```
Las copias `runs/sim*` quedan en la VM hasta que se decida borrarlas, por nombre.

## Archivos

| Archivo | Qué hace |
|---|---|
| `escenarios.json` | Los tres niveles: qué roturas, en qué puestos del ranking de MAIN y qué errores de formato. Fijado antes de correr |
| `00_preparar_csv.py` | Arma los tres CSV desde el dataset (`--muestra`: desde el dataset reducido, con las mismas columnas). Reutiliza las herramientas de los experimentos 04 y 15 y suma el intercambio de columnas, el otro orden, la columna extra y el `;` con coma decimal. Escribe `manifiesto.json` con las roturas y los avisos esperados, sin datos de clientes |
| `controlar_mes.py` | La lista de control de cada mes (criterios 1 a 6). Solo lee. Sin `--manifiesto` sirve en el examen. Si el mes no cerró, dice qué hacer: esperar, relanzar, no relanzar, restaurar la lista oficial (F3) o destrabar (F4) |
| `destrabar_mes.py` | Destraba un mes cuyo proceso murió durante la carga (caso F4): pasa el intento colgado a fallido con la misma función del pipeline, y el mes se puede relanzar. Toma el mismo bloqueo que `procesar`: si hay un proceso corriendo, no toca nada. Sin `--si` solo muestra |
| `seguir_mes.sh` | Mientras corre el mes, cada 20 s: segundos, pasos hechos y marcador |
| `simulacro.sh` | `copiar`: copia una base para el simulacro y guarda su huella. `comprobar`: controla que la base original no cambió |
| `evidencia.sh` | `resultados_32.tar.zst`: registros, controles, reportes, tablero y recibos de cada copia, sin datos de clientes |
| `PROCEDIMIENTO_CLASE.md` | Se movió a `../33_comandos_clase/`; los pasos a mano de este simulacro están en `../33_comandos_clase/PLAN_B_A_MANO.md` |
| `resultados/csv.json` | El manifiesto de los CSV completos |

## Resultado

**El simulacro pasa.** En la VM (`c2-integrar-guardia`, 2026-12-09), sobre una copia de la base de junio, los tres meses completos se procesaron a mano con el procedimiento de la clase: el archivo subido desde la Mac, copiado a `input/` y procesado con un solo `procesar` por mes. La huella del pipeline es la del ensayo final (`source-sha256:4c8168b3…`): `src/` no cambió.

| Mes | Nivel | Tiempo | Lista | Avisos esperados | Guardia: repara / marca | Control |
|---|---|---|---|---|---|---|
| 202007 | bajo | 604,1 s | 154.772 clientes, 4.500 envíos | 1/1 | 1/1 · 1/1 | `TODO OK` |
| 202008 | medio | 639,7 s | 156.234 clientes, 4.500 envíos | 7/7 | 2/2 · 4/4 | `TODO OK` |
| 202009 | alto | 654,7 s | 157.519 clientes, 4.500 envíos | 9/9 | 3/3 · 9/10 | falta `cpayroll_trx` |

- **Criterios 1 a 4 y 6:** cumplidos en los tres meses. El margen más chico es de 245 s. La base de junio y la de la muestra quedaron intactas (`simulacro.sh comprobar`).
- **Criterio 5:** cumplido salvo `cpayroll_trx` (ruido) en 202009, el mismo límite que mostró la muestra. Es un entero con muchos ceros: el ruido no mueve sus señales lo suficiente para cruzar los umbrales de la guardia. Queda anotado como límite conocido, sin cambiar los umbrales.
- **Lo nuevo del nivel alto anduvo con los archivos completos:** el `;` con coma decimal (`INPUT_READ_FALLBACK`), las columnas en otro orden, la columna extra (`INPUT_COLUMN_DROPPED`), las dos columnas intercambiadas (las dos quedaron marcadas) y `ctrx_quarter` en cero (reparada).
- **Se anota, no decide:** los tres meses publicaron con el modelo reentrenado del mes, con la clase madura hasta t−2. La guardia marcó además columnas que no rompimos (cambios reales de 2020 contra los rangos de 2019): 7 en 202007, 3 en 202008 y 11 en 202009. Cada mes sumó unos 0,5 GB a la base.

**Los casos de falla (parte A) cambiaron el procedimiento:**

| Caso | Qué pasó | Qué cambió |
|---|---|---|
| F1, nombre y mes equivocados | Rechazados como se esperaba. El intento rechazado ya pone en marcha el reloj del mes | El procedimiento lo dice |
| F2, corte con la lista provisoria | Al cortar el proceso principal quedan vivos sus hijos `multiprocessing`. El relanzamiento publica; la guardia figura sin avisos porque ya había corrido | Cortar y buscar con `churn_pipeline\|multiprocessing`; explicar la guardia en 0/0 |
| F3, corte con la lista oficial | Relanzar falla siempre, pero antes deja otra lista en `output/` y el marcador aconseja relanzar | `controlar_mes.py` mira si la lista oficial ya está registrada, dice «NO relanzar» y da el `cp` que la restaura desde `artifacts/campaigns/` |
| F4, corte durante la carga | El mes queda trabado: todo relanzamiento responde `ReconciliationRequired` y el mes se queda sin lista | `destrabar_mes.py` pasa el intento colgado a fallido; el control lo detecta y da el comando |
| F5, mes salteado | El mes posterior no publica (no se puntúa con la historia incompleta); el salteado publica. Relanzado después, el posterior publica fuera de tiempo | El control dice qué mes falta procesar antes |

**Límites conocidos, para el oral:** la guardia no marca el ruido en columnas enteras con muchos ceros (`cpayroll_trx`); un mes relanzado muestra la guardia en 0/0; un mes relanzado o salteado puede publicar fuera de los 900 s, con aviso.
