# 30 · Un cliente que falta no es una baja

**El problema.** El reentrenamiento mensual de MAIN arma la clase con la presencia del cliente: si un cliente del mes m no aparece en m+1, es BAJA+1; si aparece en m+1 pero no en m+2, es BAJA+2. Si al archivo de un mes le faltan clientes, ya sea porque el saneado de la entrada descartó filas o porque el CSV llegó incompleto, esos clientes parecen bajas en los dos meses anteriores. El modelo se reentrena con esas bajas falsas.

Con la ventana de 4 meses, el error dura: si a 202007 le faltan clientes, entran bajas falsas en la clase de 202005 y en la de 202006. Esas clases se usan en los reentrenamientos de 202007, 202008 y 202009, los tres meses de la clase.

**Qué cambia.**
1. **Control en el reentrenamiento** (`src/churn_pipeline/refresh.py`, `check_labels`): antes de entrenar, se mira la tasa de positivos (BAJA+1 y BAJA+2) de cada mes de la ventana. Hay dos umbrales, en `config/e2e_trial.json` (`refresh`):
   - **desde 1,76 %** (`max_positive_rate`), solo un aviso, `REFRESH_MONTH_LABELS_SUSPECT`: el mes se entrena igual, y el reporte advierte que su clase y su ganancia no son confiables;
   - **desde 16,5 %** (`exclude_positive_rate`), el mes además sale del entrenamiento (aviso `REFRESH_MONTH_LABELS_EXCLUDED`). Si no queda ningún mes, MAIN usa su respaldo de siempre: el reentrenado del mes anterior o el modelo fijo.

   Sin esas claves, no hay control.
2. **El saneado conserva al cliente** (`src/churn_pipeline/validation/sanitize.py`): una fila cortada o con campos de más, en la que se leen el cliente y el mes, ya no se descarta. El cliente queda sin datos del mes y se puntúa con su historia (aviso `INPUT_ROWS_KEPT_EMPTY`). Si no se leen, se descarta como antes.

En un mes normal no cambia nada. Los umbrales no se activan, el modelo reentrenado es el mismo byte a byte (también con solo el aviso), y el saneado solo corre cuando el CSV tiene errores.

**De dónde sale el aviso.** Es 1,5 veces la tasa mensual más alta de 2019. Las tasas, por presencia, de 201901 a 201908 (`01_tasas_2019.py`, `resultados/tasas_2019.json`):

| Mes | 01 | 02 | 03 | 04 | 05 | 06 | 07 | 08 |
|---|---|---|---|---|---|---|---|---|
| % positivos | 1,08 | 1,12 | 1,17 | 1,07 | 0,97 | 0,98 | 0,96 | 0,91 |

Detecta un faltante desde un 0,6 % de los clientes, más o menos. Si falta un 1 %, los positivos del mes afectado se duplican.

## Cómo correrlo

Desde la carpeta del repo, con el `.venv` (`PYTHONPATH=src` si el `.venv` está instalado desde otra copia del repo):

```bash
# 1. Tasas de 2019 y umbral (unos segundos)
.venv/bin/python experimentos/30_clientes_faltantes/01_tasas_2019.py --dataset <ruta>/competencia_02_crudo.csv

# 2. Escenario de 2019 (10–15 min en la Mac; necesita runs/fuente_main, ver experimentos/14_datos_locales)
.venv/bin/python experimentos/30_clientes_faltantes/02_escenario_2019.py --fuente runs/fuente_main
```

**El escenario** reproduce en 2019 el caso de la clase. Se puntúa 201910 con la ventana 201905–201908, y a 201909 le falta un 5 % de sus clientes (sorteo fijo). Por eso aparecen bajas falsas en 201907 y 201908. Se entrenan tres modelos con la receta de producción y la primera semilla, y se comparan con 4.500 envíos sobre la clase de 201910:

| Modelo | Con qué se entrena |
|---|---|
| limpio | La ventana con la clase verdadera |
| roto | La ventana con las bajas falsas (lo que hacía el pipeline) |
| control | Con las bajas falsas, sin los meses que superan 1,76 % (en los dos escenarios salen 201907 y 201908) |

Solo se rompe la clase. Las columnas de 201910 son las verdaderas.

## Resultado

Mac, 2026-12-08. Primera semilla de producción, 451 árboles, 4.500 envíos sobre 201910 (`resultados/escenario_2019.json` y `resultados/escenario_2019_25.json`):

| Faltan en 201909 | Positivos en 201907–08 | limpio | roto | control | roto − limpio | **control − roto** |
|---|---|---|---|---|---|---|
| 5 % (6.671) | 5,9 % | 295,35 M | 290,95 M | 282,15 M | −4,4 M | **−8,8 M** |
| 25 % (33.355) | 25,7 % | 295,35 M | 274,45 M | 282,15 M | −20,9 M | **+7,7 M** |

- **Las bajas falsas cuestan poco si son pocas:** son clientes al azar, y el orden de los mejores 4.500 casi no cambia. El costo crece con el faltante, unos −0,85 M por punto.
- **Sacar los dos meses cuesta siempre lo mismo:** −13,2 M contra el limpio, porque se entrena con la mitad de la ventana.
- **El cruce,** interpolando entre los dos puntos, está en una tasa de positivos de alrededor de 16,5 %. Por eso el mes sale del entrenamiento recién desde ahí; por debajo, solo el aviso.
- **Precisión:** 1 semilla y un mes. Cada BAJA+2 vale unos 1,1 M, y las diferencias son de 4 a 19 BAJA+2. El cruce es aproximado.

**Veredicto:** cumple el criterio de merge en la Mac. En un mes normal no cambia el modelo (prueba byte a byte), y el control se activa solo cuando, en 2019, gana dinero. Las suites completas y el 202007 sintético se comprueban en el ensayo final.
