# Tutorial — instalar el pipeline en una VM propia

Recorrido para una VM Linux x86_64 con disco persistente y un usuario con sudo. Los comandos siguientes se ejecutan en **Bash dentro de la VM**, salvo donde se indique Cloud Shell o equipo personal. Es un procedimiento documentado; aún falta que otro integrante lo reproduzca en una VM nueva.

## 1. Preparar la VM y los insumos

Usar una VM propia de Google Cloud con Ubuntu 24.04 LTS, Git, Python >=3.11 y acceso al repositorio y a los insumos privados de [Empezar aquí](00_EMPEZAR_AQUI.md). La prueba real se ejecutó con 12 vCPU, 256 GB de RAM y disco de 145 GiB. Esa es la configuración probada, no un mínimo. Para una instalación nueva proponemos disco de 200 GiB para disponer de margen; no se ha medido esa configuración. Una VM menor requiere repetir la prueba de tiempo y memoria.

El propietario elige proyecto, zona, tipo de máquina y presupuesto en la consola de Compute Engine. No crear recursos en el proyecto de otro integrante. Spot puede interrumpirse: usar un entorno estable para la demostración si el equipo lo decide. Mantener el disco al apagar y no eliminarlo al finalizar el ensayo.

```bash
sudo apt-get update
sudo apt-get install -y git python3-venv libgomp1
python3 --version
df -h "$HOME"
free -h
```

Confirmar que los datasets y los pesos fueron transferidos íntegros. Para archivos acompañados por un listado de huellas confiable, ejecutar `sha256sum -c archivos.sha256` desde su directorio. Los modelos además se verifican con el manifiesto. No poner datos privados en Git, un sitio público ni un servidor HTTP de todo el runtime.

## 2. Obtener una versión concreta del código

```bash
git clone --branch tp3-pipeline --single-branch \
  https://github.com/thenseler-gmail/dmeyf2026.git "$HOME/dmeyf-tp3"
cd "$HOME/dmeyf-tp3"
git rev-parse HEAD
git status --short
```

Registrar el commit en la ficha. El repositorio privado puede pedir autenticación individual. Si se distribuye un ZIP, registrar el commit y su SHA-256 por separado. No mezclar archivos de Clara encima de este checkout.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install '.[duckdb,models]'
.venv/bin/python tools/check_installed_sql.py
.venv/bin/python -m churn_pipeline --help
.venv/bin/python -m pip freeze > "$HOME/tp3-dependencias.txt"
```

DuckDB queda fijado a 1.5.6 y LightGBM a 4.7.0. Reinstalar el paquete después de actualizar código: cambiar el checkout no cambia automáticamente una instalación normal de pip.

## 3. Separar código, datos y runtime

```bash
export CODE="$HOME/dmeyf-tp3"
export PIPE_ROOT="$HOME/churn_runtime"
export PRIVATE="$HOME/tp3_privado"
umask 0077
mkdir -p "$PIPE_ROOT/input" "$PIPE_ROOT/logs" "$PRIVATE/bootstrap" "$PRIVATE/ensayo" "$PRIVATE/releases"
cd "$CODE"
.venv/bin/python -m churn_pipeline inicializar-bd --root "$PIPE_ROOT"
```

El archivo de BD queda en `$PIPE_ROOT/state/churn.duckdb`. DuckDB es embebido: no hay servidor, usuario/clave SQL ni puerto para abrir. El comando aplica las 13 migraciones actuales, con orden y huellas; inicializar de nuevo verifica/aplica versiones faltantes. Las macros de features quedan instaladas en la BD. No ejecutar archivos SQL a mano ni editar migraciones ya aplicadas. Detalle: [instalación DuckDB](INSTALACION_DUCKDB.md).

Distribuir los insumos en `$PRIVATE`: `bootstrap/201904.csv` a `201912.csv`, `ensayo/202001.csv` a `202006.csv`, y los dos releases bajo `releases/`. Todos los CSV tienen encabezado, coma como separador, un cliente por mes, `foto_mes` coherente y ninguna clase. No usar un CSV con target y confiar en que el pipeline lo ignore.

## 4. Instalar pesos sin entrenar

```bash
.venv/bin/python tools/model_release.py install \
  --release "$PRIVATE/releases/main-opt27-2019-20261130-v1" \
  --root "$PIPE_ROOT" --plan config/features_paq_main.json
.venv/bin/python tools/model_release.py install \
  --release "$PRIVATE/releases/clara-base-eq-2019-import-v1" \
  --root "$PIPE_ROOT" --plan config/features_b0.json
```

El instalador verifica hashes y contrato, publica por rename y no sobreescribe un ID diferente. BASE_EQ mantiene su restricción de comparación: verificar archivos no demuestra su target desconocido. No intentar hacerlo oficial. No hay entrenamiento mensual.

## 5. Crear configuración local con rutas absolutas

Desde `$CODE`, con las variables de los pasos anteriores exportadas:

```bash
.venv/bin/python - <<'PY'
import json, os
from pathlib import Path
code=Path(os.environ['CODE']).resolve()
root=Path(os.environ['PIPE_ROOT']).resolve()
cfg=json.loads((code/'config/e2e_trial.json').read_text())
for key in ('policy','schema','economics'):
    cfg[key]=str((code/'config'/cfg[key]).resolve())
for strategy in cfg['strategies']:
    strategy['plan']=str((code/'config'/strategy['plan']).resolve())
    strategy['release']=str(root/'artifacts/models/releases'/Path(strategy['release']).name)
destination=root/'workflow.json'
destination.write_text(json.dumps(cfg,indent=2)+'\n')
print(destination)
PY
```

Revisar `$PIPE_ROOT/workflow.json`: dos estrategias, MAIN oficial, BASE_EQ `comparison_only=true`, dos recetas correctas, política provisional, 4 hilos por worker, paralelo y timeout 900 s. `config/scoring_candidates.json` es inventario histórico y **no activa** modelos. La configuración efectiva es la pasada con `--config`.

## 6. Cargar historia una sola vez

Con el watcher todavía detenido:

```bash
for month in 201904 201905 201906 201907 201908 201909 201910 201911 201912; do
  .venv/bin/python -m churn_pipeline cargar "$PRIVATE/bootstrap/$month.csv" \
    --root "$PIPE_ROOT" --engine duckdb --schema "$CODE/config/validation.json" \
    > "$PIPE_ROOT/logs/bootstrap-$month.json" || exit 1
done
```

Usar `cargar`, no `recibir` seguido de `cargar`. Bootstrap ingresa historia sin publicar campañas. No cargar enero con `cargar` como preparación: enero debe atravesar `procesar` o `vigilar`. No usar `--allow-missing-history` para certificar el ensayo. Los nueve meses históricos coinciden con el bootstrap usado en la corrida real de enero; conservarlo para la reproducción.

## 7. Ejecutar pruebas del código

```bash
.venv/bin/python -B -m unittest discover -s tests -v
.venv/bin/python -B -m unittest discover -s integration_tests -v
.venv/bin/python -B -m unittest discover -s duckdb_tests -v
```

Guardar resultados en la ficha. Las pruebas sintéticas no reemplazan la secuencia real. Ante un fallo, no continuar declarando aceptación.

## 8. Arrancar servicio desatendido

Este ejemplo instala un servicio del sistema para el usuario actual; necesita sudo. Las rutas se expanden al crear la unidad. No mantener una segunda instancia manual contra el mismo runtime.

```bash
sudo tee /etc/systemd/system/tp3-pipeline.service > /dev/null <<EOF
[Unit]
Description=Pipeline mensual TP3
After=network.target

[Service]
Type=simple
User=$(id -un)
WorkingDirectory=$CODE
Environment=PYTHONUNBUFFERED=1
UMask=0077
ExecStart=$CODE/.venv/bin/python -m churn_pipeline vigilar --root $PIPE_ROOT --config $PIPE_ROOT/workflow.json
Restart=no

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now tp3-pipeline
sudo systemctl status tp3-pipeline --no-pager
```

`Restart=no` evita reintentos ciegos sobre una entrada rechazada. Un operador revisa el intento antes de reiniciar. El watcher revisa input cada segundo; `--wait-seconds` limita una ventana de espera, no es el intervalo entre sondeos. En modo continuo vuelve a esperar sin salir al terminar esa ventana. El servicio arranca al encender la VM y espera CSV completos; una VM apagada no observa archivos.

## 9. Validar enero–junio

Seguir [manual de operación](MANUAL_OPERACION.md) para entregar **un mes por vez**, verificar ready/CSV/dashboards y registrar tiempo desde el comienzo de la copia. Repetir hasta junio. No ejecutar la secuencia entera de golpe si se quiere revisar cada resultado con el tutor. Completar el [checklist](01_CHECKLIST_VALIDACION.md) y la [devolución](02_DEVOLUCION_RESULTADOS.txt).

Para una ejecución manual en lugar del servicio: detenerlo y usar `.venv/bin/python -m churn_pipeline procesar "$PRIVATE/ensayo/202001.csv" --root "$PIPE_ROOT" --config "$PIPE_ROOT/workflow.json"`. El replay no recalcula una campaña ya publicada; comparar identidades y hashes.

## 10. Ver dashboards y cerrar

Para una consulta puntual, servir **solo** la carpeta de dashboards en la VM:

```bash
.venv/bin/python -m http.server 8766 --bind 127.0.0.1 --directory "$PIPE_ROOT/dashboards"
```

Desde otra terminal del equipo personal, abrir un túnel SSH según [acceso a VM](ACCESO_VM_EQUIPO.md), y visitar `http://127.0.0.1:8766/negocio.html` o `/data_science.html`. No abrir el puerto a Internet. El servidor del ejemplo es temporal y no es un despliegue de hosting permanente.

Al terminar: detener watcher, descargar evidencia, respaldar un runtime consistente y apagar desde Cloud Shell/consola. Comprobar estado `TERMINATED`. El servicio no apaga automáticamente la VM. [Backup y cierre](MANUAL_OPERACION.md).
