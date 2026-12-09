# 33 · Comandos de la clase

Tres comandos por mes para operar el examen. El paso a paso está en [PROCEDIMIENTO_CLASE.md](PROCEDIMIENTO_CLASE.md).

| Dónde | Comando | Qué hace |
|---|---|---|
| Mac | `./subir.sh 202007 <archivo>` | Sube el archivo a la VM como `~/clase/202007.csv`, con el nombre con que haya venido, y controla que llegó entero |
| VM | `./clase_mes.sh 202007` | Controla el archivo y el mes antes de copiar. Si todo está bien, lanza el mes y muestra el avance y el control final. Si algo está mal, no arranca y dice qué hacer |
| Mac | `./tablero.sh 202007` | Trae el tablero del mes y lo abre |

**Por qué.** En el simulacro (experimento 32), un archivo con otro nombre o un mes salteado ponían en marcha el reloj del mes sin que el mes avanzara. Ahora esos errores se detectan antes de copiar, y el reloj no arranca. Además, nadie tiene que escribir variables.

**Qué controla `clase_mes.sh` antes de copiar:**
- que el mes sea el siguiente al último publicado;
- que el archivo exista, tenga `numero_de_cliente` y sea de ese mes;
- que no haya otro mes corriendo;
- que haya disco.

Si el mes ya tuvo un intento, no lo relanza: muestra el control, que dice qué hacer.

**No cambia el pipeline:** `src/` queda igual y la base de junio sirve tal cual.

## Resultado

- **En la Mac:** 34 casos de los controles, con bases y procesos falsos.
- **En la VM, con la muestra** (2026-12-09, sobre una copia de su base, tope 420 s):

  | Mes | Archivo | Tiempo | Control |
  |---|---|---|---|
  | 202007 | `202007.csv` | 50,5 s | `TODO OK` |
  | 202008 | `agosto.csv` (otro nombre, pasado como ruta) | 50,6 s | `TODO OK` |
  | 202009 | `202009.csv` (`;` con coma decimal) | 51,7 s | `TODO OK` |

  - Cada mes, con un solo `procesar`: una fila por cliente y 4.500 envíos.
  - El mes salteado (202009 antes que 202007) no arrancó y no dejó ningún intento en la base: hay exactamente un intento por mes.
  - `subir.sh` subió y verificó los tres archivos. `tablero.sh` trajo el tablero de 202009, y con 202008 se negó porque el tablero de la VM ya era el de 202009.
  - La base de la muestra y la base de la clase (`runs/ensayo_2020`) quedaron intactas.
  - Con la muestra, la ganancia del tablero da negativa: son unos 6.000 clientes y la política manda 4.500 envíos, casi todos a clientes que no se van. No vale: la muestra prueba la operación, no el dinero. Con la base completa, la de la clase, da positiva (simulacro, experimento 32).

## Archivos

| Archivo | Qué hace |
|---|---|
| `PROCEDIMIENTO_CLASE.md` | El paso a paso de la clase |
| `PLAN_B_A_MANO.md` | Los mismos pasos sin los comandos, como en el simulacro |
| `clase_mes.sh` | El mes entero en la VM |
| `antes_de_lanzar.py` | Los controles previos (solo lee) |
| `subir.sh`, `tablero.sh` | Mac: subir el archivo y traer el tablero |
