# Etapa 29 — La exploración en el dashboard

## Qué es

La etapa 28 juntó en `config/exploracion.json` lo que se probó para armar el pipeline: las dos estrategias y 18 ideas, cada una con cuánto dio y qué se decidió. Esta etapa hace que el dashboard lo muestre, porque la cátedra pidió ver la exploración en el reporte.

Es solo reporte: las listas para marketing y la ganancia no cambian.

## Dónde se ve

Una tarjeta **«Exploración»** en la página **Mantenimiento**, en la versión suelta (`data_science.html`) y en la de Quarto:
- arriba, las dos estrategias: la oficial, que repara los datos y reentrena cada mes, y `modelo_roturas`, el modelo fijo preparado para que falten datos;
- después, una tabla por problema (el modelo queda viejo; columnas que llegan rotas; a quién enviar el estímulo; entregar siempre en menos de 15 minutos), con etapa, idea, diferencia de ganancia en millones por mes, contra qué se compara, decisión y resumen;
- debajo de cada idea, un desplegable con cómo se midió, el detalle, los escenarios roto y limpio, el intervalo del 95 %, otras medidas y el veredicto tal cual;
- al final, los términos usados.

Los textos salen del archivo sin cambios. La página Negocio no cambia.

## Cómo funciona

- `config/e2e_trial.json` tiene `"exploration": "exploracion.json"`, una ruta relativa a `config/` como las demás.
- `workflow.py` pasa esa ruta al dashboard. `dashboard_interactive.py` arma la sección en HTML fijo, sin JavaScript, y la pone solo en Mantenimiento, entre las marcas `<!--exploracion-->` y `<!--/exploracion-->`.
- `tools/build_quarto_dashboards.py` toma lo que está entre esas marcas y lo pone en una tarjeta. Por eso sale igual en las dos versiones.
- `experimentos/15_ensayo_2020/01_configurar.py` pasa la ruta a absoluta, como hace con las demás, para que el ensayo la encuentre.

**Si el archivo falta, no es JSON o le falta un dato,** la tarjeta dice «Exploración no disponible» con la razón, y el dashboard y el mes terminan normalmente. Es todo o nada: no se muestran ideas a medias. Una configuración sin la clave `exploration` deja las páginas como antes.

## Cómo se actualiza

Se edita `config/exploracion.json` y se corre su control (`experimentos/28_contenido_exploracion/verificar_exploracion.py`). El dashboard toma el contenido nuevo en el mes siguiente.

## Medición (Mac M4, 2026-12-07)

Con la base de una corrida del banco de 2019 (201910 del escenario roto), sin y con la sección:

| | Sin la sección | Con la sección |
|---|---|---|
| Render de Quarto (3 corridas alternadas) | 2,42 / 2,39 / 2,39 s | 2,85 / 2,89 / 2,94 s |
| `data_science.html` suelta | 205 KB | 238 KB |
| Mantenimiento en Quarto | 2.950 KB | 2.987 KB |
| Negocio (suelta y Quarto) | igual | igual |

Suma **unos 0,5 s** al render de Quarto, que tiene un tope de 60 s. Leer el archivo y armar la sección tarda milisegundos.

## Pruebas

- `tests/test_dashboard.py` (`ExplorationTests`):
  - la sección está en Mantenimiento, en la versión suelta y en la de Quarto, y no en las otras páginas;
  - sin la clave, las páginas quedan como antes;
  - un archivo que falta, que no es JSON o al que le falta un dato dice «no disponible» y el dashboard termina;
  - el texto del archivo sale escapado.
- `duckdb_tests/test_workflow.py`: un mes cuya configuración apunta a un archivo que no existe se publica igual, y su Mantenimiento lo avisa.
