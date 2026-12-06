# 16 · Los modelos de producción, rearmables desde el repo

**Qué cambia.** El pipeline necesita dos modelos entrenados: el oficial (MAIN) y uno de comparación (la consigna pide al menos dos estrategias). Hasta ahora, `config/e2e_trial.json` apuntaba a dos modelos que no están en git y que solo tenía quien los había recibido por un canal privado. Con este cambio, cualquiera del grupo los rearma en cualquier máquina, incluida la VM de Google Cloud del examen, con el repo y la carpeta `runs/fuente_main/` (ver `experimentos/14_datos_locales/`).

| Estrategia | Antes | Ahora |
| --- | --- | --- |
| `tp_main_optuna27` (oficial) | `main-opt27-2019-20261130-v1`, recibido aparte | `main-opt27-2019-rearmado-v1`, rearmado con `tools/train_main_2019.py`: la misma herramienta, los mismos datos, meses (201903–201910), semillas (20) e hiperparámetros |
| comparación | `clara_base_eq` (receta B0), pesos importados de un paquete privado | `control_sin90`, rearmado con `tools/train_sin90_2019.py` |

**La recomendación oficial y los envíos no cambian:** el modelo de comparación se puntúa y se muestra en el reporte, pero no decide a quién se estimula.

## Por qué se reemplaza el modelo de comparación

El modelo anterior no se podía rearmar: se conocían sus columnas, sus meses, sus semillas y sus árboles, pero no sus hiperparámetros, su clase ni con qué se entrenó. El propio pipeline lo marcaba como pendiente en cada mes (`BASE_EQ_target_provenance`).

`control_sin90` es MAIN con las 90 columnas de toda la historia del cliente vacías al entrenar (bloque `ACH_T`: `relmaxT`, `relmediaT` y `desdemaxT`). El modelo conserva las 1.653 columnas de la receta de MAIN y nunca usa esas 90: su importancia es 0, y el entrenador lo controla. Tiene 3 semillas y se entrena con 201903–201910, igual que MAIN.

Es la misma comparación que usó el banco de 2019 (la simulación de producción con meses de 2019) desde la etapa 05. Así, producción queda con la configuración con la que se decidió todo, y los tiempos medidos en el banco valen: entre 599 y 819 s por mes en una `c2d-highmem-8`. En el reporte, cada mes muestra cuánto aportan las columnas de toda la historia.

## Cómo se rearman

Desde `dmeyf2026/`, con el `.venv` del repo y `runs/fuente_main/`:

```bash
experimentos/16_modelos_repo/rearmar_modelos.sh
```

- Lee los nombres de los dos releases de `config/e2e_trial.json` y los deja en `artifacts/models/releases/`, donde los busca la configuración. **Desde la etapa 20 los dos modelos ya están en git en esa carpeta:** en un clon del repo el guion solo los verifica, en segundos, y el entrenamiento queda como control de que se pueden regenerar.
- Antes de entrenar, controla la fuente: las huellas de los 8 bloques de columnas, las filas, y la clase reconstruida solo con 2019, sin clase después de 201910.
- Si un release ya está completo, solo lo verifica. Si se cortó, sigue desde la última semilla guardada.
- Verifica cada release con `tools/model_release.py verify` y escribe `resultados/modelos.json`, con las huellas de cada archivo, los meses, las filas y el entorno.
- Tiempo en una `c2d-highmem-8`: unos 80 minutos MAIN y unos 13 minutos `control_sin90`.

Después se instalan en el runtime como siempre:

```bash
.venv/bin/python tools/model_release.py install --release artifacts/models/releases/main-opt27-2019-rearmado-v1 --root <runtime> --plan config/features_paq_main.json
.venv/bin/python tools/model_release.py install --release artifacts/models/releases/sin90-estatico-201903-10-v1 --root <runtime> --plan config/features_paq_main.json
```

**Control de reproducción.** Con `CONTROL=<carpeta del paquete sin90-estatico del banco>`, el guion entrena además `control_sin90` con los meses del banco (201903–06) y compara archivo por archivo contra el paquete que se usó en las etapas 05 a 13.

## Archivos

| Archivo | Qué hace |
| --- | --- |
| `../../tools/train_sin90_2019.py` | Entrenador de `control_sin90`: copia de `tools/train_main_2019.py` con el bloque `ACH_T` vacío, 3 semillas e id `control_sin90` |
| `../../config/e2e_trial.json` | La segunda estrategia pasa a `control_sin90`, y MAIN apunta al release rearmado |
| `rearmar_modelos.sh` | Rearma y verifica los dos modelos; escribe `resultados/modelos.json` |

## Resultado

**En la Mac (`resultados/reproduccion_mac.json`):**
- **Reproduce el paquete del banco.** `tools/train_sin90_2019.py` con 201903–06 da las 3 semillas **idénticas byte a byte** al `sin90-estatico` que usaron las etapas 05 a 13. Aquel se entrenó en una VM Linux x86 y este en una Mac ARM. Unos 100 a 150 s por semilla en la Mac.
- **Producción:** la validación previa con 201903–201910 pasa (1.037.551 filas, semillas 294103, 342929 y 161093, los 8 bloques con su huella). Lo mismo para MAIN con `tools/train_main_2019.py`.
- `config/e2e_trial.json` carga con el cargador del pipeline, y las 280 pruebas del repo pasan (157 + 111 + 12).

**En la VM:** el rearmado completo de los dos modelos corre dentro del ensayo de 2020 (etapa 15), que también mide el tiempo del mes con esta configuración.
