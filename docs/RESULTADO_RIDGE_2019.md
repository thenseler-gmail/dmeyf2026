# MAIN con y sin imputaci?n BayesianRidge

Resultado cerrado el 3/12/2026. **No activar Ridge en producci?n con esta evidencia**: mantener MAIN sin imputar. Ambos tratamientos usan exactamente los mismos pesos por partici?n; MAIN se entren? con faltantes, no con imputaci?n. Esto no prueba c?mo funcionar?a un MAIN reentrenado con datos imputados ni con indicadores como features.

| Mes evaluado | Train MAIN / Ridge | Ganancia sin imputar | Ganancia Ridge | Diferencia | AUC sin / Ridge |
|---|---|---:|---:|---:|---:|
| Septiembre 2019 | Marzo?julio | $268.950.000 | $268.950.000 | $0 | 0,920445 / 0,915640 |
| Octubre 2019 | Marzo?agosto | $300.850.000 | $292.050.000 | ?$8.800.000 | 0,929035 / 0,923860 |
| Total | | $569.800.000 | $561.000.000 | ?$8.800.000 | |

Ganancia TP a 4.500 contactos por mes, referencia com?n provisional; no es una pol?tica elegida con los resultados. En la banda de 3.000?6.000 contactos, la ganancia media de Ridge fue menor por $1.436.121 en septiembre y $7.989.570 en octubre. Son dos meses ya explorados anteriormente: evidencia exploratoria, sin afirmaci?n de significancia ni garant?a futura.

## Tiempos

| Operaci?n | Septiembre | Octubre |
|---|---:|---:|
| Ajustar imputador offline | 58,76 s | 64,08 s |
| Aplicar imputador al mes | 6,39 s | 8,79 s |
| Nodo de aplicaci?n completo | 13,86 s | 16,90 s |
| Features + scoring sin imputar, reevaluaci?n | 99,59 s | 94,73 s |
| Features + scoring Ridge, reevaluaci?n | 89,94 s | 91,64 s |

Los hist?ricos se transformaron y cachearon por separado durante el bootstrap. Estos tiempos no representan el pipeline completo desde CSV ni acreditan por s? solos el l?mite de 15 minutos. No se ajusta Ridge en la ejecuci?n mensual. El entrenamiento temporal de MAIN (20 semillas por partici?n) solo fue necesario para este ensayo de 2019 y no debe sumarse al costo mensual de inferencia.

## Verificaciones y precisi?n

La primera ejecuci?n complet? las dos particiones el 2/12. Se corrigi? la proyecci?n SQL imputada a DOUBLE para conservar la precisi?n intermedia de MAIN; estimaci?n Ridge Float64 y contrato final de matriz Float32. El 3/12 se repuntuaron ambos tratamientos con los mismos 40 modelos, imputadores y cache originales, sin volver a entrenar. Las predicciones sin imputar resultaron exactamente iguales a la primera ejecuci?n. El cambio de precisi?n alter? algunos scores imputados, pero no la ganancia a 4.500 ni la conclusi?n.

La prueba identidad reproduce exactamente las 1.653 features originales. Ganancia y AUC se verificaron independientemente con payoff y rangos SciPy. Las pruebas de fallback verifican mismos pesos, warning y publicaci?n completa: si falla el nodo o lector imputado se termina sin imputar; contador efectivo cero y contador de intentos separado. Los indicadores de faltantes se guardan, pero no se incorporan al modelo actual.

Pruebas: suite previa 84 DuckDB OK (1.048,239 s); tras la correcci?n, identidad 1/1 OK (266,759 s) y workflow 3/3 OK (63,489 s). No se afirma haber repetido toda la suite despu?s del cambio. Tambi?n hab?a 149 unitarias y 12 de integraci?n aprobadas en la implementaci?n anterior.

## Artefactos

- [Curvas interactivas: septiembre, octubre y suma](evidencia/ridge_2019_20261203/comparacion_main_ridge.html).
- [M?tricas y procedencia](evidencia/ridge_2019_20261203/FINAL_RESULT.json).
- [Curvas CSV](evidencia/ridge_2019_20261203/curves.csv).
- [Dise?o y reproducci?n desde fuente](ENSAYO_RIDGE_2019.md).

Solo se versionan agregados: no contienen filas de clientes, scores individuales ni pesos. Los artefactos originales y modelos permanecen privados. Producci?n no se activ? ni se modificaron sus resultados de enero?junio. La VM qued? TERMINATED el 3/12 a las 09:46 ART, confirmado por API tras el apagado autom?tico.
