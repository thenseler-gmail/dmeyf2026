# Decisiones del nodo06 — revisión inicial

Fecha: 2026-11-30. Ninguna elección de modelo activa ni aceptación externa.

| ID | Decisión/propuesta y motivo | Alternativa | Origen/estado |
| --- | --- | --- | --- |
| 06-01 | Revisar último MAIN además de Clara con commit/fingerprints y artefactos reales | Usar README antiguo o asumir que todos los PAQ son el mismo modelo | Pedido de Tomás; revisión completada |
| 06-02 | Distinguir candidato/configuración de modelo exportado; inventario review-only, todos enabled=false | Copiar parámetros o predicciones .npy y declararlos modelo operativo | Propuesta técnica; sin activación |
| 06-03 | Exigir receta, target/pesos, orden de columnas, historia y política de enviar por estrategia | Validar solo cantidad de features o importar K anterior | Contrato propuesto; implementación pendiente |
| 06-04 | Conservar BASE_EQ como candidato de control compatible y MAIN27 como candidato del último trabajo; documentar rutas BASE_EQ+RED o MAIN+control | Elegir un principal automáticamente sin resolver recetas/artefactos/política | Recomendación técnica; decisión equipo/Tomás pendiente |

No se modifica Clara ni TP_Experimentos, no se publican pesos/datos ni se inicia entrenamiento/cloud. Validación de docentes/equipo pendiente. [Revisión y evidencias](../REVISION_CANDIDATOS_SCORING.md).
