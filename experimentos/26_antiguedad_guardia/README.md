# Etapa 26 — Límite de antigüedad para el valor de reemplazo de la guardia

## Qué se prueba y por qué

**La guardia** (nodo `03A_GUARDIA`) revisa cada columna del mes que entra. Compara a cada cliente con su valor en un **mes de referencia**: el mes anterior o, si ahí la columna ya estaba marcada como rara, el último mes en que no lo estaba. Si la columna llega rota, le pone a cada cliente su valor de ese mes de referencia.

**El problema:** si una columna queda marcada varios meses seguidos, la referencia no avanza. La columna se sigue comparando con un mes cada vez más viejo, así que sigue pareciendo rara y se sigue reparando con ese mes viejo.

**El caso concreto en 2019:**
- **Junio trae el aguinaldo.** La mediana de `mpayroll` (sueldo depositado) pasa de 59.292 en 201905 a 86.339 en 201906 (+46 %).
- **En 201907 el sueldo vuelve a lo normal.** Contra junio, eso parece una rotura de escala (cociente 0,70), y la guardia marca la columna.
- **Desde ahí, la referencia queda fija en 201906.** La columna se compara con junio todos los meses y se repara con el sueldo de junio de 201907 a 201910. Contra el mes anterior, en cambio, sería normal (cocientes de 1,03 a 1,06).
- **En el banco de 2019** son 4 de las 7 reparaciones de más del escenario limpio y 3 de las 5 del roto.

Que a un cliente le dejen de depositar el sueldo es una señal fuerte de baja. Si la columna queda fija en un mes viejo, esa señal no llega al modelo.

**La regla nueva:** si una columna sigue marcada por mezcla, ruido o escala y su mes de referencia tiene más de **2 meses** de antigüedad (k = 2, fijado antes de medir):
- la guardia no la repara: la columna entra al modelo tal como llegó;
- ese mes pasa a ser la nueva referencia, y el mes siguiente se compara contra él;
- el reporte lo avisa con `GUARD_STALE_REFERENCE_ACCEPTED`.

Las columnas que llegan en cero se siguen reparando siempre. Una columna toda en cero es una rotura segura, y dejarla pasar devuelve la pérdida medida en la etapa 05.

**Ejemplo con `mpayroll` en el escenario limpio:**

| Mes | Referencia | Antigüedad | Antes | Con el límite |
|---|---|---|---|---|
| 201907 | 201906 | 1 mes | se repara con junio | se repara con junio |
| 201908 | 201906 | 2 meses | se repara con junio | se repara con junio |
| 201909 | 201906 | 3 meses | se repara con junio | entra como llegó; 201909 pasa a ser la referencia |
| 201910 | 201906 | 4 meses | se repara con junio | se compara con 201909: normal, sin marca |

**Riesgo:** si una columna llega rota de verdad tres meses seguidos, con el mismo tipo de rotura, el tercer mes entra rota. En clase, eso pasa solo si se rompe la misma columna en 202007, 202008 y 202009, y se pierde 202009.

## Qué cambia en el pipeline

| Archivo | Cambio |
|---|---|
| `src/churn_pipeline/guard.py` | Regla nueva y tabla `ops.guard_accepted` con los meses aceptados, que dejan de contar como rotos al elegir la referencia. Sin `max_reference_age` en la configuración, todo queda como antes |
| `config/e2e_trial.json` | `"max_reference_age": 2` en la sección `guard`. **Se apaga sacando esa línea** |
| `src/churn_pipeline/workflow.py`, `cli.py` | Pasan el valor a la guardia |
| `src/churn_pipeline/dashboard_issues.py` | Texto del aviso nuevo |
| `experimentos/01_banco_2019/03_banco.py` | `--antiguedad`: el banco usa el mismo k que producción |
| `duckdb_tests/test_guard.py` | 6 pruebas nuevas |

**Tiempo:** la guardia agrega una consulta chica, menos de 0,1 s por mes.

## Cómo se mide

- **Banco de 2019:** simulación de producción con 201908–10 como meses nuevos. Hay dos escenarios: el roto (columnas rotas a propósito, etapa 04) y el limpio.
- **Ganancia esperada** = 0,75 × roto + 0,25 × limpio, por mes. Es el mismo peso de las etapas 09 a 21, fijado antes de medir.
- **Se compara contra la corrida de la etapa 21,** que es lo que publica hoy `tp3-pipeline`.
- **Control:** 201908 no cambia con el límite, así que tiene que salir idéntico byte a byte a la etapa 21.
- **El banco corre con el tope de reentrenamiento de producción (700 s)** y se controla que todos los meses se reentrenen. Con el tope por defecto del banco (450 s), el reentrenamiento podría cortarse y la diferencia mezclaría el modelo de respaldo.

**Lista en la Mac** (`01_lista_reparaciones.py`, sin entrenar nada): qué hace la guardia con el límite y sin él.

| Escenario | Deja de reparar | Acepta (no repara y toma como referencia) | Filas que cambian |
|---|---|---|---|
| Roto | `mpayroll` en 201909 | `mpayroll` en 201909; `minversion1_pesos` en 201910 (ya no se reparaba: no cambia ningún valor) | 201909: 63.237 |
| Limpio | `mpayroll` en 201909 y 201910 | `mpayroll` en 201909; `minversion1_pesos` en 201910 | 201909: 63.237; 201910: 63.520 |

- **Reparaciones de más (columnas que no se rompieron):** de 5 a 4 en el roto y de 7 a 5 en el limpio.
- **Lo que no cambia:** ninguna reparación de ceros, ninguna reparación por familia que no sea `mpayroll`, ninguna rotura del escenario. En 201910 del roto, `mpayroll` llega multiplicada por 1,5 y la guardia no la marca, ni antes ni ahora: el rango normal a un mes ya incluye el salto del aguinaldo.

## Cómo correrlo

```bash
# En la Mac, desde la raíz del repo (unos 3 minutos por escenario)
PYTHONPATH=src <venv>/bin/python experimentos/26_antiguedad_guardia/01_lista_reparaciones.py --escenario rota --runs <carpeta runs>
PYTHONPATH=src <venv>/bin/python experimentos/26_antiguedad_guardia/01_lista_reparaciones.py --escenario limpia --runs <carpeta runs>

# En una VM c2d-highmem-8, desde dmeyf2026/ (unas 2 horas): pruebas, los dos bancos y apagado
nohup setsid experimentos/26_antiguedad_guardia/correr_vm.sh > corrida_26.log 2>&1 < /dev/null &

# En la Mac, con el tar de la VM extraído en <runs>/vm_c2-antiguedad-guardia/
PYTHONPATH=src <venv>/bin/python experimentos/26_antiguedad_guardia/02_comparar.py --runs <carpeta runs>
```

## Resultado y veredicto

**Corrida en la VM:** pruebas 159, 144 y 12 OK. **Controles OK:** 201908 sale idéntico byte a byte a la etapa 21 en los dos escenarios, los tres meses se reentrenan, y las reparaciones y aceptadas son las de la lista de la Mac.

**Modelo oficial, diferencia contra la etapa 21 (millones por mes):**

| Mes | Roto | Limpio | Esperada (75 % roto, 25 % limpio) |
|---|---:|---:|---:|
| 201908 | 0,00 | 0,00 | 0,00 |
| 201909 | +4,40 (4 `BAJA+2` más entre los 4.500 enviados) | 0,00 | +3,30 |
| 201910 | 0,00 | 0,00 | 0,00 |
| **Promedio** | **+1,47** | **0,00** | **+1,10** [−0,53 ; 2,73] |

- **Modelo de comparación (`control_sin90`):** +4,31 por mes esperado [1,73 ; 6,89].
- **Tiempo:** la guardia sigue en ~1,5 s. El mes en paralelo, como en producción, tardó 542–544 s.
- **Precisión:** el intervalo del oficial incluye el 0. La ganancia viene de un solo mes y es chica, pero la regla del grupo no pide significancia.

**Veredicto: ganancia esperada positiva (+1,10 millones por mes), cada mes en menos de 900 s y las pruebas pasan. Se integra al pipeline.**

**Aviso para quien corra el banco:** desde la etapa 22, el reentrenamiento de 201910 tarda unos 505 s. El tope por defecto de `03_banco.py` (450 s) lo cortaría, así que hay que pasar `--tope-refresco 700`, como hace `correr_vm.sh`.
