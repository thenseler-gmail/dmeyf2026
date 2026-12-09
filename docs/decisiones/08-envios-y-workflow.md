# Decisiones de envío, imputación y ejecutor

2026-12-01. Fuente: pedidos explícitos de Tomás. Validación del grupo/docentes pendiente.

| ID | Decisión | Motivo/estado |
| --- | --- | --- |
| 08-01 | Nodo separado para convertir scores en enviar | Permite cambiar políticas/versiones sin tocar entrenamiento; pedido de Tomás |
| 08-02 | Usar provisionalmente top4500 del MAIN, desempate por cliente | Reutilización de MAIN para el ensayo. Regla final sin cupo sigue pendiente; no heredar3750 de Clara |
| IMP-01 | Método de imputación pendiente; conservar faltantes y registrar0cambios | Respuesta explícita de Tomás; no introducir incompatibilidad con modelos entrenados |
| WF-01 | Dos modelos en un recorrido; MAIN oficial, BASE_EQ comparación | Pedido de Tomás; BASE_EQ target/pesos pendientes se exponen, no se inventan |
| WF-02 | Inferencia paralela acotada, coordinador único para escrituras | Leer DuckDB concurrentemente sin múltiples writers ni locks anidados; medir duración real |
| WF-03 | CSV+dosHTML+recibo con hashes+ready y publicación del ensayo | Hacer revisión concreta de entregables; no garantiza transacción filesystem/BD |
| WF-04 | Watcher de CSV completos, .part→rename y mes inicial de producción | Ejecución desatendida y separación de bootstrap; systemd supervisa errores/reinicios |

El ensayo no valida rentabilidad/calibración ni imputa datos. El estado producción de la política y del recorrido completo permanece no aprobado. Los costos y umbrales finales no se eligen con2020.

## WF-05 — Presupuesto mensual y ejecución SQL

El presupuesto900s incluye todos los pasos y debe dejar margen para futuras imputaciones. Tras detectar alto consumo de ventanas sobre filas anchas, se versionó optimización012:rankings estrechos y joins porcliente. No cambia estrategias/features/modelos. Se validó paridad exacta antes de probarla con volumen real. Los dos primeros intentos se detuvieron por guardia de recursos y no acreditan SLA. Más VM/disco queda como alternativa si la medición completa no alcanza; no se escaló hardware automáticamente.

## 08-DYN-01 — Diseño de envíos dinámicos retomado (9/12/2026)

Origen: Tomás pidió actualizar la principal y trabajar la cantidad de envíos; propuso una regresión que use población y BAJA+1/+2 estimadas. La política vigente sigue siendo top 4.500 provisional. No se cambió su configuración ni se eligió un método definitivo.

Alternativas para discutir: proporción de clientes como control dinámico sencillo; regla individual de ganancia esperada usando P(BAJA+2) calibrada; estimación suavizada de ganancia marginal por bandas de ranking; regresión mensual de cantidad usando población y conteos estimados fuera de entrenamiento. La regresión mensual tiene pocas observaciones independientes en 2019; muchos clientes no equivalen a muchos meses. BAJA+1 puede aportar contexto, pero la función económica actual remunera BAJA+2, no ambas clases por igual.

Revisado experimento17: Platt con umbral2,5% ya se ensayó y reportó −7,99M/mes en su evaluación cruzada limpio/roto; varios pares usan meses posteriores para calibrar anteriores y no representan operación causal. Solo agosto→octubre fue el par temporal fiel, con diferencia ponderada−0,84M. Conservar ese antecedente sin presentarlo como descarte de toda política dinámica ni como validación temporal extensa.

Contrato de evaluación propuesto: mantener el mismo MAIN/predicciones entre políticas, seleccionar usando solo2019, calibrar/ajustar únicamente con etiquetas maduras disponibles al decidir y validar hacia adelante con retraso t−2. Si se estima una regresión de K, sus entradas históricas deben ser estimaciones fuera de entrenamiento, no bajas reales del mes sustituidas por estimaciones al aplicar. Los máximos retrospectivos de ganancia son solo techo diagnóstico, no una política ejecutable. Incluir cantidad de envíos, ganancia, variabilidad y comportamiento ante datos deteriorados. Los scores nativos ponderados no se usan directamente como probabilidades de BAJA+2.

Estado técnico: propuestas de contrato, sin implementación, entrenamiento, VM ni despliegue. Validación de docentes/equipo pendiente. 08-02 continúa como política provisional hasta elegir y validar una sustitución explícita.

## 08-DYN-02 — Auditoría para no repetir experimentos (9/12/2026)

Se revisaron README, código y JSON agregados de las etapas13,17,18, además del informe técnico de la principal30999f3. Resultados reportados, no reproducidos en esta revisión: etapa17 Platt(logit MAIN) y umbralBAJA+2>2,5%, cantidad variable,−7,99M/mes; etapa18 segundo modeloBAJA+2vsBAJA+1 con combinación analítica y4500 fijos,−0,46M/mes; etapa13 promedio50/50 de posiciones de MAIN ycontrol_sin90,4500fijos,−0,27M/mes. Las cifras ponderan75%escenario roto/25%limpio enAgo–Oct2019. Solo17 cambia cantidad. Su único par fielt−2 (Ago→Oct) dio−0,84M ponderado; no presentarparescruzadosconcalibraciónfutura como backtest operativo. Los resultados17/18/13 usan la etapa12, anterior a posteriores cambios de guardia.

No se encontró documentada una regresión de cantidad mensual basada en población y conteos estimados, una política de porcentaje de población ni un porcentaje actualizado con curvas históricas maduras. Son propuestas por validar, no afirmación sobre todo trabajo del equipo fuera de la principal. La calibración multimes o por bandas sería una variante de la familia17: no presentarla como método completamente distinto ni asumir que agrupar rankings resuelve por sí mismo transferencia de riesgo entre meses.

Propuesta de primera comparación:4500control,porcentaje de población y porcentaje actualizado con curvas pasadas(t−2), manteniendo el ranking MAIN vigente. Regresión de fracción o cantidad como variante posterior, muy regularizada por pocos meses disponibles. Definir cómo suavizar curvas/mesetas y congelar criterio antes de evaluar; nunca usar máximo del mes evaluado para decidir sus envíos. Confirmar identidad de scores con MAIN vigente antes de reutilizarlos; los controles nativos20semillas del ensayoRidge no equivalen automáticamente al refrescomensual4meses/3semillas.

Estado: auditoría y propuestas, sin nuevo ensayo, cambios de política, entrenamiento o VM. Selección final de alternativas con Tomás pendiente; validación externa pendiente.

## 08-DYN-03 — Comparación solicitada con MAIN vigente (9/12/2026)

Tomás pidió probar porcentaje fijo, porcentaje adaptativo histórico, regresión mensual y experimento17 con el pipeline actual, contra4500. DAG, entradas/salidas y restricciones en [protocolo](../ENSAYO_ENVIOS_DINAMICOS_2019.md). Primero inventariar scores compatibles con refresco4meses/3semillas/451árboles y guardia actual; congelar las especificaciones pendientes antes de entrenar. Platt original usa t−2 y umbral2,5%; ningún par con futuro. No usar2020 ni promover políticas por este pedido. Estado: diseño, sin corrida nueva; validación externa pendiente.

## 08-DYN-04 — Replicar validaciones del equipo

Tomás pidió realizar las mismas validaciones que sustentaron la conclusión del equipo. Incorporadas al protocolo: bancoAgoOct2019limpio/roto,control4500recalculado,feedbackindependiente,Plattoriginal/controlpuesto4501,6paresdiagnósticospor escenario,parcausalAgoOct,bootstraporiginal,peso75/25,criteriohistóricodeltamediamayor0. Diferenciar réplica cruzada de evaluación operativa hasta t−2; no exigir igualdad de ganancias actuales con etapa12. Sin corrida nueva ni resultados atribuibles. Validación externa pendiente.

## 08-DYN-05 — Aprendizaje2019 y evaluación2020 autorizados

Tomás pidió ejecutar, ampliar meses y aclaró expresamente fijar reglas2019 manteniendo refresco mensual MAIN hasta t−2. Protocolo actualizado: bancoJunOct2019,5meses,dosescenarios;2020enero–abrilconganancia,mayo/juniosinlabelmadura. Grilla de porcentajes fija0,5–8%paso0,05pp,adaptativoúltimos3mesesmaduros,Ridgealpha10con3entradas/3filas2019exploratorias,Plattoriginal y réplicadiagnóstica17. Contratos/limitaciones en docs/ENSAYO_ENVIOS_DINAMICOS_2019.md. Implementación experimental en tools/run_send_policy_bank.py y tools/evaluate_send_policies.py;201unitariaslocalesOK y3invariantesincluidas. Servicio tp3-send-policies-20261209 iniciado en VM; primer estado confirmadoRUNNING/duckdb_tests,unitcloudOK. Sin políticas activadas, sin merge/push. Validación externa pendiente.

## Recuperación de envíos — 9/12/2026

Consulta de Tomás detectó servicio inicial detenido: unit_tests0, duckdb_tests0 (170pruebas,4omitidas,1567s),corrupt_csv0; clean_prepare falló antes de entrenar. Causa: adaptador del banco solo retiraba máscaras util.f32, dejando la máscara derivada greatest(Master_fultimo_cierre,Visa_fultimo_cierre) de julio al ampliar JunOct. Corregido exclusivamente experimentos/01_banco_2019/03_banco.py con reconocimiento explícito y comprobación de ambas dependencias contra plan; prueba de regresión local4/4OK. No se modificó SQL/productivo/modelo.

Runner admite --validated-from únicamente para fallo inicial clean_prepare sin meses completados, exige core src/config con hashes idénticos y pasos previos aprobados; verifica hashes de CSV rotos antes de reutilizar. Corrida inicial y logs preservados. Nuevo root /home/tomas_henseler/tp3_send_policies_20261209_v2, servicio tp3-send-policies-20261209-v2 activo/running. Estado comprobado RUNNING/clean_prepare: unitarias nuevas0, superó retirada de16máscaras y llegó a5/5Historia. Aún sin entrenamiento ni ganancias. Revisar servicioV2 en próximos controles; no usar el servicio anterior como actual.

## Banco2019 cerrado y continuación2020 — 9/12/2026

Consulta de avance detectó v2FAILED/freeze_2019.10/10meses2019 completos,REFRESHEDsinfallos; etapafreeze escribióRESULT.json y ambosFROZEN2019 pero falló únicamente el printfinal: json.dumps recibió flush=True por error. Corregido a print(json.dumps(...),flush=True). Compilación y4pruebasdeinvariantesOK. Entrenamientos intactos, no repetir.

Continuación inspeccionada tools/resume_send_policy_holdout.py: exige fallofreeze,10meses correctos,src/config con hashes idénticos; preservaFREEZE_FAILED_STATE_PRESERVED.json y congela hashesFROZEN_2019_SHA256.json; revalida2019 sin cambiar coeficientes. Servicio vigente tp3-send-policies-holdout-20261209, raíz conserva tp3_send_policies_20261209_v2. Estado verificado active/running,RUNNING/holdout_prepare; freeze_2019_rechecked terminó EVALUATED sin error, ahora prepara BD2020.30GiB libres enúltimocontrol. No hay resultados2020 todavía. Código/configoperativos sin cambios ni publicación. Actualizar estimaciones con preparación2020 y no afirmar experimento completo.

## Cierre verificado de envíos y gráficos — 9/12/2026

16/16meses completados, todosREFRESHED;2020tiempos696.191–728.984s. No confundir con ensayo limpio de examen (banco sinQuarto,auxiliarinfraestructura). Reglas/coeficientes2019congeladoscomprobados porSHAantesdespués,48controlesagregadosindependientesOK. Resultadosenero–abril:control625.900M. Diferenciasacumuladaslimpio/roto(historia2019):fijo+4.8125/−13.530M;adaptativo+7.3425/+6.655M;regresión−12.815/−41.6075M;Platt17−72.6825/−84.260M. Adaptativomejora1.835625/1.663750Mpromediomensual,IC95incluyencero. No afirmargananciarobusta ni adoptar. Amboshistorias usan idénticosclientes/scores2020,noescenarios2020separados. Regresiónsolo3filas2019.

Respaldoignoradolocal runs/send_policies_20261209/final_summary.tar.gz SHA256cc846807176e0162addcb6655d3db6f472a9e9e30fed617484fdc884e383ddba verificado. RESULT.json descargado;modelos/BDprivadosremotosconservados. VMTERMINATEDconfirmadoAPItrasapagadoautorizadoalcierre. Reporte docs/RESULTADO_ENVIOS_20261209.md;gráficosmensual/acumulado/deltayCSV docs/evidencia/envios_20261209, generadortools/plot_send_policy_results.py. Se aclaró aTomás6.66–7.34Msonacumulados4meses,no pormes. Sin publicación/merge/cambio4500. Pendiente ensayoexamen/dashboards/oral sigueenplanificaciónsolamente.

## 08-DYN-06 — Implementación en rama porcentaje-adaptativo

Origen: Tomás pidió implementar la mejora en una rama y después autorizó push sin merge. Contrato: últimos3mesesmaduros,t−2,grilla/economía del ensayo y curva inicial2019limpia, resoluciónmensualinmutableantesdeprovisorio. Alternativa queda4500; fallback4500sin historia/cobertura. Motivo: implementar candidato que ganó7.3425Mexploratorios sin declarar mejora concluyente. Alternativas:seguir4500,reemplazoporfijo,regresión,Platt;historial08-DYN01–05conservado. [Contrato y pruebas](../POLITICA_PORCENTAJE_ADAPTATIVO.md). Estado técnico: código local y reproducción exacta4/4meses;no entrenamiento nuevo ni despliegue. Validación externa pendiente. Publicación autorizada por Tomás; no implica aprobación del equipo/docentes.
