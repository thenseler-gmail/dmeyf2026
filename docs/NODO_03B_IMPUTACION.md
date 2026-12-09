# Nodo 03B — Imputación y continuidad

Contrato acordado con Tomás el 1/12/2026. Estado: implementación opcional en src y pruebas en curso; el workflow vigente sigue conservando faltantes. Ver ENSAYO_RIDGE_2019.md. No se ha entrenado/activado un nuevo MAIN de producción.

## Responsabilidad y ubicación

Ingesta de raw original → limpieza/máscaras MAIN → indicadores de faltantes → imputación de variables base → features SQL por mes calendario → validación → scoring. Raw se conserva. Los flags se calculan antes de rellenar; ausencia de fila histórica sigue siendo ausencia, no una observación imputada.

## Ajuste y aplicación

- `fit`: operación offline al preparar un release. Aprende escalador e imputador con las filas de entrenamiento permitidas de 2019. En validación temporal se ajusta por partición, sin datos del mes evaluado.
- `transform`: operación mensual que carga los artefactos congelados y no aprende parámetros nuevos. Trata coherentemente mes actual e historia empleada por las features.
- Release candidato agrupa contrato de datos/features, escalador, imputador y modelos MAIN entrenados con ese tratamiento. Artefactos entrenados fuera de Git.

## Fallo de imputación: WARNING y fallback

**Decisión explícita de Tomás: la falla de imputación no debe bloquear la corrida mensual.** La propuesta anterior del asistente de detener el pipeline queda sustituida.

| Ruta | Datos/features | Modelo |
|---|---|---|
| Imputación exitosa | Datos imputados; esquema de features e indicadores versionado | MAIN de la versión seleccionada |
| Imputación fallida o artefacto inutilizable | Datos con faltantes; mismas columnas, orden y contrato de indicadores | El mismo MAIN, con los mismos pesos |

Aclaración posterior de Tomás: la ruta mensual utiliza el mismo MAIN con o sin imputación; no cambia de modelo al fallar el imputador. La propuesta previa del asistente de seleccionar automáticamente el baseline era una alternativa adicional, no una obligación técnica, y queda sustituida.

El esquema debe ser idéntico: columnas, orden, tipos e indicadores presentes en ambos casos. LightGBM admite NaN de forma nativa con su configuración correspondiente. Eso permite ejecutar los mismos pesos, pero no demuestra que el desempeño sea equivalente: el candidato entrenado con datos imputados debe evaluarse también sin imputación sobre particiones de 2019 antes de activarlo.

El baseline actual se conserva para comparación experimental y reversión deliberada de un release, separado del fallback de imputación. Referencia técnica: https://lightgbm.readthedocs.io/en/v4.7.0/Advanced-Topics.html#missing-value-handle

Ante fallo de carga, integridad/compatibilidad, transform o validación de su salida:

1. Descartar el staging de la transformación incompleta; no reutilizar valores parcialmente imputados ni modificar raw.
2. Registrar evento de nodo 03B con severidad WARNING, causa sanitizada y el código `IMPUTATION_SKIPPED_FALLBACK_NATIVE`.
3. Construir la matriz sin imputación desde los originales para la ventana histórica correspondiente, con el mismo esquema requerido por MAIN. No mezclar una transformación parcial con filas originales. Ejecutar el mismo release y sus pesos.
4. Continuar con validación, scoring, persistencia, estrategia de envío, marketing y dashboards. La alternativa BASE_EQ mantiene su ruta.
5. Registrar qué modelo se usó efectivamente. La campaña oficial sigue teniendo una recomendación por cliente.

El fallback corresponde a la imputación. Las validaciones existentes de entrada, cobertura, scores y publicación mantienen sus contratos; no convertir resultados inválidos en válidos mediante un warning.

## Observabilidad

Persistir en el historial de calidad existente y en reporte JSON:

- Mes, intento, operación (`fit` o `transform`), estado y duración.
- `imputation_applied`, `fallback_used`, identificador de política y causa/código de warning.
- Release/plan candidato intentado y release/plan efectivo (el mismo modelo en ambas rutas).
- En éxito, filas/columnas/valores imputados y proporciones agregadas; sin clientes ni valores individuales en logs de dashboard.

El dashboard DS debe mostrar el warning y la ruta efectiva. Negocio debe poder identificar la estrategia realmente aplicada. Persistir el metadato también con los scores/recibo, para que cambiar la configuración futura no reescriba la historia. Si la corrida completa usando el fallback, el resultado se presenta como terminado con warnings, no como imputación exitosa.

## Pruebas requeridas antes de activar

- Artefacto de imputación faltante, alterado o incompatible → warning + matriz sin imputar + el mismo MAIN + entregables válidos.
- Excepción de transform y resultado inválido → descartar transformación parcial y preservar raw.
- Éxito → candidato/flags/receta correctos y cero fallback.
- Fallback reproduce la aplicación de los mismos pesos sobre una matriz sin imputar del mismo contrato; validar cobertura y valores finitos. Medir también su calidad fuera de entrenamiento, sin exigir igualdad con otro modelo baseline.
- Calidad/recibo indican ruta y release efectivos; reintentos no duplican publicaciones.

Los flags no desaparecen si falla la imputación: `x_faltante_original` mantiene el estado original y `x_imputado=0` indica que no hubo reemplazo efectivo. Los lags se construyen según mes calendario; ausencia de fila histórica conserva NULL. Diferenciar estos significados si el diseño utiliza un solo tipo de indicador.

El MAIN actual permanece disponible como referencia. Entrenamiento nuevo, flags definitivos, integración del fallback y ensayo en nube quedan como próximos pasos; no se ejecutaron al registrar este contrato.

## Alcance confirmado del primer ensayo

Tomás eligió comparar solo los mismos pesos con/sin imputación y aprobó validación2019. Los flags se guardan para diagnóstico, sin agregarlos al modelo actual de1653columnas. El fit de MAIN temporal se requiere únicamente para tener validación fuera de entrenamiento; no cambia entre tratamientos. [Protocolo y ejecución](ENSAYO_RIDGE_2019.md).


Actualizaci?n 3/12/2026: [ensayo Ridge finalizado](RESULTADO_RIDGE_2019.md). La macro opcional usa DOUBLE en c?lculos intermedios, conservando el contrato final del release. Instalar la versi?n corregida del paquete antes de usar la ruta imputada. La configuraci?n productiva sigue sin imputaci?n: esta prueba con los mismos pesos no mostr? mejora. No hace falta reentrenar para instalar esta correcci?n.

## Ensayo de reentrenamiento autorizado8/12/2026

Tomás confirmó comparar directamente MAINnativo y MAINreentrenado con recetaBayesianRidge delgrupo. El experimento03/12 conserva su alcancehistórico, pero noes la comparaciónprincipal nueva. [Contrato delnuevoensayo](ENSAYO_MAIN_RIDGE_ENTRENADO.md): candidato2413features (MAIN1653+760indicadoresoriginalesactual/lag1/lag2/delta1/delta2),152basesMAIN,fitofflineporfold2019,control20semillas y40modeloscandidatos. Se evalúa también fallbacksinimputar usando mismocandidato/flags. EstoNOactiva elrelease ni integra todavía flags enworkflow/refrescomensual.
