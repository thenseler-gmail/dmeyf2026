# Decisiones del nodo06 — revisión inicial

Fecha: 2026-11-30. Ninguna elección de modelo activa ni aceptación externa.

| ID | Decisión/propuesta y motivo | Alternativa | Origen/estado |
| --- | --- | --- | --- |
| 06-01 | Revisar último MAIN además de Clara con commit/fingerprints y artefactos reales | Usar README antiguo o asumir que todos los PAQ son el mismo modelo | Pedido de Tomás; revisión completada |
| 06-02 | Distinguir candidato/configuración de modelo exportado; inventario review-only, todos enabled=false | Copiar parámetros o predicciones .npy y declararlos modelo operativo | Propuesta técnica; sin activación |
| 06-03 | Exigir receta, target/pesos, orden de columnas, historia y política de enviar por estrategia | Validar solo cantidad de features o importar K anterior | Contrato propuesto; implementación pendiente |
| 06-04 | Conservar BASE_EQ como candidato de control compatible y MAIN27 como candidato del último trabajo; documentar rutas BASE_EQ+RED o MAIN+control | Elegir un principal automáticamente sin resolver recetas/artefactos/política | Recomendación técnica; decisión equipo/Tomás pendiente |

No se modifica Clara ni TP_Experimentos, no se publican pesos/datos ni se inicia entrenamiento/cloud. Validación de docentes/equipo pendiente. [Revisión y evidencias](../REVISION_CANDIDATOS_SCORING.md).

## Entrenamiento offline autorizado — 2026-11-30

La prohibición de adelantar entrenamiento/cloud del estado inicial queda sustituida para esta corrida por el pedido explícito de Tomás: entrenar una vez con 2019, guardar y correr en nube. No constituye aprobación externa del equipo/docentes.

| ID | Decisión y motivo | Alternativa | Origen/estado |
| --- | --- | --- | --- |
| 06-06 | Entrenar MAIN27 una vez sobre 201903–201910; 20 semillas, 451 árboles y parámetros originales. 201901–201912 solo como fuente histórica/etiquetas | Reentrenar mensualmente o elegir parámetros con 2020 | Pedido de Tomás; corrida cloud iniciada, finalización pendiente |
| 06-07 | Reutilizar bloques originales en lectura tras verificar ocho huellas, float32, IDs y orden exacto de 1653 columnas contra plan PAQ SQL; reconstruir etiquetas con SQL 2019 | Recalcular/cambiar features al exportar o confiar solo en el nombre PAQ | Preflight real cloud aprobado; paridad SQL de volumen real aún pendiente |
| 06-08 | Pesos nativos LightGBM y manifest con contrato, versiones, fechas, parámetros, semillas y hashes; checkpoint atómico por semilla y roundtrip exacto | Pickle o solo guardar predicciones | Implementado; roundtrip real se exige al terminar cada modelo, no acredita calidad fuera de muestra |
| 06-09 | VM existente aislando directorio, respaldo privado autorizado y apagado final/timer; no modificar datos ni entorno original | Entrenar local con memoria ajustada o crear infraestructura adicional | Tomás pidió nube y autorizó explícitamente destino de respaldo; corrida activa |
| 06-10 | Instalar releases inmutables, verificados y sin activación automática. Mantener score ponderado separado de probabilidad calibrada y política enviar | Habilitar modelos al copiarlos o heredar cupo fijo | Herramienta/tutorial implementados; consumidor mensual y políticas pendientes |

Procedimiento: [entrenamiento e instalación](../MODELOS_DEPLOY.md). El contrato de BASE_EQ no se modifica. No se publica campaña ni se declara cumplido el SLA del TP con esta corrida.

## Consumidor de inferencia — 2026-11-30

| ID | Decisión y motivo | Alternativa | Origen/estado |
| --- | --- | --- | --- |
| 06-11 | Release y plan explícitos por CLI; verificar contrato y librería antes de inferir | Cargar automáticamente último directorio o pesos incompletos | Tomás pidió avanzar mientras entrena; implementado, validación externa pendiente |
| 06-12 | Inferencia por lotes y validación de matriz/población dentro del mismo snapshot; promedio float64 de scores individuales válidos con features float32 | Materializar toda historia o reutilizar ciegamente un reporte anterior | Implementado y probado con fixtures; volumen real pendiente |
| 06-13 | Artefacto intermedio numero_de_cliente,score por intento; sin enviar ni publicación hasta definir políticas | Llamar probabilidad a un score ponderado o heredar cupos | Mantiene pedido de Tomás; adaptador inicial MAIN, BASE_EQ pendiente de contrato |
| 06-14 | Registrar dictámenes/errores/warnings en QualityStore con nodo06 y contrato plan+manifest, sin otra migración | Crear un sistema de logs independiente | Reutiliza observabilidad para dashboard; prueba DuckDB aprobada |

Los modelos sintéticos de pruebas se definen manualmente; no son entrenamiento ni evidencia de calidad del modelo. No utilizar un checkpoint parcial como ensemble productivo. No se ejecuta entrenamiento ni se modifica el job cloud desde el scorer.

## Evidencia de entrenamiento/exportación completados

2026-11-30:MAIN27 terminó20/20, returncode0 yroundtrip_exact en cada modelo. Release final y respaldo íntegros; instalado/verificado localmente sin activación. Adaptador NativeEnsemble cargó los20pesos e infirió dos filas sintéticas. Completa la ejecución técnica de06-06/08, no la evaluación de calidad, comparación conBASE_EQ ni aceptación del TP. Ver tutorial para fingerprint y límites.

## SC-IMP-TRAIN — Retomar entrenamiento imputado con indicadores (8/12/2026)

Origen: tarjeta de Trello aportada por Tomás; pedido previo4/12 de reproducir Missings. La prueba3/12 usó mismos pesos entrenados sin imputar e indicadores diagnósticos fuera de1653features. No respondió al entrenamiento E5 ni invalida esa hipótesis. Primero reproducción separadaE0/E5 con protocolo congelado en experimentos/04_imputacion_entrenada/protocolo.json; ambos usan indicadores originales, E5imputa train/test/historia antes de features. FitBayesianRidge solo train201903–08; test201910,30semillas comunes,1500features,361árboles,N4352,targetbinario sinpeso3. No adoptar automáticamente en MAIN1653/peso3 ni seleccionar con2020. Alternativa de adaptar MAIN directamente se posterga para distinguir reproducción de transferencia. Ganancia publicada+5.17M es promedio porsemilla; ensamble+9.9M, solooctubre2019. Estado técnico: runner/recursos preparados sincorrida,3pruebascontratoOK8/12; README corregido sobre preservaciónbytes. Validación externa/equipo: pendiente. Falta fuente idéntica, entornoaislado, preflight, entrenamiento y resultados propios; VMnoencendidaenestaretomada.

## SC-IMP-MAIN — MAIN directo sustituye prioridad de reproducción externa (8/12/2026)

Origen: instrucción explícita de Tomás: hacerlo directamente en nuestro MAIN. Sustituye la prioridad de SC-IMP-TRAIN de reproducir primero Missings; se conserva aquel protocolo como antecedente. Comparar baselineMAIN con candidato reentrenadoRidge+indicadores, no mismos pesos de3/12. Propuesta temporal/receta y límites en docs/PRUEBAS_MEJORA_MAIN.md. Estado: alcanceconfirmado, esquemadeflags/ejecutor porconcretar; no entrenamiento ni VMencendida. Validación externa/equipo pendiente. Distinguir MAINoffline20semillas del refrescomensualvigente4meses/3semillas: integraciónposteriornoacreditada.

## SC-IMP-MAIN-RECIPE — Receta concretada y ejecutor nuevo (8/12/2026)

Origen: Tomás confirma MAINnativo vsBayesianRidge y receta delgrupo. StandardScaler+IterativeImputerBayesianRidge,60kfilasuniformes,sinreemplazo,mediana,25vecinas,10rondas,keepempty,seed100003; muestra ajustadasolotrain. AdaptacionesMAIN explícitas:152bases,Float64interno/salidaFloat32,muestraNumPy envezPolars,calendarioexacto. Flagsactual/lag1/lag2/delta1/delta2=760,candidato2413. Comparaciónpaquete,noatribuir efectoexclusivoRidge. Alternativa reproducirMissingsantes descartadaporusuario; no cambiarhiperMAIN/20semillas/peso3/451árboles/corte4500. Estadoimplementado tools/compare_main_trained_ridge_2019.py;4testscontratoespecíficosOK y205unitariasfuentesactualesOK. VMencendida,unidadtp3-main-trained-ridge-20261208 activa verificandoantesdeentrenar; resultadorealpendiente. Referencia [ENSAYO_MAIN_RIDGE_ENTRENADO](../ENSAYO_MAIN_RIDGE_ENTRENADO.md). Validaciónexterna/equipopendiente, no promoción.

ValidaciónrealSC-IMP-MAIN-RECIPE8/12:40candidatoscompletos y40controlesverificados; gananciaensamble−2.2Mporfold/−4.4Macumuladoa4500. Promediodeltaporseed−0.33Msep/+1.265Moct, noequivalealensamble. AUCmenorambosmeses; bandamedia3000–6000levementemayor. Ambosfits10rondas/ConvergenceWarning,sinfallotransform. Verificaciónindependiente descores (payoff/rangosSciPy),sha40modelos/451árboles/2413features/payloadsimputadoresOK. Recomendaciónnomoverrelease; sinpromociónniaprobaciónexterna. [Resultado](../RESULTADO_MAIN_RIDGE_ENTRENADO_20261208.md). Tomáspreguntaampliarmeses; propuestaMayOct2019oJulOct, alcancependientedeelección,no entrenoadicionaliniciado.

## SC-IMP-MAIN-EXPAND — Mayo a octubre2019 (8/12/2026)

Origen: Tomás pidió másmeses y confirmó corramoslo tras recomendaciónMayOct. Congelarreceta/semillas/corte delensayocerrado;4foldsnuevosMayAug,trainMar..t−2,80controles y80candidatos. SepOctreutilizados conartefactos/verificaciónprevia. Motivo: medirheterogeneidadmensual, no elegirhiperparámetrosposterior. AlternativaJulAugsolonoescogida. Declararmenoshistoria/tamañotrain deprimerosfolds y2019yaexplorado. Contrato docs/AMPLIACION_MAIN_RIDGE_2019.md. Estadoimplementado/controlmeses,identidadejecucióninmutable,verificadorgenericoycombinadordisjuntoconchecks;7testsespecíficosy208unitariasOK. VMencendida conoutputaislado,preflightencurso. Validaciónexternapendiente,noresultadosnuevos ni promoción.

CierreSC-IMP-MAIN-EXPAND9/12:80controles+80candidatosnuevosverificados(postfitSHA/451/esquemas/payoff/AUCrangos/banda/semillas),consolidacióndisjuntaMayOctconprotocoloidénticoOK. Gananciasnativo/candidato1639.0/1615.9M,delta−23.1M a4500,mejorajunioyempeora5meses;bandamediacumulada−18.564M. AvisosfitRuntimeWarning/ConvergenceWarningpersistidos,nocambiadosparámetros. Nopromoveresta configuración. Doc RESULTADO_MAIN_RIDGE_SEIS_MESES_20261209.md. Validaciónexternapendiente. Tomásautoriza publicar exclusivamenteenbayesian-ridge,sinmergeyretornaratp3-pipeline.
