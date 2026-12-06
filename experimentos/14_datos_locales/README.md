# 14 · Los datos del banco de 2019, dentro del repo (sin ir a git)

**Qué cambia.** El banco de 2019 (la simulación de producción con meses de 2019 que se usa para decidir) leía dos insumos de una carpeta de afuera del repo, la del trabajo de Experimentos Colaborativos. Ahora viven en `runs/fuente_main/`, dentro del repo. `runs/` está en `.gitignore`, así que no se suben a git: son datos de clientes y pesan unos 7 GB.

| Archivo | Qué es | Lo usa |
| --- | --- | --- |
| `runs/fuente_main/exp/pipeline/bloques/` | Las columnas de MAIN (el modelo oficial) ya calculadas para 2019: 26 archivos (`.npy` con las columnas, `.json` con sus nombres, `.firma.json` con sus huellas, y `filas.npz` con qué cliente y mes es cada fila), unos 6,9 GB | `01_banco_2019/02_entrenar_main.py` (entrenar el MAIN estático del banco), `verificar_columnas.py`, `02_tiempos_entrenamiento/02_medir_tiempos.py` |
| `runs/fuente_main/data/base_2019.parquet` | Los meses de 2019 con la clase (`clase_ternaria`) hasta 201910, 177 MB | `01_banco_2019/evaluar_banco.py` (la ganancia de cada corrida) |

**De dónde salen.** Los generó el pipeline del trabajo de Experimentos Colaborativos, con la receta de MAIN. Se movieron sin tocarlos: mismos archivos y tamaños, y el parquet con el mismo sha256 (`df93c56d…52e2ae`). Además, `02_entrenar_main.py` controla la huella de cada bloque antes de entrenar.

**Qué se cambió en el repo.** Solo la ruta `"fuente_bloques"` de los `parametros*.json` de los experimentos 01–04, 06 y 09–12: ahora es `"../../runs/fuente_main"`. El código no cambia. El dataset crudo (`competencia_02_crudo.csv`) sigue en `../dataset/`, fuera del repo.

**El pipeline de producción no los necesita.** El procesamiento de cada mes usa los modelos de `artifacts/models/releases/` y calcula sus columnas desde la base DuckDB. Esta carpeta solo hace falta para correr el banco de 2019.

## Cómo tenerla en otra máquina

Copiar la carpeta entera desde una máquina que la tenga, respetando la estructura. Por ejemplo, a una VM:

```bash
gcloud compute scp --recurse runs/fuente_main <vm>:~/TPs/competencia_2/dmeyf2026/runs/ --zone=<zona>
```

Si la VM ya tenía la carpeta vieja de Experimentos Colaborativos, alcanza con moverla adentro de la VM:

```bash
cd ~/TPs/competencia_2/dmeyf2026
mkdir -p runs/fuente_main/exp/pipeline runs/fuente_main/data
mv ~/TPs/experimentos_colaborativos/feature_historico/exp/pipeline/bloques runs/fuente_main/exp/pipeline/
mv ~/TPs/experimentos_colaborativos/feature_historico/data/base_2019.parquet runs/fuente_main/data/
```

## Cómo se verificó

- Antes y después de mover: el mismo listado de archivos con sus tamaños, y el mismo sha256 del parquet.
- Los 14 `parametros*.json` resuelven a una carpeta de bloques y a un parquet que existen.
- `evaluar_banco.py`, sobre la corrida del experimento 12 (escenario roto), lee la clase de la ruta nueva y da lo mismo que se publicó: 177,65 / 252,45 / 274,45 M.
