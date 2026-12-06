# 12 · La guardia de datos como un paso del pipeline

**La pregunta.** Con la reparación como un paso propio del pipeline, ¿salen exactamente los mismos puntajes que midió el experimento 09?

- **Qué se integra.** El experimento 09 reparaba los CSV con un script, antes del pipeline, y ganó **+6,33 millones por mes** de ganancia esperada. Ahora ese trabajo lo hace el pipeline mismo, en un paso nuevo llamado **guardia** (nodo `03A_GUARDIA`). El detector es el de los experimentos 06 y 07, y la reparación es la del 09: no se cambia nada de lo que se midió.
- **Qué hace cada mes.** Después de cargar el CSV y antes de la imputación, el reentrenamiento y los puntajes:
  1. compara cada columna con la del último mes en que estaba sana (cinco señales: ceros, vacíos, correlación, valores iguales y cociente de medianas);
  2. marca las columnas que salen de lo normal;
  3. si una columna marcada llegó **en cero**, le pone a cada cliente su valor del último mes sano. El cliente que no estaba en ese mes queda vacío.

  Las otras roturas (por ejemplo, media columna vacía o un cambio de escala) solo quedan como aviso.
- **Dónde queda registrado.** Las marcas de cada mes se guardan en la base (`ops.guard_marks`, `ops.guard_runs`). La guardia las usa para elegir la referencia de los meses siguientes. Además, el nodo deja su reporte en el control de calidad, con un aviso por columna reparada o marcada.
- **Nunca frena el pipeline.** Si la guardia falla, el mes sigue como llegó y queda el aviso `GUARD_FAILED_NOT_REPAIRED`. Cada mes se revisa una sola vez: repetir el mes no repara dos veces.
- **Se apaga sacando una sección.** La guardia corre solo si la configuración tiene la sección `"guard"` (`config/e2e_trial.json`), con el archivo de rangos normales y su sha256. Sin esa sección, el pipeline queda como antes.
- **Tiempo:** entre 1 y 1,5 segundos por mes en la Mac.

## Qué cambia en el pipeline

| Archivo | Cambio |
| --- | --- |
| `src/churn_pipeline/guard.py` | Nuevo: el detector y la reparación sobre `core.clientes_mes` |
| `src/churn_pipeline/workflow.py` | El nodo `03A_GUARDIA` después de la carga; valida la sección `"guard"` |
| `src/churn_pipeline/cli.py` | Comando `churn_pipeline guardia <mes>`: la guardia sobre un mes ya cargado |
| `src/churn_pipeline/quality.py`, `dashboard_issues.py` | El nodo nuevo en el control de calidad y el texto de sus tres avisos |
| `config/guard_ranges.csv`, `config/e2e_trial.json` | Los rangos normales del experimento 07 y la guardia activada |
| `experimentos/01_banco_2019/03_banco.py` | `preparar --guardia` y `--guardia-historia 201907 --rangos-historia <csv>` (apagadas por defecto) |
| `duckdb_tests/test_guard.py`, `duckdb_tests/test_workflow.py` | Pruebas nuevas |

**Importante para el ensayo completo.** La guardia elige la referencia mirando las marcas que guardó en los meses anteriores. Por eso la base con 202001–06 tiene que rearmarse desde cero con la guardia activa. Si no, 202006 (49 columnas en cero) quedaría sin marcas, y en 202007 una columna en cero se repararía copiando los ceros de 202006.

## Cómo se verifica

**En la Mac** (`02_verificar_mac.py`, unos 10 minutos por escenario). Se cargan los CSV sin reparar en una base y se corre la guardia mes por mes. Después se compara con otra base cargada con los CSV que reparó el script del experimento 09. Tienen que dar:

- las mismas reparaciones (mes, columna y mes de referencia);
- `core.clientes_mes` idéntica, celda por celda.

En el banco, 201907 hace de 202006 (un mes de historia que ya llega roto). Se revisa con rangos recalculados sin 201907 (`rangos_sin_201907.csv`, de `01_rangos_201907.py`), igual que en el experimento 09.

**En una VM** (`correr_vm.sh`, unas 2 horas). Se corre el banco con la guardia sobre los CSV sin reparar, en los dos escenarios (roto y limpio). `03_comparar.py` exige lo mismo que publicaron las corridas del experimento 09, en las dos estrategias y en cada mes: la misma ganancia, los mismos envíos, las mismas bajas estimuladas y el mismo AUC. La oficial tiene que publicar:

| Escenario | 201908 | 201909 | 201910 |
| --- | --- | --- | --- |
| Roto | 177,65 M | 252,45 M | 274,45 M |
| Limpio | 215,05 M | 270,05 M | 303,05 M |

Además, cada mes tiene que tardar menos de 900 s.

## Archivos

| Archivo | Qué hace |
| --- | --- |
| `01_rangos_201907.py`, `rangos_sin_201907.csv` | Los rangos sin 201907, para revisar 201907 en el banco |
| `02_verificar_mac.py` | La comparación en la Mac contra los CSV del experimento 09 |
| `parametros_rota.json`, `parametros_limpia.json` | Los del experimento 09, con los CSV sin reparar y corridas propias |
| `esperado.json` | Lo fijado antes de la corrida |
| `03_comparar.py`, `correr_vm.sh` | La corrida de la VM y su comparación con el experimento 09 |

## Resultado

**En la Mac: idéntico en los dos escenarios.**

| Escenario | Reparaciones | Iguales al 09 | `core.clientes_mes` | Repetir un mes |
| --- | --- | --- | --- | --- |
| Roto | 24 | sí | idéntica (1.286.487 filas, 0 diferencias) | no cambia nada |
| Limpio | 12 | sí | idéntica (1.286.487 filas, 0 diferencias) | no cambia nada |

En la Mac, la guardia tardó entre 0,8 y 1,4 s por mes, casi todo en la detección; la reparación, menos de 0,1 s.

**En la VM: exactamente lo mismo que el experimento 09** (`resultados/verificacion_vm.json`). En los dos escenarios y en las dos estrategias, cada mes da la misma ganancia, los mismos envíos, las mismas bajas estimuladas y el mismo AUC. Los CSV para marketing salen idénticos byte a byte.

| Escenario | Estrategia | 201908 | 201909 | 201910 |
| --- | --- | --- | --- | --- |
| Roto | Oficial (reentrenamiento mensual) | 177,65 M | 252,45 M | 274,45 M |
| Roto | Comparación (`control_sin90`) | 173,25 M | 245,85 M | 265,65 M |
| Limpio | Oficial (reentrenamiento mensual) | 215,05 M | 270,05 M | 303,05 M |
| Limpio | Comparación (`control_sin90`) | 216,15 M | 251,35 M | 294,25 M |

- **Reparaciones:** las mismas de la 09. En el roto son 24: 13 en 201907, 1 en 201908, 1 en 201909 y 9 en 201910. En el limpio son 12: 4 en 201907 y 8 en 201910, las columnas que ya llegan en cero en 201910.
- **Tiempo de la guardia:** entre 1,4 y 1,5 s por mes en la VM.
- **Tiempo del mes:** igual que en el experimento 09, porque la guardia no lo cambia. Va de 599 a 819 s; el mes más lento es 201908 del escenario roto, con 818,7 s, debajo de los 900.
- **Pruebas del repo:** pasan las tres suites (157, 111 y 12 pruebas).
- **Un tropiezo de la primera corrida:** el control que rehace en la VM los rangos sin 201907 exigía que el archivo fuera idéntico byte a byte. No lo fue: la correlación cambia en el último decimal entre la Mac (ARM) y la VM (x86), en 301 filas de 3040. Ahora el control exige las mismas filas y diferencias relativas menores a 1e-9, y pasa con 0 filas fuera de tolerancia. Esa diferencia no cambia ninguna reparación.
