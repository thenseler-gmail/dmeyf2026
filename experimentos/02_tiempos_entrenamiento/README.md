# 02 · Tiempos de entrenamiento según los meses y los núcleos

**La pregunta.** ¿Cuántos segundos tarda entrenar una semilla de MAIN (el modelo oficial de `tp3-pipeline`: 1.653 columnas, 451 árboles) según la cantidad de meses de entrenamiento y la cantidad de núcleos? ¿Y cuántas semillas entrarían en el tiempo que le sobra a cada mes dentro de los 15 minutos?

**Para qué sirve.** Es una medición, no una estrategia: no cambia el pipeline ni gana dinero por sí misma. Es el dato que hace falta para saber qué **refresco** es posible. El refresco es reentrenar MAIN cada mes dentro del pipeline con la clase que va madurando, y es la estrategia con más dinero en juego. También sirve para elegir la máquina del examen: si el refresco entra en 8 núcleos, entra en una máquina más grande.

## Qué se mide

Para predecir 202009 en el examen, la clase madura llega hasta 202007. Por eso las ventanas terminan ahí:

| Ventana | Meses | Filas |
| --- | --- | --- |
| 4 meses | 202004–202007 | 606.582 |
| 8 meses | 201912–202007 | 1.183.563 |
| 12 meses | 201908–202007 | 1.721.913 |
| 17 meses | 201903–202007 | 2.358.637 |

- **Máquina:** una VM de Google Cloud `c2d-highmem-8`, con 8 vCPU y 64 GB.
- **Núcleos:** las 4 ventanas se miden con 8 hilos. Las de 4 y 8 meses se repiten con 4 hilos, para ver cuánto baja el tiempo al duplicar los núcleos.
- **Semillas:** 2 por ventana, las dos primeras de producción, con la misma receta e hiperparámetros que MAIN.
- **Cómo se arma una ventana sin usar 2020:** las únicas filas con las 1.653 columnas calculadas son las de 201903–201910. Se repiten en orden hasta llegar a las filas de cada ventana. El tiempo de LightGBM depende de cuántas filas y columnas hay, no de cuáles son. De 2020 se usa solo la cantidad de filas de cada mes.
- **Control:** antes de las ventanas se entrena 201903–06 tal cual, con 506.871 filas. En la corrida del banco tardó unos 114 s por semilla en la misma máquina, así que tiene que dar parecido.
- **Tiempo libre del mes, provisorio:** 900 s, menos 358 s del proceso del mes sin reentrenar (el peor mes del ensayo de enero a junio), menos 120 s de margen: **422 s**. El número definitivo sale del ensayo completo, en la máquina que se elija para el examen.

## Cómo correrlo

Desde `dmeyf2026/`, con el `.venv` del repo. Las rutas están en `parametros.json`.

```bash
.venv/bin/python experimentos/02_tiempos_entrenamiento/01_contar_filas.py
.venv/bin/python experimentos/02_tiempos_entrenamiento/02_medir_tiempos.py --maquina c2d-highmem-8
```

El paso 1 cuenta las filas por mes del CSV crudo y tarda unos segundos. El paso 2 necesita los bloques de columnas de MAIN en `runs/fuente_main/` (`fuente_bloques`; ver `experimentos/14_datos_locales/`) y unos 30 GB de memoria para la ventana de 17 meses. Por eso corre en la VM.

## Archivos

| Archivo | Qué hace |
| --- | --- |
| `parametros.json` | Rutas, ventanas, hilos, semillas y el presupuesto de tiempo |
| `comun_tiempos.py` | Lee los parámetros y reusa la receta, los hiperparámetros y las semillas de `01_banco_2019/02_entrenar_main.py` |
| `01_contar_filas.py` | Cuenta las filas por mes de 201903–202007 en el CSV crudo, sin leer ninguna otra columna. Escribe `resultados/filas_por_mes.json` |
| `02_medir_tiempos.py` | Arma cada ventana, construye el dataset de LightGBM y entrena las semillas. No guarda modelos. Escribe `resultados/tiempos_<máquina>.json` después de cada corrida |

## Resultado

Corrida en `c2d-highmem-8` (2026-12-04): 1 h 01 min, memoria máxima 27,9 GB. Detalle en `resultados/tiempos_c2d-highmem-8.json`.

| Ventana | Filas | Hilos | Segundos por semilla | Armar matriz + dataset | Memoria máxima | Semillas que entran en 422 s |
| --- | --- | --- | --- | --- | --- | --- |
| Control 201903–06 | 506.871 | 8 | 113 | 13 s | 9,7 GB | 3 |
| 4 meses | 606.582 | 8 | 127 | 14 s | 11,2 GB | 3 |
| 4 meses | 606.582 | 4 | 169 | 14 s | 11,2 GB | 2 |
| 8 meses | 1.183.563 | 8 | 258 | 22 s | 18,5 GB | 1 |
| 8 meses | 1.183.563 | 4 | 343 | 22 s | 18,5 GB | 1 |
| 12 meses | 1.721.913 | 8 | 340 | 30 s | 22,8 GB | 1 |
| 17 meses | 2.358.637 | 8 | 479 | 38 s | 27,9 GB | 0 |

- **El tiempo crece en proporción a las filas:** unos 0,2 ms por fila en todas las ventanas.
- **Duplicar los núcleos rinde poco:** de 4 a 8 hilos, 1,33 veces más rápido. Una máquina más grande ayudaría, pero no en proporción a los núcleos; cuánto, se mide en el ensayo completo.
- **MAIN con 20 semillas no entra en ninguna ventana.** Entran 3 semillas con 4 meses, 1 con 8 o 12 meses y ninguna con 17.
- **Control:** 201903–06 tardó 112,7 s por semilla, contra 114 s en la corrida del banco. El script mide lo mismo.
- **Reservas:** armar la matriz tardó 1 a 2 s porque los archivos ya estaban en la memoria de la VM; desde el disco puede tardar más. Los 422 s libres usan los 358 s del mes medidos en la VM de 12 vCPU; en 8 vCPU el mes puede tardar más. Las dos cosas se confirman en el ensayo completo.

Cómo leer las columnas del resultado:
- **"Matriz"** es el tiempo de leer las columnas desde los archivos. En el refresco, las columnas de cada mes van a estar guardadas: recalcular 1.653 columnas de 17 meses no entra en el tiempo, porque calcularlas lleva unos 200 s por mes.
- **"Dataset"** es el tiempo de construir el dataset de LightGBM.
- **"Memoria máxima"** incluye los bloques leídos desde el disco.
