# 13 · Promedio de los dos puntajes

**La pregunta.** Cada mes el pipeline ya puntúa a todos los clientes con dos modelos: el oficial, que se reentrena cada mes, y el de comparación (`control_sin90`), estático y sin las 90 columnas de toda la historia. ¿Gana más dinero recomendar con el promedio de los dos que con el oficial solo?

- **Por qué podría ganar.** Los dos modelos tienen columnas y meses de entrenamiento distintos, así que se equivocan en clientes distintos. Sin la guardia de datos, con meses rotos, cada uno perdía más en un mes distinto. Promediar no cuesta tiempo: los dos puntajes ya se calculan.
- **Cómo se combina** (fijado antes de medir): cada puntaje pasa a su posición dentro del mes, de 0 a 1, y se promedian las dos posiciones, 50/50. Los dos modelos dan puntajes en escalas distintas, y así ninguno pesa más por su escala. Se envía a los mismos 4.500 clientes de hoy, los de mayor promedio.
- **Cómo se mide.** Con las corridas del experimento 12, que son el pipeline actual con la guardia, en la simulación de producción con 2019: meses 201908–10, escenario roto (como los meses de la clase) y limpio. No se entrena nada: los dos puntajes de cada cliente ya están guardados en la base de cada corrida. La ganancia esperada pesa 75 % el escenario roto y 25 % el limpio, el mismo peso de los experimentos 09 a 12.

```bash
.venv/bin/python experimentos/13_promedio_puntajes/01_promedio.py
```

Tarda unos segundos. Escribe `resultados/promedio.json`.

## Resultado

**Ganancia esperada: −0,27 M por mes** (intervalo del 95 %: −3,88 a +3,62). No gana.

| Escenario | Mes | Oficial | Comparación | Promedio | Promedio − oficial |
| --- | --- | --- | --- | --- | --- |
| Roto | 201908 | 177,65 M | 173,25 M | 176,55 M | −1,10 M |
| Roto | 201909 | 252,45 M | 245,85 M | 249,15 M | −3,30 M |
| Roto | 201910 | 274,45 M | 265,65 M | 279,95 M | +5,50 M |
| Limpio | 201908 | 215,05 M | 216,15 M | 215,05 M | 0,00 M |
| Limpio | 201909 | 270,05 M | 251,35 M | 261,25 M | −8,80 M |
| Limpio | 201910 | 303,05 M | 294,25 M | 305,25 M | +2,20 M |

- Por escenario: roto +0,37 M por mes (−4,46 a +5,27) y limpio −2,20 M por mes (−6,15 a +1,60).
- Con la guardia, el modelo oficial ya no pierde tanto en los meses rotos, y el de comparación queda abajo en casi todos los meses. El promedio queda entre los dos: gana solo en 201910.
- Los envíos cambian poco: entre 4.062 y 4.354 de los 4.500 clientes son los mismos que elige el oficial.
- **Control:** el oficial y el de comparación, recalculados desde la base, dan exactamente lo que publicó el pipeline en el experimento 12.
- **Precisión:** el intervalo sale de remuestrear clientes dentro de cada mes. No incluye la variación de un mes a otro, que con 3 meses no se puede estimar.
