# 15 · Primer ensayo de producción 202001–06 desde una base vacía

**Qué es.** Correr el `tp3-pipeline` de hoy sobre enero a junio de 2020, un mes por vez, como en clase. Arranca de una base vacía, corre en la VM y se cronometra cada mes. El pipeline de hoy ya incluye el reentrenamiento mensual (el modelo oficial, MAIN, se reentrena cada mes con los últimos 4 meses con clase conocida) y la guardia de datos (detecta columnas rotas y repara las que llegan en cero). **No decide estrategias:** la ganancia de 2020 es seguimiento, como pide la consigna.

**Por qué.** El último ensayo de 2020 (1/12, `docs/RESULTADO_SEIS_MESES_20261201.md`) es anterior al reentrenamiento y a la guardia. Además, la guardia necesita la base rearmada desde cero: para elegir contra qué mes comparar, mira qué columnas marcó en los meses anteriores. Sin rearmar, las 49 columnas en cero de 202006 quedarían sin marcar, y en 202007 la guardia copiaría esos ceros.

## Qué se comprueba

- Los seis meses se publican: el CSV para marketing, el marcador `output/churn_<mes>.ready.json` y las tres páginas del dashboard. Cada uno, en **menos de 900 s** desde que llega el CSV, con el detalle de tiempo por paso (en el banco de 2019, el mes más lento tardó 819 s).
- La guardia corre todos los meses. En 202006, cuántas de las 49 columnas en cero marca y repara, contra qué mes y cuánto pesan en MAIN.
- Ningún mes se frena: los problemas quedan como avisos en el control de calidad.
- Las campañas de enero a abril se evalúan solas cuando llega el mes t+2 (enero al entrar marzo, y así). Se informan junto a las del ensayo del 1/12, sin sacar conclusiones de estrategia.
- **Mes sintético roto.** En una copia de la base terminada en junio, se procesa un 202007 inventado: el CSV de 202006 con `foto_mes` 202007 y cinco columnas rotas con la herramienta de la etapa 04 (en cero, media columna vacía, mezclada entre clientes, con ruido, multiplicada por 1,5). Hay que ver que la guardia lo detecte y que el mes se publique en menos de 900 s. La base de junio, la que se lleva a clase, no se toca: el guion lo controla. No se usa el 202007 real porque cada archivo se procesa una sola vez y procesarlo antes de clase va contra la consigna.

## La historia: todo 2019

Antes de enero se carga todo 2019 (201901–201912) con `cargar`, que mete los meses en la base sin publicar campañas. No se usa la clase de 2019 para nada: el pipeline la calcula solo cuando el mes t+2 está cargado.

Para reentrenar, el pipeline necesita las columnas de MAIN ya calculadas de cada mes de la ventana. Para calcular las de un mes, necesita sus 9 meses anteriores cargados. Con 2019 completo, el primer mes con columnas es 201910. Por eso:
- **202001 y 202002 salen con el MAIN sin reentrenar**, con un aviso en el control de calidad. Sus ventanas (201908–11 y 201909–12) tienen meses sin columnas. Es lo que pasaría al arrancar el pipeline solo con 2019.
- **Desde 202003 reentrena todos los meses** (ventana 201910–202001).
- En clase no cambia nada: las ventanas de 202007, 202008 y 202009 (202002–05, 202003–06 y 202004–07) están completas.

## Cómo correrlo

**Lo que hace falta y no está en git.**
- El dataset crudo en `../dataset/competencia_02_crudo.csv`.
- Solo si hay que rearmar los modelos (desde la etapa 20 están en git): `runs/fuente_main/` (las columnas de MAIN de 2019 y la clase hasta 201910; ver `experimentos/14_datos_locales/`).

**Los dos modelos se rearmaron en la VM para este ensayo** con `experimentos/16_modelos_repo/rearmar_modelos.sh` (etapa 16), con los nombres que les da `config/e2e_trial.json`:
- el oficial, MAIN (`main-opt27-2019-rearmado-v1`), con `tools/train_main_2019.py`: los mismos datos, controlados por huella antes de entrenar, los mismos meses (201903–201910, 1.037.551 filas), las mismas 20 semillas y los mismos hiperparámetros que el modelo que se usó el 1/12. Unos 80 minutos;
- el de comparación, `control_sin90` (`sin90-estatico-201903-10-v1`), con `tools/train_sin90_2019.py`: MAIN con las 90 columnas de toda la historia del cliente vacías, 3 semillas, los mismos meses. Unos 13 minutos. Es la comparación con la que corrió el banco de 2019;
- desde la etapa 20 los dos modelos están en git, en `artifacts/models/releases/`: el guion solo los verifica, en segundos. Se rearman solo si faltan.

Control: en enero y febrero el MAIN no se reentrena (ver arriba). Si en esos meses la guardia no repara nada, su ganancia tiene que dar como en el ensayo del 1/12 (264,55 y 34,65 M). En la etapa 16, `control_sin90` rearmado salió idéntico byte a byte al del banco: se espera lo mismo del MAIN. `control_sin90` no tiene referencia del 1/12 (la comparación de entonces era otro modelo, reemplazado en la etapa 16).

1. **En la Mac**, desde `dmeyf2026/`, los CSV del ensayo (menos de un minuto):
   ```bash
   .venv/bin/python experimentos/15_ensayo_2020/00_preparar_csv.py
   ```
   Escribe `runs/ensayo_2020_csv/` (un CSV por mes, sin clase, líneas copiadas sin tocar, y `sintetico/202007.csv`), y en `resultados/csv.json` las filas y el sha256 de cada CSV, junto con las roturas del sintético.
2. **En la VM**, con el código, los CSV y los modelos subidos, desde `dmeyf2026/`:
   ```bash
   nohup setsid experimentos/15_ensayo_2020/correr_vm.sh > corrida_15.log 2>&1 < /dev/null &
   ```
   El guion, en orden:
   - instala Quarto si falta (sin Quarto, el dashboard no se publica y el mes termina en error);
   - corre las pruebas del repo;
   - rearma los dos modelos (si ya están completos, solo los verifica) y controla los CSV contra su sha256;
   - crea la base vacía, instala los dos modelos y escribe `workflow.json` (copia de `config/e2e_trial.json` con rutas absolutas);
   - carga 2019 y guarda las columnas de 201910–201912;
   - procesa 202001 a 202006 con `procesar`, cronometrados;
   - copia la base, procesa el sintético en la copia y controla que la base de junio no haya cambiado;
   - lee los resultados, arma `resultados_15.tar.zst` (registros, reportes, dashboards y recibos, sin datos de clientes) y apaga la VM, también si algo falla.
3. `resultados/ensayo.json` lo escribe `02_leer_resultados.py` al final del guion y viaja en el tar.

**Prueba en la Mac.** El guion se probó entero con una muestra del 5 % de los clientes (los mismos en todos los meses) y los modelos del banco de 2019 en lugar de los de producción. Para eso alcanza con `PARAMETROS=<otro parametros.json> SIN_PRUEBAS=1 SIN_APAGAR=1 experimentos/15_ensayo_2020/correr_vm.sh`. Salió todo lo esperado:
- se publicaron los 6 meses más el sintético;
- 202001 y 202002 salieron con el MAIN sin reentrenar y desde 202003 reentrenó;
- la guardia marcó las 5 columnas rotas del sintético;
- la base de junio quedó intacta;
- el tar no tiene números de cliente.

Con una muestra tan chica, los tiempos, las marcas de la guardia y las ganancias no valen. Esa prueba ya corrió con `control_sin90` como modelo de comparación. Después de la etapa 16 se volvieron a probar en la Mac los pasos que cambiaron: el rearmado (con modelos ya presentes, solo verifica), el control de los CSV, la instalación de los dos modelos y el `workflow.json`.

## Corrida con muestra (antes del ensayo largo)

**Para qué.** El ensayo completo tarda más de 2 horas. El 2026-12-08 se cortó después de 202001 por un error del script que lee los resultados, no del pipeline: la guardia anotaba de otra forma las reparaciones por familia desde la etapa 21. Para no perder otra corrida larga, antes se corre el mismo guion con un cliente de cada 20. Pasa por todos los pasos (historia, los seis meses, el sintético con las roturas de formato, el control de la base de junio, el mes forzado, la lectura de cada mes y el tar) en unos 13 minutos (medido en la VM el 2026-12-08). **Solo comprueba que el guion llegue al final:** con tan pocos clientes, los tiempos, las marcas de la guardia y las ganancias no valen.

**Qué cambia respecto del ensayo** (`parametros_muestra.json`):
- los CSV salen de un dataset reducido, con los clientes cuyo `numero_de_cliente` es múltiplo de 20: los mismos en todos los meses, sin azar (`00_muestra.py`);
- el tope del mes baja de 900 a 420 s (`cambios_config`, que solo acepta `timeout_seconds`), para que el mes forzado, que corre hasta el tope, dure 7 minutos. El código es el mismo: el reloj del mes, el corte del reentrenamiento y el cierre se calculan con ese tope;
- todo va a carpetas `runs/muestra_2020*`: no toca las del ensayo.

**En la Mac** (unos segundos):
```bash
.venv/bin/python experimentos/15_ensayo_2020/00_muestra.py
.venv/bin/python experimentos/15_ensayo_2020/00_preparar_csv.py --parametros experimentos/15_ensayo_2020/parametros_muestra.json --sin-control-filas
```

**En la VM**, sin las suites (ya pasaron en la corrida del 2026-12-08 y vuelven en el ensayo):
```bash
PARAMETROS=experimentos/15_ensayo_2020/parametros_muestra.json SIN_PRUEBAS=1 ETIQUETA=muestra \
  nohup setsid experimentos/15_ensayo_2020/correr_vm.sh > corrida_muestra.log 2>&1 < /dev/null &
```
La evidencia queda en `resultados_muestra.tar.zst`. Tiene que terminar con `TODO OK` en el registro y dejar `runs/muestra_2020_control/ensayo.json` con los seis meses, el sintético y `base_de_junio_intacta: true`, y `runs/muestra_2020_control/mes_forzado.json` con el aviso `REFRESH_CUT_MONTH_TIME`.

## Disco

El guion controla el disco al arrancar (`disco_necesario_gb` de `parametros.json`: 32 GB para la base de junio, sus dos copias y margen) y antes de cada copia de la base (su tamaño más 4 GB). Si no alcanza, corta con `SIN DISCO` en lugar de fallar al final.

## Archivos

| Archivo | Qué hace |
| --- | --- |
| `parametros.json` | Rutas (CSV, base, carpeta de los modelos, `runs/fuente_main`), meses de historia y de ensayo, meses con columnas guardadas y mes sintético. Los modelos salen de `config/e2e_trial.json` |
| `escenario_202007.json` | Las cinco roturas del sintético. Misma semilla (20261210) e intensidad que la etapa 04, fijadas antes de correr |
| `comun_ensayo.py` | Lee los parámetros; da las variables al guion; controla los CSV; calcula la huella de la base de junio |
| `parametros_muestra.json` | Lo mismo para la corrida con muestra: otras carpetas, el dataset reducido y el tope del mes en 420 s |
| `00_muestra.py` | El dataset reducido de la corrida con muestra (un cliente de cada 20) |
| `00_preparar_csv.py` | CSV por mes y mes sintético. Una rotura que no cambia ninguna fila (columna ya en cero en 202006, o ruido que se redondea al mismo valor en una columna 0/1) se vuelve a sortear con la misma semilla |
| `01_configurar.py` | `workflow.json` del runtime: la configuración de producción con rutas absolutas, validada con el cargador del pipeline |
| `correr_vm.sh` | La corrida completa en la VM, desde el rearmado de los modelos |
| `02_leer_resultados.py` | Por mes: tiempos por paso, guardia, reentrenamiento, envíos, avisos y evaluaciones → `resultados/ensayo.json` |

## Resultado

Corrida en una VM `c2d-highmem-8` (8 vCPU), desde una base vacía. Detalle por mes y por paso en `resultados/ensayo.json`; los modelos rearmados, con las huellas de cada archivo, en `resultados/modelos_vm.json`.

**Todo se publicó y todo entró en los 900 s.** Las pruebas del repo pasaron (157, 111 y 12).

| Mes | Tiempo | Margen | Reentrenamiento | Guardia: marcadas / reparadas (peso en MAIN de lo reparado) |
| --- | --- | --- | --- | --- |
| 202001 | 324 s | 576 s | no (MAIN sin reentrenar, como se esperaba) | 4 / 0 |
| 202002 | 325 s | 575 s | no (ídem) | 3 / 1 (0,03 %) |
| 202003 | 678 s | 222 s | sí, 397 s | 5 / 1 (0,03 %) |
| 202004 | 679 s | 221 s | sí, 395 s | 20 / 9 (0,72 %) |
| 202005 | 683 s | 217 s | sí, 395 s | 19 / 6 (0,44 %) |
| 202006 | 705 s | 195 s | sí, 415 s | 40 / 32 (19,5 %) |
| 202007 sintético (en una copia) | **717 s** | **183 s** | sí, 410 s | 43 / 33 (24,3 %) |

- **Dónde va el tiempo de un mes con reentrenamiento:** unos 27 s de ingesta, 2 s de guardia, unos 400 s de reentrenamiento y unos 240 s de puntajes de cada modelo (los dos en paralelo). Memoria máxima: 10 GB.
- **Los modelos rearmados:** MAIN en 4.636 s (77 min) y `control_sin90` en 683 s (11 min). **El MAIN rearmado da lo mismo que el original:** en 202001 y 202002, sin reentrenar, 264,55 y 34,65 M, igual que el ensayo del 1/12.
- **El sintético:** la guardia marcó las cinco roturas (cero, media columna, mezcla, ruido y escala), el mes se publicó y la base de junio quedó intacta.
- **Lo que la guardia marca y no repara:** solo repara columnas en cero. En 202006 marcó además 8 columnas por cambios de escala, mezcla o ruido, que pesan el 28 % de MAIN (por ejemplo `ctrx_quarter`, `Master_status`, `Visa_status`, `cpayroll2_trx`). Pueden ser cambios reales de la pandemia o roturas: queda para otra etapa.

**Campañas evaluadas al llegar t+2** (seguimiento: la consigna no deja usar 2020 para elegir estrategias). Ganancia en M:

| Mes | MAIN | Ensayo del 1/12 (MAIN sin reentrenar ni guardia) | `control_sin90` |
| --- | --- | --- | --- |
| 202001 | 264,55 | 264,55 | 268,95 |
| 202002 | 34,65 | 34,65 | 28,05 |
| 202003 | 154,55 | 160,05 | 157,85 |
| 202004 | 188,65 | 191,95 | 179,85 |

En 202003 y 202004, los dos primeros meses con reentrenamiento, MAIN da 5,50 y 3,30 M menos que el MAIN sin reentrenar del 1/12. En el banco de 2019 el reentrenamiento ganaba 8,07 M por mes. Se informa como seguimiento; no cambia ninguna decisión.
