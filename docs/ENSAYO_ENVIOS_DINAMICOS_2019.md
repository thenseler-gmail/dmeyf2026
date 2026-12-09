# Comparación de políticas de envíos con MAIN vigente

9/12/2026. Origen: Tomás pidió probar las tres alternativas discutidas y el experimento 17 con el pipeline actual. Autorización para el experimento; no implica promoción ni publicación. Diseño previo a implementación, conforme a AGENTS.md. Validación externa pendiente.

## DAG y contratos

Identificar datos y versiones → generar/verificar scores MAIN fuera de entrenamiento → construir historia madura de políticas → decidir cantidades sin etiquetas del mes → evaluar contra top4500 → consolidar resultados.

Todas las políticas comparten exactamente los scores, población y desempate del MAIN vigente. Referencia: tp3-pipeline 30999f3, config/e2e_trial.json: refresco de cuatro meses hasta t−2, tres semillas, 451 árboles, guardia y controles de clase actuales. Registrar exclusiones, fallbacks y versión real de cada modelo; no reemplazar esta receta por el control de veinte semillas del ensayo Ridge.

Entradas: mes, cliente, score, escenario, manifiesto de modelo y features, población; etiquetas en un circuito separado con mes de disponibilidad. Toda curva histórica empleada para aprender una política debe proceder de predicciones fuera de entrenamiento. Solo 2019 para diseño/selección; no usar 2020.

Salida por mes/política/escenario: cantidad, fracción, ganancia, diferencia pareada frente a4500, BAJA+2 captadas, parámetros, meses usados, tiempos, fallbacks y hashes. Las etiquetas actuales intervienen únicamente después de guardar la decisión.

## Brazos solicitados

| Brazo | Regla | Pendiente de congelar antes de evaluar |
| --- | --- | --- |
| Control | Top4500 | Ninguno |
| Porcentaje fijo | K=floor(r·N), r aprendido en un período inicial y luego congelado | Período inicial y criterio de selección de r |
| Porcentaje adaptativo | K=floor(r_t·N), r_t actualizado con curvas históricas disponibles hasta t−2 | Suavizado, agregación de curvas y criterio de meseta |
| Regresión mensual | Predecir fracción de envíos usando población y conteos BAJA+1/+2 estimados; ajustar con meses maduros | Estimador de conteos fuera de entrenamiento, regularización, mínimo de meses y límites |
| Experimento17 actual | Platt sin regularización sobre logit(score), BAJA+2 contra resto, enviar si p>0,025 | Manejo explícito de fallos de ajuste |

Para la evaluación operativa del brazo17, utilizar el mes t−2 para calibrar t y conservar el ajuste original; no mezclarlo con una variante multimes. No calibrar desde un mes futuro hacia uno pasado en esa evaluación. El bloque de réplica histórica descrito debajo conserva los pares cruzados originales exclusivamente como diagnóstico. La regresión mensual es una prueba distinta de reordenar BAJA+1 (etapa18). No usar bajas reales del mes como entradas sustituidas por estimaciones al aplicar.

Los meses insuficientes para aprender un brazo se informan como no evaluables, sin inventar entrenamiento ni contar un fallback4500 como resultado de ese brazo. Comparación principal en meses comunes; cobertura y arranque separados. Los máximos retrospectivos de ganancia son diagnósticos, nunca decisiones del mes evaluado.

Informar limpio y deteriorado por separado; cualquier combinación75/25 debe identificarse como escenario supuesto. Ganancia mensual/acumulada, cantidades y estabilidad son resultados principales. Pocos meses limitan la inferencia; no presentar bootstrap de clientes como evidencia de estabilidad entre meses.

## Estado y siguiente paso

Diseño registrado, sin implementación ni ejecución nueva. Primero inventariar scores y datos compatibles con MAIN vigente; luego congelar período común, métodos de porcentaje/regresión y costo de generar faltantes antes de entrenar o encender la VM. El brazo de regresión puede requerir mayor historia que los otros. La política operativa continúa top4500.

## Punto 1 — Inventario local verificado (9/12/2026)

- Inspeccionados archivos privados en runs/, artifacts/ y data/, los manifiestos disponibles y seis bases DuckDB locales mediante conexiones de solo lectura. No se imprimieron datos individuales.
- Los scores de mayo–octubre2019 conservados del ensayo Ridge pertenecen al control nativo de20semillas y a candidatos imputados. Los manifiestos de mayo–agosto declaran entrenamiento expansivo desde marzo, sin contrato refresh. No se admiten como equivalentes al MAIN actual; incluso agosto, con cuatro meses de entrenamiento, conserva20semillas y falta demostrar igualdad de features/guardia.
- La reproducción contiene seis reportes202001–202006: enero/febrero usan20modelos; marzo–junio3. Las bases locales con scores tienen lotes2020, no2019. No usar estos meses para elegir la política.
- La etapa26 documenta resultados del banco limpio/roto de agosto–octubre2019 con guardia de antigüedad2, pero localmente solo están código y agregados. No está runs/fuente_main ni una base/parquet del banco2019. Esa documentación no prueba disponibilidad de predicciones individuales ni equivalencia completa con30999f3.
- Conclusión: ningún conjunto local de scores2019 quedó certificado para evaluar las cinco políticas sobre MAIN vigente. Conservar los artefactos existentes. Falta inventario de archivos de la VM apagada; no se encendió ni se consultó su filesystem en este avance. No puede afirmarse todavía que se necesite reentrenar todo, ni estimarse duración.
- Siguiente punto: recuperar/verificar fuentes2019 y artefactos remotos, determinar cobertura causal y solo entonces congelar meses y generación de faltantes. Para evaluar t, el brazo17 exige al menos un score anterior con etiquetas maduras; la regresión requiere historia adicional.

### Cierre de inventario remoto y semillas

Tomás confirmó tres semillas, descartando la propuesta intermedia de diez: coincide con el refresco vigente. Se consultó GCP y se encendió la VM existente exclusivamente para inventario de lectura. Disco raíz193GiB,151GiB usados,43GiB libres. Localizadas fuentes base_2019.parquet y filas.npz en los directorios de los experimentos anteriores ya utilizados para el ensayo Ridge. Su existencia no certifica todavía las huellas ni compatibilidad del nuevo banco.

La búsqueda acotada a /home/tomas_henseler (profundidad6 para directorios de bancos y7 para fuentes/BD) encontró código de etapas01/26 pero ningún runtime banco2019/antigüedad ni fuente_main. Los runtime TP3 encontrados corresponden a ensayos2020; los scores Ridge conservados no equivalen al MAIN vigente. No se afirma ausencia absoluta fuera de ese alcance. No se encontró un banco reutilizable certificado: planificar generación nueva de scores2019, una sola vez por mes/escenario para las cinco políticas. No hubo entrenamiento, instalación ni borrado. Solicitado apagado al cerrar inventario; verificar estado API antes de declararlo completado.

## Validaciones del equipo solicitadas por Tomás

Pedido explícito posterior: realizar las mismas validaciones con las que el equipo llegó a su conclusión. Referencia revisada: README y código de17_envios_calibrados, evaluar_banco.py y banco2019. Se conserva el experimento de cinco políticas; se incorpora el siguiente bloque de réplica.

1. Banco real agosto–octubre2019, escenarios limpio y roto de la etapa04, guardia vigente y tres semillas por refresco. Preservar las adaptaciones de borde2018 y de máscaras de meses nuevos del banco, registradas como tales. Comprobar que ningún fallback se presente como refresco correcto y registrar entrenamiento/tiempos.
2. Recalcular ganancia oficial desde scores, decisiones y etiquetas: identidad exacta con el control4500 publicado por NUESTRA corrida. Las ganancias históricas de etapa12 son antecedente, no valores que deba igualar una versión actualizada del pipeline.
3. Cotejar feedback_labels del pipeline contra clase independiente del banco, cubriendo identidad/población además de BAJA+2. Replicar al menos el control original de agosto.
4. Platt original: Newton, sin regularización,100iteraciones,tolerancia1e-10,logit recortado a[1e-12,1−1e-12],umbral estricto p>0,025. Verificar pendiente positiva y convergencia. Forzando umbral en la probabilidad del puesto4501 debe recuperarse exactamente la campaña4500. Si hay empates que impiden igualdad con umbral estricto, registrar fallo del control y el desempate; no modificar silenciosamente el método.
5. Réplica diagnóstica: seis pares ordenados entre agosto/septiembre/octubre por escenario, promedio de los dos calibradores ajenos por mes y promedio mensual. Reportar diferencias pareadas y combinación75%roto/25%limpio. Los pares que usan futuro no forman parte del backtest operativo.
6. Reportar por separado agosto→octubre, que respeta t−2; incluir envíos, BAJA+2 observadas y esperadas, error de calibración, tiempos y techo retrospectivo no ejecutable.
7. Reutilizar bootstrap pareado y parámetros del evaluador original; IC95 mediante percentiles2,5/97,5. Aplicar también a las diferencias de las otras políticas sobre meses comunes. El intervalo de clientes no representa incertidumbre entre meses.
8. Registrar criterio histórico del equipo: diferencia media ponderada positiva; no sustituirlo por exigencia de significancia que ellos no impusieron. Informar ese veredicto por separado de la recomendación operativa basada en evaluación temporal. No promover automáticamente ningún brazo.

Estado: validaciones especificadas contra las fuentes; todavía no ejecutadas sobre nuevos scores. La réplica17 de tres meses no alcanza por sí sola para entrenar y validar una regresión mensual; ese brazo conserva su requisito de historia adicional.

## Protocolo de ejecución fijado antes de resultados — 9/12/2026

Tomás autorizó implementar/ejecutar y amplió el pedido: aprender reglas con2019 y evaluar2020. Aclaración explícita: mantener refresco mensual del MAIN hasta t−2; no congelar MAIN. Tres semillas,451árboles,ventana4meses y controles de clase/guardia actuales. Código experimental aislado en tools/run_send_policy_bank.py y tools/evaluate_send_policies.py; no cambia campaña operativa.

- Banco de aprendizaje: junio–octubre2019 (cinco meses), limpio/roto. Junio es el primer mes con cuatro meses calendario de entrenamiento dentro de2019 (enero–abril); permite historia de calibración para agosto. Usar banco original con borde de features antes de2019, máscaras retiradas de meses nuevos y roturas etapa04 sin alterar semilla/importancias. A diferencia del banco del equipo que arranca en agosto, julio se procesa como mes nuevo: su guardia y sus efectos de historia se miden dentro del recorrido. No atribuir equivalencia byte a byte con el historial bootstrap de la etapa26.
- Holdout: archivos enero–junio2020, ganancias enero–abril con etiquetas maduras. No convertir mayo/junio sin etiqueta en ganancia cero. El refresco MAIN sí puede usar etiquetas2020 maduras; esto fue autorizado explícitamente. Reutilizar tres miembros verificados del release estático2019 para fallback; se declara diferencia frente al fallback de20 del ensayo anterior.
- Porcentaje fijo: grilla0,5%–8%,paso0,05puntosporcentuales; maximiza ganancia mensual media sobre2019, empate hacia menor fracción. Se congela antes de evaluar2020.
- Porcentaje adaptativo: misma grilla/objetivo, últimos tres meses con predicciones fuera de entrenamiento y etiquetas maduras hasta t−2. Regla congelada con2019, actualización automática de historia permitida sin escoger variantes mirando2020.
- Regresión: Ridge lineal con intercepto, estandarización de tres entradas (N/130000, BAJA+1 estimadas/N y BAJA+2 estimadas/N),alpha10fijo,fracción limitada a0,5%–8%. Target histórico: mejor fracción de la misma grilla por mes de2019. Los conteos de cada fila se estiman con Platt por clase ajustado solo en meses anteriores hasta t−2, sobre scores fuera de entrenamiento. Junio/julio carecen de calibradores maduros; filas ajustables agosto–octubre: tres observaciones mensuales, marcar exploratorio y fuerte limitación. Coeficientes congelados2019; estimaciones actuales usan calibradores disponibles hasta t−2. No afirmar que tres meses permitan una regresión robusta.
- Etapa17 causal: Platt original del último mes con scores/etiquetas maduras, umbral2,5%; réplica diagnóstica de seis paresAgoOct por escenario separada. Conteos de la regresión usan Platt agrupado de historia madura, no presentar esto como cambio a etapa17.
- Contrato compartido de campañas: score descendente/cliente ascendente, idénticos scores entre las cinco políticas. Comparación auxiliar del workflow solo para satisfacer su contrato de dos estrategias: subconjunto de una semilla del fallback estático, etiquetado bank_infrastructure, no candidato ni resultado científico.
- Primero guardar parámetros2019; luego preparar/evaluar2020. Reportar versiones, huellas, fallbacks, cobertura, pocas observaciones y todos los resultados. Conservar ambos bancos2019 para bootstrap original; no reclamar que calibradores aprendidos en limpio/roto representen dos escenarios observados distintos en2020: ese holdout es la misma secuencia real.

Verificación local inicial: tres pruebas de invariantes (desempate, madurez de entradas de regresión, historia insuficiente) y compilaciónPython aprobadas. Pruebas completas y ejecución real pendientes al fijar esta sección. Validación de equipo/docentes pendiente; sin adopción ni push.
