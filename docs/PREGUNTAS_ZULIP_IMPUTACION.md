# Preguntas para Zulip — BayesianRidge

Hola, ¡gracias por compartir el código y los tiempos! Encontramos E5 en `03_imputar_multivariada.py`: muestra de 60k filas de train, StandardScaler y IterativeImputer con BayesianRidge, 10 rondas y 25 vecinas. Queremos probarlo en nuestro MAIN y nos ayudarían estas precisiones:

1. **Tiempo mensual:** ¿los 6 minutos corresponden solo al fit o también a transformar el train completo? ¿Cuánto tarda transform en un mes de aproximadamente 150k clientes? ¿Midieron RAM pico y tamaño del imputador guardado?
2. **Versión del experimento:** ¿ese benchmark y el resultado que comentaron corresponden a Exp1 sin indicadores o a Exp2 con indicadores de ausencia y sus lags/deltas? ¿Qué commit/configuración y versiones efectivas usaron?
3. **Estabilidad:** ¿la mejora se mantuvo en otros meses además de octubre? ¿Probaron otra muestra/semilla de las 60k filas? ¿Cuántas rondas efectivas (`n_iter_`) alcanzó y hubo warnings de convergencia?
4. **Dominios y faltantes estructurales:** vimos que rellenan las variables base sin redondeo ni límites explícitos. ¿Evaluaron un tratamiento distinto para códigos de categorías, contadores y nulos por no tener un producto? ¿Hubo valores imputados fuera del dominio esperado?
5. **Historia temporal:** vimos shift de filas para los lags numéricos y joins por mes exacto para los indicadores. ¿Probaron también lags numéricos por mes calendario? Nos interesa saber cuánto cambia en clientes que faltan un mes y reaparecen.

Nuestra idea es ajustar el imputador únicamente con 2019 y guardarlo junto al modelo, para hacer solo transform cada mes. Mantendríamos las mismas semillas e hiperparámetros al comparar con el baseline. ¡Gracias!
