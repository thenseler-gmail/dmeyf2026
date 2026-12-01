# DAG vigente y decisiones pendientes

> **Actualización:** completada y verificada la secuencia real enero–junio. Ver [resultado completo](RESULTADO_SEIS_MESES_20261201.md); las referencias a una secuencia pendiente que siguen describen el estado anterior.

Estado al 1 de diciembre de 2026. Complementa el [DAG inicial](DAG_EQUIPO.md); este documento es el mapa de operación actual.

```mermaid
flowchart TD
  A[CSV completo: part → csv] --> B[01 Recepción, identidad y lock]
  B --> C[02 Validación raw]
  C --> D[03 Ingesta DuckDB]
  D --> E[03B Preservar faltantes: imputación pendiente]
  E --> F[04 SQL PAQ MAIN]
  E --> G[04 SQL B0 Clara]
  F --> H[05 Validación matriz MAIN]
  G --> I[05 Validación matriz BASE_EQ]
  H --> J[06 Inferencia MAIN]
  I --> K[06 Inferencia BASE_EQ]
  J --> L[07 Persistir scores de ambos]
  K --> L
  L --> M[08 Estrategia de envío por modelo]
  M --> N[Registrar campaña oficial y alternativas]
  N --> O[Evaluar campañas anteriores maduras t+2]
  O --> P[09 CSV marketing + dashboards acumulativos]
  P --> Q[Bundle, hashes, recibo, publicación y ready]
```

MAIN/BASE_EQ se calculan en procesos paralelos de lectura; el coordinador es el único escritor. Si falla un modelo no se publica un resultado parcial. El lock cubre el mes completo. Cada validación distingue error bloqueante de warning; eventos/reportes se conservan para DS.

La segunda validación es necesaria: un raw válido puede producir matrices con columnas/orden/tipos erróneos, historia insuficiente o valores no válidos tras SQL. Los faltantes permitidos por el contrato no implican automáticamente error ni imputación.

DuckDB almacena historia, ingestas, calidad, releases, scores, decisiones y evaluación. Python coordina transacciones, modelos y artefactos. Las features históricas y selección por ranking se expresan en SQL versionado. No hace falta un servicio de BD ni Google Workflows para esta versión.

| Decisión | Estado técnico | Qué debe resolver el grupo/docentes |
|---|---|---|
| Imputación | Nodo explícito conserva nulos, cero cambios | Método, ubicación, variables y necesidad de reentrenar |
| Envíos | Top4.500 provisional del MAIN | Política final por modelo sin cantidad fija, definida con 2019 |
| Modelo oficial | MAIN; BASE_EQ alternativa | Criterio para cambiar oficial y procedencia BASE_EQ |
| Score | Nativo bajo columna obligatoria probabilidad | Calibración y significado comercial aceptado |
| Evaluación | BAJA+2 t+2, payoff MAIN, AUC población | Confirmar regla/economía y manejo de etiquetas oficiales |
| Nube | Un ensayo real de enero exitoso | Validar enero–junio, recursos y margen con cambios futuros |
| Operación | Watcher y servicio documentados | Roles, acceso compartido, responsable de costos/incidentes |
| Recuperación | Replay de publicación completa verificado | Reconciliación de cortes y restore independiente |
| Reportes | HTML con mes/modelo y métricas | Curvas de ganancia, drift de referencia, alertas y umbrales |

Entrenamiento y selección de estrategias se limitan a 2019. Feedback de 2020 sirve para seguimiento; no justifica ajustar retrospectivamente las campañas del ensayo. Cada cambio de contrato debe registrar versión, motivo, pruebas y aprobación externa por separado.
