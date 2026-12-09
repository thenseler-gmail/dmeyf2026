# Comparación de políticas de envíos2019→2020

Reglas definidas con junio–octubre2019; evaluación retrospectiva enero–abril2020, con MAIN refrescado hasta t−2, tres semillas por mes. La secuencia operativa llegó hasta junio2020; mayo y junio no tienen etiquetas maduras para informar ganancia.

Los dos ajustes usan historias2019 diferentes (limpia o con roturas artificiales). Ambos se aplican a los mismos clientes y scores reales2020. No son dos escenarios observados diferentes de2020; no ponderar sus resultados como si lo fueran.

## Resultados acumulados frente a4.500fijos

Importes en millones. El control obtuvo625,900M en enero–abril.

| Política | Ajuste2019limpio | Ajuste2019conroturas |
| --- | ---: | ---: |
| Porcentaje fijo | +4,8125 | −13,5300 |
| Porcentaje adaptativo | +7,3425 | +6,6550 |
| Regresión mensual | −12,8150 | −41,6075 |
| Platt/experimento17 | −72,6825 | −84,2600 |

El adaptativo representa una diferencia media mensual de1,835625M y1,663750M, respectivamente. Sus IC95% pareados de clientes para la diferencia media mensual son[−1,004094;4,489719]M y[−1,045516;4,118641]M: ambos incluyen cero. Estos intervalos no estiman variación entre meses. Solo cuatro meses de evaluación; sin adopción automática ni ajuste posterior mirando2020. La regresión se ajustó con solo tres filas mensuales2019: evidencia exploratoria limitada.

## Regla adaptativa

Se conserva el orden MAIN. Para decidir en t se toman los últimos tres meses con scores fuera de entrenamiento y etiquetas disponibles hasta t−2. Se prueban porcentajes de0,5% a8%,paso0,05puntosporcentuales, y se elige el de mayor ganancia media histórica (empate hacia menor porcentaje). Se contactan floor(porcentaje×población_actual) primeros clientes, desempate por cliente ascendente. El algoritmo/grilla se fijó con2019; durante2020 actualiza su historia automáticamente con etiquetas maduras. No usa las etiquetas del mes que está decidiendo ni continúa optimizando después de conocer2020.

## Evidencia y límites

16/16meses operativos completados con refresco real: diez del banco2019 y seis2020.2020 duró696,191–728,984s/mes (11:36–12:09). Es el banco experimental sin presentaciónQuarto ni la alternativa productiva modelo_roturas; no acredita el ensayo de instalación limpia del examen.

Controles originales de17 sin problemas reportados; congelación de parámetros2019 comprobada por hashes antes/después de2020. Verificados48controles aritméticos independientes sobre agregados (economía por contactos/aciertos, diferencias y sumas); no equivalen a reconstrucción independiente de todas las decisiones desde scores individuales.

Respaldo privado local: runs/send_policies_20261209/final_summary.tar.gz, SHA256 cc846807176e0162addcb6655d3db6f472a9e9e30fed617484fdc884e383ddba, validado contra copia remota. Modelos, bases y scores individuales conservados en el disco de la VM. Las dos interrupciones previas y su recuperación permanecen en registros; no se repitieron los entrenamientos2019.

Gráficos: [mensual](evidencia/envios_20261209/ganancia_mensual.png), [acumulada](evidencia/envios_20261209/ganancia_acumulada.png), [diferencias](evidencia/envios_20261209/diferencia_acumulada.png). Datos: [CSV agregado](evidencia/envios_20261209/ganancias.csv). Generador: tools/plot_send_policy_results.py. No se publicaron cambios ni se cambió top4500.
