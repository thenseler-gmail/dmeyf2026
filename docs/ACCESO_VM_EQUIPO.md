# Acceso del equipo a la VM compartida

Método propuesto, pendiente de que el propietario asigne accesos y de una prueba con cada integrante. No se modificaron IAM, firewall, metadatos ni cuentas Linux para habilitar al grupo.

## Datos del entorno existente

| Campo | Valor |
|---|---|
| Proyecto | `proj-uba-261025192707274` |
| Zona | `northamerica-northeast2-a` |
| VM | `to-256ram-12vcpu-20261102-233922` |
| Ensayo conservado | `/home/tomas_henseler/tp3_e2e_20261201/runtime_final` |
| Estado comprobado al cerrar el ensayo | `TERMINATED` |

El acceso SSH no concede permisos para arrancar/apagar la VM ni acceder al bucket. El propietario coordina el encendido y los costos. No copiar claves privadas, credenciales de Tomás ni usar su identidad Google.

## Preparación por el propietario

Recabar los correos Google del equipo y definir quién opera y quién administra. Propuesta: OS Login individual y túnel IAP. Antes de habilitar OS Login, comprobar el acceso administrativo alternativo: cambiar este metadato modifica el mecanismo de autenticación SSH y puede invalidar el acceso por claves de metadatos.

Dar `roles/compute.osLogin` a operadores; reservar `roles/compute.osAdminLogin` para administradores. Si la VM tiene una cuenta de servicio adjunta, revisar también `roles/iam.serviceAccountUser` sobre esa cuenta. Para identidades de otra organización puede hacer falta `roles/compute.osLoginExternalUser`. Revisar permisos de consulta del proyecto necesarios para gcloud. Alcanzar los permisos al recurso apropiado, sin dar Owner al grupo. [Referencia OS Login](https://docs.cloud.google.com/compute/docs/oslogin/set-up-oslogin).

Para IAP: habilitar el acceso al túnel a los integrantes mediante `roles/iap.tunnelResourceAccessor`, restringir a esta VM y permitir desde `35.235.240.0/20` hacia TCP 22 en una regla dirigida a esa VM. Comprobar políticas de organización y permisos de lectura requeridos. No es necesario abrir el puerto del dashboard. [Referencia IAP](https://docs.cloud.google.com/iap/docs/using-tcp-forwarding).

Estas son tareas de configuración del propietario, no comandos que el compañero deba ejecutar para concederse permisos. No habilitar OS Login automáticamente sobre la VM de trabajo sin revisar el acceso existente.

## Conectarse con la identidad propia

En Cloud Shell, o terminal con Google Cloud CLI instalada:

```bash
gcloud auth list
gcloud compute ssh to-256ram-12vcpu-20261102-233922 \
  --project proj-uba-261025192707274 \
  --zone northamerica-northeast2-a --tunnel-through-iap
```

Usar `gcloud auth login` si hace falta iniciar sesión en el equipo personal. En Cloud Shell comprobar la cuenta ya autenticada. Si aparece permiso denegado, enviar el error al propietario; no intentar cambiar IAM desde la cuenta del compañero. La VM debe estar encendida.

## Acceso a carpetas y operación compartida

OS Login crea usuarios individuales; no concede automáticamente lectura de `/home/tomas_henseler`. El ensayo histórico se conserva allí. Antes de habilitar operación compartida, el administrador debe preparar un despliegue separado, por ejemplo `/srv/dmeyf-tp3/code` y `/srv/dmeyf-tp3/runtime`, instalar los releases e historia según la guía y asignar permisos Linux a un grupo del equipo.

Propuesta: código y releases de solo lectura para operadores, input de escritura para quienes entregan meses, resultados de lectura y runtime/BD de escritura únicamente para la cuenta que ejecuta el servicio. Si varios operadores necesitan mantenimiento, detener el servicio y coordinar un único responsable. Evitar que todos abran DuckDB con escritura. Los permisos de grupo y `UMask=0007` se configuran solo para ese despliegue compartido; no ejecutar `chmod -R 777` sobre la carpeta de Tomás.

La guía de VM propia usa una sola cuenta y `UMask=0077`; no trasladar esos permisos literalmente a un despliegue compartido. GitHub y bucket requieren accesos separados. Compartir datos/modelos por un canal privado autorizado.

## Ver dashboards por túnel

Con un servidor escuchando en `127.0.0.1:8766` dentro de la VM, desde el equipo personal:

```bash
gcloud compute ssh to-256ram-12vcpu-20261102-233922 \
  --project proj-uba-261025192707274 --zone northamerica-northeast2-a \
  --tunnel-through-iap -- -N -L 8766:127.0.0.1:8766
```

Mantener la terminal abierta y visitar `http://127.0.0.1:8766/negocio.html` y `/data_science.html`. Si el puerto local está ocupado, cambiar el primer `8766` por `8767` y abrir ese puerto. El servidor debe servir solo dashboards. Descargar marketing por SCP/canal privado, no desde un servidor de todo el runtime.

## Pendientes para hacerlo efectivo

- Correos y roles del equipo; propietario que aprueba/asigna.
- Verificar OS Login/IAP actuales y probar acceso administrativo antes de cambios.
- Preparar carpeta compartida, cuenta de servicio Linux y permisos.
- Probar SSH, lectura de dashboards, entrega de CSV y logs con una cuenta distinta.
- Acordar horario de uso, responsable de encendido/apagado y respaldo.
