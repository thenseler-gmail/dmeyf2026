# Integración de nodos 01 y 02

Fecha: 2026-11-29. Pruebas locales con datos sintéticos, archivos, bloqueo del sistema operativo y SQLite reales. No usan mocks. No equivalen a aceptación del pipeline completo ni del entorno cloud.

## Composición probada

`src/churn_pipeline/pipeline.py` contiene `receive_and_validate`: abre `Reception.session`, valida el original recibido bajo el mismo lock y guarda `validation.json` junto al original del intento. Si los datos son rechazados, `ValidationRejected` conserva el reporte y la sesión registra el intento FAILED. Si aprueban, queda RECEIVED: todavía no se ejecutaron ingesta, modelos ni publicación.

También verifica que el hash del original y la identidad de metadatos coincidan entre nodos. Una entrega ya publicada se devuelve sin revalidar ni publicar de nuevo. Esa rama no se considera cubierta por los seis casos actuales; publicación se probará al implementar ese nodo.

La función de composición es una API Python parcial, no agrega un nuevo comando CLI. Los comandos recibir y validar siguen siendo independientes. El futuro ejecutor mensual debe continuar todos los nodos dentro de una única sesión de recepción y puede llamar `validate_received` allí, manteniendo el lock hasta finalizar.

## Casos cubiertos

1. Archivo válido con contrato real de 152 columnas: bytes y hashes coinciden entre origen, original, input y reporte. Estado persistente tras reabrir SQLite; ninguna campaña publicada.
2. Archivo con target: reporte INVALID conservado, intento FAILED, original preservado y lock liberado.
3. Duplicados y posterior corrección: nuevo intento ligado al anterior, primera llegada preservada, ambos originales y reporte de rechazo conservados.
4. Repetición tras validar pero sin completar el mes: exige reconciliación y conserva el reporte anterior.
5. Otra ejecución activa: rechaza antes de registrar un intento o copiar originales.
6. Original alterado entre recepción y validación: rechaza por hash y registra fallo sin publicar.

## Ejecución

Desde la raíz, en PowerShell:

```powershell
$env:PYTHONPATH = "$PWD/src"
python -B -m unittest discover -s integration_tests -v
```

En Linux: `PYTHONPATH=src python -B -m unittest discover -s integration_tests -v`.

Las 79 pruebas unitarias se ejecutan por separado con `-s tests`. El workflow raíz ejecuta ambas suites en Windows/Linux y Python 3.11/3.14; se debe consultar su resultado para afirmar ejecución remota.

## Decisiones de integración

| ID | Decisión | Motivo y alternativa | Origen | Estado técnico | Validación externa |
|---|---|---|---|---|---|
| INT-01 | Componer APIs reales bajo una única sesión | Probar la interacción y el lock; repetir lógica solo en un helper de tests no probaría código reutilizable | Pedido de Tomás y propuesta técnica | Implementada | Pendiente |
| INT-02 | Guardar reporte antes de propagar rechazo | Registrar FAILED y permitir corrección sin perder diagnóstico; un reporte inválido sin excepción dejaría RECEIVED | Propuesta técnica | Implementada y probada | Pendiente |
| INT-03 | Validar original archivado y comprobar hashes/metadatos | Mantener identidad entre nodos | Propuesta técnica | Implementada; hash alterado probado | Pendiente |
| INT-04 | No llamar publicado a un mes solo validado | Respetar la entrega completa requerida | Contrato de nodos | Implementada y probada | Pendiente |

## Pendientes

Integración con ingesta/publicación y CLI del DAG, replays de campañas publicadas, fallos de disco/BD, recuperación tras muerte de proceso, pruebas sobre Linux destino, volumen real y presupuesto de 900 s. La consistencia ante pérdida total del disco y la restauración requieren pruebas posteriores.