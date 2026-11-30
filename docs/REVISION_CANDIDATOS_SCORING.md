# Candidatos para scoring: Clara y último MAIN

Fecha: 2026-11-30. Pedido de Tomás: revisar el próximo nodo y considerar la última versión de TP_Experimentos. Es una revisión de código, metadatos e integridad; no es selección definitiva, entrenamiento, scoring ni aceptación económica.

## Versiones verificadas

- TP_Experimentos: main `4c661f51ddc0acecb428204cc7f26effea8f9d88`, confirmado también en GitHub al revisar. Checkout actual en rama video, mismo commit; modificaciones locales de guiones y archivos no versionados preservadas. No cambiar ramas ni ejecutar notebooks para inspeccionarlo.
- La incorporación de Optuna es `770abaa`: MAIN usa trial27, 113 hojas, mínimo de hoja1852, learning_rate0.01391671442151648, feature_fraction0.29874911813255606, bagging_fraction0.7560705071238571 y451 árboles. PAQ_P3 original continúa definido aparte con50 hojas/296 árboles.
- README y algunos informes locales conservan estados y resultados del baseline anterior. Para identificar la configuración actual se revisaron parametros.py, notebooks03/05 y commit; no se asumió que el informe antiguo describía el último MAIN.
- SHA256 de pipeline/parametros.py: `f523e39c6e7cfac4d884935635c7e0698e9caed469e40dad7968c8e47dff6860`.
- SHA256 de pipeline/funciones.py: `c34caa2b82e7beea29487300bfcfe0c7a0fdaaef5fe532ffdb457d6f98775abf`.

## Comparación

| Candidato | Features | Artefactos observados | Trabajo para conectarlo |
| --- | --- | --- | --- |
| Clara BASE_EQ | B0,634; lag1/2 y delta1/2 de fuentes autorizadas | Tres LightGBM, hashes y columnas verificados; entrenamientos declarados marzo–octubre2019 | Coincide con el plan B0 actual; verificar contrato completo, importar modelos privados y probar inferencia |
| Clara RED |108 actuales, con ranks intrames en montos; excluye detalle Visa_/Master_ | Tres LightGBM, hashes y columnas verificados | Implementar receta RED; población mensual completa y ranks exactos; no requiere historia |
| Clara PAQ |1.653 en bloques AC/CURADA/ACH/MVH/R | Tres LightGBM, hashes y columnas verificados; modelos de52 hojas/297 árboles | Implementar PAQ y sus reglas de limpieza; no es equivalente al último MAIN |
| Último MAIN de TP_Experimentos |1.653, mismo conjunto de ocho bloques, configuración Optuna trial27 | Código/configuración y predicciones de evaluación; no se encontraron modelos exportados en el árbol local inspeccionado | Migrar PAQ, recuperar/exportar artefactos si existen o preparar entrenamiento offline autorizado; empaquetar manifiestos |

Se inspeccionaron los records y los encabezados de los nueve model.txt del snapshot201912 dentro del TAR, sin extraerlo, cargar LightGBM ni ejecutar predicciones. SHA256 de cada peso coincide con su record y la lista completa de feature_names coincide. Los tres BASE_EQ coinciden exactamente con config/features_b0.json, incluidas634 columnas y orden. La inspección también encontró copia de los modelos en snapshot202006; no se ejecutó ni adoptó ese snapshot.

Los metadatos de Clara declaran train_months201903–201910. Esto es compatible con el límite de2019, pero no demuestra por sí solo cómo se construyeron targets/pesos ni revalida los datos usados para entrenar. No se copiaron pesos, datos, predicciones individuales ni metadatos privados completos al repo.

## Gaps importantes

1. **PAQ no es B0 ampliado por padding.** AC tiene760 columnas y otra convención de nombres; CURADA/ACH/MVH/R agregan operaciones y estados específicos. Igual cantidad de columnas tampoco garantiza mismas fórmulas ni limpieza.
2. **Historia PAQ:** FOTOS9 se usa con range(FOTOS+1): actual más nueve meses anteriores. Para enero2020 alcanza desde abril2019 hasta diciembre2019 como historia; no solo noviembre/diciembre. Faltantes por cliente y mínimo de fotos requieren reproducir sus reglas, no imputar por conveniencia.
3. **Calidad/preprocesamiento:** el último MAIN usa meses rotos y máscaras específicas, incluida una máscara de Visa para combinaciones; la adaptación PAQ de Clara desactiva esa máscara adicional y su operación aplica saneamiento dinámico. Nuestro pipeline conserva raw y advierte, sin ese saneamiento. No se pueden intercambiar modelos/recetas solo porque comparten el nombre PAQ.
4. **Predicciones no son modelos.** Los notebooks03/05 inspeccionados guardan .npy y CSV de envíos, sin exportar Booster mediante save_model. Esos vectores no permiten puntuar clientes/meses nuevos. La búsqueda se limitó al árbol local; puede haber artefactos remotos que todavía debamos recuperar.
5. **Los parámetros incrustados no describen necesariamente los pesos existentes.** El paquete de Clara contiene parámetros de selección del MAIN reciente, pero sus records/pesos examinados declaran52 hojas/297 árboles. No modificar records para hacerlos pasar por Optuna113/451.
6. **Definición del score:** MAIN entrena BAJA+1 o BAJA+2 con peso3 para BAJA+2. Ese score no equivale automáticamente a probabilidad calibrada de BAJA+2. El README de Clara también advierte ausencia de calibración; sus records inspeccionados no documentan todo el contrato de target/pesos. Hay que completar esa procedencia antes de interpretar económicamente un corte.
7. **Envíos:** Clara fija3.750 y el notebook05 fija4.500. Ninguno se adopta: Tomás pidió una regla propia por estrategia sin cupo fijo. Parámetros de decisión/calibración deberán definirse solo con2019.
8. **Evaluación:** los resultados históricos de PAQ_P3 contra AC no se trasladan automáticamente al último MAIN ni a los modelos finales reentrenados. El informe Optuna considera incierta la mejora económica del trial27; no seleccionar por resultados de2020 ni inferir superioridad de calidad por ser la última versión.

## Recomendación para decidir

Mantener último MAIN/trial27 como candidato principal de investigación del grupo, y BASE_EQ de Clara como control de integración ya compatible con B0. Clara aporta también RED como posible alternativa de operación con otra dependencia de datos. No son estrategias activadas.

Dos rutas concretas:

- **Primera versión con menos trabajo pendiente:** BASE_EQ+RED de Clara; requiere receta RED, importación privada verificada y política de envío por estrategia. No se elige automáticamente cuál será oficial.
- **Incorporar el último trabajo del grupo:** MAIN/trial27 junto a un control de Clara; exige receta PAQ, paridad con TP_Experimentos y artefactos offline reproducibles antes de scoring. Requiere más implementación; no se resuelve copiando hiperparámetros sobre los modelos de Clara.

La elección del principal, número de semillas, ventana final, contrato de faltantes y política económica se debe acordar. No se inició entrenamiento, búsqueda, cloud ni importación operativa. Ver [contrato del nodo06](NODO_06_SCORING.md) e [inventario inactivo](../config/scoring_candidates.json).
