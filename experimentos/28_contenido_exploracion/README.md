# Etapa 28 — Contenido de la exploración para el dashboard

## Qué es y para qué sirve

La consigna premia la exploración: estrategias originales y poder justificar por qué se eligieron. El tutor pidió "mostrar que pensaron el problema, que exploraron soluciones para resolverlo". Lo que se probó para armar el pipeline estaba repartido en los README de cada experimento.

**`config/exploracion.json`** lo junta en un solo archivo de datos, con una fila por idea medida:
- qué problema atacaba;
- cómo se midió y contra qué;
- cuánto dio;
- el veredicto, copiado tal cual de su experimento;
- qué se decidió: se incorporó, quedó como alternativa o se cerró.

Incluye las ideas que no se adoptaron, porque también son exploración.

Está pensado para que el dashboard lo muestre (es JSON, como los datos que el dashboard ya incrusta) y para preparar el oral. Este experimento no toca el código del pipeline ni el del dashboard.

## Qué tiene el archivo

| Bloque | Contenido |
|---|---|
| `glosario` | Los términos propios del trabajo (MAIN, reentrenamiento, banco de 2019, escenario roto y limpio, guardia, IC 95 %, regla de merge), en palabras comunes |
| `problemas` | Los cuatro problemas, en orden: el modelo queda viejo; columnas que llegan rotas; a quién enviar el estímulo; entregar siempre, en menos de 15 minutos |
| `estrategias` | Las dos estrategias del pipeline: la **oficial**, que repara los datos y reentrena cada mes, y **`modelo_roturas`**, un modelo fijo preparado para que falten datos. Cada una dice qué etapas la componen |
| `ideas` | 18 ideas (etapas 03, 05 a 13, 17 a 19, 21 a 23, 26 y 27), agrupadas por problema y ordenadas por etapa dentro de cada grupo |

**Campos de cada idea:**

| Campo | Qué es |
|---|---|
| `etapa`, `titulo`, `problema`, `tipo` | El número de etapa (la carpeta `experimentos/NN_*`), qué se probó, el problema que atacaba y si es una estrategia, una herramienta o una medición |
| `como_se_midio`, `contra` | Cómo se midió y contra qué se compara |
| `diferencia_M`, `ic95_M` | Diferencia de ganancia en millones de pesos por mes, con 2 decimales, y su intervalo del 95 %. En las estrategias de seguro es la ganancia esperada: 75 % el escenario roto y 25 % el limpio |
| `roto_M`, `limpio_M` | La diferencia en cada escenario, cuando se midieron los dos |
| `otras_medidas` | Lo que no se mide en dinero: segundos del mes, roturas encontradas, falsas alarmas |
| `veredicto` | El veredicto de la etapa, tal cual (puede tener varias líneas) |
| `decision` | `mergeada`, `alternativa`, `cerrada`, `herramienta` o `medicion` |
| `resumen` | Una línea en palabras comunes, para negocio y para una tabla |
| `detalle` | De 2 a 4 frases para Data Science y el oral: qué hace, con un ejemplo de meses, y por qué quedó o no |
| `fuentes` | De qué archivo de resultados y de qué clave sale cada número |

Cuando un dato no corresponde (por ejemplo, la etapa 22 no cambia la ganancia), el campo es `null`.

**Cómo leer los números:**
- Todos salen del banco de 2019, salvo los tiempos de las etapas 22 y 23, que salen de un 202007 sintético corrido en la máquina de la nube.
- El intervalo remuestrea clientes dentro de cada mes y no incluye la variación de un mes a otro: la precisión real es menor.
- Las comparaciones no son todas contra lo mismo (ver `contra`). Por ejemplo, la etapa 27 se compara con el modelo de comparación anterior, y la 03 solo con los meses limpios. Por eso los números no se suman entre ideas.

## El control

```bash
python experimentos/28_contenido_exploracion/verificar_exploracion.py
```

Para cada número del archivo abre su fuente (un JSON de `experimentos/*/resultados/`), sigue la clave, redondea y compara. También controla que estén todos los campos, que los valores de `tipo` y `decision` sean válidos y que el orden sea por problema y por etapa. Si algo no coincide, dice qué número, cuánto da la fuente y sale con error.

- **La etapa 08** no se incorporó y su resultado está solo en el branch `ezequiel/detector-suaves`. El control lo lee con `git show`. Si ese branch no está en el clon, esos números aparecen como «sin verificar» y no cuentan como error.
- **La etapa 19** no tiene carpeta propia. Sus números se recalculan a partir de las ganancias de cada modelo publicadas en `experimentos/13_promedio_puntajes/resultados/promedio.json`.

`tests/test_exploracion.py` corre el mismo control dentro de la suite `tests`: si cambia un resultado y el archivo queda viejo, la prueba falla.

**Resultado (2026-12-07):** 73 números verificados, 0 errores, 0 sin verificar.

## Cómo se actualiza

Al cerrar una etapa nueva:
1. se agrega su idea en el grupo que corresponde, en orden de etapa, con `fuentes` apuntando a su `resultados/`;
2. se corre el control.

Los textos son impersonales y explican cada idea por lo que hace.
