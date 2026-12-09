# Nodo08 — Aplicar estrategia de envío

Pedido de Tomás,2026-12-01: separar la decisión enviar del scoring, ejecutar ambas estrategias y completar el ensayo hasta marketing y dashboards. Usar inicialmente lógica de MAIN y dejar decisión final documentada.

El nodo recibe scores persistidos y política versionada; calcula enviar, conserva decisiones en DuckDB y exporta numero_de_cliente,probabilidad,enviar. No entrena ni cambia el modelo. MAIN sigue siendo oficial; BASE_EQ se compara.

## Política provisional para este ensayo

config/send_main_legacy_trial.json reproduce ENVIOS_PRODUCCION=4500 del MAIN original4c661f5: score descendente, desempate por numero_de_cliente ascendente. Selecciona min(4500,población); no fabrica clientes si son menos. El mismo nodo se aplica a ambos scores para comparar las listas. No se adopta el cupo3750 de Clara.

La regla está marcada PROVISIONAL_FOR_END_TO_END_TRIAL y producción no aprobada. La decisión final permanece PENDING_NO_FIXED_QUOTA_REQUIREMENT, porque Tomás había solicitado una política final sin cupo fijo. No confundir la excepción de ensayo con aprobación del grupo/docentes. Cambiar política tiene hash/ID nuevos y permite comparar decisiones sin recalcular scores ni reentrenar; si cambia preprocesamiento/features, sí habrá que revisar compatibilidad del modelo.

probabilidad conserva el score nativo porque ese es el formato solicitado para el CSV del ensayo; **no es una probabilidad calibrada de BAJA+2**. BASE_EQ tiene target/pesos pendientes de documentación y solo puede ser comparación diagnóstica. Su lista no reemplaza la oficial.

## SQL y persistencia

Migración010_campaigns.sql crea core.campaign_batches/decisions y marts.campaign_summary. apply_send_policy.sql realiza ranking/decisiones masivas. Catálogo10migraciones,30SQL empaquetados. Un lote por score_batch_id+policy_sha256, sin sobreescrituras. Tabla de cabecera y decisiones confirman en una transacción; CSV posterior se puede reexportar por replay. Valida conteo, seleccionados, ranking, scores y regla exacta antes de exportar.

Pruebas DuckDB: prioridad de score, desempate, población pequeña, reexportación idempotente, coexistencia de políticas e invalidación de reglas no implementadas. Cambiar status a producción o pedir expected_gain no implementado falla explícitamente.
Actualización9/12: la rama porcentaje-adaptativo agrega [política adaptativa](POLITICA_PORCENTAJE_ADAPTATIVO.md), seleccionada por config/e2e_trial.json; el contrato top4500 anterior se conserva como rollback. No atribuir esta implementación a aprobación externa.
