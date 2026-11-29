# Revisión del avance de Clara y propuesta de DAG

Fecha: 2026-11-29. Estado: revisión de código y verificaciones parciales; no es aceptación productiva ni económica.

## Dictamen

Sí, podemos construir a partir de este trabajo. Tiene una base operativa valiosa: calidad causal, features históricas, tres estrategias, fallback técnico, recuperación, hashes y publicación atómica. No reemplazarlo por un desarrollo desde cero.

No cumple aún las condiciones adicionales de Tomás: base de datos persistente y dos dashboards diferenciados. La entrega prepara Google Cloud, pero el README declara que la aceptación en nube todavía está pendiente. No se verificó en esta revisión el entrenamiento ni el contenido del paquete privado.

## Alcance y evidencia

Origen revisado: `Churn_Cloud_Validacion/churn-cloud-entrega-privada/churn-cloud/repositorio`, carpeta hermana del proyecto.

- Leídos README, AGENTS, manifiestos, código de operación, cloud, calidad, features, scoring y pruebas.
- Los 34 archivos públicos declarados en MANIFEST_ENTREGA.json existen y coinciden con sus SHA256. También coinciden los archivos de codigo con cloud/modelo_manifest.json.
- Los 20 archivos Python parsean correctamente mediante AST.
- Ejecutadas las 10 pruebas de test_calidad.py: todas pasan. Entorno disponible Windows Python 3.14.6, distinto de Linux Python 3.14.4 fijado por la entrega; esto NO equivale a aceptación del entorno de destino.
- Hay 38 métodos de prueba en total (29 del motor/calidad/entrega/watchdog y 9 cloud); no se ejecutó la suite completa.
- El intérprete disponible no tiene duckdb y Windows no reproduce fcntl, killpg y symlinks de Linux. No se instalaron dependencias ni se alteraron los archivos de Clara.
- El archivo privado pesa aproximadamente 1,66 GB; no se extrajo ni se copiaron sus datos/modelos. Los hashes anteriores corresponden al código público, no a una verificación del contenido privado.
- No se creó infraestructura, no se entrenó ni se ejecutaron enero–junio con modelos reales.

## DAG actual reconstruido

La configuración e instalación ocurren fuera del presupuesto mensual:

```mermaid
flowchart TD
    A[Plan de VM GCP] --> B[Crear VM Linux mediante apply]
    B --> C[Transferir paquete privado]
    C --> D[Verificar hashes e instalar entorno]
    D --> E[Pruebas sintéticas]
    E --> F[Restaurar diciembre y aceptar enero a junio]
    F --> G[Restaurar snapshot de junio para producción]
```

La operación mensual sigue este flujo:

```mermaid
flowchart TD
    A[Comando churn mes con archivo en inbox] --> B[Verificar código y aceptación del entorno]
    B --> C[Bloqueo exclusivo y copia a input con cronómetro]
    C --> D[Supervisor 850 s y copia original del intento]
    D --> E[Hash, reintento y orden de meses]
    E --> F[Verificar versiones y cargar hasta 9 meses previos]
    F --> G[Validar input y sanear columnas sospechosas]
    G --> H[Preparar datos actuales e historia saneada]
    H --> I[Features y scoring RED]
    I --> J[Features y scoring BASE_EQ]
    J --> K[Features y scoring PAQ]
    K --> L[Elegir PAQ o RED como fallback técnico]
    L --> M[Exigir al menos dos estrategias válidas]
    M --> N[Campaña top 3750 con desempate por cliente]
    N --> O[Crear generación con CSV, clean Parquet y calidad JSON]
    O --> P[Guardar estado acumulado y reporte HTML]
    P --> Q[Publicar generación cambiando symlink current]
    Q --> R[Recibo final y control de tiempo cloud]
```

RED, BASE_EQ y PAQ se ejecutan secuencialmente; cada estrategia promedia tres semillas y su subprocess de predicción tiene timeout de 180 s. Ese timeout no incluye todo el cálculo de features; el supervisor global limita el worker a 850 s. No hay un motor de DAG explícito: las dependencias están expresadas en funciones y comandos.

La ruta idempotente retorna ALREADY_COMMITTED antes del scoring. Los fallos previos a la publicación preservan la generación anterior; un fallo posterior puede dejar el nuevo mes publicado, lo cual se registra para reconciliar.

## Qué conservar

| Pieza | Evidencia | Decisión |
|---|---|---|
| Contrato de input y validación | codigo/calidad.py:39 | Conservar y separar controles de reparación |
| Históricos calendario | seleccion/features.py:31; preparacion_catalogo.py:27; historicas_equipo.py:353 | Conservar semántica y usar como referencia al migrar a SQL |
| Schemas del modelo e IDs | motor_resiliente.py:40–57 | Conservar; son parte de la validación posterior a features |
| Tres estrategias y fallback | motor_resiliente.py:24 | Conservar diseño; confirmar receta y justificación en 2019 |
| Top K determinista | motor_resiliente.py:73; runtime.py:9 | Conservar mecanismo; justificar K=3750 antes de ratificar política |
| Hashes, originales y generaciones | motor_resiliente.py:152; operar.py:6 | Conservar trazabilidad; adaptar consistencia al agregar la BD |
| Supervisor y aislamiento de predicción | operar_prototipo.py:6; runtime.py:37 | Conservar |
| Preparación GCP y aceptación destino | cloud/gcp.py; cloud/operacion.py | Reutilizar; falta validar en la VM real |
| Pruebas sintéticas y CI | codigo/test_*.py; cloud/test_cloud.py; .github/workflows/tests.yml | Reutilizar y ampliar según cambios |

## Hallazgos y prioridades

### P1 — Base persistente ausente respecto del requisito nuevo

`motor_resiliente.py:91–97` abre DuckDB sin ruta para leer/escribir Parquet y cierra la conexión. No crea una base persistente ni tablas de negocio. El estado vive en JSON, los datos en Parquet y las campañas en CSV. DuckDB es un motor de base de datos, pero su uso aquí no implementa el repositorio persistente que Tomás solicita.

Agregar tablas y transacciones para ejecuciones, datos mensuales, scores por estrategia, recomendaciones, controles y etiquetas. Evitar mantener JSON y BD como dos fuentes independientes de verdad.

### P1 — Se descartan los scores individuales de las alternativas

`score()` retorna resultados de todas las estrategias (`motor_resiliente.py:82–88`), pero `run_month()` recibe `output,result,_` en la línea 185. Se guarda únicamente el score de la campaña seleccionada, junto con resúmenes de las alternativas.

Consecuencia: las curvas de ganancia, AUC y decisiones alternativas no se pueden reconstruir directamente al llegar las etiquetas. Habría que volver a puntuar con el entorno/modelos congelados. Guardar desde el inicio cliente, mes, estrategia, versión y score, y las recomendaciones alternativas o su política versionada.

### P1 — No están los dos dashboards ni la evaluación posterior con etiquetas

`render()` en `motor_resiliente.py:144` produce una tabla acumulativa y detalles JSON dentro de HTML. Es un reporte técnico básico válido como punto de partida, pero mezcla públicos y no implementa dos vistas. `gain_status` queda en pending_no_labels; no hay ingesta de etiquetas, join temporal ni actualización de métricas supervisadas.

Agregar dos vistas sobre resultados persistidos y un flujo independiente de evaluación tardía. No inferir BAJA+2 por ausencia salvo que su definición y completitud estén formalmente verificadas.

### P1 — Saneamiento automático experimental y cobertura insuficientemente acotada

`calidad.py:85–117` marca columnas completas como NaN por ceros masivos, faltantes, constantes o cambios de escala. Es una política deliberada, no un diagnóstico probado. La prueba `test_detector_cannot_distinguish_real_zero_shift` reconoce explícitamente que puede tratar un cambio real como un defecto.

Además, columnas ausentes se completan con nulos (`calidad.py:61–75`). El bloqueo global en `motor_resiliente.py:29` solo exige alguna observación finita en la matriz actual; no define mínimos de cobertura por cliente, grupo o estrategia. Un modelo puede producir scores variables con información muy incompleta.

Separar detección, decisión y tratamiento. Definir para cada regla cuándo advertir, degradar o bloquear; persistir motivos y cobertura. Un NaN permitido por LightGBM no demuestra que la campaña tenga información suficiente. Mantener la política actual congelada como versión de referencia, sin editar la entrega de Clara.

### P2 — Tiempo e idempotencia requieren reconciliación más explícita

En `cloud/operacion.py:148–154` se comprueban los 900 s después de publicar. Es posible publicar y luego registrar FAIL por tiempo; el worker también puede morir después del cambio de current y antes del recibo. El motor documenta ese caso, pero conviene representar separadamente entrega publicada y cumplimiento de SLA.

También, un reintento idéntico termina sin generar campaña nueva, pero el wrapper lo registra como PASS de la ejecución actual y vuelve a medir. Conservar el primer instante de llegada/publicación; no interpretar el reintento rápido como cumplimiento del intento original. No se encontró una garantía de salida ante cualquier entrada: el timeout evita bloqueo, no asegura una campaña válida.

### P2 — Validaciones esenciales mediante assert

`runtime.py:32` y buena parte de `aceptar_destino.py:20–37` usan assert. Python con optimización puede deshabilitarlos. La operación documentada no activa optimización, por lo que no demuestra un fallo presente, pero reemplazarlos por validaciones explícitas al profesionalizar la aceptación evita una dependencia accidental del modo de ejecución.

### P2 — Trazabilidad del entrenamiento y aceptación cloud todavía por demostrar

El README declara entrenamiento marzo–octubre de 2019. El runtime valida un cutoff relativo al mes procesado, pero eso solo no prueba el origen completo del entrenamiento ni impone por sí mismo el tope absoluto 201912 para futuras versiones. Revisar manifiesto de entrenamiento, dataset, selección y política K antes de certificar cumplimiento.

La preparación cloud distingue honestamente ensayo local y nube. No se encontró evidencia desplegada en la carpeta pública revisada. La aceptación captura gce_id y gce_zone cuando están disponibles, pero su ausencia no impide PASS_DESTINATION_TECHNICAL; para certificar nube hay que exigir y revisar esa evidencia específica.

El backup y la restauración ante pérdida de VM están descritos como tareas manuales pendientes, no probados por el código.

## DAG objetivo propuesto

```mermaid
flowchart TD
    A[Archivo mensual disponible] --> B[Registrar llegada, hash y ejecución; bloquear duplicados]
    B --> C[Validar archivo y contrato de datos]
    C --> D[Cargar staging en BD]
    D --> E[Validar carga y consolidar snapshot mensual]
    E --> F[Calcular features causales con historia]
    F --> G[Validar contrato y cobertura de features]
    G --> H[Ejecutar al menos dos estrategias]
    H --> I[Validar y guardar todos los scores]
    I --> J[Aplicar política de campaña y guardar recomendación]
    J --> K[Preparar CSV y agregados de reporte]
    K --> L[Publicar CSV obligatorio]
    K --> M[Actualizar dashboard de negocio]
    K --> N[Actualizar dashboard de Data Science]
    L --> O[Verificar entregas y cerrar ejecución]
    M --> O
    N --> O
```

Los nodos representan dependencias, no una obligación de ejecutar modelos en paralelo. El paralelismo se decide después de medir memoria y tiempo; tres procesos con varios hilos podrían empeorar el rendimiento.

Las fallas deben dejar registro aun si no se publica un mes nuevo. La vista de mantenimiento muestra los intentos fallidos; la de negocio conserva la última campaña válida con su fecha visible.

Flujo adicional, fuera de la predicción sin target:

```mermaid
flowchart LR
    A[Etiquetas reales disponibles] --> B[Validar definición, mes y completitud]
    B --> C[Persistir etiquetas versionadas]
    C --> D[Unir a scores y campañas históricas]
    D --> E[Calcular ganancia, curvas y métricas por estrategia]
    E --> F[Actualizar ambos dashboards]
```

## Arquitectura proporcionada

Propuesta inicial, pendiente de acuerdo: una VM Linux de Google Cloud, un único comando Python para el mes y PostgreSQL persistente para datos y resultados. PostgreSQL puede estar en esa VM para el TP; administrarlo allí exige respaldos y una restauración probada. Un servicio administrado es una alternativa operativa, no un requisito para empezar ni un despliegue autorizado.

Mantener archivos originales y modelos como artefactos separados. Generar dos reportes HTML acumulativos desde consultas/agregados de BD permite cumplir sin un servidor web adicional. Si se requieren dashboards interactivos o acceso concurrente, definir la interfaz después; no es necesario para diseñar los contratos.

Una alternativa más pequeña es DuckDB persistente con un único escritor y reportes estáticos. No confundirlo con el DuckDB temporal actual. Si los dashboards consultan la base en vivo desde otros procesos durante la escritura, hay que diseñar y probar la concurrencia; PostgreSQL resulta más natural para ese escenario. Referencia oficial: https://duckdb.org/docs/2.0/connect/concurrency.

No agregar Airflow, Kubernetes, feature store ni servicios distribuidos sin una necesidad demostrada. El ejecutor puede expresar el DAG con funciones y estados explícitos, preservando módulos testeables.

### Tablas mínimas propuestas

| Tabla | Propósito / clave lógica |
|---|---|
| ejecuciones | run_id, mes, hash, llegada, estado, tiempos, código y configuración |
| intentos_etapas | intento, etapa, estado, duración y error; conservar reintentos |
| clientes_mes | cliente y mes únicos; datos validados y procedencia |
| calidad | ejecución, etapa, regla, columna o grupo, métrica y decisión |
| versiones_modelo | estrategia, versión, artefacto, entrenamiento y contrato de features |
| scores | cliente, mes, estrategia y versión de ejecución aceptada |
| recomendaciones | cliente, mes y campaña publicada; score elegido y enviar |
| etiquetas | cliente, mes objetivo, definición de clase, disponibilidad y versión |
| metricas | mes, estrategia, versión y métrica; distinguir sin etiquetas y evaluado |

Las features pueden ser una tabla o vista versionada según costo y reproducibilidad; no es necesario guardar una copia completa en cada intento. Conservar cómo reconstruir la matriz exacta usada.

La BD y los archivos no comparten una transacción. Diseñar publicación con estados prepared/published/failed y recibos verificables: preparar resultados, generar archivos temporales, publicar y reconciliar si hay interrupción. No declarar éxito solo porque un INSERT terminó.

### Migración de features a SQL

No reescribir todas las features de golpe. Usar el Python actual como referencia y migrar primero lags/deltas y agregados sencillos. Exigir igualdad de IDs, orden y nombres, máscaras de nulos, ventanas calendario y precisión de resultados, luego comparar scores y campañas.

Clara ya resuelve correctamente el caso de meses ausentes mediante calendario. En SQL no sustituirlo por LAG de una fila sin comprobar el mes. Preservar diferencias entre ventanas que incluyen t y las que usan solo meses anteriores, el mínimo de observaciones, ranks y tratamiento float32/float64.

### Dashboards

Negocio: fecha y vigencia de campaña, clientes y envíos, distribución de riesgo, segmentos relevantes, política de selección y resultados reales cuando existan. No presentar el promedio del score como tasa esperada de BAJA+2 ni como ganancia estimada calibrada.

Data Science: estado y tiempo de cada etapa, presupuesto de 900 s, intentos fallidos, esquema y calidad de datos, cobertura histórica, drift de features/scores, versiones, fallback, comparación de rankings y, al llegar etiquetas, ganancia, curvas, AUC y estabilidad. Drift informa cambios; no demuestra automáticamente pérdida de desempeño.

## Secuencia recomendada

1. Acordar este DAG y la política de calidad; confirmar receta/modelos existentes sin entrenar.
2. Definir tablas, claves y contrato de publicación/recuperación.
3. Integrar la persistencia de datos y todos los scores conservando inicialmente las features Python.
4. Agregar validaciones de cobertura, flujo de etiquetas y dos reportes.
5. Migrar a SQL únicamente las features justificadas, con pruebas de paridad.
6. Ejecutar suite Linux y aceptación 202001–202006 en la VM; medir copia a entrega, ensayar fallos y restauración.

Este documento no cambia código, modelos, K, umbrales ni infraestructura del trabajo de Clara.