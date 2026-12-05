# 04 · Meses rotos simulados en el banco

**La pregunta.** ¿El banco de 2019 puede simular meses rotos como los que la cátedra va a entregar en clase?

- **El banco de 2019** (experimento 01) es una simulación de producción: el pipeline real procesa 201908, 201909 y 201910 como si fueran meses nuevos, y la ganancia se mide con la clase de 2019. Es lo que decide si una estrategia se integra a `tp3-pipeline`.
- **MAIN** es el modelo oficial de `tp3-pipeline`.

**Por qué hace falta.** En clase, 202007, 202008 y 202009 llegan modificados a propósito. La cátedra mencionó cinco tipos de cambio: columna en cero, media columna sin datos, columna mezclada, ruido y cambio de distribución. Además, 202006 ya viene con 49 columnas en cero, y queda como historia de los meses de la clase. Hasta ahora, el banco tenía un solo mes roto: 201910, con 14 columnas en cero. Con eso no se puede saber cuánto dinero protege una defensa (detectar y reparar columnas, un modelo más robusto, una regla para elegir modelo) ante los otros tipos de rotura.

**Qué es.** Una herramienta, no una estrategia: no cambia el pipeline, ni `src/`, ni `config/`, ni los scripts del banco. Escribe una copia de los CSV del banco, con algunos meses rotos a propósito, en otra carpeta. El banco corre igual sobre esa carpeta. Hace lo que en clase hace la cátedra, antes de que el CSV llegue al pipeline, así que no suma tiempo al mes.

## El escenario de la clase (`escenario_clase.json`)

Fijado antes de medir cualquier estrategia:

| Mes del banco | Hace de | Roturas |
| --- | --- | --- |
| 201907 | 202006 (mes de historia roto) | 10 columnas en cero |
| 201908 | 202007 | una de cada tipo: cero, media columna, mezcla, ruido, escala |
| 201909 | 202008 | una de cada tipo |
| 201910 | 202009 | una de cada tipo (y siguen las 14 en cero que ya trae 201910) |

- **Qué columnas.** Se sortean con una semilla fija (20261210) entre las 30 variables del CSV que más pesan en MAIN, para que cada rotura mueva dinero. El peso es la ganancia de los cortes de los 20 modelos del estático del banco (201903–06), sumada por variable del CSV (`resultados/importancia_variables.csv`). Una columna de MAIN que sale de dos variables (Master + Visa) suma en las dos, así que los porcentajes suman más de 100.
- **Reglas del sorteo.** Columnas distintas en cada mes, y nuevas mientras alcancen (en este escenario alcanzaron: ninguna se repite). En cada mes no se rompen las columnas que MAIN ya marca como rotas en ese mes: en la historia tienen máscara y la rotura no tendría efecto, y en 201910 ya están en cero.
- **Intensidad media:**

| Tipo | Qué hace |
| --- | --- |
| Cero | 0 en todas las filas, también en las que estaban vacías (como una carga que convierte los vacíos en 0) |
| Media columna | el 50 % de las filas, al azar, queda vacío |
| Mezcla | los valores de la columna se reparten al azar entre los clientes: la distribución no cambia, pero cada cliente recibe el valor de otro |
| Ruido | a cada valor se le suma un número al azar de una normal con desvío igual a la mitad del desvío de la columna en ese mes (correlación con el original: 0,89) |
| Escala | cada valor se multiplica por 1,5 |

Los enteros siguen enteros (se redondea) y los vacíos siguen vacíos, salvo en la media columna. No se tocan `numero_de_cliente`, `foto_mes` ni la cantidad de filas.

**Qué salió sorteado** (`resultados/roturas_clase.csv`; rango = puesto en el peso de MAIN):

| Mes | Tipo | Columna (rango) |
| --- | --- | --- |
| 201907 | cero | `ctrx_quarter` (1), `mcaja_ahorro` (2), `Visa_mpagospesos` (3), `Visa_status` (4), `Visa_Finiciomora` (6), `mcuentas_saldo` (9), `Visa_msaldopesos` (17), `cproductos` (21), `Visa_mfinanciacion_limite` (24), `Visa_cconsumos` (29) |
| 201908 | cero · media columna · mezcla · ruido · escala | `mcomisiones` (26) · `Master_msaldopesos` (27) · `Master_status` (5) · `mprestamos_personales` (7) · `mcuenta_corriente` (8) |
| 201909 | cero · media columna · mezcla · ruido · escala | `ctarjeta_visa_transacciones` (11) · `cdescubierto_preacordado` (12) · `Master_mpagominimo` (28) · `mactivos_margen` (23) · `Visa_mpagominimo` (16) |
| 201910 | cero · media columna · mezcla · ruido · escala | `Master_Finiciomora` (13) · `Master_mpagospesos` (10) · `Master_msaldototal` (30) · `Visa_msaldototal` (19) · `mpayroll` (15) |

201907 es un escenario duro: tiene en cero las dos variables que más pesan en MAIN (26 % del peso entre las dos). Así fue el sorteo. La semilla no se cambia para buscar un escenario más cómodo.

**Cómo se propaga.** 201907 y los meses que se procesan rotos quedan guardados como historia: entran en las columnas de meses anteriores (lags, deltas, tendencias) de los meses siguientes y en los meses con los que el refresco reentrena MAIN (201909 entrena con 201904–07; 201910, con 201905–08). En clase va a pasar lo mismo con 202006 y 202007.

## Cómo correrlo

Desde `dmeyf2026/`, con el `.venv` del repo. Tarda unos 10 segundos.

```bash
# Primera vez: calcula el peso de cada variable con el estático del banco y lo guarda en resultados/.
.venv/bin/python experimentos/04_meses_rotos/01_romper_meses.py \
    --paquete runs/banco_2019_releases/banco-estatico-201903-06-v1

# Después alcanza con esto (usa el peso guardado):
.venv/bin/python experimentos/04_meses_rotos/01_romper_meses.py
# Solo ver qué columnas se rompen, sin escribir CSV:
.venv/bin/python experimentos/04_meses_rotos/01_romper_meses.py --solo-sorteo

# Controles (1 a 2 minutos):
.venv/bin/python experimentos/04_meses_rotos/02_verificar_roturas.py
```

Lee los CSV limpios de `runs/banco_2019_csv/` (experimento 01, `01_preparar_csv.py`) y escribe en `runs/banco_2019_csv_roto/` los 10 meses, más `manifiesto_roturas.json`, que dice qué se rompió, dónde y cómo. Nunca escribe sobre los CSV limpios.

**El banco con los meses rotos.** `parametros_roto.json` es una copia de los parámetros del banco con el refresco (`03_refresco/parametros_fase_b.json`, que es `tp3-pipeline` hoy), con dos cambios: lee los CSV rotos y usa su propia base, `runs/banco_2019_roto/`. Se corren los mismos comandos de `03_refresco/correr_vm_fase_b.sh`, cambiando solo `--parametros`:

```bash
P=experimentos/04_meses_rotos/parametros_roto.json
.venv/bin/python experimentos/01_banco_2019/03_banco.py --parametros $P preparar --refresco \
    --oficial runs/banco_2019_releases/banco-estatico-201903-06-v1 --control runs/refresco_2019_releases/sin90-estatico
.venv/bin/python experimentos/01_banco_2019/03_banco.py --parametros $P procesar 201908
# ... 201909 y 201910, como en la fase B
```

**Otros escenarios.** Se escribe otro `escenario_<nombre>.json` (meses, tipos, intensidad, semilla) y se pasa con `--escenario`. La tabla queda en `resultados/roturas_<nombre>.csv`.

## Archivos

| Archivo | Qué hace |
| --- | --- |
| `escenario_clase.json` | El escenario oficial: meses, tipos por mes, intensidad, semilla, cantidad de variables del sorteo |
| `parametros_roto.json` | Los parámetros del banco con los CSV rotos y una base propia |
| `roturas.py` | Las funciones: lectura del escenario, peso de cada variable, sorteo, cada tipo de rotura, lectura y escritura de los CSV |
| `01_romper_meses.py` | Escribe los CSV rotos, el manifiesto y la tabla de `resultados/` |
| `02_verificar_roturas.py` | Los controles; escribe `resultados/verificacion_roturas.json` |
| `resultados/importancia_variables.csv` | Peso de cada variable del CSV en MAIN |
| `resultados/roturas_clase.csv` | Una fila por rotura del escenario |
| `resultados/verificacion_roturas.json` | Resultado de cada control, con lo que avisó el nodo 02 en cada rotura |

## Resultado: 101 de 101 controles OK

Corridos en una Mac, sobre los CSV reales de 2019:
- **Sorteo:** se reproduce con la semilla; todas las columnas están entre las 30 que más pesan; en cada mes son distintas, y ninguna tiene ya máscara en su mes. Con otra semilla sale otro sorteo.
- **Archivos:** los 6 meses sin romper son idénticos byte a byte a los limpios. En los 4 rotos hay las mismas filas, en el mismo orden, con los mismos `numero_de_cliente` y `foto_mes`, y todas las columnas no rotas son iguales campo por campo.
- **Cada rotura cumple su definición:** todo en 0; filas vaciadas solo en la media columna (el 50 %); los mismos valores en otro orden en la mezcla; desvío del ruido de 0,50, 0,50 y 0,50 (esperado 0,5); cada valor por 1,5 exacto en la escala; enteros siguen enteros.
- **El pipeline no se frena:** el nodo 02 (validación del CSV) no da error en ningún mes roto, y las advertencias nuevas caen solo en columnas rotas.
- **Reproducible:** otra corrida con la misma semilla da los mismos archivos.

**Veredicto:** el banco puede simular meses rotos como los de la clase. Cumple el criterio de merge para herramientas: no toca `src/`, `config/` ni las pruebas; lo van a usar las estrategias de defensa y el ensayo completo; los controles salieron bien.

### Qué ve hoy el nodo 02

El nodo 02 compara cada columna con el mes anterior y avisa `MASS_ZERO` si pasa a tener al menos 95 % de ceros y antes tenía como mucho 50 %. Pasándole el mes anterior limpio como referencia:

| Tipo | Roturas | Avisadas |
| --- | --- | --- |
| Cero | 13 | 12 (no avisa `Visa_status`: ya tenía 96 % de ceros) |
| Media columna | 3 | 0 |
| Mezcla | 3 | 0 |
| Ruido | 3 | 0 |
| Escala | 3 | 0 |

Avisa 12 de las 25 roturas, todas de tipo cero. Se le escapan las 12 de los otros cuatro tipos. Y en el pipeline mensual el nodo 02 corre sin mes de referencia (experimento 01), así que hoy no avisa ninguna. El manifiesto sirve como respuesta correcta para medir cualquier detector de columnas rotas: qué columna, qué mes y qué tipo.

## Qué sigue

Cuánto pierde `tp3-pipeline` con este escenario: una corrida del banco con `parametros_roto.json` contra la corrida limpia de la fase B (en una VM, unos 60 minutos). Ese número es la línea de base de las estrategias de defensa. Cuánto pesa el escenario roto contra el limpio en la ganancia esperada se fija antes de medir la primera de esas estrategias.
