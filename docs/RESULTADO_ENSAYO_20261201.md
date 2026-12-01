# Resultado del ensayo real — 1 de diciembre de 2026

> **Actualización:** completada y verificada la secuencia real enero–junio. Ver [resultado completo](RESULTADO_SEIS_MESES_20261201.md); las referencias a una secuencia pendiente que siguen describen el estado anterior.

## Alcance efectivamente ejecutado

Enero de 2020: 142.929 clientes, CSV sin target, historia abril–diciembre de 2019, ambos modelos reales en paralelo, validación, features SQL, scores persistidos, estrategias de envío, archivo oficial marketing, ambos dashboards y publicación con recibo/hash. No se reentrenó con 2020.

MAIN: 20 pesos, 1.653 features. BASE_EQ de Clara: tres pesos, 634 features B0, habilitado exclusivamente como comparación por procedencia incompleta de su target. Preservación explícita de faltantes, sin imputación nueva. Política provisional: top 4.500 por estrategia, desempate por cliente; MAIN oficial.

## Tiempo y recursos

VM existente: 12 vCPU, 256 GB RAM, disco 145 GiB. Tiempo interno del workflow: **328,6639 s**. Medición desde llegada hasta artefactos registrada: 328,7405 s. Se recuperó una **cota conservadora externa de 333,35 s** desde antes de copiar hasta el cierre; no es un cronómetro externo exacto. Bootstrap y entrenamiento quedan fuera de la operación mensual y fueron realizados previamente.

Los primeros dos intentos se detuvieron por recursos sin publicar. La optimización SQL 012 calcula 90 rankings en proyecciones estrechas, conservando contrato y valores de las 1.653 features. En el intento exitoso se observaron aproximadamente 8 GB en el worker MAIN; no es una medición certificada del pico total. El margen respecto a 900 s se verificó solo para enero con la política actual, sin una imputación futura.

El supervisor posterior tuvo un error al interpretar barras de progreso como JSON. Se recuperó el verificador: campaña/bundle/CSV correctos, hashes comprobados, replay `ALREADY_PUBLISHED`. Se deshabilitaron barras de progreso en conexiones del runtime para preservar la salida JSON. No confundir ese error de verificación con un fallo del DAG.

## Evaluación posterior de enero

Fotos completas: enero 142.929, febrero 146.184, marzo 148.313. Población de enero: CONTINUA 141.800, BAJA+1 608, BAJA+2 521. Etiquetas observadas mediante regla t+2, disponibles hasta marzo; no se modificaron features, scores ni envíos de enero.

| Modelo | Envíos | BAJA+2 contactados | Ganancia del TP (ARS) | AUC BAJA+2 |
|---|---:|---:|---:|---:|
| MAIN (oficial) | 4.500 | 353 | 264.550.000 | 0,944231 |
| BASE_EQ (alternativa) | 4.500 | 346 | 256.850.000 | 0,939809 |

Ganancia con payoff MAIN: +1.072.500 por contacto BAJA+2 y -27.500 por otro contacto. Enero es el único mes evaluado: acumulado igual al resultado mensual de cada modelo. No sumar ambas estrategias.

## Evidencia conservada

Local, ignorada por Git: `runs/e2e_cloud_20261201/`, con `E2E_RESULT.json`, `EVALUATION_RESULT.json`, CSV, feedback/fuente, BD descargada y dashboards. Originales de dashboards preservados en `original_dashboards/`; HTML convencionales actualizados luego con métricas/selectores.

Recibo original: `24fe9153bd0c448eabc61a90a4f7f78c`. SHA-256 del CSV marketing: `8797cfc4c98068845d316a72bf9735ca857b2eba38313b7aac5c517fc63ec497`. El CSV tiene 142.929 filas y 4.500 enviar=1. La evidencia privada no se incorpora al repositorio.

La VM se reinició únicamente para recuperar artefactos y feedback, sin repetir scoring. Su estado final `TERMINATED` fue comprobado. El servidor local de dashboards es independiente y no ejecuta modelos.

## Qué no está aceptado todavía

- Secuencia real completa enero–junio, estabilidad de tiempos y crecimiento de BD/temporales.
- Instalación independiente por otro integrante y prueba de restauración/reinicio.
- Imputación definitiva y su compatibilidad con entrenamiento/features.
- Política final sin cupo fijo y calibración/semántica comercial del score.
- Procedencia del target/pesos de BASE_EQ.
- Encadenamiento automático completo del feedback maduro, curvas de ganancia, drift y alertas.
- Recuperación general de fallos durante publicación y operación compartida con cuentas individuales.

No se declara aceptación productiva ni aprobación de docentes/equipo. Ver [checklist](01_CHECKLIST_VALIDACION.md).
