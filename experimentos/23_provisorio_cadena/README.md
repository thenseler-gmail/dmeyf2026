# Etapa 23 — CSV provisorio temprano y cadena de respaldo al puntuar

## Qué se busca
Que el mes deje **siempre** un CSV para marketing en `output/churn_<mes>.csv`. Tiene que pasar aunque falle el modelo oficial al puntuar, aunque falle el modelo de comparación, o aunque el mes se corte después de puntuar (Quarto, la base o el proceso). Sin fallas, el pipeline publica **exactamente lo mismo que antes**: los mismos puntajes, las mismas campañas y el mismo CSV.

## Cómo funciona
Hasta esta etapa, el CSV para marketing, el marcador `.ready.json` y el reporte se publicaban juntos al final. Si algo fallaba antes, el mes quedaba sin CSV.

Ahora `output/churn_<mes>.csv` mejora de a pasos:

1. **CSV provisorio** (en la VM, hacia los 7 minutos del mes). Mientras se reentrena MAIN, otro proceso arma las columnas del mes y las guarda. Con esas columnas puntúa MAIN con el modelo de respaldo: el reentrenado del mes anterior o, si no hay, MAIN fijo. Escribe la lista en `output/churn_<mes>.csv`. Cuesta segundos, porque las columnas ya están armadas.
2. **Campaña oficial.** Apenas se registra en la base, antes de armar el reporte, reemplaza al provisorio.
3. **`.ready.json`.** Sale al final, con todo verificado, como siempre. La regla para leer la salida no cambia: **consumir `output/churn_<mes>.csv` cuando existe el `.ready.json`**.

Mientras no está el `.ready.json`, el archivo `output/churn_<mes>.provisorio.json` dice qué lista hay en `output/`:
- `PROVISIONAL`: la lista con el modelo de respaldo;
- `OFFICIAL_NOT_VERIFIED`: la campaña oficial, antes de que esté el reporte;
- `MONTH_FAILED`: el mes falló, y el archivo dice qué lista quedó.

Al terminar bien, el archivo se borra.

## La cadena de respaldo de la oficial
Si MAIN no puede puntuar con un modelo, prueba con el siguiente:

1. MAIN reentrenado este mes;
2. MAIN reentrenado el mes anterior: es el del CSV provisorio, así que no se vuelve a puntuar (0 s);
3. MAIN fijo (entrenado con 201903–201910);
4. la campaña del modelo de comparación (`control_sin90`).

Lo que se publica es lo que se registra como campaña oficial del mes. Dos meses después, la evaluación cuenta lo que realmente se envió.

Un escalón se intenta solo si entra en el tiempo del mes. Se reservan 120 s para el cierre: campañas, reporte y Quarto.

**El modelo de comparación ya no tumba el mes.** Si falla, la oficial se publica sola, con un aviso.

## Qué ve el reporte
Cada escalón deja un aviso con texto en la página de warnings:
- `OFFICIAL_FALLBACK_PREVIOUS_REFRESH`, `OFFICIAL_FALLBACK_STATIC` y `OFFICIAL_FROM_COMPARISON`: qué escalón publicó;
- `COMPARISON_FAILED`: falló el modelo de comparación;
- `PROVISIONAL_FAILED`: no se pudo escribir el CSV provisorio;
- `REFRESH_FAILED_FALLBACK_*`: falló el reentrenamiento. Antes salía sin explicación.

El nodo nuevo `06P_PROVISORIO` guarda el detalle: el provisorio, cada escalón y su tipo de fallo. El recibo del mes (`receipt.json`) dice qué modelo publicó y por qué (`published`, `backup`).

## Qué no cubre
- **El mes que pasa los 900 s.** Queda como antes, con el mes en error, aunque ahora con una lista en `output/`. Va en la etapa siguiente, coordinada con el dashboard.
- **El CSV de entrada que rechaza la validación** (columna que falta, valores no numéricos, clientes duplicados) **o con valores fuera de float32.** Falla antes de que existan las columnas del mes, así que no hay lista provisoria. Va en otra etapa: sanear la entrada en vez de rechazarla.

## Cómo se prueba
- Pruebas con fallas forzadas, en `duckdb_tests/test_refresh.py` (`SharedMatrixWorkflowTests`) y `duckdb_tests/test_workflow.py`:
  - falla la comparación, al cargar o al predecir;
  - falla el reentrenado del mes, y también el anterior;
  - falla todo MAIN;
  - falla la base después del provisorio;
  - falla Quarto;
  - muere el proceso que arma las columnas.
  
  En cada caso el mes deja un CSV, con su aviso.
- **En la VM** (`correr_vm.sh`):
  - las tres suites;
  - el 202007 sintético sobre la base de junio, comparado byte a byte con lo que publica `tp3-pipeline`;
  - el mismo mes con el reentrenamiento cortado a 60 s, que cae al reentrenado anterior;
  - una muestra de clientes de 202001–03 con los dos caminos.
- **Criterio de merge,** fijado antes de escribir el código:
  - sin fallas, CSV, puntajes y campañas idénticos;
  - cada falla forzada publica un CSV con su aviso;
  - en la VM, el reentrenamiento termina con el modelo del mes en 600 s o menos (el tope es 700) y el mes tarda 650 s o menos;
  - el CSV provisorio se escribe antes de que termine el reentrenamiento;
  - las suites pasan.

Para correrlo en la VM, desde `dmeyf2026/`:
```bash
nohup setsid experimentos/23_provisorio_cadena/correr_vm.sh > corrida_23.log 2>&1 < /dev/null &
```
`01_comparar.py` lee lo que deja `procesar` y escribe los resultados en `resultados/`.

## Resultado y veredicto
Medido en la VM c2d-highmem-8, el 2026-12-07, con el 202007 sintético sobre la base de junio del ensayo:

| | Antes (`tp3-pipeline`) | Ahora |
|---|---:|---:|
| Mes completo | 616,0 s | **611,4 s** |
| Reentrenamiento de MAIN (`REFRESHED`, el mismo paquete) | 560,2 s | 555,2 s (termina en el segundo 589,1) |
| CSV provisorio escrito | — | en el segundo **415,4** (21,4 s de puntuación) |
| Puntajes, campañas y CSV para marketing | | **idénticos byte a byte** |

- **Reentrenamiento cortado a 60 s:** el mes publicó MAIN reentrenado en 202006, que es el del provisorio. Lo reusó sin volver a puntuar y terminó en 357,7 s.
- **Muestra de clientes de 202001–03:** idéntica en los tres meses con los dos caminos.
- **Suites:** pasan las tres (159, 138 y 12 pruebas).
- **Peor mes posible:** si el reentrenamiento llega a su tope de 700 s, se publica el provisorio y el mes queda en unos 756 s, con 144 s de margen contra los 900.

**Veredicto: cumple el criterio de merge.** No cambia lo que se publica cuando no falla nada (ganancia igual) ni suma tiempo al mes. A cambio, el mes deja un CSV en los casos de falla que antes lo dejaban sin nada.

Es una sola medición de un mes. El ensayo completo, después del último merge, mide los seis meses con este código.

Archivos: `resultados/sintetico_vm_1.json`, `resultados/tope_corto_vm_1.json` y `resultados/identidad_muestra_vm_1.json`.
