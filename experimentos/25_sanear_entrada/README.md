# Etapa 25 — Sanear el CSV de entrada en lugar de rechazarlo

## Qué se busca
Que un CSV con formato inválido no deje el mes sin lista para marketing ni sin reporte. Hasta esta etapa, cualquier error de la validación (una columna que falta, un texto en una columna numérica, un cliente repetido, una fila con menos campos) rechazaba el mes entero a los pocos segundos. Eso pasaba antes de que existieran las columnas del mes, así que tampoco salía el CSV provisorio. Un mes perdido son unos 250 M.

Con un CSV válido, el pipeline hace **exactamente lo mismo que antes**.

## Cómo funciona
1. **Se valida el original como siempre.** Si no tiene errores, el camino es el de siempre y no suma tiempo.
2. **Si tiene errores, se arma una copia arreglada** en `raw/<intento>/saneado.csv`. Se valida con el mismo validador y se carga la copia. El original queda intacto, con su huella (sha256), y su reporte de validación queda en `validation_original.json`. Lo que se arregló queda en `saneado.json`, con conteos y nombres de columnas, sin datos de clientes.
3. **Si la copia no se puede armar o no pasa la validación, el mes se rechaza como antes.** Nunca queda peor que antes.

## Qué se arregla
| Problema | Qué se hace |
|---|---|
| Otra codificación de caracteres (no UTF-8) | Se lee como latin-1 |
| Otro separador (`;` o tabulador) | Se lee con ese separador; con `;`, la coma decimal pasa a punto |
| Comillas mal cerradas | Se leen sin el modo estricto |
| Nombres de columna con espacios o con otras mayúsculas | Se corrigen |
| Columna sin nombre, repetida, con la clase o fuera de las esperadas | Se descarta (de una repetida queda la primera) |
| Falta una columna numérica | Se carga vacía y **la guardia le pone a cada cliente su último valor sano**, como a una columna que llega en cero |
| Fila con otra cantidad de campos, con un número de cliente inválido o de otro mes | Se descarta la fila |
| `foto_mes` ilegible | Se toma el mes del nombre del archivo |
| Cliente repetido | Queda la fila con más datos; si empatan, la primera |
| Celda que no es un número | Queda vacía |
| Valor absurdamente grande (más de 1e20) | Queda vacío |
| Cliente sin ningún dato este mes | Se conserva: tiene sus columnas de los meses anteriores |

**Se rechaza como antes:**
- un archivo vacío o sin filas;
- un archivo sin `numero_de_cliente`;
- un archivo que no deja ninguna fila;
- un archivo con más de la mitad de las filas de otro mes, que puede ser el archivo de otro mes.

## El valor que no entra en float32
Los modelos trabajan con números de precisión simple (float32, hasta 3,4e38). Antes, un valor como `1e39` pasaba la validación del CSV y entraba a la base. Fallaba después, al armar las columnas del mes, cuando ya había pasado el reentrenamiento: el mes caía sin lista. Además, el valor quedaba en la base, y como MAIN usa columnas de los meses anteriores, también podían caer los meses siguientes.

Ahora la validación rechaza todo valor más grande que 1e20 en valor absoluto (código `VALUE_OUT_OF_RANGE`), y la copia arreglada lo deja vacío. El valor más grande de 2019 y 2020 es 5,4e8, así que un mes real no cambia. Con 1e20 de tope, ninguna columna derivada de MAIN puede pasar el límite de float32: los cocientes dividen por más de 1e-12 y no hay productos entre columnas.

## Qué ve el reporte
Avisos nuevos, con texto en la página de warnings:
- `INPUT_SANITIZED`: el mes se cargó desde una copia arreglada;
- `INPUT_READ_FALLBACK` (codificación, separador o coma decimal), `INPUT_HEADER_FIXED` e `INPUT_COLUMN_DROPPED`;
- `INPUT_COLUMN_COMPLETED` y `GUARD_MISSING_COLUMN_REPAIRED`: la columna que faltaba y su reparación;
- `INPUT_ROWS_DROPPED`, `INPUT_DUPLICATE_DROPPED`, `INPUT_MONTH_FROM_FILENAME`, `INPUT_VALUE_BLANKED` e `INPUT_EMPTY_ROWS_KEPT`.

El recibo del mes (`receipt.json`) trae el resumen en `sanitized`, solo cuando hubo copia arreglada.

## Cómo se prueba
- `tests/test_validation_sanitize.py`: un caso por arreglo y los rechazos.
- `duckdb_tests/test_workflow.py`, el mes entero con un CSV roto:
  - con y sin guardia, entrega lista y reporte;
  - un CSV sin `numero_de_cliente` se rechaza como antes;
  - si el armado de la copia falla, también se rechaza como antes, sin texto con datos.
- `01_romper_y_medir.py`: desde un mes real, arma un CSV por rotura y mide los segundos que suma la copia arreglada. Comprueba también que la copia de un CSV válido cargaría exactamente las mismas filas que el original.

  ```bash
  PYTHONPATH=src .venv/bin/python experimentos/25_sanear_entrada/01_romper_y_medir.py \
      --csv runs/banco_2019_csv/201910.csv
  ```
- `02_muestra.sh` (la lanza `correr_vm.sh`): con CSV válidos, una muestra de 202001–03 (1 de cada 20 clientes, con 2019 como historia) procesada con el código de `tp3-pipeline` y con el de esta etapa. Puntajes, campañas y CSV para marketing tienen que salir idénticos byte a byte (`03_comparar.py identidad`).
- `correr_vm.sh` (VM), sobre copias de la base de junio del ensayo:
  - el 202007 sintético con los dos códigos, que tiene que salir idéntico byte a byte;
  - el mismo mes con el formato roto, que tiene que publicar dentro de los 900 s (`03_comparar.py formato`), y cuántos segundos suma;
  - la muestra de 202001–03 con los dos códigos.
- **El ensayo final** suma roturas de formato al 202007 sintético (`experimentos/15_ensayo_2020/escenario_202007.json`, clave `formato`): falta `mcuentas_saldo`, hay 10 filas cortadas, 20 clientes repetidos y un `1e39`. `00_preparar_csv.py --sin-formato` arma el sintético de antes.

## Resultado
**Cumple el criterio de merge.** Corrida en la VM del ensayo (`resultados/*_vm.json`) y medición en la Mac (`resultados/saneado_201910.json`).

| Control | Resultado |
|---|---|
| CSV válido, 202007 sintético | Puntajes, campañas y CSV para marketing idénticos byte a byte; el mismo reentrenamiento (`sintetico_vm.json`) |
| CSV válido, muestra de 202001–03 | Idénticos byte a byte los tres meses (`identidad_muestra_vm.json`) |
| 202007 con el formato roto | Publica la lista del modelo reentrenado del mes en 675,9 s. Se carga la copia arreglada: 152.702 de 152.732 filas (se descartan las 10 filas cortadas y las 20 copias de clientes repetidos), se vacía el `1e39`, y la guardia repara `mcuentas_saldo`, la columna que faltaba (`formato_vm.json`) |
| Avisos del mes roto | `INPUT_SANITIZED`, `INPUT_COLUMN_COMPLETED`, `INPUT_ROWS_DROPPED`, `INPUT_DUPLICATE_DROPPED` e `INPUT_VALUE_BLANKED` en la validación; la reparación, en la guardia |
| Segundos que suma | 0 s con un CSV válido (no se arma copia). Con el formato roto, +10,4 s en el mes entero (665,5 → 675,9 s); el armado de la copia, 11,0 s |
| 11 roturas sobre 201910 (Mac) | Las 10 que se pueden arreglar cargan la copia, con unos 13 s más cada una. El archivo de otro mes se rechaza como antes. La copia de un CSV válido cargaría exactamente las mismas filas |
| Suites (VM) | `tests` 181 OK, `duckdb_tests` 149 OK, `integration_tests` 12 OK |

La diferencia de 7,1 s del sintético válido (658,4 → 665,5 s) es variación entre corridas: con un CSV válido el código nuevo hace exactamente los mismos pasos. Las listas son idénticas.

**Dos cosas para tener en cuenta:**
- En el 202007 sintético, `mcuentas_saldo` ya llega en cero (es una de las columnas que rompe el escenario), y la guardia la repara igual con el CSV limpio. Con el formato roto la columna directamente no está, y se repara por la marca nueva `columna_ausente`: sin esa marca, una columna vacía no se repara. El caso de una columna sana que falta lo cubre `duckdb_tests/test_workflow.py`.
- Al medir en la Mac apareció un número de cliente escrito en notación científica (`4.8e+07`), que la validación acepta. Con `;` como separador llega como `4,8e+07`, y el saneado lo descartaba: la coma decimal no admitía exponente. Se corrigió (prueba `test_semicolon_file_with_decimal_comma_and_exponent`) después de la corrida en la VM. Solo afecta a la copia arreglada de un CSV con `;`.
