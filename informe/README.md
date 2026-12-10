# Informe técnico de la competencia 2

El informe para la defensa del pipeline mensual de bajas. Explica el mapa del pipeline, cómo se decidió cada cambio con el banco de 2019, las dos estrategias, los resultados, el tiempo del mes, la operación en clase y las preguntas probables del oral.

| Archivo | Qué es |
|---|---|
| `informe_tecnico.md` | El informe. Cada número cita su archivo en este repositorio |
| `informe_tecnico.pdf` | El mismo informe en PDF. El mapa completo va solo en una página apaisada |
| `figuras/` | Las 13 figuras en PNG, más el mapa en SVG |
| `scripts/` | El código que genera las figuras desde los resultados de `experimentos/` y `config/` |
| `hacer_pdf.sh`, `codigo_partible.lua`, `mapa_apaisado.lua`, `filas_separadas.lua`, `tablas.tex` | Pasan el informe a PDF. Los dos últimos ponen una línea gris entre las filas de las tablas |

## Lo que falta completar

El informe refleja las etapas 01 a 30. Lo único marcado con `[COMPLETAR]` es **el ensayo final**: 202001–06 desde cero, más el 202007 sintético y un 202007 con el reentrenamiento demorado. De ahí salen los tiempos por mes, la etapa 30 en la VM y las suites completas con las etapas 24 y 30 juntas. Con esos números se actualiza el `.md` y se vuelve a generar el PDF.

## Volver a generar las figuras

Desde la raíz del repositorio:

```bash
.venv/bin/python -m pip install matplotlib    # una sola vez; no es una dependencia del pipeline
.venv/bin/python informe/scripts/generar_todo.py
```

También hacen falta numpy, pandas y duckdb, que el pipeline ya instala.

- Los scripts **solo leen** archivos del repositorio y escriben solo en `informe/figuras/`.
- `scripts/datos.py` comprueba con `assert` que cada número coincida con el publicado en su etapa. Si un resultado cambia, el script se detiene y avisa.
- **La figura 3** (curva de ganancia) usa las corridas locales del banco de la etapa 26 en `runs/`, que no se versionan. Sin ellas, el script conserva la figura versionada y avisa.

| Script | Figuras |
|---|---|
| `fig_01_mapa.py` | 01 mapa completo (PNG y SVG) |
| `diagramas.py` | 02 meses, 07 cadena de respaldo, 08a guardia, 10 flujo de trabajo |
| `graficos.py` | 03 curva de ganancia, 04 ideas, 05 meses rotos, 06 reloj, 08b detector, 09 seguimiento 2020, 11 demoras de la etapa 24, 12 clientes faltantes (etapa 30) |
| `estilo.py` | Paleta de la cátedra y ayudas comunes de dibujo |
| `datos.py` | Lectura de los resultados y controles |

## Volver a generar el PDF

Hace falta pandoc y xelatex:

```bash
bash informe/hacer_pdf.sh
```

Si la instalación de TeX no trae el español de babel, la división de palabras al final de línea sigue las reglas del inglés. El texto no cambia.
