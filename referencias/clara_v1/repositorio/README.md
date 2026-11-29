# Churn: entrega para Google Cloud

Versión del modelo: candidato v1 congelado. Infraestructura: Compute Engine, Linux x86_64. Se conserva el modelo y su política: PAQ principal, RED como respaldo técnico y BASE_EQ como comparación; tres semillas por estrategia. No se entrena durante la instalación ni durante el procesamiento mensual.

**Estado:** entrega preparada y ensayada localmente. La instalación y aceptación en Google Cloud deben ejecutarse en el proyecto del equipo antes de declarar que está disponible allí. El funcionamiento técnico no demuestra ganancia futura. Los umbrales de calidad siguen siendo experimentales y la causa de los ceros de junio sigue sin confirmarse.

## Qué se entrega

- `repositorio/`: código, versiones, instalador, pruebas y guía; apto para compartir por GitHub después de revisar el destino.
- `privado/`: modelos, históricos, seis entradas de ensayo y dependencias. Nunca publicar en GitHub.
- `runtime/`, `.venv/`, `instancias/` y `evidencia/`: se generan en la máquina destino. Conservan originales, estado, salidas y registros.
- `churn-cloud-entrega-privada.tar.gz`: paquete completo para transferir; contiene datos privados.

El código no depende de la carpeta del proyecto anterior ni de rutas de esta computadora. La carpeta extraída debe conservar la estructura `churn-cloud/repositorio` y `churn-cloud/privado`. Una instalación creada no se traslada moviendo `.venv`; se reinstala desde el paquete.

## 1. Preparar el proyecto del equipo

Se necesita una cuenta autenticada, un proyecto con facturación y permiso para habilitar servicios, crear una VM, una red y un firewall. No se crea una cuenta, no se habilita facturación y no se asignan permisos IAM automáticamente.

Para acceso de integrantes, el administrador del proyecto debe asignar acceso a IAP y OS Login según sus tareas. La instalación requiere acceso administrativo al sistema operativo. Cada integrante usa su propia cuenta. No se comparten contraseñas ni claves de servicio.

Referencia inicial: **e2-standard-8, 8 vCPU y 32 GiB de RAM, 80 GB de disco persistente**. Es un punto de partida para medir, no un mínimo ni un rendimiento ya validado. La zona de ejemplo es `us-central1-a`: confirmar ubicación y estimación de costo con el equipo antes de crear. No se usa GPU ni una VM interrumpible.

Desde Cloud Shell o una computadora con Google Cloud CLI, dentro de `repositorio/`:

```sh
gcloud auth login
python3 cloud/gcp.py --project ID_REAL_DEL_PROYECTO --zone us-central1-a
```

El comando imprime el plan y no crea recursos. Una vez elegido el proyecto y revisado el plan:

```sh
python3 cloud/gcp.py --project ID_REAL_DEL_PROYECTO --zone us-central1-a --apply --receipt creacion_cloud.json
```

La creación usa una red nueva `churn-v1`, SSH solo desde IAP y una VM `churn-pipeline-v1` sin cuenta de servicio adjunta. Mantiene disco y protección contra borrado. Tiene IP externa para descargar paquetes del sistema; no se abre HTTP, HTTPS ni SSH al público. El recibo conserva la imagen de Ubuntu resuelta y las acciones realizadas. Si una creación falla parcialmente, revisar ese recibo y los recursos antes de reintentar: el script no borra ni reutiliza silenciosamente recursos existentes.

## 2. Transferir la entrega privada

Usar la terminal de la computadora que tiene el paquete. Desde la carpeta `churn-cloud/`:

```sh
gcloud compute scp churn-cloud-entrega-privada.tar.gz churn-cloud-entrega-privada.tar.gz.sha256 churn-pipeline-v1:~/ --project=ID_REAL_DEL_PROYECTO --zone=us-central1-a --tunnel-through-iap
gcloud compute ssh churn-pipeline-v1 --project=ID_REAL_DEL_PROYECTO --zone=us-central1-a --tunnel-through-iap
```

En la terminal de la VM:

```sh
sha256sum -c churn-cloud-entrega-privada.tar.gz.sha256
test ! -e churn-cloud
tar -xzf churn-cloud-entrega-privada.tar.gz
cd churn-cloud/repositorio
bash cloud/instalar.sh --sistema
```

No extraer sobre una instalación existente. La instalación compila Python 3.14.4 si hace falta, usa dependencias incluidas con versiones y hashes fijos, verifica el modelo y ejecuta 38 pruebas. Necesita conexión para los paquetes del sistema. Esa preparación inicial no forma parte de los 15 minutos del procesamiento mensual. No se entrenan modelos.

## 3. Aceptar esta máquina antes de usarla

```sh
./churn aceptar
```

Restaura diciembre y recorre enero a junio. Comprueba los archivos esperados, scores, contacto, estrategias, integridad, reintento y tiempos desde la copia a `input/` hasta el reporte. Las campañas deben coincidir exactamente con las de referencia; una diferencia se investiga, no se acepta automáticamente como equivalente.

El resultado se guarda en `../evidencia/aceptacion_destino.json`. Debe decir `PASS_DESTINATION_TECHNICAL` y registrar los seis meses. En Google Cloud debe incluir los campos `gce_id` y `gce_zone`; el campo `environment` identifica dónde se ejecutó. El registro interno del motor conserva su etiqueta histórica `PASS_LOCAL_TECHNICAL`: por sí sola no prueba que se ejecutó en la nube.

Si falla, consultar el registro `../evidencia/aceptacion-*.log`, corregir la causa y repetir. Cada ensayo usa una instancia nueva. No editar el resultado para habilitar producción. Si cambia el código, las dependencias o el entorno, hay que repetir la aceptación.

Después del PASS:

```sh
./churn preparar
./churn verificar
mkdir -p ../inbox
```

Esto restaura el estado verificado hasta junio para continuar con julio. No sobrescribe una instancia de producción existente. Otro integrante debe repetir el procedimiento o demostrar que puede operar la instancia con su cuenta; la prueba automática no sustituye esa práctica.

## 4. Operación mensual durante la clase

Subir primero el archivo a `churn-cloud/inbox/`, fuera de `input/`. El archivo se llama `202007.csv`, separado por comas, con encabezado y sin target. Desde la computadora con ese archivo:

```sh
gcloud compute scp 202007.csv churn-pipeline-v1:~/churn-cloud/inbox/ --project=ID_REAL_DEL_PROYECTO --zone=us-central1-a --tunnel-through-iap
```

En la VM, desde `churn-cloud/repositorio/`:

```sh
./churn mes ../inbox/202007.csv
```

La orden copia el archivo a `input/` y mide desde esa copia hasta terminar. Repetir en orden para agosto y septiembre. Para ejecuciones largas, mantener una sesión persistente como `tmux`; no iniciar dos procesos del mismo mes o instancia. El comando rechaza operaciones concurrentes.

Resultados:

- `../instancias/produccion/output/churn_202007.csv`: `numero_de_cliente`, `probabilidad`, `enviar`.
- `../instancias/produccion/reporte.html`: seguimiento acumulativo, alertas y comparación de estrategias.
- `../evidencia/mes-202007-*.json`: tiempo, estrategia, estado y huella de campaña.

Descargar el CSV y el reporte con `gcloud compute scp`, invirtiendo origen y destino. El reporte se abre localmente; no hace falta publicar un sitio. No calcular ni presentar ganancia de 2020 sin etiquetas. `probabilidad` contiene el score del modelo, no una probabilidad calibrada de BAJA+2.

Si PAQ falla técnicamente, RED puede generar la campaña siempre que termine otra estrategia. Datos ambiguos o menos de dos estrategias válidas dejan el mes pendiente. La campaña previa conserva su fecha. Repetir un archivo idéntico no publica otra campaña; un archivo distinto para un mes publicado se rechaza. Ver detalles en [la guía del motor](codigo/README.md).

## 5. Acceso del equipo, respaldo y costos

El instalador crea archivos privados bajo la cuenta que instala. Dar acceso IAM a otra persona no le concede automáticamente acceso a ese directorio Linux. Para la práctica, cada integrante puede instalar su propia copia; para una única instancia compartida, un administrador debe configurar el acceso del sistema operativo o ejecutar la operación bajo la cuenta técnica definida por el equipo. No correr instancias paralelas que publiquen campañas oficiales diferentes.

Apagar la VM cuando no se usa. Conservar el disco no equivale a tener un respaldo. Tras la aceptación, detener la VM y crear una imagen de máquina privada desde Google Cloud; guardar el recibo de creación, la aceptación y el archivo de entrega. Probar una restauración antes de declarar validada la recuperación ante pérdida de la VM. El disco, la imagen y eventualmente la IP pueden seguir generando cargos con la VM apagada. Configurar una alerta de presupuesto: no equivale a un límite de gasto.

## Cumplimiento y límites

| Requisito | Implementación / evidencia necesaria |
|---|---|
| Estrategias definidas solo con 2019 | Modelo congelado; entrenamiento marzo–octubre; no usa etiquetas de 2020 |
| Dos estrategias o más por mes | PAQ, BASE_EQ y RED; se exige al menos dos válidas para publicar |
| Una recomendación por cliente | Campaña única, hasta 3.750 contactos, desempate determinista |
| Menos de 15 minutos | Medición por mes en destino; hay que comprobarla en Google Cloud |
| Procesamiento una sola vez | Reintento idempotente, publicación y huellas verificadas |
| Seguimiento acumulativo | Reporte HTML, estado, alertas y recibos por mes |
| Enero–junio probado | Ensayo local realizado; ensayo de la nube aún necesario |
| Repositorio compartido | Carpeta pública preparada; falta elegir/subir al repositorio del equipo |
| Ganancia estable | Evidencia retrospectiva limitada; no está garantizada por el despliegue |

## Referencias oficiales

- [Crear VM Linux](https://docs.cloud.google.com/compute/docs/create-linux-vm-instance)
- [Referencia de creación de instancias](https://docs.cloud.google.com/sdk/gcloud/reference/compute/instances/create)
- [Acceso IAP](https://docs.cloud.google.com/iap/docs/using-tcp-forwarding)
- [Tipos de máquina](https://docs.cloud.google.com/compute/docs/general-purpose-machines)
- [Python 3.14.4](https://www.python.org/downloads/release/python-3144/)
- [Imágenes de máquina para respaldo](https://docs.cloud.google.com/compute/docs/machine-images/create-machine-images)
- [Alertas de presupuesto](https://docs.cloud.google.com/billing/docs/how-to/budgets)

Fecha de preparación: 25 de noviembre de 2026. El traslado no modifica ni sustituye el repositorio original aceptado del equipo.
