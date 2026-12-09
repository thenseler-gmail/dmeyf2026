# Pruebas de mejora de MAIN

## Prioridad vigente — 8/12/2026: entrenamiento imputado directamente en MAIN

Tomás indicó explícitamente trabajar directamente sobre nuestro MAIN, sin reproducir primero E0/E5 de Missings. El ejecutor de reproducción externa queda como antecedente preparado, no como paso previo requerido. Esta sección sustituye la prioridad anterior y conserva debajo su historial.

Comparación principal: baseline MAIN entrenado con faltantes frente a un candidato MAIN **reentrenado** con BayesianRidge e indicadores originales de faltantes usados como features. Se mide el paquete imputación + indicadores + reentrenamiento; con dos tratamientos no se atribuye por separado el efecto de cada componente. No repetir la prueba del 3/12 de mismos pesos como comparación principal.

Contrato concretado tras la confirmación de Tomás de usar la receta del grupo; detalle y comandos en [ensayo MAIN reentrenado](ENSAYO_MAIN_RIDGE_ENTRENADO.md):

- Evaluación exploratoria en septiembre y octubre de 2019. Train marzo–julio para septiembre y marzo–agosto para octubre, igual que el ensayo MAIN previo. No usar 2020 para seleccionar.
- Mantener target BAJA+1/+2, peso 3 para BAJA+2, receta de las 1.653 features MAIN, hiperparámetros, 451 árboles, 20 semillas originales y promedio de scores. El candidato añade un esquema versionado de indicadores; no puede declararse que ambos tienen idéntico esquema. Enumerar y fijar columnas antes de entrenar.
- Orden: limpieza/máscaras MAIN → marcas originales de faltantes → imputación de bases → features MAIN por calendario. El imputador se ajusta solo con train de cada partición y se aplica congelado a train, historia y evaluación. No imputar la ausencia de una fila/mes como si fuera una celda faltante.
- Usar las marcas originales como predictores, estables con y sin imputación. Para las 152 bases MAIN: marca actual, lags calendario 1/2 y deltas firmados 1/2, sumando 760 indicadores y 2.413 features candidatas. Conservar aparte el diagnóstico de reemplazo efectivo. No incluir identificadores ni target en el imputador o los indicadores.
- Reutilizar los 40 modelos baseline temporales anteriores solo si se verifican datos, esquema, pesos, semillas y receta; en otro caso reentrenarlos. Entrenar 40 modelos candidatos nuevos (20 por partición).
- Comparar ganancia al mismo corte provisional de 4.500, curvas/banda, AUC BAJA+2, diferencias por semilla y ensamble, tiempos y memoria. No optimizar el corte o los hiperparámetros mirando esos meses.
- Evaluar también el candidato con los mismos pesos y su esquema de indicadores, pero sin aplicar imputación, para medir la degradación del fallback solicitado por Tomás. Es una ruta adicional de inferencia, no otra elección automática de modelo.
- El MAIN mensual vigente tiene refresco de cuatro meses/tres semillas, guardia y un modelo alternativo. Esta evaluación offline de 20 semillas conserva el comparador temporal del 3/12; no acredita todavía la integración con el refresco mensual actual. Antes de promover, validar esa integración y el límite de 900 s.

Estado: alcance y receta directa MAIN confirmados por Tomás. Ejecutado el desarrollo del nuevo ejecutor aislado y sus pruebas; preflight real iniciado en VM, todavía sin resultado de entrenamiento. No activar producción ni atribuir los +5 M externos a este ensayo. Aprobación de docentes/equipo pendiente.

Fecha: 1/12/2026. Origen: Tomás pidió establecer un baseline, probar una estrategia de imputación que él definirá y, como segunda prueba, un ensamble de 30 semillas. Este protocolo registra el alcance; no inicia entrenamiento ni cambia el pipeline vigente. Validación del grupo/docentes pendiente.

| Versión | Tratamiento de faltantes | Semillas | Comparación |
|---|---|---:|---|
| Baseline MAIN | Preservación actual | 20 | Referencia |
| MAIN con imputación | Estrategia pendiente de Tomás | 20, mismas del baseline | Efecto de imputar |
| MAIN 30 semillas | Preservación actual | Las 20 del baseline + 10 nuevas | Efecto de ampliar el ensamble |

No combinar ambos cambios en la primera comparación. Si después interesa medir la combinación, será otra prueba explícita.

## Condiciones comunes

- Mismas features/receta, target BAJA+1/+2, peso 3 para BAJA+2, hiperparámetros/451 árboles y agregación por promedio; solo cambia el factor indicado. La estrategia de imputación podrá exigir revisar su punto de aplicación y contrato antes de implementarla.
- Mismos meses y particiones temporales de 2019, con entrenamiento hasta t−2 para el mes evaluado. Solo datos y etiquetas permitidos de 2019; 201912 no recibe target inventado. No elegir variantes mirando 2020.
- Fijar y guardar los identificadores de las 30 semillas antes de medir. Las primeras 20 deben coincidir exactamente con las del baseline. Reutilizar esos modelos en el ensamble de 30 solo si corresponden a la misma partición y configuración.
- Los 20 pesos de producción, entrenados marzo–octubre de 2019, no permiten validar honestamente sobre esos mismos meses. Recuperar predicciones fuera de entrenamiento o ejecutar un baseline temporal equivalente. Los agregados anteriores con 10 semillas no se presentan como un baseline de 20 semillas ya calculado.
- Si la imputación estima estadísticas, ajustarlas solo con las filas de entrenamiento de cada partición y aplicar los parámetros congelados al mes evaluado. Nunca ajustar usando el mes de validación ni la población completa de 2020.
- Mantener la misma regla de envío en las comparaciones iniciales para aislar los cambios. La política top 4.500 actual sigue siendo provisional; elegir la política definitiva es un experimento aparte con 2019.

## Evaluación y entrega

Comparar ganancia mensual/acumulada, AUC BAJA+2, curvas de ganancia, diferencias frente al baseline y estabilidad entre meses. Mantener semillas pareadas en la comparación de imputación. No asumir que 30 semillas mejoran la ganancia; medir también tiempo de inferencia, memoria y costo de entrenamiento. Ampliar el ensamble no vuelve a calcular las features 30 veces: los modelos comparten la matriz.

Los meses de 2019 ya fueron consultados en experimentos previos; no afirmar que constituyen un test nuevo e intacto. Separar selección y evaluación temporal, documentando el carácter exploratorio y las limitaciones. Los resultados de 2020 existentes son seguimiento, no un criterio para elegir la imputación ni las semillas.

Guardar configuración, particiones, semillas, transformaciones, huellas, métricas y predicciones privadas por experimento. No activar ni reemplazar el release actual antes de evaluar. Los pesos siguen fuera de Git. Revalidar el tiempo mensual completo <900 s si se adopta un candidato.

## Próximos pasos

1. Recuperar los artefactos de validación temporal de 2019 y verificar su compatibilidad con MAIN actual.
2. Congelar el protocolo y preparar/reproducir baseline de 20 semillas; documentar qué se puede reutilizar.
3. Recibir la definición de imputación de Tomás.
4. Ejecutar las dos comparaciones separadas, con entrenamiento en nube cuando se concrete la corrida.

Estado: diseño registrado; baseline temporal de 20 semillas pendiente de verificar/reproducir, imputación sin definir, diez semillas adicionales sin fijar y ningún entrenamiento nuevo iniciado.
