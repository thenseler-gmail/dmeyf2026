# Resultado real enero–junio de 2020

Ensayo completado el 1/12/2026, con código congelado en `c656e79`. Enero conserva su publicación anterior; febrero–junio continuaron en el mismo runtime. Reutiliza BASE_EQ y la receta B0 de Clara junto a MAIN de Experimentos. [Evidencia agregada sin datos de clientes](evidencia/ensayo_202001_202006_20261201.json).

## Ejecución

| Mes | Clientes | Copia → cierre con CSV y dashboards | Estado |
|---|---:|---:|---|
| Enero | 142.929 | ≤333,35 s (cota conservadora) | Verificado, preservado |
| Febrero | 146.184 | 347,08 s | Completo |
| Marzo | 148.313 | 349,08 s | Completo |
| Abril | 148.831 | 351,08 s | Completo |
| Mayo | 150.267 | 357,08 s | Completo |
| Junio | 152.712 | 358,08 s | Completo |

Todos cumplen 900 s en esta configuración. Enero tiene una cota externa conservadora recuperada, no una medición exacta del mismo supervisor. Febrero–junio se midieron desde antes de copiar el `.part` hasta la salida exitosa del proceso, posterior a publicación/ready. Bootstrap, entrenamiento y preparación de los archivos fuente se realizaron previamente. La transferencia a input sí está dentro del reloj.

VM de 12 vCPU, 256 GB de RAM y disco de 145 GiB, DuckDB 1.5.6, LightGBM 4.7.0; MAIN (20 pesos, 1.653 features) y BASE_EQ (3 pesos, 634 features) en paralelo con 4 hilos cada uno. Misma política provisional de 4.500 por estrategia, MAIN oficial, mismo preprocesamiento que preserva faltantes. No hubo entrenamiento ni ajuste de estrategias con 2020.

## Métricas disponibles

Payoff del TP: +$1.072.500 por BAJA+2 contactada, -$27.500 por otro contacto, cero sin contacto. AUC sobre todos los clientes, BAJA+2 positiva, empates por rango promedio.

| Mes | Ganancia MAIN | AUC MAIN | Ganancia BASE_EQ | AUC BASE_EQ |
|---|---:|---:|---:|---:|
| Enero | $264.550.000 | 0,944231 | $256.850.000 | 0,939809 |
| Febrero | $34.650.000 | 0,953900 | $23.650.000 | 0,951408 |
| Marzo | $160.050.000 | 0,946968 | $150.150.000 | 0,944195 |
| Abril | $191.950.000 | 0,934355 | $178.750.000 | 0,932629 |
| Mayo | Pendiente t+2 | Pendiente | Pendiente t+2 | Pendiente |
| Junio | Pendiente t+2 | Pendiente | Pendiente t+2 | Pendiente |

Acumulado evaluado enero–abril: **MAIN $651.200.000; BASE_EQ $609.400.000**. No sumar alternativas. No se calcula AUC acumulado promediando AUC mensuales.

Al ingresar marzo se evaluó enero; abril incorporó febrero; mayo incorporó marzo y junio incorporó abril. Se usaron fotos completas para la regla t+2, separadas de las features y sin cambiar campañas anteriores. Mayo requiere julio y junio requiere agosto. Ganancias pendientes no son cero.

## Verificaciones realizadas

- Seis publicaciones y seis CSV oficiales; 142.929–152.712 clientes por mes, IDs únicos y 4.500 envíos en cada CSV.
- Doce batches de scores y doce campañas (dos por mes), 1.778.472 decisiones individuales. Replay de los seis meses `ALREADY_PUBLISHED`, sin duplicar campañas ni recalcular modelos.
- Hashes del marcador, recibos y artefactos de los seis bundles comprobados después de descargarlos. CSV de enero conserva su hash original.
- Cálculo independiente local de las ocho combinaciones mes/modelo evaluables: NumPy para ganancia y SciPy `rankdata` para AUC; coincidencia con SQL (tolerancia AUC 1e-12).
- Ambos HTML incluyen seis meses/dos modelos. Se ejecutó la lógica JavaScript con DOM simulado en 24 combinaciones; pendientes y longitud del histórico correctos. Esto prueba lógica de filtros, no inspección visual completa en navegador.
- Suites locales: 144 unitarias + 12 integración + 80 DuckDB = 236 OK. CI del commit c656e79 exitoso en [GitHub Actions](https://github.com/thenseler-gmail/dmeyf2026/actions/runs/46693881610).

## Artefactos y cierre operativo

Evidencia privada en `runs/six_months_cloud_20261201/`: `six_months/`, `publications/`, `export_six_months/` (CSV, HTML, feedback, DBgzip), `state/churn.duckdb`, `LOCAL_ARTIFACT_VERIFICATION.json` y `LOCAL_DATABASE_VERIFICATION.json`. No van a Git. El JSON enlazado al inicio contiene solo agregados, hashes y estado de aceptación.

El supervisor completó la secuencia sin sesión SSH y programó apagado; la VM efectivamente se detuvo. Se encendió después solo para descargar evidencia, sin ejecutar modelos otra vez, y se volvió a apagar. El servidor local de dashboards sirve los HTML completos y no procesa datos.

## Pendientes y hallazgos

- Febrero escribió seis `FileNotFoundError` ignorados al limpiar semáforos en finalizadores de `multiprocessing`; proceso terminó con código 0 y todos sus artefactos/metrics se verificaron. Marzo–junio tuvieron stderr vacío. Conservar el log y diagnosticar la causa antes de cerrar industrialización. Este warning del runtime todavía no se ingiere automáticamente en el dashboard DS; es un gap de observabilidad, distinto de los errores/warnings de validación que sí persisten.
- Definir imputación y política final sin cupo fijo con el grupo; 4.500 es provisional. Revisar impacto sobre entrenamiento, semántica de scores y tiempo.
- Completar procedencia de target/pesos BASE_EQ y decidir calibración. No se lo habilita como oficial.
- Probar instalación independiente en otra VM, acceso del equipo y restauración. Esta ejecución no acredita esos pasos.
- Resolver recuperación general de cortes durante publicación, drift de referencia, curvas de ganancia y alertas.

Resultado: ensayo funcional enero–junio aprobado técnicamente bajo la configuración provisional. **No equivale a aceptación productiva ni aprobación de docentes/equipo**.
