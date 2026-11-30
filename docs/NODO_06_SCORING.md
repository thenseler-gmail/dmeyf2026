# Nodo06 — Scoring, contrato propuesto

Estado: diseño y revisión de candidatos. No hay modelos activos ni comando scoring implementado todavía. La combinación autorizada para adaptar es MAIN/Optuna27 + BASE_EQ de Clara; artefactos y reglas de envío aún pendientes. Origen: siguiente nodo solicitado por Tomás, incluyendo último MAIN de TP_Experimentos como alternativa.

## Entrada

Mes, población exacta, matriz aprobada por nodo05 con historia suficiente y manifiesto de release. Al menos dos estrategias, una recomendación oficial definida antes de mirar resultados de producción. No aceptar model_contract_status=PENDING como compatibilidad comprobada.

Cada estrategia debe declarar:

- ID/versionado y rol; artefactos LightGBM privados y SHA256, versión de librería y forma de ensamblado.
- Lista completa de features ordenadas, dtype y fingerprint de receta/preprocesamiento, no solo cantidad o nombre de familia.
- Ventana/historia, máscaras, manejo de faltantes y conversiones; semántica de percentiles/ranks cuando aplique.
- Target, pesos, train_months y procedencia verificable dentro de201901–201912. Diciembre no aporta target; no inferir etiquetas futuras en producción.
- Qué representa el score y, si aplica, calibrador versionado con evidencia de2019.
- Política de enviar propia y versionada, sin cantidad fija de contactos; validación económica solo con2019.
- Límites de tiempo/memoria e hilos, compatibles con900segundos del mes completo.

Importar pesos verificados por canal privado; no publicar modelos ni usar pickle arbitrario como formato de intercambio. Preferir exportación nativa y metadatos reproducibles. Instalación y ejecución mensual no deben iniciar entrenamientos ni Optuna.

## Validaciones y salida

Antes de inferir: integridad del artefacto, lista y orden de columnas, contrato de receta, versión, faltantes y temporalidad. Después: un score por cliente/estrategia, finito y dentro del rango declarado; cobertura exacta y estado de estrategia. No fabricar scores constantes o envíos cero para ocultar fallos. Acordar fallback/degradación y cuándo la ausencia de una estrategia bloquea la campaña.

Salida por cliente: mes, numero_de_cliente, strategy_id/version, model_release, score, score_target, probabilidad si está definida, enviar y versión de política. Persistencia en DuckDB corresponde al siguiente contrato; el nodo no publica directamente campañas ni dashboards. Mantener resultados de todas las estrategias y seleccionar una recomendación oficial por cliente mediante política explícita.

Los fallos de scoring y controles de scores deberán alimentar el historial de observabilidad por un nodo nuevo; actualmente QualityStore solo admite nodos02/05. Extenderlo deliberadamente con su migración/contrato, no reutilizar un código de nodo incorrecto.

## Pasos de implementación

1. Elegir candidatos a partir de la [revisión](REVISION_CANDIDATOS_SCORING.md).
2. Completar receta necesaria: B0 ya disponible, RED y PAQ pendientes.
3. Recuperar/exportar o preparar offline modelos con sus manifiestos, sin alterar los experimentos originales. Cualquier entrenamiento se acuerda explícitamente.
4. Implementar validador de manifiesto y adaptador de inferencia, pruebas sintéticas y prueba real contra predicciones de referencia autorizadas.
5. Definir enviar, persistencia y publicación; ensayar la secuencia completa con recursos de nube y volumen real.

## Avance de recetas

PAQ MAIN y B0 disponibles en DuckDB, con planes separados, paridad sintética y validación/observabilidad compartidas. Ver [adaptación](PAQ_MAIN_ADAPTACION.md). Esto no activa modelos ni transforma un score ponderado en probabilidad calibrada. Próximo paso: manifiestos, pesos y política de enviar para el release offline.
