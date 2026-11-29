# Memoria del proyecto

Última actualización: 2026-11-29 (America/Buenos_Aires).

## Objetivo

Construir el TP 3 de DMEyF: pipeline mensual de churn, al menos dos estrategias, una recomendación por cliente, reporte acumulativo y ejecución completa en hasta 15 minutos. Fuente de requisitos: `docs/CONSIGNA_ORIGINAL.md`. Resumen y cuestiones abiertas: `docs/CONSIGNA.md`.

## Acuerdos con Tomás

- Avanzar paso a paso. En esta etapa solo se pidió el esqueleto y el workspace.
- Usar un proyecto y un repositorio completamente separados del experimento anterior.
- Ubicación definitiva acordada: `C:\Users\tomas\OneDrive\Documents\Maestria\DMEyF\dmeyf2026\dmeyf-tp3-pipeline`, carpeta hermana de `Tp_experimentos`.
- Abrir VS Code únicamente con este workspace (`tp3.code-workspace`).
- Luego definir el DAG del workflow: pasos, dependencias, entradas y salidas. Definir contratos, validaciones y comportamiento ante fallos antes de implementar los nodos.
- No se eligió un framework de orquestación. Un DAG puede ejecutarse con scripts.
- Mantener este archivo actualizado con lo que se vaya haciendo.

## Trabajo realizado

- Esqueleto con `config/`, `docs/`, `src/churn_pipeline/`, `tests/`, `input/`, `output/`, `reports/`, `artifacts/`, `data/`, `state/` y `logs/`.
- Repositorio Git local inicializado originalmente con rama `main`; rama de trabajo y publicación elegida: `tp3-pipeline`. Remoto: `https://github.com/thenseler-gmail/dmeyf2026.git`.
- `.gitignore` excluye datos, modelos, productos de ejecución, entornos y credenciales; `.gitkeep` conserva carpetas vacías.
- `.gitattributes` define normalización de archivos de texto.
- Workspace VS Code con una sola carpeta y configuración UTF-8.
- `config/pipeline.toml` registra el contrato inicial; todavía no hay código que lo consuma.
- README, resumen de consigna y próximos pasos. Se agrega la consigna original íntegra como documento separado.
- `AGENTS.md` indica leer y mantener esta memoria.

## Verificaciones y límites

- Se verificó que el JSON del workspace es válido y que Git ignora ejemplos de input, modelos, estado y `.env`.
- No hay lógica de negocio, entrenamiento, scores, reportes ni pruebas implementados.
- No se instalaron dependencias ni se creó un entorno virtual.
- El comando `python --version` del entorno anterior falló con acceso denegado; revisar intérprete al configurar este proyecto.
- No se copiaron datos, credenciales ni código del experimento anterior. No se activaron recursos de nube.

## Antecedentes

En `Tp_experimentos` existen `pipeline/funciones.py`, `pipeline/parametros.py` y `docs/CONTEXTO_MAESTRO.md`, con antecedentes de PAQ_P3, medias móviles y Optuna. Son referencias para revisar más adelante; no son dependencias del nuevo proyecto. El código anterior importa `resource`, que requiere adaptación para Windows.

## Pendientes inmediatos

1. Definir con Tomás el DAG y los contratos de sus nodos.
2. Acordar entorno y diseño de estrategias antes de implementar.
3. Resolver cómo se incorporarán etiquetas posteriores para evaluar ganancia real y cómo se conservará la historia para variables temporales.
4. Implementar por etapas y probar finalmente 202001–202006 en orden.

## Registro de avances

- **2026-11-29:** se creó inicialmente el esqueleto dentro de `Tp_experimentos`. Tomás corrigió la ubicación y pidió recrearlo como proyecto hermano, abrirlo solo en VS Code y guardar consigna y memoria. Se prepara la transferencia con verificación de archivos antes de eliminar la copia anidada. La confirmación de transferencia y apertura debe registrarse al finalizar.

- **2026-11-29, transferencia completada:** proyecto copiado a su ubicación definitiva como carpeta hermana; 37 archivos verificados por hash antes de eliminar la copia anidada. Repositorio Git independiente comprobado. Se solicita apertura del workspace en VS Code con --reuse-window; confirmar visualmente al retomar.

- **2026-11-29, verificación posterior:** se confirmó que la carpeta anidada ya no existe. code --status muestra una única ventana de workspace tp3 con la carpeta dmeyf-tp3-pipeline. Tomás autorizó publicar en GitHub; se consultó el destino porque la cuenta thenseler-gmail tiene dmeyf2026 pero no un repo específico del pipeline. Publicación pendiente hasta resolver el destino.

- **2026-11-29, destino confirmado:** Tomás eligió usar thenseler-gmail/dmeyf2026 existente. Se prepara publicación del esqueleto en rama dedicada tp3-pipeline, con estructura independiente en la raíz de esa rama. main conserva su contenido. Se publica solo documentación, configuración y carpetas vacías; sin datos, credenciales ni modelos. Verificar push y sincronización al finalizar.

- **2026-11-29, publicación verificada:** push inicial completado, commit 98909c3 en origin/tp3-pipeline. Se verificó igualdad del SHA local/remoto, tracking configurado y árbol de trabajo limpio. main permanece en c436bf856a2fe4005996208bbfac1845ab17752a. URL: https://github.com/thenseler-gmail/dmeyf2026/tree/tp3-pipeline. Esta entrada se publica en un commit de documentación posterior.
