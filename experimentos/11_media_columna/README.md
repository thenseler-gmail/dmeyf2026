# 11 · Reparar la media columna vacía

**La pregunta.** ¿Cuánto dinero suma reparar también las columnas que llegan con la mitad de los clientes vacíos?

- **El problema.** El detector ya marca esas columnas (los vacíos suben por encima de lo normal), pero los experimentos 09 y 10 reparan solo las columnas en cero. En el escenario roto hay una por mes, justo en los tres meses que se puntúan: `Master_msaldopesos` (1,1 % de MAIN) en 201908, `cdescubierto_preacordado` (3,0 %) en 201909 y `Master_mpagospesos` (3,6 %) en 201910.
- **La reparación: solo las celdas vacías.** El cliente que llegó vacío recibe su valor del último mes sano de esa columna; el que llegó con valor lo conserva. Si el cliente estaba vacío también en ese mes, o no estaba, sigue vacío. Las demás reparaciones son las del experimento 10.

## Qué marca, antes de medir

En cuatro escenarios (el roto, el limpio y los de confirmación de los experimentos 06 y 08), la marca de media columna aparece 7 veces, y las 7 son roturas de verdad: **ninguna falsa alarma**. En el limpio no aparece, así que sus CSV son idénticos a los del experimento 10.

En el escenario roto:

| Mes | Columna | Llegaron vacías | Se llenan | Siguen vacías |
| --- | --- | --- | --- | --- |
| 201908 | `Master_msaldopesos` | 74.168 | 56.409 | 17.759 |
| 201909 | `cdescubierto_preacordado` | 66.710 | 65.538 | 1.172 |
| 201910 | `Master_mpagospesos` | 108.330 | 27.818 | 80.512 |

Las que siguen vacías son, sobre todo, clientes que ya estaban vacíos en el mes anterior (por ejemplo, sin tarjeta Master).

## Cómo se mide

Contra el experimento 10, en la misma VM:
- **Roto:** el banco sobre los CSV de esta etapa, contra la corrida rota del experimento 10.
- **Limpio:** los CSV son idénticos byte a byte a los del experimento 10 (lo controla `02_verificar.py`), así que el pipeline daría lo mismo. No se repite la corrida: la diferencia es 0 por construcción.
- **Ganancia esperada por mes** de la oficial = 0,75 × (roto) + 0,25 × (limpio). Misma regla y mismos controles que el experimento 10.

## Cómo correrlo

Una VM `c2d-highmem-8` corre los experimentos 10 y 11 uno tras otro (unas 3 horas), desde `dmeyf2026/`:

```bash
nohup setsid experimentos/11_media_columna/correr_vm.sh > corrida_10_11.log 2>&1 < /dev/null &
```

El guion corre las pruebas del repo, rehace los CSV rotos del experimento 04, escribe los CSV reparados de los experimentos 10 y 11, corre tres bancos (10 roto, 10 limpio, 11 roto), los controles y las comparaciones, y apaga la VM. Necesita en `runs/`: `banco_2019_csv/`, `banco_2019_releases/`, `refresco_2019_releases/`, y las corridas del experimento 09 en `base_09_rota/` y `base_09_limpia/`.

## Archivos

| Archivo | Qué hace |
| --- | --- |
| `media.py` | La reparación de las celdas vacías, sobre el detector del experimento 10 |
| `01_reparar_csv.py` | Los CSV reparados de un escenario y su manifiesto |
| `parametros_rota.json`, `parametros_limpia.json` | El limpio apunta a la corrida limpia del experimento 10 |
| `esperado.json` | Lo fijado antes |
| `02_verificar.py`, `03_comparar.py` | Los controles y la comparación, con los scripts del experimento 10 |
| `correr_vm.sh` | La corrida de los experimentos 10 y 11 |

## Resultado

**Reparar la media columna no se adopta: la ganancia esperada es 0,00.**

Corrida en la misma VM que el experimento 10. Los controles salieron bien; los CSV limpios fueron idénticos a los del experimento 10, así que esa corrida no se repitió.

| Estrategia oficial, contra el experimento 10 (M) | 201908 | 201909 | 201910 | Promedio por mes |
| --- | --- | --- | --- | --- |
| Escenario roto | 0,00 | 0,00 | 0,00 | **0,00** |
| Escenario limpio | 0,00 | 0,00 | 0,00 | **0,00** |

- Llenar las celdas vacías cambia algunos clientes de la lista y mejora apenas el AUC, pero el modelo estimula exactamente las mismas bajas reales en los tres meses.
- Se midió encima del experimento 10, que tampoco se adopta.
- La reparación que se integra al pipeline es la del experimento 09.
