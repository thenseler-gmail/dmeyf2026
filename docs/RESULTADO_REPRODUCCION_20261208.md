# Reproducción del pipeline mensual — 8/12/2026

Se completó enero–junio de 2020 en la VM existente desde una base nueva, con el código de `bc04573` y una corrección de distribución: `config/guard_ranges.csv` con finales LF. Los seis meses publicaron sus salidas dentro de 900 segundos. Esto verifica la ejecución operativa de esta configuración; no demuestra igualdad numérica con la corrida de otro integrante ni aprobación externa.

| Mes | Segundos, incluida la copia | Clientes | Columnas reparadas | MAIN efectivo |
|---|---:|---:|---:|---|
| 202001 | 425,720 | 142.929 | 2 | Estático |
| 202002 | 437,393 | 146.184 | 3 | Estático |
| 202003 | 521,054 | 148.313 | 3 | Refrescado |
| 202004 | 520,290 | 148.831 | 11 | Refrescado |
| 202005 | 520,588 | 150.267 | 9 | Refrescado |
| 202006 | 521,228 | 152.712 | 35 | Refrescado |

Cada mes ejecutó MAIN y `modelo_roturas`. La configuración del equipo usa 4.500 envíos por estrategia; esta reproducción conserva esa política sin adoptarla como requisito de la consigna. Enero/febrero usaron el modelo estático por falta de matrices históricas para completar su ventana de refresco. Marzo–junio completaron el refresco de cuatro meses y tres semillas. La guardia terminó sin excepción en los seis meses, con avisos y reparaciones registrados; los avisos no se presentan como ausencia de incidencias de datos.

## Verificación y evidencia

- Instalación, `pip check` y recursos SQL aprobados. Código original: 198 unitarias (5 omitidas), 12 de integración y 170 DuckDB (4 omitidas), todas las ejecutadas aprobadas. La repetición cotejó los archivos de fuente contra ese snapshot y conservó la evidencia de las suites; no repitió la suite DuckDB completa porque no se cambió su código.
- Preflight real de rangos y familias aprobado antes de inicializar la nueva base. CSV de entrada cotejados con su manifiesto SHA256. Bootstrap 201901–201912 y matrices de 201910–201912 calculados nuevamente.
- Verificación final `VERIFIED_SIX_MONTHS`: recibos y todos los artefactos declarados con SHA256 correcto; aliases de marketing coincidentes; cliente único, campos obligatorios, score finito entre 0 y 1 y enviar binario; filas y envíos coincidentes con las campañas. Quarto renderizado en los seis meses.
- Evaluaciones posteriores disponibles para enero–abril mediante presencia en t+1 y ausencia en t+2. Mayo/junio no tienen evaluación madura en esta secuencia. No se usaron julio–septiembre reales ni se eligieron estrategias usando esta corrida.
- VM: 12 CPU, 256 GB RAM. Disco ampliado de 150 a 200 GB con autorización explícita; raíz ext4 ampliada en línea. Ensayo aislado en `/home/tomas_henseler/tp3_reproduction_20261208_lf`.
- Archivo privado de evidencia: `runs/reproduction_20261208/verified_evidence.tar.gz`, SHA256 `95b256e1e182b3be441912b7cdc64df17694bd40376974a53165af88e652ae7a`. Incluye publicaciones de marketing con datos individuales: conservar fuera de Git y de servicios públicos.

## Incidente de distribución resuelto

El primer intento de diagnóstico tenía CRLF en el CSV de rangos y la guardia lo rechazó por hash, continuando sin reparación. Se detuvo y se conservó por separado. Transformar exclusivamente CRLF a LF reproduce exactamente el SHA256 ya exigido por la configuración: `4eddcd0b81b40678bbdd702c07bb8db81e6cd36907b7f5842b1964e6d0e76319`. La corrección local fija LF para ese recurso en `.gitattributes`; no cambia rangos, umbrales ni el hash esperado. Registro: [03-GUARD-LF](decisiones/03-ingesta.md).

Pendientes: comparación numérica con una referencia acordada del equipo, revisión de calidad de las reparaciones y ganancias, revisión visual de dashboards y publicación de la corrección cuando Tomás lo indique. No hay aceptación atribuida a docentes/equipo. Cierre de VM y descarga se registran en `MEMORIA.md` al verificarlos.

## Ganancias informadas por la evaluación t+2

Valores agregados leídos de los resultados finales y vinculados a cada estrategia por campaign_id; no constituyen todavía una comparación contra la referencia externa del equipo.

| Mes evaluado | MAIN (ARS) | modelo_roturas (ARS) |
|---|---:|---:|
| 202001 | 263.450.000 | 261.250.000 |
| 202002 | 36.850.000 | 31.350.000 |
| 202003 | 152.350.000 | 153.450.000 |
| 202004 | 187.550.000 | 183.150.000 |
| Acumulado enero–abril | 640.200.000 | 629.200.000 |

Mayo/junio sin evaluación madura; no completar con cero ni incluirlos en el acumulado supervisado. El período2020 es seguimiento de la configuración recibida, sin selección de modelos en esta reproducción.
