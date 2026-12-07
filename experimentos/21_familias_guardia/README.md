# 21 · La guardia repara la columna que se rompe sola en su grupo de productos

**La pregunta.** Si la guardia también repara las columnas que llegan barajadas, con ruido o multiplicadas por un factor, ¿cuánta plata se recupera?

**Resultado: gana +11,46 millones por mes** de ganancia esperada. Ya está en `tp3-pipeline`.

## Qué cambia

La **guardia** es el paso del pipeline que revisa cada mes que llega, columna por columna, y marca las que se ven rotas (nodo `03A_GUARDIA`, experimento 12).

- **Antes**, solo reparaba las columnas que llegaban **en cero**: cada cliente recibía su valor del último mes sano. Las marcadas por otro motivo entraban igual al modelo:
  - *mezcla*: los valores barajados entre clientes;
  - *ruido*: valores alterados al azar;
  - *escala*: toda la columna multiplicada por un factor.
- **Ahora también se reparan esas**, con el último valor sano de cada cliente, **siempre que sea la única columna marcada de su grupo de productos ese mes**.
- **Si varias columnas del mismo grupo se mueven juntas**, se toma como un cambio real del banco (por ejemplo, algo que cambió en todas las tarjetas Visa) y no se toca nada. Queda el aviso `GUARD_FAMILY_MOVED_NOT_REPAIRED`.
- **El cliente que no estaba en el mes sano conserva el valor con que llegó.** No se lo deja vacío porque el modelo lee un vacío como cero en las columnas que nunca tuvieron vacíos al entrenar: eso recrearía la rotura "llega en cero".

**Los grupos de productos** son 19, armados por nombre según el diccionario de datos de la cátedra: perfil, rentabilidad, cuentas, débito, Visa, Master, préstamos, plazo fijo e inversiones, seguros, haberes, débitos automáticos, pagos, descuentos, comisiones, moneda extranjera, transferencias, cajeros, cheques y canales. Están en `config/guard_families.json` y cubren las 152 columnas que revisa la guardia.

**Por qué "sola en su grupo":** la cátedra dijo que en clase 202007–09 llegan con **columnas sueltas** rotas a propósito (una en cero, una mezclada, ruido en otra). Una columna que se mueve sola es probablemente una rotura; un grupo entero que se mueve es probablemente un cambio real. La regla se fijó antes de medir, sin mirar 2020.

## Qué cambia en el pipeline

| Archivo | Cambio |
| --- | --- |
| `config/guard_families.json` | Nuevo: los 19 grupos |
| `config/e2e_trial.json` | La sección `"guard"` agrega `families` y su sha256. **Sacando esas dos líneas, la guardia hace exactamente lo de antes** |
| `src/churn_pipeline/guard.py` | Elige las columnas que se movieron solas en su grupo y las repara |
| `src/churn_pipeline/workflow.py`, `cli.py` | Pasan los grupos a la guardia |
| `src/churn_pipeline/dashboard_issues.py` | Texto de los dos avisos nuevos: `GUARD_FAMILY_COLUMN_REPAIRED` y `GUARD_FAMILY_MOVED_NOT_REPAIRED` |
| `experimentos/01_banco_2019/03_banco.py` | Opción `--familias` (junto con `--guardia`) |
| `duckdb_tests/test_guard.py` | 8 pruebas nuevas |

**Tiempo:** la guardia sigue tardando 1,5 s por mes.

## Cómo se midió

En el **banco de 2019**, la simulación de producción que decide todos los cambios: el pipeline procesa 201908, 201909 y 201910 como si fueran meses nuevos. Cada mes se corre en dos versiones:

- **rota:** con 5 columnas rotas a propósito por mes, una de cada tipo, como puede pasar en el examen (las roturas del experimento 04);
- **limpia:** el mismo mes sin roturas.

Se compara contra el pipeline de antes, con los mismos modelos, las mismas semillas y los mismos 4.500 envíos. La única diferencia es la regla nueva.

**Ganancia esperada = 75 % del resultado en la versión rota + 25 % del resultado en la limpia.** Se espera que el examen traiga meses rotos; la versión limpia cubre lo que se pierde si las roturas son otras. El peso se fijó antes de medir y es el mismo de los experimentos 09 a 13.

## Resultado

**Estrategia oficial** (MAIN, que se reentrena cada mes), con la regla nueva menos el pipeline de antes, en millones por mes:

| Mes | Rota | Limpia | Esperada |
| --- | ---: | ---: | ---: |
| 201908 | +24,20 | −3,30 | +17,32 |
| 201909 | +2,20 | −2,20 | +1,10 |
| 201910 | +20,90 | +1,10 | +15,95 |
| **Promedio** | **+15,77** | **−1,47** | **+11,46** |

- **Cómo leer un número:** en 201908 roto, antes había 274 `BAJA+2` entre los 4.500 envíos y ahora hay 296. Con los envíos fijos, cada `BAJA+2` de más reemplaza a un cliente que no se iba: suma 1,0725 M y ahorra 0,0275 M. Los 22 de más dan **+24,2 M**.
- **Precisión:** intervalo del 95 % (bootstrap pareado de clientes, sin la variación entre meses) de **4,93 a 17,99 M** para la esperada; en la rota, de 7,56 a 24,82. En la limpia va de −5,01 a 1,75: esa pérdida no se distingue de 0.
- **Recupera el 57 % de lo que se perdía por los meses rotos:** con la guardia de antes, la versión rota quedaba 27,87 M por mes debajo de la limpia; ahora, unos 10,6 M.
- **La estrategia de comparación** (`control_sin90`, modelo estático) va en la misma dirección: +14,30 M por mes.

**Qué repara.** De las 9 roturas de mezcla, ruido o escala de la versión rota, repara 7. En 201908, por ejemplo, `Master_status` (barajada) y `mprestamos_personales` (con ruido). No repara:

- las columnas con **media columna vacía**, que la regla deja afuera a propósito (repararlas no ganó en los experimentos 10 y 11);
- `mcuenta_corriente` en 201908, porque otra columna de su grupo (`mcaja_ahorro_dolares`) tuvo una falsa alarma ese mes;
- `mpayroll` en 201910, que la guardia no marca.

**Reparaciones de más:** 5 en la versión rota y 7 en la limpia. Son columnas sanas que cambiaron de verdad (sobre todo `mpayroll`, con el aguinaldo) y se reemplazaron por el valor de un mes anterior. Es lo que cuesta la regla en los meses limpios: −1,47 M por mes.

**Tiempo.** El mes más lento tardó 837 s de los 900 permitidos (201908 roto; con el pipeline de antes, 819 s). La diferencia no viene de la guardia, que tarda lo mismo: se supone variación de la máquina, a revisar en el ensayo completo.

## Control con 2020 (solo informativo)

La regla, ya fija, se aplicó a las marcas que dejó la guardia en el ensayo de 202001–06 (`02_control_2020.py`). Habría reparado 19 columnas y dejado 23 sin tocar porque su grupo también se movió. En el mes sintético 202007 del ensayo (una copia de 202006 con 5 roturas conocidas), repara 2: `mcaja_ahorro` (barajada) y `cproductos` (escala).

Dos cosas a tener en cuenta:

- **Una columna marcada varios meses seguidos queda congelada en su último valor sano.** `cpayroll_trx` queda marcada por escala los seis meses de 2020, así que quedaría fija en su valor de 201912.
- **En 202006 repararía `ctrx_quarter`,** la columna que más pesa en MAIN, en un mes con muchos cambios: puede ser un cambio real.

## Cómo correrlo

Desde la raíz del repo, con `PYTHONPATH=src`:

| Archivo | Qué hace | Dónde |
| --- | --- | --- |
| `01_lista_reparaciones.py --escenario rota\|limpia --runs <carpeta runs>` | Qué repara la regla mes por mes, sin modelos (unos 5 minutos por escenario) | Mac |
| `correr_vm.sh`, `parametros_rota.json`, `parametros_limpia.json` | Pruebas y el banco con la regla nueva, en los dos escenarios (unas 2 horas) | VM |
| `02_comparar.py --runs <carpeta runs>` | La comparación con el pipeline de antes y la ganancia esperada | Mac |
| `02_control_2020.py` | El control con 2020 (segundos) | Mac |

Resultados en `resultados/`: `ganancia_esperada.json` (resumen), `comparacion_*.json` (por escenario y estrategia), `lista_reparaciones_*.json` y `control_2020.json`.
