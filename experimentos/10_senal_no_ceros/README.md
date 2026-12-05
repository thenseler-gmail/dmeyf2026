# 10 · Una señal nueva: los valores distintos de cero que desaparecen

**La pregunta.** ¿Cuánto dinero suma que el detector vea las columnas en cero que hoy no ve, porque cuando están sanas ya son casi todo ceros?

- **El problema.** El detector de los experimentos 06 y 07 marca una columna "en cero" cuando los ceros suben más de 10 puntos por encima de lo normal. `Visa_status` (5,0 % de la importancia de MAIN, el modelo oficial) tiene 96 % de ceros cuando está sana: si llega toda en cero, sube a 100 % y no se marca. En el experimento 09 fue la única columna en cero del escenario roto que quedó sin reparar.
- **La señal nueva.** La fracción de clientes con un valor que no es vacío ni cero. Una columna se marca si esa fracción cae a **menos de la mitad del mínimo de los meses sanos** (201901–07 limpios; para revisar 201907, 201901–06), y solo si ese mínimo es de al menos 0,1 %. Es la misma forma que la regla de "ceros que bajan" del experimento 06. Se fijó antes de medir.
- **La reparación** es la del experimento 09: la columna entera, con el último valor sano de cada cliente. Una columna con media columna vacía también tiene la mitad de valores; esa se trata en el experimento 11.

## Qué marca, antes de medir

| Escenario | Marcas nuevas |
| --- | --- |
| Roto (el del experimento 04) | `Visa_status` en 201907; las 6 columnas de descuentos en cero reales de 201910 |
| Limpio | las 6 de descuentos de 201910 |

- **Ninguna falsa alarma**, ni en estos dos escenarios ni en los de confirmación de los experimentos 06 y 08.
- Las 6 de descuentos pesan 0,06 % de MAIN entre todas. Con ellas, el detector ve las 14 columnas en cero reales de 201910, no 8.
- Las 24 reparaciones del experimento 09 quedan iguales.

## Cómo se mide

Como el experimento 09, cambiando solo el detector: el banco de 2019 (experimento 01) corre sobre los CSV reparados con la señal nueva, y se compara con las corridas reparadas del experimento 09.

- **Ganancia esperada por mes** de la oficial = 0,75 × (roto) + 0,25 × (limpio), el mismo peso del experimento 09.
- **Regla:** se integra si es mayor que 0, cada mes entra en 900 s y las pruebas pasan.
- **Controles fijados antes:** CSV y reparaciones iguales a los de la Mac (`esperado.json`); las bases publican lo del experimento 09 (roto: 177,65 / 252,45 / 274,45 M; limpio: 215,05 / 270,05 / 303,05 M); el modelo reentrenado para 201908 es idéntico al de la fase A.

Se corre en la misma VM que el experimento 11, con `../11_media_columna/correr_vm.sh`. Necesita en `runs/` las corridas del experimento 09 en `base_09_rota/` y `base_09_limpia/`.

## Archivos

| Archivo | Qué hace |
| --- | --- |
| `senal.py` | La señal nueva y el detector mes por mes con ella |
| `01_reparar_csv.py` | Los CSV reparados de un escenario y su manifiesto, con lo que agrega contra el experimento 09 |
| `parametros_rota.json`, `parametros_limpia.json` | Los del experimento 09, apuntando a CSV y corridas propias |
| `esperado.json` | Lo fijado antes |
| `02_verificar.py`, `03_comparar.py` | Los controles y la comparación, con los scripts del experimento 09 |

## Resultado

**La señal nueva no se adopta: pierde 1,93 millones por mes de ganancia esperada** (IC 95 % aproximado: [−4,56 ; 0,70]).

Corrida en una VM `c2d-highmem-8`, junto con el experimento 11. Los controles salieron bien (CSV y reparaciones iguales a los de la Mac, bases correctas, modelo reentrenado de 201908 idéntico al de la fase A).

| Estrategia oficial, contra el experimento 09 (M) | 201908 | 201909 | 201910 | Promedio por mes |
| --- | --- | --- | --- | --- |
| Escenario roto | 0,00 | −6,60 | −1,10 | **−2,57** |
| Escenario limpio | 0,00 | 0,00 | 0,00 | **0,00** |
| **Ganancia esperada (75 % / 25 %)** | 0,00 | −4,95 | −0,83 | **−1,93** |

- La señal hace lo que debe: marca `Visa_status` y los 6 descuentos de 201910, sin falsas alarmas.
- Pero reparar `Visa_status` en 201907 no paga: en 201909 el modelo estimula 6 bajas reales menos. Los descuentos no cambian ningún envío.
- Queda la versión del experimento 09.
