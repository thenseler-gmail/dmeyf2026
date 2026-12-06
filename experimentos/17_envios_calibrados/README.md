# 17 · Envíos con probabilidad calibrada (umbral 2,5 %)

**La pregunta.** Hoy el pipeline envía el estímulo a los 4.500 clientes de mayor puntaje, haya muchas o pocas bajas ese mes. ¿Gana más dinero enviar a los clientes cuya probabilidad de `BAJA+2` pasa el 2,5 %?

- **Por qué podría ganar.** Un estímulo cuesta 27.500 y una `BAJA+2` estimulada deja 1.072.500: enviar conviene si la probabilidad pasa 27.500 / 1.100.000 = 2,5 %. Con un umbral, un mes con más bajas recibe más envíos y uno con menos, menos. En 2019 el nivel ya se mueve: 543, 615 y 632 `BAJA+2` en agosto, septiembre y octubre.
- **Por qué hay que calibrar.** El puntaje del modelo no es una probabilidad de `BAJA+2`: entrena `BAJA+1` y `BAJA+2` juntas, con peso 3 para `BAJA+2`. La calibración (Platt) lo convierte en probabilidad con una regresión logística de `BAJA+2` contra el resto sobre el logit del puntaje: dos números por mes.
- **El riesgo.** Un umbral sobre la probabilidad depende del nivel de los puntajes, y un mes roto los corre. Los 4.500 fijos solo dependen del orden. Por eso se mide también en el escenario roto.

## Cómo se mide (fijado antes de medir)

- **Datos.** Las corridas del experimento 12: el pipeline actual con la guardia de datos, en la simulación de producción con 2019, meses 201908–10, escenario roto (como los meses de la clase) y limpio. No se entrena nada: los puntajes publicados y la clase de cada cliente ya están guardados. Cada mes se puntuó con un modelo que no vio su clase (el de agosto entrenó con marzo a junio).
- **Calibración cruzada.** En producción, el mes t se calibraría con el mes t−2, el último con clase conocida. En la simulación eso solo se puede hacer con octubre calibrado con agosto. Para tener los tres meses, cada mes se calibra con cada uno de los otros dos (6 pares por escenario) y se promedia por mes. El par agosto → octubre se informa aparte.
- **Regla.** Se envía si la probabilidad calibrada pasa 0,025.
- **Ganancia esperada.** Diferencia contra los 4.500 publicados, promedio de los 3 meses, 75 % escenario roto y 25 % limpio (el mismo peso de los experimentos 09 a 13). Se adopta si es mayor que 0.
- **Se informa además:** los envíos de cada par, las `BAJA+2` que la calibración espera entre los enviados contra las que hubo, y el techo (la mejor cantidad de envíos de cada mes mirando el resultado, que no se puede saber de antemano).
- **Controles.** La oficial recalculada da lo publicado en el experimento 12; la clase de agosto que guardó el pipeline coincide con la de la simulación; con el umbral forzado a la probabilidad del envío 4.501, la regla vuelve a dar los 4.500 envíos publicados.

```bash
# desde la raíz del repo; --runs es la carpeta runs/ con las corridas del experimento 12 y fuente_main/
.venv/bin/python experimentos/17_envios_calibrados/01_calibrar.py --runs runs
```

Tarda unos 8 segundos. Escribe `resultados/calibracion.json`.

## Resultado

**Ganancia esperada: −7,99 M por mes** (intervalo del 95 %: −14,11 a −2,15). No gana: **no se adopta ni queda como alternativa.** La probabilidad calibrada tampoco se muestra en el reporte.

| Escenario | 201908 | 201909 | 201910 | Promedio por mes | Pares a favor |
| --- | --- | --- | --- | --- | --- |
| Roto (75 %) | −20,20 M | −11,67 M | +2,45 M | −9,81 M (−17,42 a −2,37) | 2 de 6 |
| Limpio (25 %) | +1,80 M | −1,53 M | −7,89 M | −2,54 M (−8,00 a +2,62) | 2 de 6 |

- **La calibración de un mes no sirve para otro.** Las `BAJA+2` esperadas entre los enviados se alejan de las observadas entre −29 % y +30 %. Según con qué mes se calibre, los envíos van de 2.319 a 7.074.
- **Los meses rotos corren el nivel de los puntajes.** En el escenario roto, el puntaje promedio es 0,013 en agosto y 0,021 en septiembre. Calibrar agosto con septiembre manda 2.319 envíos y pierde 31,32 M.
- **Como lo haría el pipeline** (octubre calibrado con agosto): +1,29 M en el roto (−4,51 a +8,28) y −7,21 M en el limpio (−22,17 a +6,72); −0,84 M con los mismos pesos.
- **Techo:** el mejor número de envíos de cada mes, mirando el resultado, va de 3.203 a 5.973 y ganaría entre 0,94 y 8,83 M por mes sobre los 4.500. Hay dinero en el punto de corte, pero el mejor corte de un mes no anticipa el del siguiente.
- **Tiempo:** ajustar la calibración tarda 0,01 s por mes.
- **Controles:** la oficial recalculada da lo publicado en el experimento 12; la clase de agosto guardada por el pipeline coincide con la de la simulación; con el umbral forzado al envío 4.501, la regla da los 4.500 envíos publicados.
- **Precisión:** los intervalos salen de remuestrear clientes dentro de cada mes. No incluyen la variación de un mes a otro, que con 3 meses no se puede estimar.
