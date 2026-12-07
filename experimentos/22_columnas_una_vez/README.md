# Etapa 22: las columnas del mes se arman una sola vez, mientras se reentrena el modelo

## Qué se prueba y por qué
Hoy, cuando entra un mes, el pipeline hace estos pasos uno detrás del otro:
1. carga el CSV (unos 28 s);
2. la guardia de datos revisa y repara columnas rotas (unos 2 s);
3. reentrena el modelo oficial con los últimos 4 meses que ya tienen la clase (unos 410 s);
4. puntúa a los clientes con los dos modelos a la vez, el oficial y el de comparación (`control_sin90`, fijo). Cada uno arma por su cuenta las mismas 1.653 columnas, y eso tarda unos 238 s.

En el ensayo de 2020, el mes más lento tardó 716,6 s, contra un límite de 900 s.

El reentrenamiento no necesita las columnas del mes que entra: entrena con meses anteriores. Y el modelo de comparación no espera al reentrenamiento. Entonces, **mientras se reentrena el modelo oficial, otro proceso arma las columnas del mes una sola vez**, puntúa el modelo de comparación y guarda la tabla. Cuando termina el reentrenamiento, el modelo oficial puntúa desde esa tabla en segundos.

No cambia ningún puntaje: el mismo CSV, las mismas campañas y el mismo reporte. Lo que cambia es el tiempo del mes, que se espera que baje a unos 480–550 s. Ese tiempo queda para algo que sí gane dinero, como más semillas o más meses en el reentrenamiento, y para que una falla no deje al mes sin entrega.

## Qué cambió en el pipeline
- `src/churn_pipeline/workflow.py`: el armado arranca junto con el reentrenamiento, y el modelo oficial puntúa desde la tabla guardada.
  - Si la tabla no se puede leer, el oficial se puntúa como antes.
  - `shared_matrix: false` en la configuración vuelve al camino anterior.
- `src/churn_pipeline/scoring.py`: `score_matrix`, que puntúa desde la tabla. Comparte con la puntuación de siempre la escritura del CSV, así que el resultado es idéntico byte a byte.
- `src/churn_pipeline/refresh.py`: la tabla guarda su validación. Las tablas viejas se borran recién después del reentrenamiento, que todavía las puede estar leyendo.
- `config/e2e_trial.json`: el tope del reentrenamiento pasa de 450 a 700 s. Ahora comparte la máquina con el armado de las columnas y en la VM tardó 560 s. Con 450 s se cortaría y el mes usaría el modelo del mes anterior, que gana menos. Si el reentrenamiento se corta, el mes termina unos 56 s después del tope: con 700 s, el peor mes posible queda en unos 756 s.
- `experimentos/15_ensayo_2020/01_configurar.py`: también escribe con ruta absoluta el archivo de familias de la guardia (etapa 21). Sin esto, en un ensayo nuevo la guardia no lo encontraba y el mes seguía sin reparar nada.
- Pruebas nuevas:
  - en `tests/test_scoring.py`: puntuar desde la tabla escribe lo mismo que leyendo la base;
  - en `duckdb_tests/test_refresh.py`: el mes completo da los mismos puntajes, campañas y CSV con el camino nuevo y con el anterior, en paralelo y en serie; si la tabla no se puede leer, el oficial se puntúa como antes; si falla el armado, el mes falla como antes.

## Cómo se mide
No hace falta el banco de 2019, porque los puntajes no cambian (la ganancia es la misma). Se adopta si:
- los puntajes, las campañas y el CSV son idénticos byte a byte a los del camino anterior;
- el reentrenamiento termina con el modelo del mes, sin cortarse;
- en la VM, el mes tarda menos que hoy;
- las tres suites de pruebas pasan.

## Cómo correrlo
1. **Prueba chica, en la Mac** (unos 13 min en total). Usa el 3,5 % de los clientes (los mismos en todos los meses), 2019 como historia y 202001 a 202003 procesados con los dos caminos. Usa los dos modelos de producción.
   ```bash
   .venv/bin/python experimentos/22_columnas_una_vez/00_muestra.py --origen runs/ensayo_2020_csv \
       --destino runs/muestra_22_csv --cada 20 201901 201902 201903 201904 201905 201906 201907 201908 201909 201910 201911 201912 202001 202002 202003
   for modo in hoy:false nuevo:true; do
     experimentos/22_columnas_una_vez/correr.sh runs/muestra_22_${modo%%:*} runs/muestra_22_csv ${modo#*:} \
       "201901 201902 201903 201904 201905 201906 201907 201908 201909 201910 201911 201912" "201910 201911 201912" "202001 202002 202003"
   done
   .venv/bin/python experimentos/22_columnas_una_vez/01_comparar.py --hoy runs/muestra_22_hoy --nuevo runs/muestra_22_nuevo \
       --meses 202001 202002 202003 --salida experimentos/22_columnas_una_vez/resultados/identidad_mac.json
   ```
2. **En la VM**, con la base de junio del ensayo de 2020: el 202007 sintético, una vez con cada camino. Al final apaga la VM. El tope de 750 s es solo para medir cuánto tarda de verdad el reentrenamiento sin que se corte; con ese dato, el de producción quedó en 700 s.
   ```bash
   TOPE=750 MODOS=nuevo ETIQUETA=2 nohup setsid experimentos/22_columnas_una_vez/correr_vm.sh > corrida_22.log 2>&1 < /dev/null &
   ```

## Resultado
**Prueba chica en la Mac: idéntico.**

| Mes | Camino anterior | Camino nuevo | Reentrenamiento |
|---|---:|---:|---|
| 202001 | 140,3 s | 44,5 s | modelo fijo, en los dos caminos (no hay meses con clase guardados) |
| 202002 | 126,4 s | 40,6 s | modelo fijo, en los dos caminos |
| 202003 | 130,1 s | 48,0 s | el del mes, en los dos caminos y con el mismo paquete: 19,5 s y 28,7 s |

En los tres meses, los puntajes de los dos modelos, las campañas y el CSV para marketing salieron idénticos byte a byte (`resultados/identidad_mac.json`). Con tan pocos clientes, los tiempos no valen para la clase. Pero muestran algo a tener en cuenta: al compartir la máquina, el reentrenamiento tardó un 47 % más.

**VM, corrida 1 (202007 sintético): idéntico, pero más lento.** El mes tardó 749,1 s, contra 726,7 s del camino anterior. El reentrenamiento pasó de 416,8 a 695,2 s: compartir los 8 núcleos con el armado lo frenó mucho más que en proporción, porque sus hilos se esperan unos a otros. Puntuar el modelo oficial desde la tabla tardó 5,2 s, contra 240,9 s (`resultados/sintetico_vm_1.json`).

**Ajuste para la corrida 2:** mientras corren a la par, los hilos de LightGBM esperan durmiendo (`OMP_WAIT_POLICY=PASSIVE`), y el armado usa 2 hilos y menor prioridad. No cambia el modelo ni los puntajes (hay una prueba que lo controla).

**VM, corrida 2 (con el ajuste): idéntico y más rápido. Se adopta.**

| 202007 sintético, en la VM | Camino anterior | Camino nuevo |
|---|---:|---:|
| Mes completo | 726,7 s | **616,0 s** (110,7 s menos) |
| Reentrenamiento (en los dos, el modelo del mes, mismo paquete) | 416,8 s | 560,2 s |
| Armar columnas y puntuar `control_sin90` | 242,5 s | 379,2 s (a la par del reentrenamiento) |
| Puntuar el modelo oficial | 240,9 s | 5,2 s (desde la tabla) |

- Puntajes, campañas y CSV para marketing idénticos byte a byte (`resultados/sintetico_vm_2.json`). Las tres suites de pruebas pasaron en la VM antes del mes: el guion se frena si alguna falla.
- Semillas del reentrenamiento: 204 y 191 s mientras corría el armado, y 148 s ya solo (en el ensayo de 2020, sin el armado, 131 s cada una). La espera pasiva hace a LightGBM un poco más lento cuando está solo, pero evita que se frene cuando comparte la máquina.
- Memoria máxima: 10,3 GB.
