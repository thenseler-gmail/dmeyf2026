# MAIN reentrenado con BayesianRidge e indicadores — resultado 8/12/2026

![Curvas de ganancia y diferencia frente a MAIN nativo](evidencia/main_trained_ridge_20261208/ganancia_main_ridge.png)

[SVG](evidencia/main_trained_ridge_20261208/ganancia_main_ridge.svg) · [Curvas CSV](evidencia/main_trained_ridge_20261208/curves.csv) · [Verificación agregada](evidencia/main_trained_ridge_20261208/FINAL_VERIFICATION.json)

**No se obtuvo mejora de ganancia al corte común de 4.500 contactos.** MAIN nativo acumuló $569.800.000 y el candidato reentrenado con imputación e indicadores $565.400.000: diferencia de **−$4.400.000** en septiembre y octubre de 2019. Se conserva MAIN nativo; no se activó ni reemplazó ningún release.

| Evaluación | MAIN nativo | MAIN imputado + indicadores | Diferencia | AUC BAJA+2 nativo / candidato |
|---|---:|---:|---:|---:|
| Septiembre 2019 | $268.950.000 | $266.750.000 | −$2.200.000 | 0,920445 / 0,919813 |
| Octubre 2019 | $300.850.000 | $298.650.000 | −$2.200.000 | 0,929035 / 0,927809 |
| Total | $569.800.000 | $565.400.000 | −$4.400.000 | — |

La ganancia media de la curva en la banda fija de 3.000–6.000 contactos subió aproximadamente $73.675 en septiembre y $905.731 en octubre. No se cambia retrospectivamente el corte para presentar una mejora al corte principal.

## Qué se comparó

Se entrenaron 40 candidatos nuevos, 20 semillas por partición, y se reutilizaron los 40 controles temporales del ensayo anterior después de verificar sus contratos. Train marzo–julio para septiembre y marzo–agosto para octubre. Mismos parámetros MAIN, 451 árboles, target BAJA+1/+2, peso BAJA+2=3, semillas y promedio de scores. Las ganancias del control coinciden con las del ensayo del 3/12.

Control: 1.653 features MAIN y faltantes nativos. Candidato: imputación de las 152 bases antes de generar las mismas features MAIN y 760 indicadores originales de ausencia (actual, lags 1/2 y deltas 1/2 por mes calendario), total 2.413 features. Se mide el paquete imputación + indicadores + reentrenamiento, no un efecto aislado del imputador.

Receta BayesianRidge: StandardScaler, IterativeImputer, mediana inicial, muestra uniforme de hasta 60.000 filas exclusivamente de train, 25 vecinas, máximo 10 rondas, keep_empty_features y semilla 100003. Se aplicó congelado a historia, train y evaluación. Se preservaron observados y raw. Adaptaciones respecto al grupo: bases/máscaras MAIN, muestra NumPy en lugar de Polars y cálculo interno Float64 para evitar overflow; no es reproducción exacta de E0/E5. [Contrato completo](ENSAYO_MAIN_RIDGE_ENTRENADO.md).

## Semillas y fallback

La diferencia promedio por semilla fue **−$330.000 en septiembre** y **+$1.265.000 en octubre**. Septiembre: 8 semillas mejoran, 1 empata y 11 empeoran. Octubre: 12 mejoran, 2 empatan y 6 empeoran. Estos promedios no son el resultado del ensamble; no sumar ni intercambiar ambas medidas.

El mismo candidato ejecutado sin imputación, con sus indicadores originales y sin cambiar pesos, produjo $260.150.000 en septiembre y $292.050.000 en octubre. Es −$6.600.000 por mes frente al candidato con imputación. Confirma que su fallback puede puntuar, pero no conserva la misma calidad; no es un nuevo baseline ni un modelo alternativo activado.

| Operación | Septiembre | Octubre |
|---|---:|---:|
| Fit offline del imputador | 58,01 s | 85,10 s |
| Transform del mes evaluado | 5,75 s | 7,97 s |

Ambos ajustes alcanzaron 10 rondas y registraron `ConvergenceWarning`. El tratamiento se completó, sin fallback del imputador. No se aumentaron iteraciones después de ver los resultados. Estos tiempos no incluyen el pipeline mensual completo ni prueban su SLA.

## Validación y conservación

- Fuente parquet, ocho bloques originales, población/orden y controles temporales verificados antes de entrenar. Paridad exacta SQL/cache de las 1.653 features nativas para septiembre y octubre.
- Cuatro pruebas específicas de calendario, reapariciones, indicadores y exclusión de evaluación del fit; suite de 205 unitarias con las fuentes actuales aprobada antes de la corrida.
- Verificación independiente desde scores privados: ganancia por payoff/orden cliente, AUC por rangos SciPy con empates, banda, diferencias por semilla y promedio del ensamble. Resultados coinciden con el runner.
- 40 modelos candidatos con SHA256, 451 árboles y orden exacto de las 2.413 features; imputadores con huella del payload y meses de entrenamiento correctos. Scores y poblaciones coinciden entre tratamientos.
- Artefactos privados bajo `runs/main_trained_ridge_20261208/`: modelos, imputadores, scores e identidad completa. No subir a Git ni a un servicio público. Solo agregados se consideran versionables.
- Respaldo privado descargado y extraído con SHA256 verificado `1775302fe865da316ad104d6331a3fbc8b57baf6abc6f1dfbe3df37491b0d304`; VM apagada, estado `TERMINATED` confirmado por API. Modelos, fuentes y runtime anteriores conservados.

Dos meses previamente explorados no demuestran un efecto general ni constituyen un test intacto. No se usó 2020 para seleccionar. El refresco mensual vigente de cuatro meses/tres semillas no fue modificado ni validado con este candidato. Aprobación de docentes/equipo pendiente. La recomendación se limita a no promover esta configuración con la evidencia obtenida.
