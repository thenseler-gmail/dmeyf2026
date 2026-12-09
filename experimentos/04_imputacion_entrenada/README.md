# Entrenamiento con imputación e indicadores

Pedido de Tomás del 4/12: comparar entrenando con datos imputados y marcas, y reproducir el resultado de Missings. Ensayo separado, sin activar releases ni modificar campañas o dashboards.

Primero se reproduce Exp2 E0 frente a E5 con selección publicada congelada. Los $5,17 M publicados corresponden a diferencia de **promedio por semilla**; la diferencia del **ensamble** es $9,9 M. Ambos resultados son de octubre de 2019, no mejoras demostradas en varios meses. No se ajustará la configuración para alcanzar esos importes.

La referencia se fija a commit `7f499d3768bb76f10685d40d1a4b5e6053077e79`; configuración, selección, código necesario y resultados agregados están en `referencias/missings_exp2_7f499d3/`, con procedencia y huellas locales. Se preservaron los bytes originales mediante `.gitattributes`: las ocho piezas con huella declarada coinciden con el manifiesto del autor y el runner vuelve a verificarlas antes de ejecutar.

Retomada el 8/12 desde la tarjeta de Trello: la prueba del 3/12 mantuvo los pesos de MAIN entrenados sin imputación y dejó los indicadores fuera de su esquema. No evaluó entrenamiento imputado con indicadores; su resultado negativo no descarta E5. Este ensayo E0/E5 está preparado, pero todavía no se entrenó ni se obtuvo una mejora propia.

Contrato congelado en `protocolo.json`: train marzo–agosto, test octubre, 30 semillas comunes, 361 árboles, 4.352 contactos, target binario BAJA+1/+2 sin peso3, ganancia solo BAJA+2. Enero/febrero y septiembre aportan historia; noviembre/diciembre permiten etiquetar octubre. Imputador ajustado exclusivamente con train (60k filas, 10 rondas, 25 vecinas, semilla100003), aplicado tanto a train como a test e historia antes de las features. No se repite Optuna: se reutiliza la selección de E0 publicada antes del test.

Las 1.500 features incluyen los 150 indicadores originales de ausencia y sus lags/deltas, en **ambos** métodos. E5 aprende de esos indicadores y los valores imputados. Se guardan además marcas `__imputado` de reemplazo efectivo en archivos diagnósticos separados: incorporarlas como features adicionales cambiaría el experimento original. Faltante original y reemplazo efectivo no se confunden.

Para reproducir se preservan los lags numéricos por desplazamiento de filas del repo ajeno; los indicadores usan calendario exacto. Esta diferencia se declara y no se adopta silenciosamente en MAIN. El esquema MAIN actual tiene 1.653 features y peso3; adaptar esta estrategia a MAIN será una comparación posterior, no se presentará esta reproducción como resultado de MAIN.

El runner verifica identidad de entrada, recursos, versiones, particiones, columnas y semilleros. Guarda pesos y predicciones privados por semilla con hashes, permite reanudar solo una identidad idéntica y exporta diferencias contra los resultados publicados. Un resultado diferente se informa como tal. No se usa 2020 para seleccionar ni reentrenar.

Entorno aislado: dependencias de la referencia, sin instalar sobre el runtime validado. Sus versiones previstas no certifican las que efectivamente usaron E0–E6; una divergencia de entorno limita la reproducción exacta. Modelos, paneles, IDs y scores quedan en `runs/` o directorio privado de nube, fuera de Git.
