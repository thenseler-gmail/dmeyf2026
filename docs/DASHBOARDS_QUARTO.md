# Dashboards y plantilla Quarto de churn

V8, ajuste solicitado por Tomás: DAG compacto; verde para validado y verde claro con borde discontinuo/etiqueta “Sin registro” para ausencia de evidencia. Este último conserva estado técnico unknown. Sustituye la presentación gris de v7 descrita abajo. Vista local: http://localhost:8773/data_science.html.

REP-06: Mantenimiento incluye DAG interactivo del flujo mensual con ramas por modelo. Elegir un nodo filtra alertas y registros de controles; “Ver todos los nodos” restablece el detalle. El color usa controles persistidos del mes/modelo, con prioridad error→warning→validado; gris significa falta de registro, no éxito. Alertas compartidas señalan ambos nodos pero aparecen una sola vez en el detalle. El fallo global registrado en 09 no acredita causa raíz en reportes. No representa ejecución en vivo. Implementación en tools/quarto_maintenance.js, incorporada al HTML sin librerías nuevas. Revisión vigente: http://localhost:8772/data_science.html.

Presentación vigente (REP-05, 4/12): dos pestañas, **Negocio** y **Mantenimiento**, con filtros superiores. Mantenimiento unifica controles y alertas, sin gráficos ni indicadores comerciales duplicados. Histórico, contratos y explicaciones se despliegan a pedido. El builder consume negocio.html y data_science.html; conserva warnings.html como redirección compatible. La generación Python base de tres reportes descrita abajo permanece igual. Revisión local: http://localhost:8771/negocio.html.

Actualización 4/12/2026. Origen: Tomás pidió gráficos mensuales/acumulados de ambos modelos, contador y detalle de warnings, y eligió como referencia [Customer Churn de J. J. Allaire](https://jjallaire.github.io/customer-churn-dashboard/). Usamos el formato dashboard y una composición propia con indicadores, filtros laterales y filas de tarjetas. No se importan datos, logo, código Python ni fuentes remotas del ejemplo.

## Qué muestran las vistas

- **Negocio**: cinco indicadores, ganancia mensual y acumulada con una serie por modelo, comparación del mes, distribución del score e historia del modelo seleccionado.
- **Data Science**: mismos gráficos comparativos, contratos, calidad por nodo, imputación y faltantes.
- **Warnings**: contador de la corrida, filtros de mes/modelo/severidad, búsqueda por código, nodo o feature; todos los registros, con explicación, acción sugerida, cantidad y unidad afectadas, nodos y registros de origen.

El mes limita el histórico mostrado; el modelo resalta una serie y filtra sus tarjetas/tablas. Los gráficos mantienen visibles MAIN y BASE_EQ. No se suman modelos. Los meses sin feedback t+2 quedan pendientes: no se convierten en cero ni se prolonga su curva de acumulado. Para enero–junio, las ganancias están evaluadas hasta abril: MAIN $651.200.000 y BASE_EQ $609.400.000.

El contador de warnings mide **alertas**, no filas afectadas. Una alerta que afecta 100 filas cuenta como un warning y conserva 100 en la columna de cantidad. Se consultan los últimos reportes por mes/nodo/contrato, descartando reintentos sustituidos. Si el mismo reporte (mismo SHA y ordinal de alerta) se registró en validación de features y scoring, se cuenta una vez y se conservan ambos nodos. Los controles comunes no se duplican por modelo. La tarjeta superior cuenta todo el mes aunque se filtre un modelo en el detalle.

El contador incluye solamente avisos persistidos en calidad. Los mensajes de stderr nunca registrados, como el aviso histórico de limpieza de procesos de febrero, siguen fuera del contador. No hay datos de clientes, valores individuales, textos arbitrarios de excepciones ni rutas privadas en el detalle.

## Generación del pipeline

El generador Python publica `negocio.html`, `data_science.html` y **`warnings.html`**, con sus hashes dentro del recibo. El workflow copia los tres a `dashboards/` y verifica su integridad antes de exponer la entrega. Los nuevos gráficos y alertas forman parte del generador habitual.

La presentación Quarto es una capa opcional preparada con `tools/build_quarto_dashboards.py`, a partir de esos tres HTML agregados. No vuelve a leer clientes, entrenar ni calcular scores. **Todavía no está activada dentro del workflow mensual ni instalada/probada en la VM**. Evaluar esa integración después de revisar la presentación con el equipo. Quarto no es dependencia obligatoria del pipeline Python.

## Preparar la presentación Quarto

Requisitos: Python del proyecto y Quarto CLI. Probado localmente con Quarto **1.11.9**. Plantilla en `templates/quarto/`: formato `dashboard`, tema SCSS propio, valueboxes y cards explícitos, `embed-resources: true` y ejecución de celdas deshabilitada. No requiere R, Jupyter, itables ni un servidor de aplicaciones.

```powershell
.venv\Scripts\python.exe tools/build_quarto_dashboards.py `
  --html-directory RUTA_RUNTIME/dashboards `
  --output runs/quarto_nueva_version --render
```

Elegir un output nuevo: la herramienta rechaza sobrescribir snapshots. Sin `--render` prepara `.qmd` e inclusiones; luego se puede ejecutar `quarto render RUTA_OUTPUT`. Si Quarto no está en PATH, usar `--quarto RUTA/quarto.exe`. Salida final: `RUTA_OUTPUT/_site/negocio.html`, `data_science.html`, `warnings.html`. `BUILD_RESULT.json` conserva versión, huellas de inputs/outputs y tiempo de render.

La vista final de esta prueba está en `runs/six_months_cloud_20261201/quarto_churn_20261204_v3/_site/`. El HTML autónomo base está en `runs/six_months_cloud_20261201/dashboards_20261204/`. El export original de la corrida de nube se preservó sin modificar. Los intentos previos de presentación se conservaron como snapshots; v2 tenía columnas sin tarjetas y quedó sustituido por v3.

Para abrir localmente:

```powershell
.venv\Scripts\python.exe -m http.server 8768 --bind 127.0.0.1 `
  --directory runs/six_months_cloud_20261201/quarto_churn_20261204_v3/_site
```

Abrir http://127.0.0.1:8768/negocio.html. Para compartir por correo, enviar juntos los tres HTML en un ZIP: cada archivo lleva sus recursos incorporados, y los enlaces entre páginas requieren conservarlos en la misma carpeta. No publicar automáticamente ni exponer la VM para verlos.

## Evidencia y límites

Render Quarto final: **7,66 s** en esta PC (8,02 s incluyendo preparación), no representa tiempo cloud ni acredita el SLA mensual. Verificación de 42 combinaciones de mes/modelo por presentación con DOM simulado y JavaScript ejecutado: acumulados por modelo, meses pendientes, filtros y conteos coinciden con los agregados reales. Pruebas específicas: valores negativos/cero/pendientes, búsqueda, más de 60 alertas, controles comunes, reintentos, deduplicación y escape de HTML. Workflow: tres páginas, hashes y replay verificados.

El acceso al navegador estuvo indisponible: no se afirma una inspección visual completa. La revisión de Tomás detectó que la primera adaptación no generaba cards; v3 verifica cinco valueboxes reales y tarjetas nativas en el HTML. Aprobación visual del equipo/docentes pendiente.

Referencias de implementación: [cards y layout de Quarto](https://quarto.org/docs/dashboards/layout.html), [valueboxes](https://quarto.org/docs/dashboards/data-display.html), [recursos incorporados en HTML](https://quarto.org/docs/reference/formats/html.html).
