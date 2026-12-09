# MAIN nativo vs BayesianRidge: seis meses de 2019

Resultado cerrado el 9/12/2026. **La receta imputada con indicadores no mejoró la ganancia acumulada al corte común de 4.500 contactos por mes**: $1.639.000.000 de MAIN nativo frente a $1.615.900.000 del candidato, diferencia **−$23.100.000**. El candidato mejora junio y pierde en los otros cinco meses. Se conserva MAIN nativo; no se promovió ni se mergeó este experimento.

![Ganancia acumulada y diferencias mensuales](evidencia/main_trained_ridge_expanded_20261209/ganancia_main_ridge.png)

| Mes evaluado | MAIN nativo | MAIN imputado + indicadores | Diferencia | Train |
|---|---:|---:|---:|---|
| Mayo | $296.450.000 | $288.750.000 | −$7.700.000 | Marzo |
| Junio | $249.150.000 | $254.650.000 | +$5.500.000 | Marzo–abril |
| Julio | $307.450.000 | $297.550.000 | −$9.900.000 | Marzo–mayo |
| Agosto | $216.150.000 | $209.550.000 | −$6.600.000 | Marzo–junio |
| Septiembre | $268.950.000 | $266.750.000 | −$2.200.000 | Marzo–julio |
| Octubre | $300.850.000 | $298.650.000 | −$2.200.000 | Marzo–agosto |
| Total | $1.639.000.000 | $1.615.900.000 | −$23.100.000 | — |

La suma de diferencias de ganancia media en la banda fija 3.000–6.000 también es negativa: aproximadamente **−$18.564.012**. No se modifica la política después de observar las curvas. El AUC mejora ligeramente en julio y disminuye en los otros cinco meses.

![Curvas mensuales](evidencia/main_trained_ridge_expanded_20261209/ganancia_main_ridge_mensual.png)

[Gráfico vectorial](evidencia/main_trained_ridge_expanded_20261209/ganancia_main_ridge.svg) · [Curvas CSV](evidencia/main_trained_ridge_expanded_20261209/curves.csv) · [Métricas verificadas](evidencia/main_trained_ridge_expanded_20261209/FINAL_VERIFICATION.json) · [Resultados por semilla](evidencia/main_trained_ridge_expanded_20261209/FINAL_RESULT.json)

## Comparación congelada

Se ejecutó la [ampliación autorizada](AMPLIACION_MAIN_RIDGE_2019.md), preservando sin reentrenar [septiembre/octubre](RESULTADO_MAIN_RIDGE_ENTRENADO_20261208.md). Mayo–agosto agregan 80 controles nativos y 80 candidatos imputados. En total se consideran 120 modelos por tratamiento, 20 semillas por cada uno de seis folds. El entrenamiento termina en t−2; el imputador se ajusta exclusivamente con train de cada fold, nunca con evaluación o 2020.

Se mantuvieron las mismas 20 semillas, hiperparámetros MAIN, target BAJA+1/+2, peso BAJA+2=3, 451 árboles, promedio de scores, corte común y banda. El candidato usa las 152 bases MAIN imputadas antes de generar sus 1.653 features, más 760 indicadores originales de faltantes y sus lags/deltas calendario: 2.413 features. El control usa 1.653. Se mide el paquete imputación + indicadores + reentrenamiento; no un efecto aislado de BayesianRidge.

Receta: StandardScaler + IterativeImputer(BayesianRidge), mediana inicial, muestra uniforme sin reemplazo de hasta 60.000 filas de train, 25 vecinas, máximo 10 rondas, keep_empty_features y semilla 100003. Adaptaciones MAIN y diferencias respecto al código del grupo: [contrato completo](ENSAYO_MAIN_RIDGE_ENTRENADO.md). No se trasladan los +5 M de la referencia externa a este resultado.

## Verificación, avisos y conservación

- Los cuatro nuevos meses superaron paridad exacta SQL/cache del MAIN nativo antes de entrenar sus controles. Siete pruebas específicas y 208 unitarias locales pasaron antes de lanzar la ampliación.
- La verificación independiente recalculó ganancia por payoff, AUC por rangos SciPy, banda, medias por semilla y ensambles desde scores privados. Comprobó los 80 controles y 80 candidatos nuevos, hashes, 451 árboles, esquemas y artefactos de imputación. Septiembre/octubre conservan su verificación previa.
- El consolidado exige mismo protocolo/fuente, folds temporales correctos y disjuntos, totales consistentes, seis meses y coincidencia de métricas/curvas a 4.500. Terminó `VERIFIED_AND_COMBINED` el 9/12/2026 a las **02:02 ART**.
- Los nuevos ajustes registraron `ConvergenceWarning` y `RuntimeWarning`; los avisos se conservan en los manifiestos. El tratamiento completó sin fallback del imputador. No se aumentaron iteraciones ni se cambiaron parámetros a partir de los resultados.
- Respaldo privado de la ampliación descargado y extraído, SHA256 `f6c0407e2802d6d34e385d6324ac671e6aa0fda295c7d2d45f76c5a17fef334b`. Modelos, scores, datos y entornos permanecen fuera de Git. Los enlaces de este informe contienen exclusivamente agregados.
- VM apagada al cerrar, estado `TERMINATED` confirmado por API. No se alteraron el runtime validado, los ensayos anteriores ni los modelos de producción.

Los primeros folds tienen menos entrenamiento e historia; estos seis meses no son réplicas independientes con igual tamaño de train. Todos los meses de 2019 ya habían sido explorados: no es un test intacto ni prueba de un efecto general del método. Con la evidencia actual no se recomienda promover esta receta. Validación externa del equipo/docentes pendiente.
