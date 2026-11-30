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
