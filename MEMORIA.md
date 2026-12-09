# Memoria del proyecto

## Ampliación6mesescerrada ypublicaciónexperimentalautorizada — 9/12/2026

Terminó05:02UTC(02:02ART)conRUN_COMPLETED=VERIFIED_AND_COMBINED,sinalertasoperativas.160modelosnuevos(80controles/80candidatos)verificadosindependientementedescores,modeloshash451árboles/esquemas/imputadores/payoff/AUCrangos/bandas/semillas. SepOctconservadossinreentrenar. Maynativo296.45M/imputado288.75M;Jun249.15/254.65;Jul307.45/297.55;Ago216.15/209.55;Sep268.95/266.75;Oct300.85/298.65. Total1639.0Mvs1615.9M,delta−23.1M,5de6mesespeor;junio+5.5M. Bandamedia3000–6000deltaacumulado−18.564012M. No optimizarcorte ni promovercandidato. NuevosfitsregistraronConvergenceWarning/RuntimeWarning;tratamientoexitososinfallback,avisospersistidos.

Evidenciaprivada581MiBdescargada yextraída conSHAf6c0407e2802d6d34e385d6324ac671e6aa0fda295c7d2d45f76c5a17fef334b confirmadoconVMenruns/main_trained_ridge_expanded_20261208. Soloagregadosadocs/evidencia/main_trained_ridge_expanded_20261209; reporte docs/RESULTADO_MAIN_RIDGE_SEIS_MESES_20261209.md,gráficoscurvassuma+6mensualesPNG/SVGinspeccionados,datos4500verificados. VMTERMINATEDconfirmadaporAPIalcierre;nootrosmodeloscorriendo. Todoprivadopreservado,noGit.

TomásautorizócrearbranchdePipelineMensualllamadobayesianRidge,pushcambiosahísinmerge yluegotraerramaprincipalparaotraprueba. NombreGitválidoelegidobayesian-ridge. Principaldeesteproyectoes tp3-pipeline; origin/mainesotrocontenidodelrepositorioyNO seusa aquí. Fetchrealtraeavanceorigin/tp3-pipelinebc04573→30999f3(ensayoseguro/lector/resumen/informe). Pendientecommit/pushde ramaexperimental yretorno/ffprincipal;sinmergeexperimentalalaprincipal. Publicarcódigo/docs/agregados,excluirChurn_Cloud_Validacion,debug.log,runs,datos/pesos privados. ReferenciaMissingsyprototipopreparadosepublicancomoantecedentessinatribuircorridaE0/E5niadopción. Mantenerhistorialdecontratosyresultados.


## Ampliación MayOct autorizada y lanzada — 8/12/2026

Tomás confirmó ok,corramoslo tras recomendaciónMayOct; instrucciónsupera consultaasyncpendiente. Alcance:agregarMayAug2019(contraSepOctcerrados)manteniendo20semillas/receta/peso3/451/corte4500. TrainMay=Mar;Jun=MarAbr;Jul=MarMay;Ago=MarJun.80controlesnuevos+80candidatos,160totalnuevos;consolidado6meses240modelosentreambosmétodosincluyendoprevios. Estimación5–8hVM.2019exploratorio,primerosfoldsmenoshistoria/tamañotrain, no2020ni cambiarhipertrasver−4.4Mprevio.

Implementación:runner --months y --train-missing-controls,identidadinmutableoutput/folds/runner/refsha;paridadSQLantesdeentrenarcontrolesfaltantes,preflightlosdeclaraPLANIFICADOSnoVERIFICADOS. tools/verify_main_trained_ridge.pygeneralizóverificaciónindependiente(candidatos+controlesnuevos451árboles/esquemas/hash,payoff/AUCrangos/banda/semillas). tools/combine_main_trained_ridge.pycombinaperíodosdisjuntosconesquemareceta/fuenteidénticos,foldst−2,totalesyanclas4500decurvas.7testsespecíficosOK0.763s;208unitariasconPYTHONPATHsrcOK8.873s. Contrato docs/AMPLIACION_MAIN_RIDGE_2019.md;decisiónSC-IMP-MAIN-EXPANDyguía actualizadas. Versionantiguarunner/resultadosenVMrespaldadosintactos.

VMencendida,48GiBlibresinicial. Unidadtp3-main-ridge-expanded-20261208 active, carpeta /home/tomas_henseler/tp3_main_trained_ridge_expanded_20261208,projectbc04573+overlay86135d646ae18d8b9dc13eb78a47decfe7c8e86c48ed1efcf30a941e1eccd878 verificadodestino. Venvpropio conversionesclavadas==dePREVIOUS/dependencies.txt,pip/SQL/testscontratopreviosalpreflight. ÚltimoconsultadoVERIFYING_SOURCE_AND_BASELINE a2026-12-09T00:57:31UTC(8/12 21:57ART). Aléxitopreflightsigueentrenamientoautomático. Lanzadorcombinatodoalterminar,marcaRUN_COMPLETED.jsonsolodespuésverify+merge;falloouterSUPERVISOR_FAILURE.json. Monitor60stp3-main-ridge-expanded-monitor-20261208 activo leeheartbeatcontroles/candidatos; noavisoschat/no timer. Códigolocalruns/main_trained_ridge_expanded_20261208. Pendienteconfirmarpreflight,entrenamiento160,verificación/resultados6meses,respaldo/descarga/apagado. NoGitpush/promoción/modelosproductivosalterados.


## MAINreentrenado terminado,curvas yconsultaampliación — 8/12/2026

ExperimentoCOMPLETED23:42:45UTC(20:42:45ART),40modeloscandidatos. A4500contacts:sep nativo268.95M/candidato266.75M;oct300.85M/298.65M;total569.8Mvs565.4M,delta−4.4M. AUCnativo/candidato sep.920444873/.919813122,oct.929035113/.927808786. Bandamedia3000–6000 mejora+73675sep/+905731oct; no cambiarcorte retrospectivo. Promediodeltaporsemilla−330000sep/+1265000oct;8/1/11mejor/igual/peorsep y12/2/6oct. Fallbackmismocandidatosinimputar260.15M/292.05M (−6.6Mporfoldrespectocandidatoimputado). Fit58.006/85.096s,transform5.747/7.972s;ambos10rondas/ConvergenceWarning, tratamientoéxitosinnofallback.

verify_final.py independienteleyóscoresprivados yrecalculópayoff/AUCrangosSciPy/banda/seedmeans/ensembles;identidadesdepoblación+ordenysemillas,payloadsimputadores/mesestrain,40modeloshash/451árboles/2413featuresOK. Respaldo238MiBtarcompleto nuevosmodelos/imputadores/scores/code/logs(sinBD/cache)descargadoyextraídoconSHA1775302fe865da316ad104d6331a3fbc8b57baf6abc6f1dfbe3df37491b0d304 verificadoconVM. Correcciónfontesanterioresnoalterada. VMTERMINATEDconfirmadaporAPIalcierre. Noproducción/commit/push.

Tomáspidiógráficodeganancia:generadotools/plot_main_trained_ridge.pyconmatplotlib3.11.2(venvlocal,--no-cache-dir),PNG/SVGagregados en docs/evidencia/main_trained_ridge_20261208,3panelesmeses/suma y diferenciasabajo,franja3000–6000 y4500marcado. Imageninspeccionadavisualmente,anclas4500verificadas contraFINAL_VERIFICATION.json. CopiadossoloagregadosJSON/curvasCSVadocs;privadosquedanenrunsignorados. Informe docs/RESULTADO_MAIN_RIDGE_ENTRENADO_20261208.md.

Últimopedido:¿compararmásmeses?Explicadoquesirveparamedirestabilidad;propuestoMayOct2019(agregaMayAug)manteniendo20seed/receta,t−2,primerosfoldsmenostrain. PreguntaasyncpendienteentreagregarMayAug(160modelosnuevos,5–8hVM)oJulAug(80modelos,3–4h). No iniciarextensiónniusardatos2020paraseleccionarhastaelegiralcance. RecomendaciónactualmantenerMAINnativoenestosdosmeses; nopresentar−4.4Mcomoefectogeneral niignorarlabandamedia positiva.


## Seguimiento MAIN imputado:11/40 candidatos — 8/12/2026

ConsultaVM: TRAINING_IMPUTED_MAIN fold201909,11de20modelos completados ysemilla505619 enejecución (12.ºmodelo); faltará foldoctubre20. Sin alertasdelmonitor,servicioactive,52.02GB libres (~49GiB). FitRidgesepterminó~61.6s; matricestrain/testpreparadas,entrenamientos~3minporsemilla. Estimacióndeahora~2h para restantes29modelos+preparaciónOct+evaluación/verificación. Aúnnogananciaspropias consolidadas. Mantenermismosparámetros sinmirarresultadosparciales; luegoverificarscores/ganancias/curvas,descargar/apagarVM. Sinpromoción/push.


## MAINreentrenado: implementación y preflight iniciado — 8/12/2026

Tomás confirmó comparar MAINnativo vsBayesianRidge conrecetadelgrupo; consultóduración,estimación3–5h incluyendo45–90minpreparación/2–3hVM. Concretado contrato docs/ENSAYO_MAIN_RIDGE_ENTRENADO.md:60kfilasuniformes/StandardScaler/IterativeImputerBayesianRidge/mediana/25vecinas/10rondas/seed100003/keepempty,fittrainporfoldsep/oct2019. Adaptacionesdeclaradas152basesMAIN,Float64interno,salida32,muestraNumPy noPolars,calendarioexacto. Indicadoresantesrellenoactual+lag1/2+delta1/2=760; candidato2413features vscontrol1653. Mismos20seeds,peso3,451árboles,hiper/corte4500. Efectopaquete conjunto. Fallbackmismocandidato sinimputación medidopor separado.

Nuevo tools/compare_main_trained_ridge_2019.py implementa fuente/blockshash/control40pesos/paridadSQL,fitimputador,traincandidato40modelos,checkpointsfirmados,prediccionespareadas/ensamble/fallback ycurvasCSV. CuatrotestsespecíficosOK0.606s. Suiteintentada conpaquetevenvlocaldesactualizadofalló; repetidaconPYTHONPATH=src:205testsOK8.433s; noocultarfailinicialcomocambiofuncional. Nómodulosproductioneditados.

VMencendidaautorizadaparacorrida,51GiBlibresinicial. Carpetaaislada /home/tomas_henseler/tp3_main_trained_ridge_20261208 conprojectbc04573+overlay SHAadeb5807d45baa6708a187db8af4070845ad666e861d87715eff718d8c6a5e71 verificadodestino. Venvpropio instalado,suitescontrato/SQL/pipcheckprevias; systemd tp3-main-trained-ridge-20261208 active,estadoVERIFYING_SOURCE_AND_BASELINEpreflight. Aléxitodelpreflightlanzadoriniciará40candidatosautomáticamente;controlsolo sihuellas/contratoscoinciden. Sourceoptuna_paq_p3_20261113,referencetp3_main_release_20261130/release,baselinetp3_ridge_2019_20261202/result. Monitor60stp3-main-trained-ridge-monitor-20261208 activo,sinalertaschat. Códigolanzador/monitorlocalruns/main_trained_ridge_20261208. Pendienteconfirmarpreflight yentreno,resultadospropios,verificar/descargar/apagarVMalcierre. Nopush/promoción, no2020.


## Cambio explícito: imputación entrenada directamente en MAIN — 8/12/2026

Tomás rechazó reproducir primero Missings y pidió hacerlo directamente en nuestro MAIN. PrioridadanteriorSC-IMP-TRAIN sustituida porSC-IMP-MAIN, sinborrarhistorial. Actualizado docs/PRUEBAS_MEJORA_MAIN.md con comparaciónbaselineMAINnativo vs candidatoMAINreentrenadoRidge+flags; efecto conjuntodelpaquete,no efectoaislado imputación. Propuesta: foldssep/oct2019contrainMarJul/MarAgo,20semillasoriginales,peso3,451árboles,featuresMAIN1653+esquemaindicadoresporfijar; baseline40pesospreviossolo reutilizablestrasverificaridentidad,40candidatosnuevos. Evaluar fallbackmismocandidato/sinimputar como inferenciaadicional. Pipelineactualrefresca4meses/3semillas: no confundir validaciónoffline20 con integraciónmensual. Falta concretar esquemaflags/ejecutorantesdeentrenar. No encenderVMniiniciarentrenamientoenestepasodecontrato; VMcontinúaapagada. No promover ni atribuir+5Mexternos a MAIN.


## Retomada de imputación entrenada desde tarjeta Trello — 8/12/2026

Tomás recordó tarjeta: prueba3/12 no evaluó métodoMissings, porque imputósoloalpredecir conMAINentrenadosinimputar. Confirmado contra resultado/protocolo. Runner04_imputacion_entrenada ya preparado4/12, sinentrenamiento; comparaE0/E5 conflagsenambos y E5trainimputado,30semillas,trainMarAgo/testOct2019. Diferenciar+5.17Mpromediosemilla/+9.9Mensamble; noresultadoMAINactual. ReleídosREADME/protocolo/código/tests; corregida fraseobsoletaREADME: bytesoriginalespreservados,no normalizados. TrespruebascontratoOK0.284s. DecisiónSC-IMP-TRAINen06/índice y procedimientonube actualizados. No se encendióVM ni entrenóenestaretomada. Siguiente paso: dataset2019etiquetadoidentidadpeer, entornoaislado, preflight; luego reproducción60modelosE0/E5. MAIN1653/peso3/guardia/refresco se evalúan como transferencia posterior, sinpromociónautomática. LaVMquedóapagada tras pipeline; no confundir ensayo mensual completo con imputación entrenada.


## Reproducción LF completa y evidencia verificada — 8/12/2026

STATE COMPLETED/within_900_alltrue. Enero425.720s/feb437.393/mar521.054/abr520.290/may520.588/jun521.228, todosincluyencopia<900. Guardia funcionó6meses, reparaciones2/3/3/11/9/35; refrescoSTATICenero/febrero esperado, REFRESHEDmarzo–junio. Verificación final propia VERIFIED_SIX_MONTHS: recibos y cada artefactodeclaradoSHA correctos, aliasmarketing idéntico, cliente único, campos/scorefinito0–1/enviarbinario/filas/envíos comprobados. QuartoRENDERED6meses. Publicaciones siguen ensayo no aprobaciónproductiva.

Evidencia20MB descargada y extraída en runs/reproduction_20261208/verified, tarverified_evidence.tar.gz SHA95b256e1e182b3be441912b7cdc64df17694bd40376974a53165af88e652ae7a verificado contraVM; Gitignora archivo (contieneCSVprivados). BD/modelos permanecen enVM; no eliminados. Informe docs/RESULTADO_REPRODUCCION_20261208.md con límites y tablas. Ganancias informadasMAINene–abr263.45/36.85/152.35/187.55M,total640.2M; modelo_roturas261.25/31.35/153.45/183.15M,total629.2M. Sin comparación con corrida externa ni validación independiente matemática de ganancias todavía; mayo/junio sinclasemadura. No usar seguimiento para elegir modelos.

StopVM solicitado según instrucción de Tomás, APIúltimoSTOPPING; confirmarTERMINATED para cerrar. Pendientes comparación referenciaacordada, revisiónvisual/calidadreparaciones y publicacióncorrección cuandoautorice. Sincommit/push.


## Avance repetición LF: cuatro meses publicados — 8/12/2026

Consulta actual: RUNNING/month_202005. Enero425.720s, febrero437.393s, marzo521.054s, abril520.290s incluyendo copia; todos<900, guardia ejecutada sin error_type, reparaciones registradas y recibos/entregablesSHA verificados por ejecutor. RefreshSTATIC esperado enero/febrero; REFRESHED real marzo467.950s (train201910–202001), abril466.555s (201911–202002). Supervisor sin alertas, servicioactive, libre53.47GB (~51GiB). Faltan mayo/junio y revisión final/evidencia/apagado. No afirmar reproducción completa ni comparación de ganancias todavía.


## Disco ampliado y repetición LF iniciada — 8/12/2026

Tomás eligió explícitamente ampliar a200GB. DiscoGCP real era150GB (raíz145GiB); resize200GB aprobado/ejecutado, growpart/dev/sda1 y resize2fs online OK. Libre63.327GB (59GiB). No se borró diagnóstico. Evidencia diagnóstica descargada privadamente a runs/reproduction_20261208/diagnostic_evidence.tar.gz; SHA ed981eee72dbc5a1a6b98926c43a84a47ba825a8490bd254b1c47ecd0a1fc2c7 coincideVM.

Nueva carpeta /home/tomas_henseler/tp3_reproduction_20261208_lf, código bc04573 con distribuciónLF de rangos (huella esperada verificada enVM), entorno/base nuevos. Ejecutor local run_corrected.py, copia remota run.py; unidad tp3-reproduction-lf-20261208 active confirmada. Reutiliza solo CSV de entrada verificados porSHA, NO BD ni campañas. Código fuente se coteja bytea byte contra snapshot ya probado, suites anteriores referenciadas con evidencia. Preflight exige rangos/familias correctos antes de BD, verificación SHA recibo/cuatro entregables y fallo bloqueante del ENSAYO si guardia falla (no altera fallbackdelproducto). Monitor por60s tp3-reproduction-lf-monitor-20261208 con ROOT/UNIT nuevos, sin notificaciones de chat. Pendiente confirmar preflight/bootstrap, enero–junio, revisar diferencias/evaluación y cierre/apagado. Sin commit/push.


## Corrección LF y preparación de repetición — 8/12/2026

Tras asentimiento de Tomás se fijó /config/guard_ranges.csv text eol=lf; archivo local LF da SHA esperado4eddcd0b81b40678bbdd702c07bb8db81e6cd36907b7f5842b1964e6d0e76319. Atributos Git text/eol verificados, sin modificar valores/rangos ni expected_sha. Registro03-GUARD-LF en decisiones03/índice, guía actualizada. Sin commit/push. Snapshot de referencia todavía bc04573 más corrección de distribución explícita para futuro ensayo.

Diagnóstico publicó enero426.212s y febrero436.680s, ambos<900; marzo estaba en curso. Detenidos ejecutor y monitor mediante systemctl stop para no continuar meses sin guardia; inactive confirmado. Datos/resultados previos intactos. STATE puede conservar RUNNING porque se detuvo externamente; NO reanudar ese runtime como reproducción válida. Disco11.256GB libres, runtime7.0GiB. Se consulta capacidad para repetir conservando evidencia: ampliar200GB o descargar/verificar evidencia y luego borrar runtime diagnóstico. Ambas alternativas pendientes de respuesta; no resize ni borrado ejecutados. VM sigue encendida, apagar al cierre autorizado; pipeline por ahora detenido.


## Enero publicado, aviso de guardia por investigar — 8/12/2026

Enero2020 TRIAL_COMPLETED,142929clientes, ambas estrategias y CSV+Quarto+ready publicados;426.212s incluyendo copia (<900). Febrero RUNNING, supervisor sin alertas operativas, disco12.44GB al consultar. RefreshSTATIC esperado por columnas201908 ausentes en bootstrap de2019. Hallazgo distinto: guardVALID_WITH_WARNINGS/ValueError, no reparó. Hash real del CSV de rangos ccb8be0e9571db309387eb79573f1f10ab7813528313874bbb03f24baaed0b35 tanto local como remoto, configuración exige4eddcd0b81b40678bbdd702c07bb8db81e6cd36907b7f5842b1964e6d0e76319. Families coincide. Guardia rechaza hash antes de DB; no afirmar ensayo completo válido aunque publique. Investigar finales de línea del CSV antes de corregir; no modificar corrida/config en curso ni sustituir hash sin verificar procedencia. Monitor actual detecta fallos operativos, no todos los warnings funcionales; esta alerta se encontró revisando resumen.


## Supervisión periódica solicitada — 8/12/2026

Tomás pidió validación periódica de problemas. No hay herramienta automations.create disponible (solo peek/update); no se creó notificación de chat ni prometer avisos automáticos. Se instaló monitor.py en carpeta aislada, unidad tp3-reproduction-monitor-20261208 active confirmada. Control cada60s, escribe MONITOR.json y MONITOR_HISTORY.jsonl; lee STATE, servicio, disco mínimo4GiB y ready por mes, avisa en registro si FAILED, servicio inactivo, SLA900s excedido o mismo paso mensual observado >20min. Termina al detectar COMPLETED/FAILED. No altera/reinicia pipeline ni apaga VM. Si falla lectura registra alerta y reintenta. Código local runs/reproduction_20261208/monitor.py. Última consulta previa: history_matrices OK207.85s, RUNNING/month_202001,13.65GB libres. Pendiente revisión manual del cierre, recibos, descarga y apagado autorizado. Esta supervisión detecta problemas en archivos/journal pero no envía mensajes al usuario por sí misma.


## Caché R eliminada con autorización — 8/12/2026

Tomás aprobó explícitamente borrar la cachéRds identificada. Verificada ruta canónica /home/ds/.cache/R/pkgcache/pkg/src y ausencia de symlink en destino; eliminados únicamente archivos regulares bajo esa carpeta, sin seguir enlaces ni tocar biblioteca instalada. Archivos estaban anidados; limpieza inicial limitada al primer nivel no liberó espacio. Limpieza completa redujo3.0GiB a128KiB. Libre antes11612217344B/después14760357888B:3148140544B recuperados (~3.15GB/2.93GiB), libre final14.76GB (~13.75GiB) mientras corrida sigue activa. No ampliar disco ni borrar swap/entornos/datos/modelos/resultados. Último estado consultado RUNNING/history_matrices; bootstrap2019 completo.


## Limpieza acotada de disco — 8/12/2026

Tomás pidió liberar espacio. Inspección: /swap39GB, /home/ds39GB (entornos instalados preservados), caché R pkgcache3.2GB de los cuales pkg/src3GB, apt400MB, pipTomás310MB, instaladorQuarto135MB. Auto-review rechazó limpieza conjunta por borrado cross-user de cachéRds; se pidió autorización específica, aún pendiente. No se ejecutó esa limpieza ni apt clean. Alternativa ejecutada: pip cache purge de Tomás (816archivos,316.6MB) y eliminación solo de quarto.deb ya extraído. Libre antes12961406976B/después13420654592B:459247616B recuperados, con corrida activa. No tocar swap, datasets, modelos, resultados ni venvs. Bootstrap201901–12 completo OK, ahora history_matrices; sin meses2020 todavía al consultar. VM encendida; ampliación200GB no autorizada/ejecutada.


## Seguimiento y corrección del ejecutor — 8/12/2026

Consulta de Tomás: primer intento FAILED antes de inicializar runtime/procesar meses. Instalación/pip check/SQL OK; 198 unitarias OK con5omitidas,12integración OK,170DuckDB OK con4omitidas en1574.541s. Falló exclusivamente el ejecutor propio al importar el helper01_preparar_csv sin su directorio en sys.path (ModuleNotFoundError: comun). CSV habían sido generados, sin campañas. Corregido sys.path y reanudación que preserva STATE_before_resume.json y omite pasos ya aprobados. Unidad transitoria recreada (la anterior desapareció al cerrar), active confirmado. Falta verificar que supere preparación y bootstrap, luego seis meses/recibos/SLA. Disco15GiB libres. Ampliación a200GB consultada, todavía sin respuesta/autorización: no ejecutar resize. VM sigue encendida, apagar al cierre según instrucción vigente.


## Reproducción del pipeline nuevo en VM — 8/12/2026

Tomás autorizó ejecutar el pipeline nuevo en la VM y pidió estimación de duración. Se estiman 2–3 horas incluyendo preparación, suites, bootstrap y enero–junio. VM existente encendida por API, acceso directo SSH agotó espera; IAP funciona. Máquina n2-custom-12-262144-ext, 12 CPU/256 GB. Disco de 145 GiB con 18 GiB libres iniciales, 17 tras preparación; margen a vigilar, no borrar resultados anteriores.

Snapshot Git bc04573 transferido como archive, SHA256 38523b67526c54ea8162aa891c25d743c783a401ce09439a88e8dfc703a505c6 verificado en VM. Carpeta nueva /home/tomas_henseler/tp3_reproduction_20261208; código separado, venv propio y ejecutor run.py (copia local runs/reproduction_20261208/run.py). Entradas previstas desde datasets/competencia_02_crudo.csv.gz, sin clase y sin reutilizar base procesada. Ejecutará suites antes de bootstrap201901–12, matrices201910–12 y meses202001–06 con config actual, MAIN y modelo_roturas, refresco y guardia vigentes. Controles: filas2019, hashesCSV, ready y HTML, reloj incluyendo copia y mínimo4GiB libres antes de cada paso. Evidencia STATE.json/logs/INPUTS.json en carpeta nueva. Aún no afirmar reproducción ni SLA comprobados; pendiente monitoreo, revisión de recibos, descarga y apagado.

Auto-review rechazó timer de apagado2h por riesgo de interrumpir VM compartida. Tomás eligió explícitamente mantener encendida hasta terminar y apagar al cierre; no se programa timer. No publicar código local de imputación ni tocar runtime previo. Quarto1.11.9 se prepara extraído localmente, sin instalar paquete de sistema. Unidad prevista tp3-reproduction-20261208; confirmar arranque y cierre.


## Actualización del repositorio — 8/12/2026

Tomás pidió actualizar todo. Se ejecutó fetch de origin y fast-forward de tp3-pipeline desde 640e485 hasta bc04573. Cambios locales de .gitattributes y MEMORIA.md resguardados temporalmente y restaurados sin conflictos; archivos no versionados conservados. HEAD coincide con origin/tp3-pipeline. Se incorporó el contenido remoto, incluidos modelos versionados por el equipo; no se ejecutaron modelos, entrenamiento, instalación de dependencias ni despliegue cloud. Sin commit/push local ni suite de pruebas en este avance. La incorporación no equivale a validación técnica o aprobación externa de los cambios del equipo.


## Entrenamiento con imputación preparado, sin corrida — 4/12/2026

Tomás pidió entrenar con imputación y marcas y reproducir los +5M de Missings. Confirmó usar el repo previo o recrearlo. Se localizó Exp2 en AgustinBerna/experimentos-colaborativos, commit7f499d3768bb76f10685d40d1a4b5e6053077e79. Resultado publicado E5−E0: +5.17M promedio por semilla, +9.9M ensamble30semillas (no confundir). Train marzo–agosto, test octubre,361árboles,N4352,binarioBAJA+1/+2sinpeso3. Ambos modelos usan indicadores originales y lags/deltas; E5 también se entrena imputado.

Código necesario/config/selección/resultados agregados guardados en referencias/missings_exp2_7f499d3 con PROCEDENCIA.json. Las ocho piezas con hash declarado coinciden exactamente con run_identity del autor, incluidos finales de línea; .gitattributes preserva bytes. Revisados auditoría, partición, preparación E0/E5, helpers y modelado. Ejecutor propio experimentos/04_imputacion_entrenada/comparar.py congela selección sin Optuna, verifica recursos/datos/entorno, guarda pesos/scores privados por semilla y marca efectiva __imputado en sidecar diagnóstico para conservar las1500features originales. Protocolo/README preparados. Tres pruebas de contrato aprobadas y compilación Python OK. Ningún modelo entrenado todavía; no se demuestra mejora propia ni se adapta este resultado automáticamente a MAIN1653/peso3.

Tomás avisó que debe apagar la computadora. Se conserva el trabajo local, sin commit/push. VM encendida solo para localizar dataset y programar apagado de seguridad130min; no se transfirió código ni se inició entrenamiento. Se solicita apagado inmediato. Al retomar: confirmar VMapagada, completar registro de decisiones03B/06/instalación y corregir README que todavía menciona normalización de finales (se preservaron bytes originales), localizar/verificar dataset, preparar entorno aislado, correr preflight y recién lanzar E0/E5. No modificar runtime activo ni desplegar dashboards. Mantener instrucción de publicar solo cuando Tomás indique.

## Publicación autorizada — 4/12/2026

El primer push encontró avance remoto 975dd32 (refresco mensual MAIN del equipo). Se integra por merge, conservando refresh/matrix_cache y presentación en el recibo. Conflicto limitado a campos del resumen de workflow resuelto preservando ambos. No se ejecuta refresco real ni se cambia la VM. Verificación posterior a integración: 157 unitarias OK y cuatro workflow sintéticos OK59.309s. Pendiente de diseño: reflejar el refresco nuevo del equipo en el DAG y tiempos visibles por nodo; no se implementan por esta publicación.

Tomás autorizó explícitamente subir los cambios al repo. Se publica el diseño local de Negocio/Mantenimiento, DAG interactivo compacto, eliminación del histograma, pruebas y prototipo de integración Quarto/servidor privado. La autorización no incluye actualizar la VM: continúa apagada y el despliegue queda pendiente. Tiempos visibles en cada nodo conversados como mejora, todavía no implementados. Verificaciones previas: 157 unitarias, cuatro workflow sintéticos y ocho pruebas dashboard/publicación aprobadas; vista v9 renderizada y JS real OK. Se excluyen Churn_Cloud_Validacion/, debug.log, datos/modelos y salidas privadas. Confirmar SHA remoto después del push.

## Prioridad vigente: cerrar dashboards antes de publicar — 4/12/2026

Apagado final confirmado por API: VM TERMINATED. No se desplegaron cambios ni se subieron archivos.

Tomás indicó explícitamente: terminar primero de definir dashboards; subir al repo solo cuando él lo diga; después actualizar la VM. No hacer commit/push ni despliegue hasta esa indicación. Pidió quitar el histograma de scores porque no aporta; eliminado de presentación Quarto y generador base. Vista local v9: runs/six_months_cloud_20261204_preview_v9/_site, http://127.0.0.1:8774/negocio.html y data_science.html. Render Quarto y JS de filtros/DAG reales OK; ocho pruebas dashboard/publicación OK.

Antes de esa indicación se preparó localmente, sin publicar, un prototipo de integración Quarto en workflow, servidor privado con puntero atómico y herramientas de túnel/refresco. Config e2e_trial tiene presentation activada para futuras pruebas: revisar/adoptar recién después del diseño. Unitarias157 OK y cuatro workflow sintéticos OK70.165s; prueba real de refresco HTML sin modelos pasó tras usar staging corto para evitar rutas largas de Windows. No se ejecutaron modelos reales ni datos mensuales nuevos.

Se encendió la VM existente para preparar instalación; solo se consultaron carpetas y se programó timer de apagado de seguridad a30min (tp3-dashboards-safety-20261204). Sin SCP, instalación, cambios de pipeline/modelos/datos ni servidor remoto. Al recibir la instrucción de posponer, se solicitó apagado inmediato; confirmar TERMINATED antes de cierre. Artefacto de código local runs/dashboard_update_20261204.tar.gz no subido. Cambios locales de integración quedan pendientes de revisión, no equivalen a despliegue aceptado.

## DAG compacto y colores solicitados — 4/12/2026

Tomás pidió nodos más chicos y verde para validados/sin registro. V8 reduce ancho máximo a 160px por nodo, padding y tipografía; DAG centrado hasta 960px. Validado: verde; sin registro: verde claro con borde discontinuo y etiqueta explícita. Cambia la presentación anterior gris, no la clasificación técnica unknown ni la evidencia. Warnings/errores conservan ámbar/rojo. Quarto dos páginas renderizadas, comprobación JS real de filtros/DAG aprobada. Snapshot quarto_churn_20261204_v8/_site, servidor local 127.0.0.1:8773. Sin inspección visual completa, nube ni cambios de modelos/datos.

## DAG interactivo en Mantenimiento — 4/12/2026

Tomás pidió DAG con errores por nodo. Quarto v7 incorpora recepción→validación raw→ingesta→imputación, ramas MAIN/BASE_EQ con features/validación/scoring y consolidación en persistencia/envíos/evaluación t+2/reportes/publicación. Topología cotejada con docs/DAG_VIGENTE.md y workflow.process_month. Cada botón muestra estado y contadores, permite filtrar alertas/controles por nodo y volver a todos. Mes/modelo filtran la evidencia. Se conserva una sola alerta compartida en el detalle aunque señale 05 y 06. Error prevalece sobre warning/validación; sin registro permanece gris. WORKFLOW_FAILED bajo 09 no identifica causa raíz; no se inventa evidencia de recepción, ingesta, features, evaluación ni publicación.

Nuevo tools/quarto_maintenance.js incluido por el builder; sin dependencias ni cambios de BD/workflow. Cuatro pruebas dashboard OK (incluye runtime DAG con error sintético, ausencia de evidencia, alertas compartidas y filtros). HTML real v7 verificado por JS: seis meses/modelos, 148 warnings junio, severidad/búsqueda, 15 nodos con todos los modelos y selección/reset. Render Quarto de dos páginas completado. Servidor local 127.0.0.1:8772; snapshot runs/six_months_cloud_20261201/quarto_churn_20261204_v7/_site. Versiones previas preservadas. Sin inspección visual automatizada; revisión de Tomás pendiente. No nube/modelos/datos modificados.

## Presentación compacta y Mantenimiento — 4/12/2026

Tomás pidió menos texto y luego unificar Data Science y Alarmas como Mantenimiento, sin gráficos. Quarto ofrece dos pestañas: Negocio (indicadores y gráficos) y Mantenimiento (alertas filtrables, nodos, imputación y detalles técnicos desplegables). No duplica ganancias ni gráficos en Mantenimiento. Conserva data_science.html; warnings.html redirige con parámetros. El workflow base conserva sus tres entregables: el cambio corresponde a Quarto opcional.

Snapshot v5 compacto conservado; v6 en runs/six_months_cloud_20261201/quarto_churn_20261204_v6/_site, servidor 127.0.0.1:8771 con HTTP 200. Quarto renderizó dos páginas. Tres pruebas dashboard OK; comprobación JS real verifica DOM diferido, seis meses, modelos, 148 warnings de junio, severidad y búsqueda. Sin inspección visual completa: navegador automatizado bloqueado por verificación de URL de Windows. Revisión de Tomás pendiente. Sin cambios de datos/modelos ni ejecución cloud.

Última actualización: 2026-11-29 (America/Buenos_Aires).

## Objetivo

Construir el TP 3 de DMEyF: pipeline mensual de churn, al menos dos estrategias, una recomendación por cliente, reporte acumulativo y ejecución completa en hasta 15 minutos. Fuente de requisitos: `docs/CONSIGNA_ORIGINAL.md`. Resumen y cuestiones abiertas: `docs/CONSIGNA.md`.

## Acuerdos con Tomás

- Avanzar paso a paso. En esta etapa solo se pidió el esqueleto y el workspace.
- Usar un proyecto y un repositorio completamente separados del experimento anterior.
- Ubicación definitiva acordada: `C:\Users\tomas\OneDrive\Documents\Maestria\DMEyF\dmeyf2026\dmeyf-tp3-pipeline`, carpeta hermana de `Tp_experimentos`.
- Abrir VS Code únicamente con este workspace (`tp3.code-workspace`).
- Luego definir el DAG del workflow: pasos, dependencias, entradas y salidas. Definir contratos, validaciones y comportamiento ante fallos antes de implementar los nodos.
- No se eligió un framework de orquestación. Un DAG puede ejecutarse con scripts.
- Mantener este archivo actualizado con lo que se vaya haciendo.

## Trabajo realizado

- Esqueleto con `config/`, `docs/`, `src/churn_pipeline/`, `tests/`, `input/`, `output/`, `reports/`, `artifacts/`, `data/`, `state/` y `logs/`.
- Repositorio Git local inicializado originalmente con rama `main`; rama de trabajo y publicación elegida: `tp3-pipeline`. Remoto: `https://github.com/thenseler-gmail/dmeyf2026.git`.
- `.gitignore` excluye datos, modelos, productos de ejecución, entornos y credenciales; `.gitkeep` conserva carpetas vacías.
- `.gitattributes` define normalización de archivos de texto.
- Workspace VS Code con una sola carpeta y configuración UTF-8.
- `config/pipeline.toml` registra el contrato inicial; todavía no hay código que lo consuma.
- README, resumen de consigna y próximos pasos. Se agrega la consigna original íntegra como documento separado.
- `AGENTS.md` indica leer y mantener esta memoria.

## Verificaciones y límites

- Se verificó que el JSON del workspace es válido y que Git ignora ejemplos de input, modelos, estado y `.env`.
- No hay lógica de negocio, entrenamiento, scores, reportes ni pruebas implementados.
- No se instalaron dependencias ni se creó un entorno virtual.
- El comando `python --version` del entorno anterior falló con acceso denegado; revisar intérprete al configurar este proyecto.
- No se copiaron datos, credenciales ni código del experimento anterior. No se activaron recursos de nube.

## Antecedentes

En `Tp_experimentos` existen `pipeline/funciones.py`, `pipeline/parametros.py` y `docs/CONTEXTO_MAESTRO.md`, con antecedentes de PAQ_P3, medias móviles y Optuna. Son referencias para revisar más adelante; no son dependencias del nuevo proyecto. El código anterior importa `resource`, que requiere adaptación para Windows.

## Pendientes inmediatos

1. Definir con Tomás el DAG y los contratos de sus nodos.
2. Acordar entorno y diseño de estrategias antes de implementar.
3. Resolver cómo se incorporarán etiquetas posteriores para evaluar ganancia real y cómo se conservará la historia para variables temporales.
4. Implementar por etapas y probar finalmente 202001–202006 en orden.

## Registro de avances

- **2026-11-29:** se creó inicialmente el esqueleto dentro de `Tp_experimentos`. Tomás corrigió la ubicación y pidió recrearlo como proyecto hermano, abrirlo solo en VS Code y guardar consigna y memoria. Se prepara la transferencia con verificación de archivos antes de eliminar la copia anidada. La confirmación de transferencia y apertura debe registrarse al finalizar.

- **2026-11-29, transferencia completada:** proyecto copiado a su ubicación definitiva como carpeta hermana; 37 archivos verificados por hash antes de eliminar la copia anidada. Repositorio Git independiente comprobado. Se solicita apertura del workspace en VS Code con --reuse-window; confirmar visualmente al retomar.

- **2026-11-29, verificación posterior:** se confirmó que la carpeta anidada ya no existe. code --status muestra una única ventana de workspace tp3 con la carpeta dmeyf-tp3-pipeline. Tomás autorizó publicar en GitHub; se consultó el destino porque la cuenta thenseler-gmail tiene dmeyf2026 pero no un repo específico del pipeline. Publicación pendiente hasta resolver el destino.

- **2026-11-29, destino confirmado:** Tomás eligió usar thenseler-gmail/dmeyf2026 existente. Se prepara publicación del esqueleto en rama dedicada tp3-pipeline, con estructura independiente en la raíz de esa rama. main conserva su contenido. Se publica solo documentación, configuración y carpetas vacías; sin datos, credenciales ni modelos. Verificar push y sincronización al finalizar.

- **2026-11-29, publicación verificada:** push inicial completado, commit 98909c3 en origin/tp3-pipeline. Se verificó igualdad del SHA local/remoto, tracking configurado y árbol de trabajo limpio. main permanece en c436bf856a2fe4005996208bbfac1845ab17752a. URL: https://github.com/thenseler-gmail/dmeyf2026/tree/tp3-pipeline. Esta entrada se publica en un commit de documentación posterior.

## Requisitos nuevos y revisión pendiente (2026-11-29)

- Tomás pide revisar el avance de Clara, reconstruir su DAG y evaluar qué reutilizar, qué falta y qué está mal respecto de la consigna.
- Condiciones agregadas por Tomás: ejecución en nube y base de datos obligatorias; solución profesional sin sobreingeniería.
- Flujo propuesto por Tomás: validación, ingesta, features históricas posiblemente en SQL, validación posterior, modelos, persistencia de resultados y dos dashboards (negocio y mantenimiento de Data Science).
- En el workspace solo está el esqueleto. Todavía no se recibió la ubicación de los archivos de Clara; se pidió carpeta, repo/rama o adjuntos. No confundir revisión_companeros del experimento anterior con el avance nuevo.
- Propuesta preliminar pendiente de contrastar con Clara: registro y bloqueo de ejecución; validación de archivo; ingesta en staging; validación y promoción de datos; features con historia disponible; validación de features; al menos dos estrategias; validación de scores; política de envíos; persistencia; exportación CSV y actualización de ambos dashboards; marcar éxito solo cuando las entregas están disponibles.
- Agregar flujo separado de etiquetas posteriores para evaluar ganancia y modelos; no inventar métricas supervisadas para meses sin clase.
- La validación posterior a features controla el contrato del modelo y la temporalidad, además de cobertura y valores inválidos. No requiere un framework nuevo.
- Pendiente revisar meses ausentes: LAG de una fila anterior no necesariamente representa el mes calendario anterior.
- No se eligió motor de base de datos, proveedor ni herramienta de dashboards. No se implementó ni desplegó nada en esta revisión.

## Revisión de Clara completada (2026-11-29)

Fuente: carpeta Churn_Cloud_Validacion/churn-cloud-entrega-privada/churn-cloud, provista por Tomás. Informe: docs/REVISION_CLARA_DAG.md. Contiene DAG actual, DAG objetivo, evidencia, prioridades y arquitectura propuesta. No se modificó el trabajo de Clara.

Verificaciones: 34 archivos públicos coinciden con MANIFEST_ENTREGA; manifiesto de codigo coincide; AST válido en 20 archivos Python; 10/10 pruebas de calidad pasan en Windows Python 3.14.6. Suite completa Linux y aceptación real en nube no ejecutadas; entorno local carece de duckdb. No se extrajo paquete privado ni se verificó entrenamiento/modelos reales.

Hallazgos principales: buena base reutilizable con calidad, históricos calendario, 3 estrategias de 3 semillas, fallback, hashes, publicación atómica, idempotencia y watchdog. DuckDB se usa temporalmente para Parquet, sin base persistente. Scores de alternativas se calculan y se descartan en run_month. Reporte único técnico HTML; faltan dos vistas y flujo de evaluación posterior con etiquetas. Saneamiento de columnas sospechosas es experimental y faltan criterios de cobertura. Revisar SLA e idempotencia de recibos, asserts de aceptación, provenance de entrenamiento y evidencia GCE.

Propuesta pendiente de acuerdo: VM Linux GCP + ejecutor modular Python + PostgreSQL persistente + dos reportes HTML desde BD; DuckDB persistente es alternativa si solo hay un escritor y reportes estáticos. No migrar todas las features a SQL de golpe; conservar Python como referencia y demostrar paridad. No se eligió ni desplegó infraestructura. Próximo paso: acordar DAG y contratos/tablas con Tomás, antes de implementar.

## Incorporación versionada de Clara (2026-11-29)

Tomás autorizó traer y versionar lo reutilizable de Clara. Se copiaron sin modificaciones los 34 archivos públicos declarados por el manifiesto fuente en referencias/clara_v1/, junto con PROCEDENCIA.json (hash de manifiesto fuente e inventario SHA256). Se verificó cada original y cada copia. Se excluyeron datos, modelos entrenados, paquetes privados y entornos. El origen no fue modificado.

Mapa y condiciones de reutilización: docs/IMPORTACION_CLARA.md. README actualizado. La referencia permanece separada del pipeline activo; no se adoptaron K, políticas ni parámetros, no se ejecutó instalación, entrenamiento ni nube. Los workflows anidados no activan CI del repo. La regla localizada -text preserva bytes de la referencia en Git. Pendiente integrar por módulos después de acordar DAG y decisiones de grupo; pruebas de integración se harán luego, como pidió Tomás.

## Construcción incremental del DAG (2026-11-29)

Tomás pide avanzar paso a paso reutilizando al máximo el trabajo de Clara. Se inicia docs/DAG_EQUIPO.md con el contrato propuesto del nodo 01, recepción y registro, sin implementación ni decisiones de tecnología. Reutilización identificada: exclusive/process de cloud/operacion.py, sha de runtime.py y manejo de intentos/duplicados de run_month.

Se propone recepción controlada inbox -> input con tiempo desde inicio de copia, registro en BD de metadatos, original inmutable, hash, exclusividad y reintentos sin duplicar publicación. Política de saltos de mes pendiente de acuerdo: Clara admite meses posteriores no consecutivos. El cupo K=3750 de Clara no viene de la consigna; en la entrega pública no se encontró su justificación y no está adoptado para el nuevo pipeline.

Siguiente conversación: revisar nodo 01 con Tomás y detallar nodo 02 de validación. No interpretar el documento como aprobación de todas sus propuestas. No se migró código a src/, no se eligió BD ni se ejecutó infraestructura o entrenamiento.

## Nodo 01 implementado y política de envíos (2026-11-29)

Tomás autorizó implementar en src y agregar tests unitarios por componente; integración para después. Se implementó exclusivamente el nodo ya definido del DAG en src/churn_pipeline/reception: dominio, archivos/hashes/copias atómicas, bloqueo local Windows/Linux, registro operativo SQLite y servicio con dependencias inyectables. Reutilización de Clara documentada en docs/NODO_01_RECEPCION.md. El motor original permanece intacto; no se activan ni migran modelos, entrenamiento, features ni infraestructura.

El contexto Reception.session conserva el lock durante los futuros pasos. Registro distingue recepción y publicación, preserva primera llegada y rechaza reintentos ambiguos hasta reconciliación. SQLite es adaptador inicial operativo, no elección final para la base de clientes/scores. La publicación final, recuperación completa y SLA de extremo a extremo siguen pendientes.

Se agregaron pyproject.toml sin dependencias de ejecución y CI unitario raíz para Windows/Linux, Python 3.11/3.14. Verificación local en Windows Python 3.14.6; no confundir configuración de CI con ejecución en GitHub ni con aceptación cloud. Los tests del servicio usan dobles; archivos, BD y locks tienen pruebas de componente en temporales.

Nueva instrucción de Tomás: no habrá cupo fijo de envíos. Cada estrategia tendrá su propia regla y se guardarán sus decisiones para medir desempeño y cantidad de contactos. No se adopta K=3750 ni se impone igual cantidad de contactos. Regla concreta pendiente. Documentado en docs/DECISIONES.md y DAG_EQUIPO.md.

Verificación final del nodo 01: 36/36 pruebas unitarias pasan en Windows Python 3.14.6 desde el proyecto destino. Incluyen archivos, dominio, SQLite, bloqueo y servicio aislados. Aún no hay pruebas de integración ni ejecución Linux/nube. La configuración CI se publica junto con el código, sin dar por ejecutado el workflow.

## Registro de decisiones por nodo (2026-11-29)

Tomás pidió documentar todas las decisiones de cada nodo para validarlas luego con docentes y equipo. Se creó docs/decisiones/PLANTILLA.md y el registro retrospectivo 01-recepcion.md con 12 decisiones, motivos, alternativas, origen, estado técnico y preguntas de validación. Todas las validaciones externas están pendientes. docs/DECISIONES.md funciona como índice; AGENTS.md exige mantener el registro al avanzar. No se cambió comportamiento ni se ejecutaron pruebas por este cambio documental.

## CLI de recepción (2026-11-29)

Tomás señaló que hace falta ejecutar el nodo por terminal antes de seguir con validación. Se implementaron cli.py y __main__.py, y entrypoint churn-pipeline en pyproject.toml. Comando: PYTHONPATH=src python -m churn_pipeline recibir inbox/yyyymm.csv --root directorio. Ayuda, metadatos JSON opcionales, salida JSON y códigos de error diferenciados. Identifica fuentes y configuración efectiva mediante hash; no consume aún config/pipeline.toml.

El comando ejecuta solo recepción, deja RECEIVED y advierte que no hay campaña ni continuación del DAG. Repetir un mes recibido necesita reconciliación (código 5); no se implementó recuperación automática. Se documentó en README, NODO_01_RECEPCION y decisiones 01-13 a 01-15, todas pendientes de validación externa.

44 pruebas unitarias locales aprobadas (36 anteriores + 8 CLI); ayuda ejecutada mediante el módulo real. Integración sigue pendiente. Carpeta Churn_Cloud_Validacion/ apareció como untracked en el proyecto; no se incorporó, modificó ni eliminó por no formar parte de este cambio.

## Consulta sobre despliegue (2026-11-29)

Se documentó docs/DESPLIEGUE_PROPUESTO.md: propuesta de una VM Linux GCP, venv, código fijado a versión y operación en disco persistente separado; acceso IAP/OS Login reutilizando referencia de Clara. DEP-01 a DEP-05 pendientes de validación. El instalador original de Clara no se usa directamente para el código nuevo. Solo puede desplegarse hoy el nodo de recepción, no el DAG completo. No se crearon recursos, no se seleccionó VM ni BD final y no se ejecutaron pruebas en nube.

Tomás consultó si vale la pena Google Workflows. Se documentó DEP-06 como alternativa no adoptada: útil para coordinar servicios/jobs, aporta poco si solo envuelve un proceso en VM. Cloud Run Jobs requeriría contenedores y adaptar el registro/bloqueo local. Recomendación provisional: modularidad y CLI actuales, definir primero DAG/BD y evaluar orquestador después. No hubo cambios de código ni despliegue.

## Primera versión con Python — decisión DEP-07 (2026-11-29)

Tomás decidió construir primero con Python solo como ejecutor, dejando Workflows para después si hay tiempo y ganas. Alcance: un proceso mensual por CLI, nodos modulares, estado persistente y despliegue en nube. La decisión no elimina SQL, la BD ni los dos dashboards. No agregar orquestadores ni distribuir nodos en esta versión. Validación de docentes/equipo pendiente. Próximo paso: definir e implementar el nodo 02 de validación, usando la CLI existente como entrada y reutilizando lo pertinente de Clara.

## Nodo 02 — Validación implementada (2026-11-29)

Tomás autorizó avanzar con validación. Se agregaron schema.py, profiles.py, report.py y validator.py en src/churn_pipeline/validation y CLI validar. Solo biblioteca estándar: no se añadieron dependencias. CSV streaming, original sin cambios, claves/mes/target/esquema/tipos/duplicados bloqueantes; perfiles y cambios de ceros/faltantes/población/fuentes como advertencias. No adopta saneamiento, imputación ni detector de escala de Clara.

Contrato provisional config/validation.json: 152 raw_columns tomadas del spec original, todas requeridas; tokens de faltantes y umbrales experimentales versionados. Diferencias deliberadas: bloquear también duplicados idénticos, columnas requeridas ausentes y numéricos inválidos. Una fila sin features observadas bloquea. foto_mes puede faltar (advertencia, sin agregar columna). Referencia opcional única, válida, anterior y del mismo contrato; se rechaza referencia futura. Umbral poblacional comparado con diferencia de conteos para no perder el caso exacto de -10% por redondeo float.

CLI: python -m churn_pipeline validar input/yyyymm.csv --report reports/validacion_yyyymm.json. Opciones --schema, --month, --metadata y --reference. Código 6 si errores de datos; 0 si solo advertencias o validación aprobada. No abre el registro de recepción ni avanza el mes: comandos independientes por ahora. Reportes sin IDs ni valores individuales, muestras de hasta 5 líneas por regla/columna; hashes de archivo, contrato y metadatos.

Contrato docs/NODO_02_VALIDACION.md y decisiones 02-01 a 02-15 en docs/decisiones/02-validacion.md. Todas pendientes de validar con docentes/equipo. No hay integración, ensayo con meses reales, benchmarks, modelos ni despliegue. Carpeta untracked Churn_Cloud_Validacion/ se preserva y no se incorpora.

Verificación final nodo 02: 79/79 pruebas unitarias locales aprobadas en Windows Python 3.14.6 (35 nuevas). Ayuda real de validar y carga del contrato de 152 columnas verificadas. No se ejecutó integración ni procesamiento privado. Próximo paso: contrato del nodo 03 y diseño de base de datos.

## Integración de nodos 01 y 02 (2026-11-29)

Tomás pidió prueba de integración. Se agregó pipeline.py con receive_and_validate y validate_received, composición real bajo Reception.session: original/hash/metadatos coherentes, reporte por intento y ValidationRejected que dispara FAILED cuando no pasa validación. Una validación aprobada queda RECEIVED, nunca publica el mes. APIs Python parciales; no se agregó comando mensual completo.

Seis tests en integration_tests/test_nodes_01_02.py usan contrato de 152 columnas, CSV sintéticos, FileStore, FileLock y SQLite reales, sin mocks. Casos: válido, target rechazado, corrección tras duplicados conservando primera llegada/originales, repetición inconclusa, concurrencia y alteración del original entre nodos. Los seis pasan localmente en Windows Python 3.14.6. CI raíz actualizado para ambas suites por separado. Documento y decisiones INT-01 a INT-04 en docs/INTEGRACION_01_02.md; validación externa pendiente. No se probaron datos privados ni nube.

## Nodo 03 — Ingesta (2026-11-29)

Tomás indicó seguir después de integración 01+02. Se implementó ingestion/rows.py y sqlite.py con adaptador SQLite inicial compartiendo state/registry.sqlite3. Tablas ingestion_schema, ingestions (una por mes) y clientes_mes (clave mes/cliente y columnas REAL nullable). Carga por lotes en BEGIN IMMEDIATE con rollback completo; conteo/hash/versiones y estado INGESTED en la misma transacción. IDs/mes INTEGER, cero separado de SQL NULL. No hay saneamiento ni reemplazo automático de meses.

Nuevo estado INGESTED permite reintentar una carga completa; RECEIVED inconcluso sigue bloqueando hasta reconciliación. Reutilización exige mismo archivo, metadatos, contrato, código y configuración. Conflictos preservan carga anterior; migraciones físicas/versiones se revisan explícitamente. No equivale a publicación y los datos de ingesta pueden permanecer si un nodo posterior falla.

CLI cargar compone nodos 01–03 bajo Reception.session y guarda validación por intento; aún no ejecuta features/modelos/publicación. Pruebas finales en destino: 93 unitarias y 10 de integración locales aprobadas en Windows Python 3.14.6, incluyendo 14 unitarias y 4 integraciones nuevas por CLI real. Ayuda de cargar verificada. Sin datos privados, benchmarks ni nube.

Contrato docs/NODO_03_INGESTA.md y decisiones 03-01 a 03-12 en docs/decisiones/03-ingesta.md. SQLite para clientes es una elección técnica provisional, comunicada en comentario, pendiente de equipo/docentes; PostgreSQL sigue abierto. Próximo nodo: historia y features, previa definición de bootstrap 2019 y semántica/paridad. Carpeta untracked Churn_Cloud_Validacion/ preservada y no incluida.

## Guía de instalación en nube (2026-11-29)

Tomás pidió generar guía progresiva. Se creó docs/INSTALACION_NUBE.md y se enlazó desde README y propuesta de despliegue. AGENTS exige mantenerla con nodos/dependencias/tablas. Alcance: VM GCP con IAP/OS Login, entorno candidato Ubuntu24.04/Python3.12, checkout fijado a 186bfd613ba2b949ba249f0d4b549b8b76d2df91, venv e instalación, suites de tests, directorio de ensayo en /srv/churn/ensayo, creación explícita de SQLite vacía y carga CLI 01–03.

Incluye consulta read-only de la base, backup SQLite mediante API más originales/reportes bajo lock y copia fuera de VM. Advierte que restaurar operativamente requiere mismo root absoluto y versión porque registro guarda rutas y configuración. Restauración completa, entorno fijado y aceptación de nube pendientes. Toda evidencia de destino marcada pendiente; no se crearon recursos, no se instalaron paquetes ni se ejecutaron comandos cloud. Decisión DEP-08 registrada.

Verificación documental: 3 fragmentos Python de la guía parseados con AST y 11 bloques shell comprobados con bash -n. No se ejecutaron sus operaciones de instalación/backup/cloud ni se certificó su funcionamiento en VM. Bloque de preparación usa set -euo pipefail para detenerse ante errores.

## Nodo 04 — Primera parte B0 (2026-11-29)

Tomás indicó seguir tras la guía. Se implementó features/plan.py, sql.py y reader.py: 634 features BASE_EQ/B0 de Clara consultadas desde SQLite, nombres/orden originales, lags exactos por calendario, actuales/deltas/rango W6 opcional y nulos por ausencia. No se adaptó PAQ ni se adoptaron modelos. Se detectó que el flujo de Clara redondea historia a float32 antes de deltas; SQL aplica UDF struct-float32 antes y después donde corresponde, manteniendo raw64 en BD.

Plan config/features_b0.json derivado del spec original, incluidas máscaras conocidas abril/mayo2019 aplicadas solo a features. Nada de saneamiento dinámico ni cambios raw. Falta de meses completos bloquea por defecto (código 7); --allow-missing-history permite ensayo explícito, no aprueba matriz para modelos. Noviembre/diciembre2019 sin target son bootstrap mínimo B0 para enero2020; se reutiliza cargar y no se importaron datos reales/privados.

CLI features MES --root, --plan y --export-csv opcional. Snapshot SQLite read-only bajo lock; resumen con linaje y plan/código en reports/features. CSV opcional en artifacts/features/plan_sha/MES.csv; sin export no se guarda toda la matriz. No cambia estado del mes ni produce campaña. Validación de matrices, PAQ y modelos pendientes.

Golden tests/fixtures/features_b0_golden.json generado ejecutando preparacion_catalogo.matrix original sobre datos sintéticos convertidos a float32, con NumPy2.5.5/Pandas3.1.1 del entorno local. 634 columnas x 3 clientes comparadas exactamente, incluidos nulos, en pruebas obligatorias sin NumPy. Se verifica hash contra referencia y PROCEDENCIA. Generador explícito tools/generate_features_golden.py para desarrollo; no ejecutar para esconder fallos.

Verificación local final: 109 unitarios y 12 de integración aprobados en Windows Python3.14.6, incluidos recorrido real cargar historia/cargar mes/features y paridad de CSV. Contrato docs/NODO_04_FEATURES.md y decisiones 04-01 a 04-12 pendientes de validación externa. No hubo entrenamiento, instalación de dependencias, extracción privada, benchmark de meses reales ni cloud. Guía nube se actualizará para esta versión antes de publicar.

Guía nube actualizada al código ae1e2bb8724a3a2b0bb6e73622312afb79d3f03e: bootstrap B0 sin target, comando features, 109 unitarios/12 integración y backup del plan. Evidencia de ejecución en nube continúa pendiente.

CI verificado después de publicar 2ee5a29: GitHub Actions run 46305342995 terminó success. Esto agrega evidencia de las suites configuradas en CI (Windows/Linux y Python3.11/3.14); no es despliegue ni aceptación GCP. Guía actualizada verificada con AST (3 fragmentos Python) y bash -n (13 bloques shell).

## Features en archivos SQL (2026-11-29)

Tomás pidió mover la lógica a .sql y consultó ejecución directa en BD. Se extrajeron fórmulas, joins y calendario a templates SQL y consulta concreta src/churn_pipeline/sql/sqlite/features_b0.sql con :month. B0 ejecuta el archivo concreto; planes alternativos usan las fórmulas de templates. Metadata de esquema/ingestas/conteos también está en .sql. Python conserva solo coordinación, enlace de identificadores autorizados y UDF churn_f32, que se registra por conexión SQLite para conservar paridad. No afirmar que un cliente SQL sin UDF puede ejecutar esa consulta.

Se agregaron package-data y smoke de instalación en CI (11 SQL assets); código identity ahora incluye .sql. Herramientas render_features_sql.py y check_installed_sql.py. Docs SQL_FEATURES y decisiones 04-13 a 04-16, validación externa pendiente. Suite local: 111 unitarios y 12 integraciones aprobadas en Windows Python3.14.6, incluida ejecución directa del .sql y paridad congelada. No se instaló localmente por faltar setuptools; se verificará el paquete instalado en CI. No se creó BD real ni se ejecutó nube.

Guía nube actualizada al código 8342379d76ff36c23df01f38e88494feaa8105f2, con SQL empaquetado, smoke de instalación y aclaración de registro UDF por conexión. Se mantienen 111 unitarios y 12 integraciones locales aprobados. Instalación real y ejecución GCP pendientes.

CI del código SQL empaquetado verificado: run 46306523258 (fb12614), cuatro jobs Windows/Linux Python3.11/3.14 con success, incluyendo pip install, smoke de los 11 SQL assets y suites completas. Se verificó sintaxis de los fragmentos de la guía. No es instalación ni aceptación en GCP.

## DuckDB elegido y guía de instalación (2026-11-29)

Tomás pidió documentar instalación de BD y stored procedures asumiendo DuckDB. Decisión DEP-09: DuckDB motor objetivo; no interpretar esto como migración ya ejecutada. Guía docs/INSTALACION_DUCKDB.md con entorno `.[duckdb]` fijado 1.5.6, archivo persistente, instalación transaccional ordenada de cuatro SQL, registro de checksums/revisión, verificación read-only, operación con lock único y backup con conexiones cerradas. Guía nube anterior señalizada como prototipo SQLite.

SQL nuevo en src/churn_pipeline/sql/duckdb: esquemas ops/core/util/features/marts, ops.schema_migrations, core.clientes_mes (152 raw DOUBLE; ID BIGINT), util.f32_v1 y features.b0_v1. Macros persistentes para consultas; no procedimientos de control transaccional. Scripts 002/004 derivados mediante tools/render_duckdb_sql.py de contratos/proyección existentes. Paquete incluye cuatro assets DuckDB además de once SQLite; extra opcional, CI ampliado y bases locales ignoradas. Decisiones 03-13 y 04-17, validación equipo/docentes pendiente.

Cinco pruebas SQL DuckDB aisladas aprobadas localmente con dependencia temporal, sin tocar datos privados ni instalarla en el entorno anterior: 634 features exactas contra golden sintético Clara, float32/NULL/overflow, persistencia sin UDF Python, futuro no altera pasado y BIGINT/clave única. CLI, registro, ingesta y lector aún SQLite: migrar antes de cargar datos en DuckDB. Catálogo operativo completo, validación de matriz, modelos/marts, instalación y restauración cloud, benchmark 15 minutos y aceptación pendientes.

Verificación adicional: 111 pruebas unitarias y 12 de integración del prototipo aprobadas; los dos ejemplos Python de la guía ejecutados correctamente sobre una base temporal nueva y luego reabierta en lectura. No se ejecutó instalación en VM ni restauración cloud.

## Migración de recepción a DuckDB (2026-11-29)

Tomás indicó seguir tras guía DuckDB. Alcance de este paso: registro operativo y catálogo; no cambiar CLI hasta poder compartir transacción con ingesta DuckDB. Nuevo database.py con instalación explícita/idempotente y upgrade desde prefijo 001–004, rechazo de ledger desconocido/modificado/discontinuo y rollback DDL+registro. Constructor DuckDBRegistry verifica catálogo en lectura y no instala. SQL 005 agrega secuencia, ops.attempts y ops.publications; activos empaquetados suben a 16.

Adaptador independiente reutiliza Reception; secuencia sustituye rowid, mapeo de filas por description, UPDATE RETURNING en lugar de rowcount, transacciones explícitas por operación. No modificar identidad publicada; referencias a intentos verificadas por el adaptador bajo lock, sin FK en tablas operativas mutables. Publicación y estado atómicos. Decisiones 01-16/17 con alternativas y validación externa pendiente. Guías instalación/nube y README actualizadas.

Pruebas de contrato de registro (7) y recepción/validación (6) parametrizadas mínimamente para reutilizarlas en ambos motores, sin copiar lógica ni modificar comportamiento SQLite. Nuevos controles de catálogo/rollback/orden/identidad. No hubo procesamiento privado, VM, modelos ni cambio de motor en CLI. Próximo paso: ingesta DuckDB con datos y estado en una transacción; luego lector y activación CLI.

Verificación final de este paso: 30 pruebas DuckDB aprobadas (incluyen las 5 SQL previas), 111 unitarias y 12 integraciones SQLite aprobadas en Windows Python 3.14.6. Ejemplos de la guía ejecutados en base temporal: creación, segunda instalación sin cambios y reapertura en lectura con cinco migraciones. Sin instalación cloud.

CI del commit fd8ca81 verificado: GitHub Actions run 46308742460, los cuatro jobs Windows/Linux Python 3.11/3.14 terminaron success, incluyendo instalación del paquete, smoke de 16 SQL y las suites configuradas. No equivale a despliegue o aceptación cloud.

## Instalación local y recorrido DuckDB 01–04 (2026-11-29)

Tomás pidió instalar DuckDB en este ambiente y probar todo con ese motor. Se creó `.venv` propio del proyecto con Python 3.14.6 y DuckDB 1.5.6, más paquete instalado (sin tocar venv del proyecto anterior). Se completaron DuckDBIngestor, DuckDBFeatureReader, migración 006_ingestion y SQL de carga/metadata/llamada B0. CLI inicializar-bd y selección --engine duckdb en recibir/cargar/features; default SQLite conservado por compatibilidad y roots mixtos rechazados. Decisiones 03-14/15 y 04-18, validación externa pendiente.

Ingesta comparte read_rows; normaliza en CSV temporal con precisión e IDs íntegros y carga masiva SQL dentro de la transacción de cabecera/datos/INGESTED. Lector valida catálogo, plan B0 instalado, cobertura y columnas; reutiliza exportación atómica/resumen. No introduce entrenamiento, PAQ ni modelos. No convierte ni elimina SQLite. Entorno/bases/runs fuera de Git; carpeta privada Churn_Cloud_Validacion preservada.

Verificación: 111 unitarias y 12 integraciones SQLite, 44 pruebas DuckDB aprobadas localmente. Se instalaron y verificaron 22 SQL en el paquete. Nuevo tools/smoke_duckdb.py ejecuta CLI instalada sin PYTHONPATH sobre fixture sintético, bootstrap 20191112 y meses 202001–202006, valida enero exacto y replay junio. Base y evidencia quedan en runs/duckdb_smoke; guía docs/ENSAYO_LOCAL_DUCKDB y README actualizado. Tiempos sintéticos no acreditan SLA ni calidad; falta ensayo real, backup/restauración y nube. Pendientes de producto: validación matriz, dos estrategias/modelos, scores, campaña y dashboards.

Ensayo instalado completado: runs/duckdb_smoke/state/churn.duckdb contiene 8 ingestas y 21 filas sintéticas; seis matrices B0 de 3 clientes y 634 features, enero exacto contra golden. Junio repetido ALREADY_INGESTED. Evidencia reports/smoke_duckdb.json con tiempos de 5.180 a 5.741 segundos por mes sintético, solo nodos implementados. No comparar estos tiempos con SLA de volumen real.

Verificación contra paquete instalado (PYTHONPATH vacío): 111 unitarias, 12 integraciones SQLite y 44 DuckDB aprobadas. Ayuda CLI y consulta read-only de las ocho ingestas verificadas después del ensayo. Ninguna campaña publicada.

CI del commit e0984ff verificado: run 46310165916, cuatro jobs Windows/Linux Python 3.11/3.14 success. Incluye instalación del paquete, 22 SQL assets, suites y ensayo sintético completo 202001–202006 por CLI instalada. La base de ensayo local permanece disponible; no hubo despliegue cloud.

## Nodo 05 — Validación estructural de matriz (2026-11-30)

Tomás indicó seguir con pipeline tras instalar/probar DuckDB. Se implementa siguiente nodo: validación de matriz, sin entrenamiento/modelos. Contrato docs/NODO_05_VALIDACION_FEATURES.md y decisiones 05-01/05-05; validación externa pendiente. Se reutilizan receta B0 de Clara y cálculo/exportación existentes, sin cambiar fórmulas ni resultados golden.

Nuevo features/validation.py: conteo/ancho/columnas/IDs ordenados únicos int64 y población igual al snapshot mediante digest de IDs, valores numéricos finitos dentro de rango float32. Perfiles streaming por columna: observados, NULL, ceros, mínimos/máximos; constantes/all-missing advierten y no imputan. Historia parcial no elegible; model_contract_status=PENDING aun con estructura válida. Integrado en calculate de ambos motores, no en rows de bajo nivel.

SQL client_ids.sql por motor (24 assets en paquete). CSV solo se reemplaza después de aprobar validación. Rechazo MatrixValidationError persiste reporte INVALID con output null, devuelve código CLI8 y preserva export previo. Fallos SQL/esquema/historia previos conservan semántica de error; no se consideran aprobación por un reporte viejo. Nueva suite de unidad y prueba DuckDB que sustituye clientes manteniendo cantidad; verifica rechazo y conservación del artefacto. CLI features y smoke incluyen dictamen estructural. Pendientes: contrato concreto de al menos dos estrategias/modelos, integración scoring y reglas propias de enviar, luego persistencia/publicación/dashboards y aceptación real/cloud.

Verificación final nodo05: 121 pruebas unitarias + 12 integraciones SQLite + 45 DuckDB aprobadas localmente (178 total). Paquete reinstalado con 24 SQL, ensayo CLI instalado en runs/duckdb_matrix_20261130 sobre bootstrap y enero–junio sintéticos; seis matrices VALID_WITH_WARNINGS, elegibles para validación de modelo pero modelo PENDING, enero exacto contra golden y replay sin duplicación. Ensayo previo preservado. Sin datos reales, modelos ni nube.

CI nodo05 verificado: commit 54440ce, GitHub Actions run 46447422123, cuatro jobs Windows/Linux Python3.11/3.14 success, incluidas instalación, 24 SQL, suites y ensayo instalado enero–junio con validación activa. No es aceptación con datos reales ni despliegue cloud.

## Errores/warnings persistentes para dashboard (2026-11-30)

Tomás indicó que errores y warnings se necesitarán en el dashboard. Se implementa OBS-01, no frontend: QualityStore y migración007, ops.validation_runs/validation_issues con snapshot JSON canónico inmutable y vistas marts de último resultado por mes+nodo+contrato. Se conserva historial de intentos/recálculos; mismo run_id+contenido idempotente, cambios rechazados, cabecera+issues transaccionales. Incluye éxitos sin issues para no confundir ausencia de problemas con ausencia de ejecución.

CLI DuckDB cargar persiste validación raw antes de ingesta (incluidos rechazos); features persiste matriz válida/invalidada y fallos técnicos por historia/esquema/ejecución. validation_run_id correlaciona JSON y BD. No almacenar texto libre de excepciones ni IDs de clientes en el nuevo registro; solo tipo/código estable y reportes agregados. SQLite y validar ad hoc siguen JSON; errores de recepción/ingesta permanecen ops.attempts. Si BD no está accesible no se promete registro en esa misma BD; se propaga el fallo. No se importan JSON anteriores automáticamente. Documentado en docs/OBSERVABILIDAD_CALIDAD.md, decisiones e instalación.

Paquete suma25 SQL. Pruebas nativas: persistencia, snapshot inmutable, idempotencia, rollback parcial, vistas sin doble conteo y contratos separados; integración CLI revisa corrección raw, historia incompleta y guardado matriz. Smoke extendido espera15 eventos históricos y14 actuales tras reintento. Modelos, dashboards, backfill, volumen real, cloud y validación externa pendientes.

Verificación OBS: 121 unitarias + 12 integraciones SQLite + 51 pruebas DuckDB aprobadas (184 total). Paquete instalado con 25 SQL; ensayo runs/duckdb_quality_20261130 completó bootstrap y enero–junio sintéticos, 15 validaciones históricas/14 actuales y replay sin duplicación. Las dos consultas de dashboard de la guía se ejecutaron en lectura: 14 grupos de estado y hallazgos detallados. Bases anteriores preservadas; ningún modelo, dashboard frontend ni cloud ejecutado.

CI observabilidad verificado: commit 7c6e05d, run46449822806, cuatro jobs Windows/Linux Python3.11/3.14 success. Incluye paquete instalado con25 SQL, suites y ensayo enero–junio con15 registros históricos/14 actuales de calidad. Frontend y aceptación real/cloud pendientes.

## Revisión de scoring y último TP_Experimentos (2026-11-30)

Tomás autorizó revisar modelos de Clara y sugirió último TP_Experimentos como alternativa. Se verificó main remoto/local4c661f51ddc0acecb428204cc7f26effea8f9d88; checkout original video en ese SHA, modificaciones locales de guiones/no versionados preservadas. El código actual sí incorpora Optuna27 mediante770abaa:113 hojas,451 árboles,1653 features y pesoBAJA+2=3 con positivos+1/+2. README/informes previos no describen necesariamente la configuración vigente. SHA params f523e39c6e7cfac4d884935635c7e0698e9caed469e40dad7968c8e47dff6860; SHA funciones c34caa2b82e7beea29487300bfcfe0c7a0fdaaef5fe532ffdb457d6f98775abf.

Notebooks03/05 inspeccionados como JSON, sin ejecutar: guardan predicciones .npy y envíos de4500, sin save_model. No se encontraron modelos exportados en árbol local revisado; no implica que no existan remotos. Último MAIN requiere recuperar/exportar artefactos o entrenamiento offline autorizado y adaptación PAQ, incluida historia9lags (abril–diciembre2019 para enero2020), faltantes/máscaras/paridad.

TAR de Clara inspeccionado en streaming sin extraer, cargar LightGBM ni ejecutar inferencia. Nueve model.txt del snapshot201912 con SHA correcto y feature_names idénticas al record. BASE_EQ634 columnas (3semillas) coincide exactamente con planB0; PAQ1653 y RED108 no. Los pesos existentes usan52 hojas/297árboles, no los113/451 del último MAIN, aunque parámetros de selección incluidos estén actualizados. train_months declarados201903–201910; integridad no sustituye auditoría de entrenamiento/target/pesos. Hay copia de modelos en snapshot202006; no se adoptó. Evidencia adicional aportada por Clara declara ensayoGCP; no se ejecutó ni se transfiere esa aceptación a nuestro pipeline.

Docs REVISION_CANDIDATOS_SCORING, NODO_06_SCORING y decisiones06. Inventario config/scoring_candidates.json explícitamente REVIEW_ONLY, todo disabled, sin datos/pesos privados ni metadatos completos. Recomendación abierta MAIN27+control o ruta inicial BASE_EQ+RED; no elegir ni activar automáticamente. Ambos cupos heredados3750/4500 se descartan para nuestro contrato. Definir target/calibración/regla propia de enviar solo con2019; no interpretar score ponderado como probabilidad calibrada BAJA+2.

Verificación estática: hashes de9pesos y listas completas, comparación de634columnas B0, AST de parámetros y lectura de notebooks; no pruebas de inferencia, importación, entrenamiento ni cloud. Solo documentación/inventario, sin cambios runtime; no se repitieron suites sin modificación de código. Próximo paso: elegir ruta y preparar receta/artefactos/contrato. Equipo/docentes pendientes.

## Adaptación autorizada MAIN/Optuna27 + BASE_EQ (2026-11-30)

Tomás pidió adaptar MAIN de Experimentos junto a un modelo de Clara. Se prepara pareja MAIN27+BASE_EQ (comparación), sin activar pesos ni definir enviar todavía. Nueva receta config/features_paq_main.json con1653 columnas,30 curadas y máscaras23+2 del MAIN más máscara Visa adicional en MVH, FOTOS9 (10 fotos con actual). Fuente original4c661f5 congelada solo funciones de features y constantes en referencias/experimentos_main_4c661f5, con hashes/procedencia; TP_Experimentos y Clara no modificados.

Compilador tools/render_paq_sql.py genera macro SQL features.paq_main_v1 en migración008 y consulta por recurso. Clase PaqPlan y selección por --plan en lector DuckDB; SQLite rechaza PAQ. No dependencias numéricas nuevas en runtime, no entrenamiento. Cálculo preservesFloat32/NULL/ratios/ranks mensuales con empates y cero_fijo, máscaras por receta sin modificar raw. Validación de matriz y QualityStore reutilizados con hash de plan diferente. Catálogo8, paquete27SQL.

Golden generado ejecutando funciones originales con NumPy2.5.5/Pandas3.1.1 sobre datos sintéticos. Coincidencia exacta enero2020(5×1653) y junio2019(3×1653), incluidas máscaras y límite de historia. Herramienta explícita generate_paq_golden de desarrollo, no usar para ocultar regresiones. Pruebas nativas sin NumPy, futuro no influye, raw intacto, export y rechazo de recetas/SQLite.

tools/smoke_main_baseeq.py ensaya ambas recetas enero–junio con bootstrap sintético completo desde paquete instalado, sin modelos. Documentos PAQ_MAIN_ADAPTACION y decisiones04-19/22,06-05. Próximo paso: recuperar/exportar MAIN o entrenamiento offline acordado, contratos de modelo/score/calibración/envíos y persistencia. Los20 seeds corresponden al notebook de producción original, no se entrenaron ni se fijó automáticamente el nuevo release. Datos reales, benchmark, cloud y validación externa pendientes.

Verificación PAQ: 121 unitarias +12 integraciones SQLite +57 DuckDB, 190 total aprobadas. Paquete instalado con27 SQL; ensayo runs/main_baseeq_features_20261130 completó ambas recetas enero–junio sintéticos, cada una con validación y quality_run_id, y comparación exacta PAQ enero contra referencia. Evidencia reports/main_baseeq_smoke.json; sin modelos, entrenamiento ni campañas. Consultas complejas y muestras pequeñas no certifican latencia de volumen real.

Seguimiento: CI del commit965a930, run46456247352: Linux Python3.11/3.14 success; Windows3.11/3.14 seguían en suite DuckDB en la última consulta. No declarar CI completo hasta verificar esos jobs. Se consultó a Tomás si hay pesos MAIN exportados en otra ubicación o si preparamos entrenamiento offline2019; sin respuesta todavía, no se ejecutó entrenamiento ni inferencia. La adaptación actual cubre recetas y su validación, no un release operativo de modelos.

## Entrenamiento MAIN offline en nube — 2026-11-30 (en curso)

Tomás pidió entrenar una vez con2019 y guardar, más tutorial para desplegar modelos nuevos. Después dijo parar y correr en nube: se interrumpió descarga local de competencia02; queda un .csv.gz.part ignorado, no hubo entrenamiento local. Se había instalado LightGBM4.7.0/NumPy2.5.5/SciPy1.18.1 en el venv propio del pipeline, sin modificar el entorno del experimento anterior.

Se usa VM Spot existente de experimentos con12vCPU/256GB, proyecto proj-uba-261025192707274, zona northamerica-northeast2-a, nombre to-256ram-12vcpu-20261102-233922. No fijar globalproject/zone de gcloud. Directorio remoto nuevo: /home/tomas_henseler/tp3_main_release_20261130. Fuente en solo lectura: /home/tomas_henseler/optuna_paq_p3_20261113; intérprete existente /home/tomas_henseler/experimento_historia/.venv/bin/python (Python3.14.4, NumPy2.4.3, DuckDB1.5.5, LightGBM4.7.0). Mantener entorno idéntico al reanudar; las versiones entran en firma de corrida. No modificar directorios anteriores.

Preflight cloud aprobado: base201901–201912 con1.563.565 filas, targets posteriores a201910 nulos, reconstrucción independiente de clase por secuencia2019 exacta, filas03–10/IDs del cache iguales al parquet. Ocho huellas blake2b16 originales correctas, dtypefloat32, sin infinitos, columnas exactas contra config/features_paq_main.json. Entrenamiento usa1.037.551 filas03–10, positivos BAJA+1/+2, pesoBAJA+2=3, MAINOptuna27 451árboles y20semillas de producción originales. No usa2020. Score binario ponderado, no probabilidad calibrada BAJA+2; política enviar sigue null.

Entrenamiento iniciado por supervisorPID4124; hijo inicialPID4125. No declarar finalizado: último estado observado, primera semilla294103 entrenando, backups exitosos (BACKUP0). Logs remotos training.log/supervisor.log; checkpoints en release/state.json; manifest.json aparece solo después de20. Timer systemd tp3-main-safety-stop-20261130 a4h y apagado+3min al terminar. Una primera conexión encontró VM terminada; se encendió y el arranque/acceso posterior pasó. No se conoce causa del apagado inicial; no atribuir preempción sin evidencia.

Auto-review rechazó primer lanzamiento porque el respaldo a bucket no tenía autorización explícita. Se consultó y Tomás respondió Sí, guardar respaldo en ese bucket. Prefijo autorizado: gs://tomas_henseler_buckito2026/tp3/models/main-opt27-2019-20261130-v1. Segundo lanzamiento autorizado exitoso. Respaldo periódico30s y final; disco persistente conservado si fallan copias. No borrar VM/disco. Al retomar: consultar logs/estado y manifest, verificar20 pesos y roundtrip, respaldo final, instalar en artifacts ignorado si corresponde y confirmar VM apagada. Si terminó con error, inspeccionar antes de reanudar; usar mismo entorno, inputs e ID.

Herramientas versionadas tools/train_main_2019.py y cloud_train_main.py (supervisor parametrizable), tools/model_release.py verify/install sin activar. Primer job remoto usa un supervisor equivalente con rutas/prefijo fijados en su carpeta; no sustituirlo mientras corre. Instalador verifica hashes, metadata, fechas, features y ensemble completo; copia por staging+rename a artifacts/models/releases/<id>, idempotente, no sobrescribe IDs. Tutorial docs/MODELOS_DEPLOY.md y decisiones06-06/10. Extras models y training opcionales, no dependencias pesadas en ejecución mensual de features ni CI.

129 unitarias aprobadas localmente (121previas+8releases); fixtures de releases solo cabeceras sintéticas, no prueba de entrenamiento. No se repitieron integraciones SQL sin cambios de SQL. CI anterior965a930 run46456247352 se confirmó después: cuatro jobs Windows/Linux3.11/3.14 success. Nueva corrida CI pendiente. Cloud training no certifica instalación del pipeline/DuckDB1.5.6 mensual, paridad SQL de volumen real, calidad fuera de muestra, SLA, campañas ni aceptación del TP. Próximo nodo aún: consumidor MAIN+BASE_EQ, contrato/semántica de score, reglas propias de envío y persistencia.

Checkpoint real confirmado: semilla294103 guardada tras240.622s, roundtrip_exact=true, SHA256 cff6e046252a9d0c2e3e5a2e892c3f67cfd8a5a4c3e7e8e25f9903e29417ec50; semilla342929 en entrenamiento (1/20 completada). Timer de seguridad activo. Estimación orientativa con esa primera semilla: unas75min adicionales, sin garantizar duración. Verificar estado real al retomar.

## Nodo06 parcial: consumidor de scoring — 2026-11-30

Tomás pidió seguir construyendo mientras entrena. Implementados src/churn_pipeline/scoring.py y CLI puntuar, exclusivamente DuckDB con release/plan explícitos. Se movió verificación/instalación a src/churn_pipeline/releases.py; tools/model_release.py es wrapper compatible. No se modificó entrenamiento en curso ni herramientas de exportación.

NativeEnsemble exige manifest completo/integridad, plan, LightGBM4.7.0, nombres/orden y número de árboles. Adaptador inicial limita semántica a positivos BAJA+1/+2 y pesoBAJA+2=3; BASE_EQ no se asume equivalente. Infiere float32 con None→NaN, promediofloat64 y verifica cada score/modelo antes de promediar. score_month procesa4096filas por lote (configurable), lee matriz/población del mismo snapshot, revalida historia/cobertura/estructura y escribe CSV intermedio atómico por runid. Solo numero_de_cliente,score; no probabilidad calibrada ni enviar/campaña ni persistencia de scores cliente.

CLI usa operation.lock y reportes agregados por intento; QualityStore admite06_SCORING sin SQL nuevo, contrato plan+manifest y errores/warnings persistentes. Dictamen modelo VERIFIED tras inferencia completa; advertencias UNCAlIBRATED_WEIGHTED_SCORE/CONSTANT_SCORE. Caída entre CSV y registro puede dejar artefacto huérfano, nunca publicación mensual. Se documentó reconciliación pendiente al componer el DAG final. Nuevo intento de scoring no repite ingesta ni marca mes publicado.

Pruebas locales:140unitarias aprobadas, incluidas11nuevas de scoring/CLI; test nativo usa árboles manuales sintéticos, prueba missing/float32 y promedio de dos modelos, no entrena localmente. Suite QualityStore DuckDB7pruebas aprobadas (una nueva verifica nodo06 en vistas). CI agrega dependencias opcionales de inferencia en Linux3.11 para no omitir prueba nativa en todas las plataformas; otras combinaciones podrán omitir ese único test si no tienen extra. No cambios en migraciones ni fuentes originales.

Última nube observada:3/20modelos guardados y verificados, semilla677561 entrenando, backupsBACKUP0. Semilla161093 tardó241.343s conroundtrip_exact=true. No declarar ensemble terminado ni usar pesos parciales para puntuar. Tutorial/instalación/decisiones06-11/14 actualizados. Pendientes: ensayo real consumidor tras release20/20, importar BASE_EQ con contrato completo, reglasenviar/calibración, nodos de persistencia/publicación/dashboards y SLA real.

Verificación final de este avance: paquete reinstalado y probado sin PYTHONPATH,140unitarias y12integracionesSQLite aprobadas;27SQL empaquetados y ayudas puntuar/model_release verificadas. QualityStoreDuckDB7pruebas ya aprobadas. Intento de instalación sin build-isolation falló por falta de setuptools en el venv; instalación estándar aislada resolvió sin cambios de dependencias productivas. CI anteriora74155b run46503678512 terminó success. CI de este avance todavía pendiente de push.

Checkpoint posterior observado:4/20modelos guardados y verificados, semilla431077 entrenando; BACKUP0. Semilla677561 tardó242.829s conroundtrip_exact=true. El entrenamiento continúa, no se modificó el supervisor ni se inició otra corrida.


## Nodo07 — persistencia automática de scores (2026-11-30)

Tomás confirmó que el producto final debe correr desatendido: CSV completo en input/ dispara todo hasta campaña/dashboards. Los comandos por nodo son construcción/diagnóstico, no el procedimiento final. Se propuso como próximo paso persistir scores y respondió dale; se implementó nodo07, manteniendo watcher/composición final pendientes.

Nueva migración009_scores.sql: core.model_releases (contrato inmutable), core.score_batches (fuentes/hashes/código/población/lote único mes+estrategia+release), core.scores (PK por lote+cliente, score finito0..1). Vistas marts.scores y marts.score_summary. Las3tablas quedaron en core para conservar FKs: prueba inicial detectó que DuckDB no permite FKs entre esquemas; no se editó ninguna migración aplicada/publicada anterior. Catálogo9migraciones,28SQL empaquetados.

ScoreStore valida dictamen modeloVERIFIED/historia/cobertura, SHA del CSV antes/después, cabecera, IDs enteros exactos, duplicados y scores; compara ingestas referidas y población con BD. Staging masivo VARCHAR→casts SQL y transacción única release+cabecera+scores. ID lógico por mes/estrategia/release/manifest/plan/fuentes normalizadas. Replay idéntico ALREADY_STORED; cambio de archivo (incluida representaciónCSV), contrato/fuentes/scores genera conflicto sin reemplazar. Nuevo release puede coexistir. No clasifica score ponderado como probabilidad calibrada ni decide enviar.

puntuar encadena persistencia automáticamente bajo operation.lock. Recuperación persistir-scores --report <reporte06> --root <runtime> no recarga modelos ni recalcula features. Reporte06 no se reescribe después; reporte/evento07 separado con nodo07_PERSISTENCIA_SCORES, statusVALID y storage_status, o ERROR sanitizado. Si BD confirma y luego falla reporte, replay recupera lote sin duplicar. No publica mes/campaña. Decisiones07-01/06, docs/NODO_07_PERSISTENCIA_SCORES.md, guías BD/nube/observabilidad y requisito desatendido actualizados.

Verificación local:141unitarias y12integracionesSQLite aprobadas contra paquete instalado sinPYTHONPATH;28SQL comprobados. SuiteDuckDBcompleta67pruebas aprobada (incluye8ScoreStore y composición featuresB0 real→predictor sintético→CLI→BD→recuperación). Una prueba adicional posterior de upgrade008→009 preservando clientes aprobada:68DuckDBdistintas/221totales. Rollback inyectado tras cabecera deja0filas en las3tablas; pruebas de conflictos, población, NaN/infinito/rango, IDfraccionario/duplicado y versiones coexistentes. NativeLightGBM fixturemanual previo sigue pasando; no se entrenó localmente ni se usó ensemble cloud incompleto.

CI anterior55ec01d run46506178551 falló en Windows3.14 por test_database_cannot_be_output: fixture reader.path sin resolver difería de output.resolve bajo rutas cortas del runner. Se corrigió comparación normalizando ambas rutas en scoring.py; prueba local pasó. Otros jobs se cancelaron por fail-fast. No atribuir éxitoCI a ese commit. CI del nuevo avance pendiente de push/verificación.

Incidente cloud: al consultar último respaldo seguía4/20; SSH mostró VMencendida pero sin supervisor ni hijo, sin manifest/cloud_result ni FINAL. No se confirmó causa ni hubo evidencia de reinicio; no atribuir a Spot/SSH/OOM como hecho. Se reanudó con mismo entorno/source/ID/checkpoints mediante servicio systemd tp3-main-training-20261130.service, User=tomas_henseler, WorkingDirectory=/home/tomas_henseler, PATHnormalincluyesnap. Ejecuta /home/tomas_henseler/experimento_historia/.venv/bin/python /home/tomas_henseler/tp3_main_release_20261130/run_cloud_training.py. Timer original4h sigue activo; respaldo autorizado y apagado+3min conservados. Log de supervisor nuevo en journalctl -u tp3-main-training-20261130; training.log continúa en carpeta original. Se actualizó tutorial para usar systemd-run en vez de nohup.

Reanudación comprobada:verificó fuentes y4checkpoints, entrenó431077 en240.319s con roundtrip_exact=true;5/20guardados y330679 entrenando al primer control posterior, servicioactive yBACKUP0. Falta verificar final20/20/manifest, backupfinal y apagado. No reiniciar entrenamiento desde cero ni modificar firma/entorno. Pendientes producto: BASE_EQ, reglasenvío/calibración, publicación/dashboard, ejecutor desatendido y ensayo real/SLA/cloud.

Control posterior:6/20modelos guardados;330679 terminó en242.716s conroundtrip_exact=true. Semilla511579 en entrenamiento, servicioactive yBACKUP0. Estado final del entrenamiento aún pendiente.

## Entrenamiento MAIN completado — 2026-11-30, verificado cerca18:42ART

Usuario decidió esperar hasta terminar. Se observó19/20 y luego se descargó respaldo final completo. cloud_result.json returncode0; training.log COMPLETE20models, segundos3893 en la última invocación reanudada. Los20modelos suman4826.012s de entrenamiento efectivo por semilla (más preflight, incidente/reanudación y backups). Última994321=239.819s, roundtrip_exact=true;20roundtrips verdaderos. No interpretar tiempos del entrenamiento offline como SLA mensual.

Respaldo final en prefijo privado autorizado gs://tomas_henseler_buckito2026/tp3/models/main-opt27-2019-20261130-v1. Primera sincronización mientras el job estaba activo tuvo404 de una generación de state.json reemplazada por un checkpoint nuevo; sincronización posterior completa terminó0 y se verificaron20pesos/manifest. Descarga local artifacts/models/downloads/main-opt27-2019-20261130-v1 con logs/state/training/cloud_result y local_verification.json. Instalación inmutable mediante release.install en artifacts/models/releases/main-opt27-2019-20261130-v1. Ambos ignorados por Git; no subir pesos.

Release manifestSHA256325184af7e6260294731f9549ddf66080d9fb0fdcbbf10b013be9c88b3a8bcc1;20pesos=118.629.319bytes. ModelReleaseverify pasó. NativeEnsemble cargó los20pesos y predijo sobre2filas sintéticas de1653features (todoNULL y ceros), valores finitos0..1; prueba de funcionamiento, no calidad/calibración ni paridadSQL real. Entrenamiento201903–201910 con1.037.551filas, esquema/plan1653, versiones cloud originales preservadas. config candidato actualizadoTRAINED_VERIFIED_NOT_ACTIVATED, enabledfalse; no campaña ni BASE_EQ incorporado todavía.

Se confirmó también CI a30e42e run46509542820 concluido success. Repara fallo anterior55ec01d de normalización Windows; verificar nuevas corridas por separado. Próximo paso: ensayo MAIN real con featuresSQL, BASE_EQ/contrato, reglasenvío/calibración y ejecutor desatendido completo. Al escribir este registro VM seguíaRUNNING durante espera del apagado+3min; registrar estadoTERMINATED cuando se compruebe, sin reiniciarla.

Cierre operativo confirmado por GCP:VM TERMINATED, lastStopTimestamp2026-11-30T21:43:44.876UTC (18:43:44ART). No se emitió stop manual ni se reinició; apagado automático completado. Entrenamiento/backup/verificación/instalación técnica finalizados. Disco y artefactos preservados.

##2026-12-01 — alcance ampliado del ensayo

Tomás retomó para prueba punta a punta, agregó imputación pero confirmó métodoindefinido y autorizó conservarfaltantes. Aclaró que la prueba debe incluir archivosmarketing ydashboardnegocio/DS. Ante pregunta sobre enviar indicó usarMAIN inicialmente y documentar decisión pendiente; se explicitó top4500original como política provisional para ensayo (excepción al requisito final sin cupo). Tomás pidió separar nodoestrategiaenvío y después confirmó incorporar BASE_EQ y ambosmodelos, idealmenteparalelos. Pidió push para compartirrepo.

Implementadoscampaign.py+migración010+apply_send_policy.sql+config provisional4500. Corecampañas/decisiones transaccionales, rankingSQLscoreDESC+clienteASC, replay/export. SeispruebasDuckDB aprobadas. preprocessing.py registra preservación0cambios/métodoNULL como pasoexplícito, sin imputación inventada. Se agregaron3unitarias de política/HTML y144unitarias totales pasaron.

Importado BASE_EQ selectivamente desde tarprivadosnapshot201912:3pesos,hash/columnas/meses03–10/297árboles y roundtripnativo verificados. Nuevo tools/import_clara_baseeq.py reproducible. Pesos en artifacts/models/releases/clara-base-eq-2019-import-v1 ignorados. Target/pesos no documentados: manifiestocomparison_only=True,score_semanticsopaque_binary_score_target_unverified,provenancepending; consumidor solo lo acepta conflagcomparación explícito. Nunca oficial. ScoreStore admite VERIFIED_ARTIFACTS_COMPARISON_ONLY solo para ese caso marcado ysu semántica; no lo presenta como contrato completo.

workflow.py/CLIprocesar+vigilar encadenan recepción1–3,imputaciónpreserve,lecturaSQL+validación+scoring2modelos,guardadoscores,políticas/decisiones,CSVmarketing,2dashboardsHTMLautónomos yrecibo/publicación. Dosworkersspawn con4hilosLGBM/SQL y96GBporworker, soloreadBD/escribenCSVprivado; padreúnicowriter bajo lockrecepción. Lecturafeaturesyscoringcomparten snapshot. Watcher exige.part→rename,first_production_month202001 ignoraCSVbootstrap. Sin--once mantieneespera; erroresdetienen pararevisión. Bundleinmutable+hashes,aliasesconvencionales yready despuésdepublicación. Reconciliacióncompletatodasventanas filesystem/BDaúnlimitación delensayo,documentada. Noafirmar rentabilidad ni probabilidadcalibrada: campoobligatorioprobabilidad reutiliza scorenativo conadvertencia.

Prueba completalocal connativefixturesmanuales (no entrenamiento) aprobada:2estrategias,CSV,ambosHTML,decisiones yreplayALREADY_PUBLISHED sin recalcular. Dashboardsexponen distribución/seleccionados/overlap deambos,calidad/versions/warnings; gananciasetiquetasydriftpendientes. La primera ejecuciónreal todavíaenprogreso al registrar esto.

Cloud:VM existente encendida nuevamente,source/data previos enlectura,jobaislado~/tp3_e2e_20261201. Timersystemdtp3-e2e-safety-stop-20261201a3h. Entornopropio. Se transfirieron source.zip público ysolo3pesosprivadosBASE+manifest porSCP, sinbucketadicional. MAINreferenciareleaseanterior por symlinksolol ectura. PREPARATIONunit tp3-e2e-prepare-20261201 exportóenero2020de~/datasets/competencia_02_crudo.csv.gz excluyendotarget:142.929clientes. Histabril–dic2019 desdeparquetFloat32sinclase,bootstrapvíaCLIreal ~28–33s/mes;bootstrapnoentraenrelojmensual. PREPARATION_COMPLETEobservado.

Unidadtp3-e2e-run-20261201 espera preparación,reinstalaúltimopaquete,arranca vigil ar--once,copiaenero.part→.csv,midecopiainiciohastaexit,correprocesarreplay y escribeE2E_RESULT.json oE2E_FAILURE.json. Logsrun.log/pipeline.stdout.json/pipeline.stderr.log. Programaapagado+10m al terminar pararecuperarartefactos;discopreservado. No declararéxito/SLA hasta verresultado. RecuperarCSVmarketingydashboardsalproyecto(ignorados) yconfirmarapagado alfinal. Cambiosfuentesdespuésdecongelarbundle requierenverificaridentidadcódigo; nopermitirjobsduplicados.

## Ensayos reales y optimización PAQ —2026-12-01

Usuario preguntó por estado/problema y propuso máquina/disco más potentes si hace falta. Se aclaró queVMactual12vCPU/256GB y quefeatures+validación+scoring+entregables sonmensuales; entrenamiento/bootstrapúnicos. Recalcó presupuesto15min y margen para imputación/otrosnodos: no dar poraceptado solo porque termine unmodelo.

Intento1(runtime,unitrun) y2(runtime_fast,unitfast) se detuvieron por guardia derecursos antesdepublicar:workerMAIN~90GBRAM,~18GBtemporales,5–6GBlibresde145GBbootdisk. BASE_EQ terminó y conservóCSV. Sin excepcióndelmodelo ni falloimputación. Se detuvieron únicamente unidadespropias, se verificóinactividady se borraron SOLOdirs.../runtime[_fast]/state/churn.duckdb.tmp conpath.resolveverificadodentrojob. Bases,CSV,modelos,logs intactos. E2E_ATTEMPT1/2_FAILURE.json e intentoslogsretienenincidente; noafirmarSLAparaellos.

011_materialized_paq.sql añadióbarrerasCTE sin editar008; noalcanzóconpoblaciónreal.012_narrow_rank_paq.sql calculalos90rankings/percentiles(cliente,valor)enCTEsestrechosmaterializados yunecliente:evitaventanasanchas. Mismasexpresionesmatemáticas,orden1653,float32,NULL,signo,empatesypoblación. Planhashigual,12migraciones32SQL.6testsPAQconreferenciaNumPyoriginalenero/juniofuturo/máscarasyrawintacto aprobarontanto011como012. No entrenamiento ni cambios delmodelo.

Unitfinaltp3-e2e-final-20261201 crea runtime_final con catálogo12. Preparacióncopiasoloabril–dic2019 desdecore/opsanteriores (attempts e historialQC preservados;secuencias nuevas),excluyeeneroytodoslosscores/decisiones/publicaciones. Temporalenero.part→csvwatcheryDAGrealotra vez. CodepackageSQL012fuenteWindows,manifestplanigual. MAIN20BASE3enparalelo4hilos cadauno; a~4mMAINscorescreciendo,~8GBRAMobservados,23GBdiscolibre. Estadofinalpendientealregistraresto. ResultadoprincipalE2E_RESULT.json;logrun_final.log/pipeline_final.stdout.json/pipeline_final.stderr.log. Apagado+10mtrascierre;timer3hseguía2h21mrestantes. RecogerHTML/marketingalruntreeignorado yconfirmarcierreVM.

Pruebaspreviaspaquete10migraciones:144unit+12SQLite+75DuckDBaprobadas(231distintas),incluyeflujodosNativefixturesconCSV/2HTML/replay.012añadepruebasparidad6aprobadas;seestárepitiendosuiteinstaladaactualcompletacon32SQL. Primerpush e5cfce2enramatp3-pipelineincluyónodoenvío,pipeline,dashboards,decisiones; no pesos/datos/ZIPprivados ni carpetaChurn_Cloud_Validacion. Optimización011/012aúnpendientepushhastaevidenciafinal.

## Cierre documental y resultado real — 2026-12-01

Enero real completó DAG MAIN20/BASE_EQ3 en paralelo:142929clientes,4500envíos por estrategia, MAINoficial. Workflow328.6639s; llegada328.7405s; cota externa conservadora333.35s (no cronómetro exacto). Supervisor posterior falló al parsear barras de progreso; verificador recuperado confirmó CSV/hash, bundle y replayALREADY_PUBLISHED. Quietprogress incorporado en código. FuenteSQL012 preserva receta/plan. Evidencia privada runs/e2e_cloud_20261201, receipt24fe9153bd0c448eabc61a90a4f7f78c, CSVsha8797cfc4c98068845d316a72bf9735ca857b2eba38313b7aac5c517fc63ec497.

Feedback enero con fotos completas enero/febrero/marzo:521BAJA2,608BAJA1,141800CONTINUA. MAIN353B2contactados,ganancia264550000,AUC0.9442311329314567; BASE346,256850000,AUC0.9398088280532882. PayoffMAIN+1072500/-27500; evaluación aislada no alteró modelos/envíos. Catálogo013 y evaluación versionada, dashboards interactivos con mes/modelo y métricas. Código de feedback automático de campañas maduras agregado; secuencia real completa todavía pendiente. JS de ambos HTML compiló vía node:vm.Script; selectores presentes, navegación independiente pendiente. Suites nuevas de evaluación5 y workflow1 habían pasado; no atribuir ejecución completa posterior a todos los cambios.

VM se reinició solo para recuperación de datos/feedback; volvió a apagarse, estadoTERMINATED confirmado. Servidor local8766 solo sirve dashboards, no ejecuta modelos. No se habilitó IAM ni carpetas del equipo.

Tomás pidió toda la documentación previa: creados índice00, tutorialVMpropia, accesoVMcompartida, manualoperación/backup/recuperación, dashboards/métricas, resultado real, DAGvigente, checklist y ficha devolución; actualizado README, tutorialdeploymodelos con activación porconfig+rollback y enlaces desde guías históricas. Organización inspirada en entrega de Clara, sin modificar carpeta Churn_Cloud_Validacion. Proceso nuevo de instalación es documentado, no ejecutado en VM nueva. No hay paquete privado único de distribución todavía: equipo requiere datos/pesos por canal privado. Grupo/docentes deben validar imputación, política sincupo, semántica/calibración, BASEprovenance, seis meses y recuperación.

Verificación documental: 11 documentos principales, 38 enlaces locales sin roturas, snippets Python compilados y argumentos de cinco comandos CLI válidos. Paquete reinstalado con33SQL; render_paq_execution_sql --check confirma1653expresiones/90rankings. Suites locales nuevas:144unitarias y12integración OK; suiteDuckDB completa en ejecución al registrar este punto. Ayuda generalCLI actualizada para reflejar campañas/dashboards. Sin nuevas corridas de nube ni cambios IAM.

## Continuación enero–junio — 2026-12-01

Tomás pidió confirmar push/URL, redactar instrucciones para equipo y completar seis meses. Pushes842afc9(códigoSQL/feedback/UI) y c656e79(documentación) confirmados en origin/tp3-pipeline. Solo carpeta ajenaChurn_Cloud_Validacion sigue untracked, no incluida. URLcompartida https://github.com/thenseler-gmail/dmeyf2026/tree/tp3-pipeline. Mensaje borrador en docs/MENSAJE_EQUIPO.md; no se envió a terceros.

Suite local completa terminada:144unit+12integración+80DuckDB=236pruebas OK; DuckDB788.616s. Distinto de corrida mensual real. Aclarado aTomás que DuckDB está instalado tanto PC(pruebas) como VM(ejecución real). PesosMAIN118629319bytes/20, BASE5413815/3, total124043134bytes; van fuera deGit y no requieren entrenamiento para deploy.

VM encendida por pedido de continuar seis meses. Timer seguridadtp3-six-months-safety-20261201 a2h. Servicio aisladotp3-six-months-20261201, código nuevo project_jan_jun_c656e79, entorno deljob actualizadoDuckDB1.5.6/LGB4.7.0, mismo runtime_final preservaenero/recibo/hash. Instala migración013, registra entregaenero yfeedback ya observado; verifica replay sinrecalcular. Exporta de fuenteprivada5CSVsinclase fuera deinput yentrega2–6 unoauno.part→csv, dosmodelos/fijo4500idénticos, métricas t+2 automáticas. Vigila5GBlibresmínimos ydeadline1100s externo, noafirmaSLA si excede900. Evidencia six_months/STATE.json, RESULT_<mes>.json, FINAL_RESULT.json/FAILURE.json; log six_months.log. Exportfinalprevisto export_six_months/(HTML,CSV,feedback,DBgzip). Programaapagado+15min alfinal/fallo para recuperación. Alregistrar:FebreroPROCESSING,21.75GiBlibres; no declarar seis meses completos hasta evidencia. Confirmar apagadofinal y descargarreportes.

## Resultado final seis meses — 2026-12-01

Supervisor completó PASSED_REAL_JANUARY_TO_JUNE_TRIAL, finished2026-12-01T17:17:44.455219UTC(14:17ART); enero preservado/hash/replay idéntico. Feb347.0788s146184clientes, Mar349.0799s148313, Abr351.0824s148831, May357.0814s150267, Jun358.0795s152712; ambosmodelos4500envíos/mes, todos<900s.12batches/12campañas/6publicaciones/1778472decisiones. Feedback automático maduraJanenMar,FebenAbr,MarenMay,AbrenJun. Totales evaluadosenero–abril MAIN651200000 yBASE609400000. AUC MAIN enero.944231/feb.953900/mar.946968/abr.934355; BASE.939809/.951408/.944195/.932629. MayJun NULL métricas correctas. No usar2020paraajustar.

Toolhost se interrumpió y reemplazó runtime durante espera; no se reinició job. Al recuperar conexión VMyaTERMINATED(lastStop17:33UTC), supervisorhabíaterminadoyapagado. Se encendió solo para recuperar archivos, timerretrieval30m. Descargados export_six_months(DBgzip~358MB,6CSV,2HTML,feedback), six_months(resultados/logs), publications(6bundles). Todo runs/six_months_cloud_20261201 ignoradoGit. Hashes/recibos/6CSV/coberturareales verificados. DBdescomprimidacatálogo13, conteos12/12/6 y métricas8combinaciones recalculadasindependienteconNumPyganancia/SciPyrankdataAUC coinciden≤1e-12. Ver LOCAL_ARTIFACT_VERIFICATION yLOCAL_DATABASE_VERIFICATION. JS conDOMsimulado ejecutó24combinaciones(6meses×2modelos×2dashboards), filtros ypendientesOK; noatribuirinspecciónvisualcompleta. CIc656e79run46693881610success.

Febrerostderr:6FileNotFoundErrorignorados al limpiarsemáforos enweakref/multiprocessingfinalizer, CLIexit0/artefactosvalidos. Otros4mesesstderrvacío. Diagnósticopendiente, gapdeobservabilidadporquewarningruntimeaúnnoentraaDS; documentadonooculto. No cambióscore/modelo nipolítica.

Servidorlocal8766 actualizadoalroot export_six_months/dashboards; nuevoPID56008, ambosHTTP200. Enerooriginalypublicacionespreservados. VMstopmanualsolicitadodespuésdescarga, operaciónGCPdone; confirmarAPIestadoantesfinal. Nuevo doc RESULTADO_SEIS_MESES_20261201, JSONagregadosanitizado docs/evidencia, mensajegrupofinalactualizado yREADME/índice/decisiones/metricasactuales. No se enviaron mensajes externos ni se cambiaron IAM.

Final VM API confirmed TERMINATED; lastStopTimestamp 2026-12-01T11:46:00.193-08:00 (16:46 ART). Local HTTP server PID56008:8766 serves six-month dashboards; only static HTML service remains, no models running. All downloaded artifacts and independent metrics verification passed.

## Diseño de mejoras MAIN — 1/12/2026

Tomás aclaró que la mejora predictiva es de MAIN, propuso imputación y luego indicó frenar hasta que él defina estrategia. No se cambió preprocesamiento ni se entrenó. Después pidió baseline comparable y agregó segunda prueba: ensamble30semillas. Registrado docs/PRUEBAS_MEJORA_MAIN.md: baseline20nulos, imputación20mismassemillas, nulos30(primeras20+10nuevas). No combinar cambios inicialmente; misma validación2019/target/hiper/receta/envíos. Producción20 entrenada03–10 no sirve como holdout de esosmeses; recuperar OOF o reproducir baseline temporal, no confundir evaluación previa10semillas con20. Todoslosmeses2019yaexplorados, reportar limitaciones. Imputación y10semillasnuevas pendientes, no entrenamiento iniciado ni VM encendida.

## Revisión Ridge de compañeros — 1/12/2026

Tomás compartió URLAgustinBerna/experimentos-colaborativos/consolidado/codigo y comentario Zulip(12CPU96GB,fitRidge~6min,miceforest~2h), pidió encontrar código y preparar preguntas. GitHubconector revisó commit7f499d3768bb76f10685d40d1a4b5e6053077e79; E5enagustin/exp_01_imputacion/03_imputar_multivariada.py y copiasidénticas(blob2f84eea965713c11d7347ab066bd0ab24afa2acb). Hasta60kfilas train sampleuniformrowsseed100003, scalerfitmismamuestra, BayesianRidge dentroIterativeImputer(mediana,max10,25vecinas,keepemptyTrue,random100003); joblibscaler+imputer; transform→inverse→np.where soloNAN,Float32. Reutiliza fit para meses, antesdelags.150bases trasexcluir2, no1653PAQ. Docs sklearn1.9.1 confirman vecinas muestreadasporcorrelación, transformsinrefit y n_iter_≤max_iter. Source codeleído,noejecutado.

PeerfinaltrainMar–Aug/testOct, selecciónE0históricaMar–Jun/validAug,fija280árbolesN4323,30semillas. Sinpesobaja2=3 en entrenamiento revisado; targetbinreapariciónt+2distintoMAIN, AUCprincipalbinaria noBAJA2. ResultadosE0ens287017500/.937506 vsE5 295817500/.938120, pHolmganancia.315, soloOctcompartido30semillas noholdoutsindependientes. No trasladar superioridad aMAIN ni 6min aSLAactual. Máscaraspreceros100%y2variablesdrop diferentes.

Tomás agregóflagsimputación y consultó anteslags. Se explicóválidoimputarbaseanteshistoria conreglaigualfit/inferencia, flagsantesrellenar, ausenciafila≠datofaltante, calendarioexacto. HelperExp1numéricousashiftfilas; Exp2flagsusanjoinmesexacto peronuméricosaúnshift. No copiaresa semántica. AdaptaciónMAINrequiereordenlimpieza/máscaras→flags→imputación→featuresSQL,rawpreservado,historiaconsistente,validación yreleasecandidato. Método/flagsdefinitivos pendientes, noimplementación src/noentreno/VMnoencendida. Docs REVISION_IMPUTACION_BAYESIAN_RIDGE y PREGUNTAS_ZULIP_IMPUTACION guardan revisión/preguntascopiables. No se mandó mensaje a Zulip.

## Contrato fit/transform y fallback de imputación — 1/12/2026

Tomás autorizó implementar candidato MAIN con Ridge+flags y enseguida pidió ordenar lógica en nodoImputación. Se acordó fit offline2019 por partición y transform mensual congelado con artefactos versionados. Antes de editar código el asistente propuso fallo bloqueante por artefacto/transform. Tomás lo corrigió explícitamente: FALLAIMPUTACION debe serWARNING y completar pipelineSINIMPUTAR comoactual. Se registra docs/NODO_03B_IMPUTACION.md: éxito con candidatoimputado; fallback con MAINbaselineactual+suplan/pesos, rawintacto, no mezcla parcial/candidatoincompatible, calidadJSON/BD/dashboard/recibo con causa yreleaseefectivo. Contratoactualizado,no implementación ni entrenamiento empezados; no afirmar fallback probado. Mensaje del asistente anterior que decía bloquear queda sustituido.

## Corrección: fallback de imputación con el mismo MAIN — 1/12/2026

Tomás cuestionó por qué cambiar de MAIN si solo cambia completitud de datos. Se aclaró que mismo modelo/pesos puede admitir NaN (documentaciónoficialLightGBM4.7.0consultada); usar automáticamente baseline era propuesta adicional del asistente, no requisito técnico ni instrucción delusuario. Contrato03B corregido: mismo release y esquema con/sinimputación, warning, flagsoriginalesestables/flagsimputado0si no rellena, rawpreservado ydescartarparcial. Evaluar degradación de calidad delcandidato sinimputación en2019antesactivar; soporteNaNno aseguraigualcalidad. Baselineactualcontrolcomparación/reversiónseparado de fallbacks. No código/entrenamiento implementados.

## Implementación y ensayo Ridge 2019 — avance 1/12/2026

Tomás pidióimplementar, medirtransformnofit, comparar ycurvas. Asyncaclaración eligió SOLO MISMOSPESOS conysinimputación, no baselineactualvsmodeloreentrenadoimputado. Se explicó que flags se guardan peroactualmodelo1653noaceptacolumnasnuevas; no utiliza flagscomofeatures. Luegoaceptó2019sep/octcondosmodelostemporales trainMarJul/MarAug respectivamente,20semillasporfold(congeladasentretratamientos), 40modelosen total. OriginalMainMarOctnopuedevalidarsehonestamentesobre2019entrenado. Fuente2019SHA/cache8bloques se verificará ySQLrealparidadantesentrenar. 2020queda seguimiento,30semillasotra prueba.

Implementados ridge.py(fit/load/transform + nodoaplicarwarningfallback/cache), toolsfit_main_imputer, render_ridge_sql ymacrotemporalSQL1653desde012(noeditar migraciones), lectorDuckDBoptionalcache, workflowopcionalporstrategyartifactmanifestsha confallbackmismospesos, informesinput_treatment/dashboardaplicación/timing/warnings. 13migraciones34SQL. sklearn1.9.1/joblib1.5.2/pandasextraopc; CIinstalaextra. Ajuste originalpeerFloat32 desbordófixtureextremo; pasado internamenteFloat64 preservandoobservados/salidaFloat32; repetirSQLtests. 148unitpass, 2workflowintegraciónpass(incluyefaltaimputador→2modelos+marketing+HTML+warning). RidgeSQL3casosen ejecución trasfixnumérico. Estado real todavía pendiente, sin mejoras afirmadas. Herramientacompare_main_ridge_2019 produceparidad preflight, checkpoints modelostemporales, fit Ridge60k/10/25/100003 porfold, warmhistoriaparte, transformmedido ycurvasJSON/CSV/HTMLautónomo. Fitoffline y transformación cacheados, datos/pesosfueraGit.

Consulta adicional delusuario sobre postdelTPExperimentos: releído video/guion_corto yguion originalsinmodificar. Borrador breve exponehistoriacurada, VisaMastercombina sumas de saldos/consumos/limites+ratio saldo/limite, cambiosrelativos simétricos1/2meses, pesobaja2, ensamble y+9Mmensualexploratorio; AUCnoimplicaganancia, pocosmeses. No enviarpostaterceros sininstrucción. Volvióapedir seguirimputación.

## Reanudacion 2/12/2026 ? Ridge

Host de herramientas interrumpido al verificar curva; no se habia iniciado entrenamiento cloud. Recuperado codigo completo y test matematico de ganancia/AUC empatados (OK). 149 unitarias,12integracion,3RidgeDuck (379.560s),2workflow (37.656s) aprobados con Float64 interno. SuiteDuck completa anterior quedo en curso; proceso54288 identificado por ruta/comando propio y detenido para no duplicar con nueva suite iniciada el2/12, log runs/ridge_duckdb_regression_20261202.log. No declarar full84pass hasta ver cierre. Paquete34SQL verificado. VMencendida para preflight/validacion autorizados, timer tp3-ridge-safety-20261202 a4h, sin crear VMnueva ni cambiar entorno original. Faltan ejecucion real y curvas finales.


## Retomada 3/12/2026 ? resultado y precisi?n

Corrida original COMPLETED_PAIRED_2019_EXPLORATORY recuperada del bucket privado; VM apagada autom?ticamente el2/12 17:57ART. Ambos folds20semillas completados. Primera ejecuci?n: septiembre native/Ridge268950000/268950000, AUC.920444873/.915635879; octubre300850000/292050000, AUC.929035113/.923866469. Aplicaci?n6.391/8.790s, nodo13.858/16.904s, fit58.755/64.082s. No declarar estos n?meros definitivos hasta revisi?n precisi?n.

Tom?s autoriz? float64 si necesario. Identificada diferencia: clean original util.f32 es DOUBLE redondeadoFloat32, cacheFLOAT produc?a c?lculos intermediosFLOAT. Generador/macroridge ahora CASTDOUBLE por base; originalsinmodificar, matriz finalFloat32seg?nrelease. Nueva pruebaidentidad(all1653featuresconynulls)exacta pas?266.759s. Suite84original termin?OK1048.239s. Correcci?ncontadorfallback efectivo0/intentadoseparado y prueba3workflow enverificaci?n.

EncendidaVMsolo para reevaluaci?nsinentrenar, timer40min tp3-ridge-eval-safety-20261203, unit tp3-ridge-eval-20261203. Copiaaisladasrc evaluation_src y output evaluation_float64_20261203; originalproject/resultinmutables. ReutilizamodelSHA/imputer/cache, verifica prediccionesnativeid?nticas y AUC/gananciaindependientes SciPy/payoff. Pendiente cierre y descarga, actualizarresultados y apagarVM. HTMLoriginaldescargado enruns/ridge_2019_20261202(nopublicarcomodefinitivo). Pesos/datosfueraGit, produccionsigue nativa.


Cierre3/12: reevaluaci?nFloat64COMPLETED, sinreentrenar40pesosniRidge. Prediccionesnativeexactamenteiguales; AUC/gananciaindependientesOK. Septiembre AUCnative.920444873/Ridge.915639932, ganancias268950000/268950000; octubre.929035113/.923860105,300850000/292050000. Acumulado569800000vs561000000(-8.8M). Bandagain delta-1.436M/-7.990M. Recomendaci?nmantenerMAINnativo,noactivado. Dosmeses2019explorados; no demuestraefecto de reentrenarMAINconimputaci?n. Reporte/curvasagregadosversionables docs/evidencia/ridge_2019_20261203, resultado docs/RESULTADO_RIDGE_2019.md. Modelos/scoresprivados. Workflow3/3OK63.489s, identidad1/1OK266.759s; full84previaOK1048.239s. VMTERMINATED APIlastStop2026-12-03T04:46:48.923-08:00(09:46ART). Descarga finalcompleta. Pendiente30semillaspruebaseparada; no iniciada.


## Dashboards y Quarto — 4/12/2026

Tras traer cambios Ezequiel (HEAD49d7600), Tomás pidió ganancias mensual/acumulada, comparación MAIN/BASE_EQ y contador+detalle de warnings. Implementados gráficos SVG de ambas series hasta mes seleccionado, modelo destacado, NULL sin convertir en0 ni extender acumulado. Página warnings.html con filtros mes/modelo/severidad/búsqueda, sin corte60, feature/descripción/acción/unidad/nodos/runids. Últimos reportes por contrato; mismo SHA/ordinal repetido en05/06 se unifica, contadorporalerta no por filas afectadas. Junio148warningsúnicos; meses1–6:12,25,26,27,9,148. Códigos reales explicados; sin textos de excepciones ni datos individuales. Captura de stderr no persistido sigue pendiente.

Workflow publica los3HTML con hashes/recibo y copia a runtime; replay no recalcula. FixtureJS prueba negativos/cero/NULL/cumulativo/filtros/67registros sintruncar/escape. Datosreales42combinaciones por presentación, totales MAIN651200000/BASE609400000 ene–abr, mayjunNULL. Unit151antesdeagregarpruebaQuarto; tresworkflowOK54.444s; dashboard+template+DuckDB4pruebasOK (repeticiónfinalenlog). HTMLbase en runs/six_months_cloud_20261201/dashboards_20261204, server8767PID63128. Originalexport/nubeinmutable.

Tomás eligió https://jjallaire.github.io/customer-churn-dashboard/. Leído qmd/SCSS; adaptación propia sin copiar datos/logo/Python/fontremota. Template templates/quarto formato dashboard, cinco valueboxes y cards explícitos, temaSCSSsystemfont, recursosincorporados, sinJupyter/R/celdas ejecutables. tools/build_quarto_dashboards prepara fuente desdeHTML agregados, rechazaoutputexistente, render opcional conQuarto. Capa opcional aúnnoactivadaenworkflow/VM. Quarto1.11.9local v3render7.659s/total8.020s. PrimerawebCosmo descartada al elegirreferencia; v2dashboard tenía columnas sincards, usuario lo detectó, corregido a valueboxes/cardsnativos y verificadoestructuralmente. Browserhostindisponible,noseafirmainspecciónvisual. RevisiónvisualdeTomáspendiente.

Final v3 runs/six_months_cloud_20261201/quarto_churn_20261204_v3/_site. Server8768PID32368 reemplaza solo previoPID62336verificadocomando; linksnegocio/data_science/warnings con?v=3 para caché. 42combinacionesJSrealesOKtambiénv3, metricsnative iguales. VMnoencendida, ningúnscore/modelocambiado. Guía docs/DASHBOARDS_QUARTO.md y decisionesnodo09/instalación/métricas actualizadas. Datos/pesosfueraGit, carpetaClaraintacta. Cierre de pruebas:152unitariasOK3.736s, suite espec?fica4/4OK8.174s, tresworkflowOK54.444s. Publicaci?nGit en este avance; solo c?digo/template/docs, no HTML privado generado.


## Correcci?n combos Quarto ? 4/12/2026
Tom?s report? combos vac?os. Causa: Quarto sit?a sidebar despu?s del script; el DOM a?n no contiene filtros al ejecutar. Generador espera DOMContentLoaded con alcance local. Snapshot v4 renderizado, tres pruebas dashboard OK con PYTHONPATH=src; comprobaci?n JS sobre los tres HTML reales exige DOM listo y verifica seis meses, modelos y cambios. Sin inspecci?n visual de navegador. Servidor local solicitado en 127.0.0.1:8769, ra?z quarto_churn_20261204_v4/_site. V3 preservada. Sin cambios de datos, modelos o nube.

Causa confirmada: al normalizar SOLO CRLF→LF en memoria, guard_ranges.csv da exactamente4eddcd0b81b40678bbdd702c07bb8db81e6cd36907b7f5842b1964e6d0e76319, esperado por configuración. CSV del snapshot contiene CRLF. No son rangos numéricos diferentes. Corrección futura: preservar LF explícito para este CSV y verificar hash esperado antes del ensayo; no alterar campañas ya publicadas ni cambiar expected_sha para ocultar diferencia.

Confirmación repeticiónLF: install/pipcheck/SQL OK, guard_preflight OK (load_ranges/load_families reales), init y releases/config OK; RUNNING/bootstrap_201901 al consultar. Preflight de guardia superado, aún no demuestra guardia mensual ni resultadosenero–junio.

Cierre operativo confirmado por API: VMTERMINATED después de descarga/extracción/hashcorrectos. No quedan modelos corriendo ni supervisor activo enVM apagada. Reproducción operativaenero–junio completada; comparación numérica con referencia externa siguependiente.

Confirmacióncloud: preflight201909/201910 completoOK a21:07:39UTC, archivosPREFLIGHT_201909.json/PREFLIGHT_201910.json presentes; controles40pesos/fuente/bloques/SQLnativoexacto e indicadoresverificados. Lanzador pasó aejecucióncompleta21:07:40UTC (repitemecanismo de verificación antesdepreparar); todavíanoresultadosni semillascandidatasconfirmadasalconsultar. MantenerVMencendidahastaterminar,descargarevidencia/verificar/apagaralcierrecomoacordado.

Seguimientoampliación: instalación/versiones/PIP/SQL/7testscontrato enVM completados implícitamenteporentradaalpreflight. PREFLIGHT_201905.jsonyaexiste: primerfolddeMayosuperóparidadSQL/cache ychecksdeindicadores, controlesnativosnuevostodavíaplanificados. PreflightJun–Augencurso,sinerrorregistradoalconsultar; aúnnoafirmar160entrenadosniresultado6meses. Mantenerresultadosanterioresconservados yno cambiarreceta segúnresultadosparciales.

## Preparación de publicación en bayesian-ridge — 9/12/2026

Rama creada desde el estado local de tp3-pipeline (bc04573), conservando el trabajo de este experimento. Se prepararon 50 archivos de código, documentación, referencias originales y resultados agregados. Se verificó que no hay datos, scores individuales, pesos, bases ni backups privados en staging; Churn_Cloud_Validacion/ y debug.log permanecen fuera. Las 13 piezas declaradas por PROCEDENCIA de Missings coinciden en staging con sus hashes; sus bytes originales se preservan, excluyéndolos del chequeo de estilo de whitespace. Código/documentación/gráficos generados pasan ese chequeo tras quitar espacios sobrantes de SVG. El CSV de rangos en staging tiene exactamente la huella LF esperada. La validación local previa al push consta en runs/main_trained_ridge_expanded_20261208/unit_tests_before_push.log. Sin merge del experimento. Tras publicar, regresar a tp3-pipeline y aplicar únicamente el fast-forward de su remoto (30999f3 al consultar).

## Publicación experimental verificada — 9/12/2026

El commit a031eb4 del experimento se publicó en origin/bayesian-ridge y se verificó su SHA contra el remoto. Las 208 unitarias pasaron antes del push (14.211s). No se creó PR ni se mergeó con tp3-pipeline. Se publicaron únicamente los 50 archivos revisados de código, referencias y agregados; datos/modelos/IDs/scores/backups privados quedaron excluidos. VM TERMINATED confirmado. Se prepara retorno a tp3-pipeline para traer sus cambios mediante fast-forward, conservando esta rama experimental para revisión.
