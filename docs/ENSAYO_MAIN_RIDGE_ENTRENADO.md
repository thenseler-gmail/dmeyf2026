# MAIN reentrenado con BayesianRidge e indicadores

Contrato concretado el 8/12/2026 tras la instrucción de Tomás de comparar directamente nuestro MAIN usando la receta de Missings. Ejecutor: `tools/compare_main_trained_ridge_2019.py`. No modifica el experimento de mismos pesos del 3/12 ni activa un release.

| Tratamiento | Entrenamiento | Features |
|---|---|---|
| Control MAIN | Faltantes nativos | 1.653 originales |
| Candidato MAIN | Bases imputadas, luego features MAIN | 1.653 originales + 760 indicadores |
| Fallback del candidato | Los mismos pesos del candidato; inferencia sin imputación | Mismas 2.413 columnas e indicadores originales |

El efecto medido es el paquete **imputación + indicadores + reentrenamiento**. No atribuirlo exclusivamente al imputador. Ambos ensambles mantienen target binario BAJA+1/+2, peso BAJA+2=3, 451 árboles, hiperparámetros MAIN, 20 semillas originales y promedio de predicciones. Corte común provisional 4.500, banda 3.000–6.000 y AUC BAJA+2; sin Optuna ni elección del corte mirando evaluación.

## Particiones y tratamiento

Septiembre 2019 se evalúa con train marzo–julio; octubre con train marzo–agosto. Los períodos ya fueron explorados: no son un test intacto. 2020 queda fuera del experimento. Los 40 modelos de control del ensayo anterior solo se reutilizan tras verificar manifiestos, archivos, fuente, bloques de features, parámetros, target, semillas, períodos y población. Se exige además paridad exacta entre las features SQL nativas y el cache original del mes evaluado.

Orden: limpieza/máscaras MAIN → indicadores originales → imputación de bases → features MAIN por calendario. Raw permanece intacto. Para cada una de las **152 bases MAIN** se añade `__was_missing` (0/1), sus lags calendario de 1 y 2 meses y sus deltas firmados actual−lag. Son 152×5=760 columnas. Un cliente ausente en un mes histórico conserva NULL en su lag y delta; no se toma la observación anterior como sustituto. Los indicadores se calculan antes de rellenar, no pasan por el imputador y son iguales en la ruta imputada y el fallback. Las marcas de reemplazo efectivo quedan como diagnóstico del cache, fuera de los predictores.

Receta del grupo: StandardScaler + IterativeImputer(BayesianRidge), mediana inicial, hasta 60.000 filas uniformes sin reemplazo de train, 25 vecinas, máximo 10 rondas, keep_empty_features y semilla 100003. Se ajusta scaler/imputador exclusivamente con train de cada fold y se aplica congelado a historia, train y evaluación antes de las features.

Adaptaciones explícitas a MAIN: se conservan sus 152 bases, incluidas las vacías, y sus máscaras; no se eliminan dos columnas como en la referencia. La muestra uniforme usa NumPy RNG sobre filas ordenadas mes/cliente, en lugar de Polars, por lo que no reproduce exactamente los IDs del muestreo ajeno. Cálculo Ridge interno Float64 y preservación de observados/salida Float32, como en el módulo ya validado; evita el overflow observado con Float32. Se conserva calendario exacto para todas las features MAIN. No se trasladan los 30 modelos, hiperparámetros o target sin peso3 de Missings. No se atribuyen sus +5 M a este ensayo.

## Ejecución aislada en Linux

Crear venv y directorio nuevos, instalar `.[duckdb,models,training,imputation]` y verificar versiones efectivas. No instalar encima del pipeline mensual validado.

```bash
.venv/bin/python tools/compare_main_trained_ridge_2019.py \
  --source /home/tomas_henseler/optuna_paq_p3_20261113 \
  --reference-release /home/tomas_henseler/tp3_main_release_20261130/release \
  --baseline-root /home/tomas_henseler/tp3_ridge_2019_20261202/result \
  --plan config/features_paq_main.json --output /RUTA_NUEVA/result \
  --threads 8 --preflight-only
```

Después del preflight aprobado, el mismo comando sin `--preflight-only` prepara tratamientos y entrena 40 candidatos (20 por fold). Un fallo de tratamiento bloquea **el ensayo**, para no presentar un fallback como imputación exitosa; no cambia el contrato del producto de continuar con warning. Checkpoints por semilla verifican firma y hash del modelo. Los manifiestos del candidato son contratos experimentales y no releases activables por el pipeline actual.

Salidas privadas: protocolo, identidades de fuentes/artefactos, modelos, scores por semilla, resultados por fold, curvas CSV y `FINAL_RESULT.json`. Reportar por separado diferencias de ensamble y promedio de semillas, además del desempeño del candidato sin imputación. Medir fit y transform separados; una evaluación offline no acredita el SLA mensual ni la integración con el refresco vigente de cuatro meses/tres semillas.

Estado técnico: ejecutor implementado; cuatro pruebas locales de indicadores/calendario/particiones aprobadas y suite de 205 unitarias con fuentes actuales aprobada. Preflight real, entrenamiento y resultados propios pendientes al crear este documento. Validación del equipo/docentes pendiente. No publicar ni promover automáticamente.

## Cierre8/12/2026

Entrenamiento40/40candidatoscompletado; [resultado verificado](RESULTADO_MAIN_RIDGE_ENTRENADO_20261208.md). Control569.8M/candidato565.4M,delta−4.4M a4500por mes; AUCmenorenambosfolds, bandamedia3000–6000levementemayor. Nopromoveresta configuración. Ambosimputadores10rondasconConvergenceWarning, sinfallbackdurantetratamiento. Respaldo privado descargado/verificado yVMTERMINATED. Validezlimitadaaestosdosmesesexplorados; comparaciónmásmesesporacordar.

## Ampliación autorizada8/12/2026

Tomás confirmó ejecutar la opción recomendada mayo–octubre2019: agregarMayAug conservandoSepOct sinreentrenarlos. [Contrato ampliado](AMPLIACION_MAIN_RIDGE_2019.md). Nuevos --months y --train-missing-controls entrenan80controles+80candidatos en outputaislado despuésdeparidadSQL; receta,20semillas y políticaiguales. ResultadoSepOct permanececerrado. Preflight ampliado enVM, noresultadosadicionalesaún.
