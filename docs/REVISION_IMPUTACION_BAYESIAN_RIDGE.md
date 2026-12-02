# Revisión de imputación BayesianRidge para MAIN

1/12/2026. Pedido de Tomás: localizar el código citado en Zulip, evaluar adaptación y preparar preguntas. Revisión de lectura, sin ejecutar código ajeno, instalar dependencias, entrenar ni cambiar el pipeline.

## Fuente identificada

Repositorio AgustinBerna/experimentos-colaborativos, commit `7f499d3768bb76f10685d40d1a4b5e6053077e79`. Método E5: [03_imputar_multivariada.py](https://github.com/AgustinBerna/experimentos-colaborativos/blob/7f499d3768bb76f10685d40d1a4b5e6053077e79/consolidado/codigo/agustin/exp_01_imputacion/03_imputar_multivariada.py#L78-L110). Las copias del script E5 en Exp1, Exp2 y Flor tienen el mismo blob `2f84eea965713c11d7347ab066bd0ab24afa2acb`; cambian los helpers/configuraciones que las rodean.

El código toma hasta 60.000 filas del rol train con semilla 100003, sin utilizar la clase para muestrear. Sobre esa muestra ajusta StandardScaler y luego IterativeImputer con BayesianRidge. Define mediana inicial, máximo 10 rondas, 25 vecinas, keep_empty_features=True y random_state=100003. Guarda escalador e imputador en un mismo joblib. Al transformar cada mes invierte la escala y reemplaza únicamente los valores originalmente NaN; conserva los observados y vuelve a Float32. Finalmente genera las variables temporales.

El [helper de Exp1](https://github.com/AgustinBerna/experimentos-colaborativos/blob/7f499d3768bb76f10685d40d1a4b5e6053077e79/consolidado/codigo/agustin/exp_01_imputacion/src/fe_imputacion.py) excluye identificadores, mes, targets y rol. Imputa variables base; el README describe 150 variables tras excluir dos sin información. No ajusta Ridge sobre las 1.653 features de nuestro MAIN.

## Aclaraciones de scikit-learn

Según [IterativeImputer](https://scikit-learn.org/stable/modules/generated/sklearn.impute.IterativeImputer.html): las 25 variables no son necesariamente las 25 más correlacionadas fijas; se sortean con probabilidades proporcionales a correlaciones absolutas. El conjunto puede variar entre ajustes de la secuencia. En transform se reutilizan estimadores y vecinos aprendidos, sin reajuste. max_iter es un máximo; n_iter_ indica las rondas efectivas, que pueden ser menores. El código deja sample_posterior=False por defecto: produce un dataset imputado, no imputación múltiple posterior.

[StandardScaler](https://scikit-learn.org/stable/modules/generated/sklearn.preprocessing.StandardScaler.html) conserva NaN al transformar y los ignora para estimar estadísticas. El ajuste debe limitarse al entrenamiento de cada partición. No estandarizar ajustando sobre el mes que se evalúa.

## Diseño ajeno y resultados: qué se puede trasladar

El [README](https://github.com/AgustinBerna/experimentos-colaborativos/blob/7f499d3768bb76f10685d40d1a4b5e6053077e79/consolidado/codigo/agustin/exp_01_imputacion/README.md) distingue selección histórica E0 con entrenamiento marzo–junio y validación agosto, de la corrida final marzo–agosto/test octubre. Los comentarios antiguos de algunos scripts no describen esa corrida final. La selección está congelada: 280 árboles, N=4.323 y 30 semillas comunes; su target binario incluye BAJA+1/+2 y el entrenamiento revisado no aplica el peso 3 de nuestro MAIN. Sus resultados no equivalen al MAIN actual.

La auditoría previa convierte columnas 100% cero de un mes a faltantes y excluye dos variables. Esto también difiere de nuestras máscaras versionadas. No copiar esa limpieza silenciosamente al probar Ridge.

En [resumen_dashboard.csv](https://github.com/AgustinBerna/experimentos-colaborativos/blob/7f499d3768bb76f10685d40d1a4b5e6053077e79/consolidado/codigo/agustin/exp_01_imputacion/resultados/resumen_dashboard.csv), E0 tiene AUC binaria de ensamble 0,937506 y ganancia 287.017.500; E5 AUC 0,938120 y ganancia 295.817.500. Son resultados de octubre bajo su protocolo y N. La tabla informa p_Holm de ganancia frente a E0 ≈0,315: hay una mejora observada del ensamble, pero no evidencia suficiente para prometer una mejora económica estable. Las 30 semillas comparten el mismo mes/clientes; no representan 30 evaluaciones temporales independientes. Su AUC binaria no es nuestra AUC BAJA+2; el script de evaluación también calcula esta última.

## Imputar antes de lags: respuesta a Tomás

Es una estrategia válida: completar las variables base y luego calcular historia, deltas, ratios y restantes features. No es automáticamente mejor que imputar después; son tratamientos distintos que requieren entrenamiento coherente. La imputación de base puede dejar faltantes derivados legítimos, por ejemplo por historia inexistente o ratios no definidos.

1. Preservar raw original y aplicar el saneamiento/máscaras acordados para MAIN.
2. Calcular flags de faltante original sobre filas existentes, antes de rellenar.
3. Transformar con el escalador/imputador congelados, ajustados solo con entrenamiento 2019.
4. Guardar una vista/tabla derivada versionada con los datos tratados; misma regla para el mes actual y la historia utilizada.
5. Calcular features SQL con meses calendario exactos y sus indicadores.
6. Validar matriz y puntuar un MAIN reentrenado con ese tratamiento.

No completar una fila de cliente/mes que no existe ni reemplazar ausencia de historia por cero. Nuestro SQL conserva joins por mes calendario. El helper de Exp1 usa shift de filas: si faltó febrero, el lag1 de marzo podría tomar enero. No incorporaremos ese comportamiento al adaptar Ridge.

Hay que definir el orden entre máscaras MAIN e imputación: si una máscara se aplica después de rellenar, puede anularlo. También revisar cómo los valores imputados alimentan CURADA, ACH, MVH y ranks; no editar migraciones anteriores para introducirlo.

## Indicadores solicitados por Tomás

Tomás propuso features que indiquen imputación. Distinguir:

- `x_faltante_original`: faltaba el valor de x en una fila existente, incluso si se decide preservarlo.
- `x_imputado`: efectivamente se reemplazó el faltante por un valor. Si todos los faltantes se completan, ambos flags coinciden.
- Los lags de estos flags permiten saber si el dato histórico fue imputado. Un mes sin fila conserva NULL, no se marca como observación imputada.

El repo ya incluye [Exp2 con indicadores originales y sus lags/deltas](https://github.com/AgustinBerna/experimentos-colaborativos/blob/7f499d3768bb76f10685d40d1a4b5e6053077e79/consolidado/codigo/agustin/exp_02_indicadores_missing/src/fe_imputacion.py), que quedan fuera del imputador. Atención: corrige a calendario los lags de indicadores, pero el helper revisado mantiene shift de filas para los valores numéricos. La versión asociada a los seis minutos no se identifica en el mensaje de Zulip.

Añadir flags modifica el conjunto de features. Si comparamos MAIN nativo contra MAIN imputado+flags, medimos el paquete completo. Para atribuir por separado la mejora a imputación o indicadores, conviene un control MAIN nativo+flags; esta ablation es propuesta, no un entrenamiento ya autorizado/ejecutado. La comparación 20 vs 30 semillas sigue separada.

## Tiempo y despliegue

Los seis minutos de fit vienen del comentario compartido, no de una medición propia. El ajuste del imputador puede ser offline, junto al entrenamiento, y persistirse como parte del release. El costo mensual que falta medir es cargarlo y transformar una población completa, además de features, ambos modelos y entregables. No sumar ni extrapolar automáticamente los seis minutos a nuestro pipeline.

El release candidato debe fijar lista/orden de columnas, tipos, semilla, muestra, partición, políticas para variables vacías/rangos, versiones y huellas de escalador/imputador/modelos. El requirements de Exp1 fija scikit-learn 1.9.1 y LightGBM 4.5.0; nuestra inferencia usa LightGBM 4.7.0. Revisar entorno real antes de reproducir; no instalar sobre el runtime validado. Los artefactos entrenados quedan fuera de Git.

## Preguntas y pendientes

Ver [mensaje preparado para Zulip](PREGUNTAS_ZULIP_IMPUTACION.md). Confirmar versión del benchmark, costo de transform, estabilidad temporal/muestreo y decisiones de dominio. No preguntar como ambiguo lo que el código ya aclara: muestra sin target, scaler con train, orden antes de features y reutilización del imputador.

Estado: candidato estudiado y preguntas preparadas. Sin implementación en src, entrenamiento nuevo ni activación. La estrategia final y el conjunto de flags quedan pendientes de definición del grupo.

## Continuidad acordada después de la revisión

Tomás definió que un fallo de imputación genera warning y el pipeline termina por la ruta sin imputar. Se conserva el MAIN baseline completo para esa ruta. Ver [contrato del nodo03B](NODO_03B_IMPUTACION.md). No activar fallback mezclando artefactos del candidato con su baseline.
