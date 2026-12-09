# Ampliación MAIN nativo vs BayesianRidge: mayo–octubre de 2019

Tomás autorizó la ampliación el 8/12/2026 después de revisar el ensayo septiembre/octubre. Se mantiene íntegro ese resultado, incluidas sus métricas y artefactos. Se agregan cuatro particiones en un experimento separado y se consolidan **seis meses**, sin volver a entrenar septiembre y octubre.

| Mes evaluado | Entrenamiento de control, candidato e imputador | Modelos nuevos |
|---|---|---:|
| Mayo 2019 | Marzo | 20 controles + 20 candidatos |
| Junio 2019 | Marzo–abril | 20 controles + 20 candidatos |
| Julio 2019 | Marzo–mayo | 20 controles + 20 candidatos |
| Agosto 2019 | Marzo–junio | 20 controles + 20 candidatos |
| Septiembre 2019 | Marzo–julio | Reutilizar ensayo cerrado |
| Octubre 2019 | Marzo–agosto | Reutilizar ensayo cerrado |

Se conserva el [contrato de MAIN reentrenado](ENSAYO_MAIN_RIDGE_ENTRENADO.md): receta BayesianRidge, muestra y semilla, máscaras/152 bases MAIN, 1.653 features de control, 2.413 del candidato, target y peso3, 451 árboles, 20 semillas y promedio. Se conservan corte provisional 4.500 y banda 3.000–6.000, sin optimizar mirando nuevos resultados. No se modifica 2020 ni el pipeline vigente. Estimación operativa: 160 modelos nuevos y 5–8 horas de VM, a verificar con los tiempos reales.

Los folds tempranos tienen menos meses de entrenamiento y menos historia. Se conservan esas limitaciones al comparar por mes: no se presenta la ampliación como seis pruebas independientes con idéntico tamaño de entrenamiento. Todos los meses de 2019 ya fueron explorados previamente; no es un test intacto. La hipótesis y la receta se mantienen después del resultado negativo inicial, sin elegir variantes retrospectivamente.

## Ejecución y controles

El ejecutor `tools/compare_main_trained_ridge_2019.py` admite `--months` y `--train-missing-controls`. El preflight comprueba fuente/bloques, calendario/indicadores y paridad exacta SQL/cache de las features nativas de cada nuevo mes; indica que los controles faltantes requieren entrenamiento y **no los presenta como verificados antes de crearlos**. En la ejecución completa se entrenan y verifican esos controles después de la paridad del mes.

```bash
.venv/bin/python project/tools/compare_main_trained_ridge_2019.py \
  --source /home/tomas_henseler/optuna_paq_p3_20261113 \
  --reference-release /home/tomas_henseler/tp3_main_release_20261130/release \
  --baseline-root /home/tomas_henseler/tp3_ridge_2019_20261202/result \
  --plan project/config/features_paq_main.json --output result \
  --threads 8 --months 201905 201906 201907 201908 \
  --train-missing-controls --preflight-only
```

El lanzador aislado usa rutas absolutas, y repite el comando sin `--preflight-only` solo después de aprobar el preflight. Los parámetros, meses, runner y referencia forman una identidad inmutable de ejecución. Resume únicamente con la misma identidad y los checkpoints de modelos verificados. No reanudar el resultado septiembre/octubre con este código modificado.

Al terminar: `tools/verify_main_trained_ridge.py --root DIRECTORIO_NUEVO` recalcula payoff, AUC por rangos, banda y diferencias de semillas desde scores privados, y comprueba candidatos, controles nuevos, árboles, esquema, hashes e imputadores. `tools/combine_main_trained_ridge.py` exige períodos disjuntos, mismo protocolo y fuente, cobertura mayo–octubre, totales consistentes y curvas a 4.500 coincidentes antes de escribir el consolidado. El ensayo septiembre/octubre ya tiene su verificación independiente conservada.

Mantener modelos, scores y datos fuera de Git; solo publicar agregados cuando Tomás lo indique. Supervisión cada minuto mediante registros, sin notificaciones automáticas al chat. Se conserva la instrucción de mantener la VM encendida durante la ejecución y apagar al cerrar, después de respaldar/verificar.

Estado al definir esta ampliación: siete pruebas específicas aprobadas; entrenamiento ampliado aún no iniciado. No atribuir resultados ni aprobación externa. Registrar ejecución, evidencia y cierre en `MEMORIA.md` y `INSTALACION_NUBE.md`.

## Cierre9/12/2026

160modelosnuevosterminadosyverificados; consolidadoVERIFIED_AND_COMBINED a02:02ART. [Resultado6meses](RESULTADO_MAIN_RIDGE_SEIS_MESES_20261209.md):MAINnativo1639.0M,candidato1615.9M,delta−23.1M;solojuniomejora. Respaldoprivadodescargado/extracción/hashcorrectos,VMTERMINATEDconfirmadoporAPI. AutorizaciónposteriorTomás:publicar código,contratos/agregadosenramabayesian-ridge,sinmerge;volveractualizarprincipal tp3-pipelineparaotraprueba.
