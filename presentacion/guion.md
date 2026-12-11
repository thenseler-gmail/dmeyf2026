# Guion del video a Michelina Porto

- **Duración:** menos de 10 minutos. Son 1.388 palabras: 9:55 leídas a 140 palabras por minuto y 10:41 a 130. El ensayo cronometrado dice si hay que recortar más. Cada tramo lo lee un locutor, que también pasa las diapositivas.
- **Cara en cámara:** el 95 % del tiempo. Sin cara pueden ir **28 s como máximo**: va sin cara solo el mapa (25 s a 140 palabras por minuto, 27 s a 130), marcado **SIN CARA**. La diapositiva de los cinco bloques tiene lugar para la cámara.
- **Reglas:**
  - el problema dura menos de 30 s;
  - no se repiten la clase ni la fórmula de ganancia;
  - no se definen términos de ciencia de datos;
  - cada decisión dice de dónde sale: un **experimento**, con su etapa, o un **supuesto**;
  - se cuenta también lo que no funcionó.

Los números de diapositiva son los de la versión de 22 diapositivas (commit `6e9b3df`), para que no cambien mientras se hacen los cambios de la lista del final. El guion ya está escrito para la versión con esos cambios: la 2 y la 3 fusionadas, la 20 adelantada, la diapositiva nueva del jueves y la 21 como cuadro.

---

## A. Lo que está en juego · 0:00–0:31

Locutor: ___

### Diapositiva 1 · Portada · 5 s

> Michelina: Tomás Henseler, Clara Rodríguez y Ezequiel Abregú. Pipeline mensual de bajas.

### Diapositiva 2 · Lo que está en juego (fusión de la 2 y la 3) · 26 s

> Cada mes entra un archivo y salen los 4.500 clientes con estímulo. Tres cosas lo hacen difícil. MAIN, nuestro modelo, aprendió con 2019 y en clase puntuó con 9 a 11 meses de atraso. Los meses llegaron rotos a propósito: sin defensa, uno roto gana 34,83 millones menos por mes. Y todo entra en 900 segundos. ¿Cómo se gana dinero así?

*Origen:* 34,83 M, experimento · etapa 05.

---

## B. Las reglas del juego · 0:31–2:45

Locutor: ___

### Diapositiva 20 (se adelanta) · Todo se decidió con 2019 · 37 s

> Primero, cómo decidimos. La consigna obliga a usar solo 2019, así que armamos el banco: una simulación de producción. Su MAIN se entrena con 201903 a 201906, y el pipeline real procesa 201908, 201909 y 201910 como meses nuevos, de a uno. 2020 es solo seguimiento. Un cambio entra si gana más dinero esperado, si el mes sigue debajo de 900 segundos y si pasan las pruebas. El dinero esperado pesa 75 % un mes roto y 25 % uno limpio: un supuesto, fijado antes de medir.

*Origen:* 75/25, supuesto.

### Diapositiva 4 · El pipeline en cinco bloques · 47 s

> El mes corre en cinco bloques. Entra el CSV del mes. El bloque 1, recepción e ingesta, toma la huella del archivo, lo valida contra el contrato y lo carga en la base. El bloque 2, guardia e imputación, detecta y repara columnas rotas. Después, dos caminos a la vez: 3a reentrena MAIN con los meses t−5 a t−2; 3b arma las 1.653 columnas, una lista provisoria y la alternativa. El bloque 4 puntúa con MAIN, guarda los puntajes y elige los 4.500 envíos, con una cadena de respaldo. El bloque 5 cierra: la ganancia de t−2, el tablero y el recibo. Sale la lista del mes y el reporte.

### Diapositiva 5 · Mapa completo · 25 s · **SIN CARA**

> El mapa completo. Arriba, en ámbar, lo que se arma una sola vez con 2019: rangos y familias, MAIN, la alternativa, el banco y el veredicto. Abajo, en verde, lo que corre cada mes; violeta, el reentrenamiento; frambuesa, las columnas. En azul, la historia en DuckDB y el catálogo. Cada borde grueso es una pieza nuestra, con su etapa.

### Diapositiva 6 · Cómo corre el mes en 900 s · 25 s

> Un solo reloj arranca con el archivo. A los 38 segundos arrancan a la vez 3a, el reentrenamiento, que termina a los 605, y 3b, Features SQL, que arma las columnas. A los 431 ya hay una lista provisoria; a los 628,4 cierra el mes, con 271,6 de margen. Desde el 810, el reloj queda reservado para el cierre.

---

## C1. Primer obstáculo: los datos rotos · 2:45–5:11

Locutor: ___

### Diapositiva 7 · Recepción e ingesta · 19 s

> Primer obstáculo: los datos. El bloque 1 registra el archivo con su huella sha256, para no procesarlo dos veces, lo valida contra el contrato y lo carga en DuckDB, en una sola transacción. Si el formato viene roto, entra saneado, en 10,4 segundos más.

*Origen:* experimento · etapa 25.

### Diapositiva 8 · Cuánto recupera la guardia · 22 s

> El bloque 2 es la guardia: detecta y repara columnas rotas. Sin defensa, un mes roto pierde 34,83 millones por mes. Reparar los ceros achica la pérdida a 27,87; la columna sola, a 10,63; el límite de antigüedad, a 9,17. En el mes roto, la oficial sube de 226,78 a 252,08.

*Origen:* experimento · etapas 05, 09, 21 y 26.

### Diapositiva 9 · Cinco señales contra el mes de referencia · 28 s

> La guardia compara las 152 columnas con su mes de referencia: el anterior o el último mes sano, solo con los clientes que están en los dos. Mira cinco señales —ceros, vacíos, correlación, valores iguales y cociente—, cada una con su rango normal de 2019. Encuentra 23 de 25 roturas; no ve los cambios suaves de escala, y el detector más fino no se adoptó.

*Origen:* experimento · etapas 07 y 08.

### Diapositiva 10 · Las 19 familias · 21 s

> Para separar una rotura de un cambio real, las 152 columnas van en 19 familias por producto, armadas por nombre con el diccionario de la cátedra: un supuesto, fijado antes de medir. Visa y Master tienen 25 cada una; Canales tiene a ctrx_quarter, la que más pesa en MAIN.

*Origen:* supuesto.

### Diapositiva 11 · Una columna sola se repara; la familia entera, no · 26 s

> En el esquema, la familia Visa. Si una columna se mueve sola, es una rotura: se repara con el último valor sano de cada cliente. Si se mueve la familia entera, puede ser un cambio real, como el aguinaldo: queda un aviso. Reparar la columna sola gana 11,46 millones por mes; en un mes sano pierde 1,47, porque repara el aguinaldo.

*Origen:* experimento · etapa 21.

### Diapositiva 12 · Se repara con el último valor sano · 30 s

> Reparar es copiar a cada cliente su valor de t−1, o el de t−2 si también estaba rota; si el último mes sano está más lejos, el mes se acepta como nueva referencia, para no congelar la columna en un valor viejo. Los ceros dieron 6,33 millones; el límite de 2 meses, 1,10. Lo que no funcionó: llenar la media vacía, 0,00; reparar las columnas casi en cero, menos 1,93.

*Origen:* experimento · etapas 09, 26, 11 y 10.

---

## C2. Segundo obstáculo: el modelo viejo · 5:11–6:01

Locutor: ___

### Diapositiva 13 · Reentrenar MAIN cada mes · 26 s

> Segundo obstáculo: el modelo viejo. La oficial entrena MAIN otra vez cada mes, con 3 semillas y los 4 meses más recientes con clase: al entrar 202007, de 202002 a 202005; 202006 todavía no tiene clase. Gana 8,07 millones por mes, de 2,77 a 13,56. En 201908 perdió 1,10; gana cuando la ventana avanza: 16,50 en 201909 y 8,80 en 201910.

*Origen:* experimento · etapa 03.

### Diapositiva 14 · Un cliente que falta no es una baja · 24 s

> La clase se arma por presencia: si al archivo le faltan clientes, parecen bajas en los dos meses anteriores, que entran al reentrenamiento. El máximo de positivos de 2019 fue 1,17 %. Desde 1,76 %, el pipeline avisa y entrena igual; desde 16,5 %, el mes sale. Un cliente que falta no es una baja.

*Origen:* experimento · etapa 30.

---

## C3. La segunda estrategia · 6:01–6:31

Locutor: ___

### Diapositiva 15 · La alternativa aprende con columnas rotas · 30 s

> La segunda estrategia va por el lado opuesto: la oficial arregla el dato; la alternativa aprende a vivir sin él. Es un modelo fijo, de 201903 a 201910, entrenado con 5 columnas rotas por mes, una de cada tipo: en cero, media vacía, mezcla, ruido y escala. Puntúa en 20,3 segundos, sin alargar el mes, y empata: 0,55 millones, de menos 2,45 a 3,55. Promediar los dos perdió 0,27.

*Origen:* experimento · etapas 27 y 13. Las 5 roturas por mes son un supuesto: no se probaron otras cantidades.

---

## C4. Siempre una lista, siempre a tiempo · 6:31–8:06

Locutor: ___

### Diapositiva 16 · 3a y 3b comparten la máquina · 23 s

> Tercer obstáculo: el reloj. Reentrenar y armar columnas a la vez, sin ajustes, fue peor que en serie: 749,1 segundos contra 726,7. Con tres ajustes —las columnas con nice 10 y 2 hilos; el reentrenamiento con 8 hilos que esperan dormidos— bajó a 616,0: 110,7 menos, con los mismos puntajes byte a byte.

*Origen:* experimento · etapa 22. Los tres ajustes se midieron juntos.

### Diapositiva 17 · Siempre hay una lista · 24 s

> La cadena de respaldo garantiza 4.500 envíos. Publica MAIN reentrenado este mes; si falla o el reloj lo corta, el del mes anterior, la lista provisoria; si no hay, MAIN fijo de 2019; si ningún MAIN puntuó, la alternativa. Lo que no funcionó: cambiar de modelo cuando el mes viene roto perdió 8,80 millones en 201910.

*Origen:* experimento · etapas 23 y 19.

### Diapositiva 18 · 4.500 envíos, en la zona plana de la curva · 25 s

> ¿A cuántos enviar? En el banco, limpio o roto, la ganancia es casi plana entre 3.000 y 6.000 envíos. Elegimos 4.500, el centro: una decisión operativa, porque el mejor corte cambia cada mes, 3.771, 3.546 y 3.737, y no se sabe antes. Calibrar y enviar desde 2,5 % perdió 7,99 millones por mes; reordenar BAJA+2 contra BAJA+1, 0,46.

*Origen:* 4.500, decisión operativa (supuesto). Etapas 17 y 18.

### Diapositiva 19 · Un solo reloj para el mes · 23 s

> Y el reloj manda: los últimos 90 segundos son del cierre. Un mes normal, 628,4. Si el reentrenamiento se demora, el reloj lo corta y el mes cierra en 827,2, con el escalón 2; el peor caso medido, 890,9. Lista y reporte salen siempre antes de 900, con un aviso si algo se cortó.

*Origen:* experimento · etapa 24.

---

## D. El jueves · 8:06–8:52

Locutor: ___

### Diapositiva nueva · El jueves llegó 202007 · 46 s

> El jueves llegó 202007, el mes con el que la cátedra mide la competencia. Según el tablero, la guardia reparó una columna en cero, ccajas_transacciones; se publicó MAIN reentrenado ese mes, el escalón 1 de la cadena, sin aviso de tiempo. Al entrar 202009, el tablero evaluó julio: sobre 154.772 clientes y 4.500 envíos, MAIN, la oficial, ganó 199,65 millones; modelo_roturas, la alternativa que en 2019 empataba con 0,55 más, ganó 160,05: 39,60 menos. No es mérito de una sola pieza: la oficial reentrena con 2020 y la alternativa quedó fija en 2019. Pero en el mes que cuenta, la estrategia elegida con 2019 fue la mejor.

*Origen:* tablero de 202007 (`~/tablero_clase/202007/`) y tablero de 202009, que evalúa 202007 (`label_as_of 202009`). Es seguimiento: no decidió nada.

---

## E. El cuadro de alternativas · 8:52–9:25

Locutor: ___

### Diapositiva 21 (rehecha) · El cuadro de alternativas · 33 s

> El cuadro, en millones por mes contra lo vigente, en el banco de 2019. Mergeadas: la columna sola, 11,46; reentrenar, 8,07; los ceros, 6,33; el límite de antigüedad, 1,10. La alternativa, 0,55, queda como alternativa. Las otras seis no se adoptaron; la que más perdió, calibrar, 7,99. Las tres primeras y calibrar tienen un intervalo que no toca el cero. En rentabilidad: un mes sin lista pierde unos 250 millones; la cadena y el reloj lo evitan.

*Origen:* informe, I.3 (decisión, M e intervalo del 95 %) e I.1 (los 250 M).

---

## F. Lo que no podemos afirmar · 9:25–9:55

Locutor: ___

### Diapositiva 22 · Lo que no podemos afirmar · 30 s

> Lo que no podemos afirmar: que valga igual en 2020, porque el banco tiene 3 meses sin pandemia y su modelo envejece 2 a 4 meses, no 9 a 11; que la guardia vea todo; que 4.500 sea el mejor corte; ni cuánto aporta cada pieza de MAIN. Lo que traemos no es un patrón: es una lista que llega cada mes, a tiempo, con la cuenta de cuánto gana.

---

## Tiempos y palabras

Estimado a 140 palabras por minuto. Se corrige con el ensayo cronometrado.

| Tramo | Palabras | Tiempo |
|---|---:|---|
| A. Lo que está en juego | 73 | 0:00–0:31 (el problema, 26 s) |
| B. Las reglas del juego | 315 | 0:31–2:45 |
| C1. Primer obstáculo: los datos rotos | 340 | 2:45–5:11 |
| C2. Segundo obstáculo: el modelo viejo | 116 | 5:11–6:01 |
| C3. La segunda estrategia | 69 | 6:01–6:31 |
| C4. Siempre una lista, siempre a tiempo | 221 | 6:31–8:06 |
| D. El jueves | 107 | 8:06–8:52 |
| E. El cuadro de alternativas | 77 | 8:52–9:25 |
| F. Lo que no podemos afirmar | 70 | 9:25–9:55 |
| **Total** | **1.388** | **9:55** |

Si hay que recortar, la diapositiva 7 (recepción) y la 14 (el cliente que falta) son las que menos le cambian la historia a Michelina.

## Cifras y fuente

| Cifra | Dónde se dice | Fuente |
|---|---|---|
| 34,83 M; 27,87; 10,63; 9,17 | 2, 8 | informe I.3 y §6.3; diapositiva 8 |
| 226,78 → 252,08 M | 8 | informe I.2, I.3 |
| 9 a 11 meses de atraso | 2, 22 | informe I.1 |
| 75 % / 25 % | 20 | informe I.3 |
| 1.653 columnas; t−5 a t−2; 4.500 envíos | 4 | diapositiva 4; informe §2.2 |
| 38 / 431 / 605 / 628,4 / 271,6 / 810 s | 6 | informe I.4; diapositiva 6 |
| 10,4 s | 7 | diapositiva 7 (etapa 25) |
| 23 de 25 | 9 | diapositiva 9 |
| 19 familias; 25 y 25 columnas | 10 | diapositiva 10 (informe §5.2) |
| +11,46; −1,47 | 11 | informe I.3, I.6 |
| +6,33; +1,10; 0,00; −1,93 | 12, 21 | informe I.3 |
| +8,07 [2,77 ; 13,56]; −1,10; +16,50; +8,80 | 13 | informe I.3; diapositiva 13 |
| 1,17 %; 1,76 %; 16,5 % | 14 | informe §6.2 (etapa 30); diapositiva 14 |
| 20,3 s; +0,55 [−2,45 ; 3,55]; −0,27 | 15 | informe I.2, I.3 |
| 749,1 / 726,7 / 616,0 / 110,7 s | 16 | diapositiva 16 (informe §6.2, etapa 22) |
| −8,80 M en 201910 | 17 | informe I.2 |
| 3.771 / 3.546 / 3.737; −7,99; −0,46 | 18 | informe §6.1, I.3 |
| 628,4 / 827,2 / 890,9 s | 19 | informe I.4; diapositiva 19 |
| `ccajas_transacciones`, escalón 1, 4.500 envíos, sin aviso de tiempo | jueves | tablero de 202007; `estado.md` del laboratorio |
| 199,65 M y 160,05 M; 154.772 clientes | jueves | tablero de 202009, fila de 202007 (captura en `imagenes/tablero_202007.png`) |
| unos 250 M por mes sin lista | 21 | informe I.1 |

**No se usan** (no están en el informe ni en el laboratorio): imputar con BayesianRidge −8,8 M; historia curada +6,80 M; canaritos con 700 columnas.

## Cambios de diapositivas que pide el guion

En orden, uno por commit:

1. **Hecho.** **Fusionar la 2 y la 3** en «Lo que está en juego»:
   - entra el archivo y salen 4.500;
   - MAIN con 9 a 11 meses de atraso;
   - un mes roto pierde 34,83 M por mes;
   - 900 s.
   
   Salen las tres filas de dinero (1.072.500, 27.500, 2,5 %) y los cinco tipos de rotura.
2. **Hecho.** **Adelantar la 20** al tramo B, antes de los cinco bloques.
3. **Hecho.** **Marcar los supuestos:** las 19 familias (10), los 4.500 (18, «decisión operativa») y el 75/25 (20).
4. **Hecho.** **Diapositiva nueva del jueves:** lo que el tablero de 202007 muestra del mes, más la oficial y la alternativa evaluadas (199,65 y 160,05 M), con una captura del tablero real.
5. **Hecho.** **Rehacer la 21 como cuadro:**
   - cuatro columnas: idea, M por mes, si el intervalo toca el cero y decisión, tal cual;
   - abajo, los 250 M de un mes sin lista;
   - los intervalos van como marca y no como número, para que se puedan decir;
   - la etapa 19 no tiene intervalo en el informe: va «—».
6. **Hecho.** **Recortes:** lo que está en pantalla y el guion no dice. Las notas de cada diapositiva tienen el texto del guion.
   - **4:** nada. Queda como en la primera versión, con los códigos de cada paso, la descripción de cada bloque y la flecha de entrada y salida (decisión del usuario).
   - **6:** los rótulos «1 · 2» y «4 · 5», los «566 s» de la barra de 3a y «provisoria · alternativa» de la de 3b.
   - **7:** los tres pasos por separado: el guion los resume.
   - **9:** en cada tarjeta, la línea «qué mide» y la de «delata»; el texto de la referencia queda, porque se dice.
   - **10:** los nombres de las 19 familias se quedan en pantalla; el guion menciona solo Visa, Master y Canales (decisión del usuario).
   - **10:** la frase de Visa y Master sobre la falsa alarma.
   - **12:** nada.
   - **15:** la franja de arriba (152 → 1.653 columnas y la provisoria a los 431 s), que ya se dice en la 6 y la 17; y el nombre `modelo_roturas`.
   - **17:** las etiquetas `REFRESHED`, `PREVIOUS_REFRESH`, `STATIC` y `COMPARISON`.
   - **20:** el rótulo «solo historia» de 201901 y 201902.
   - **22:** las explicaciones de tres tarjetas: guardia, 4.500 y piezas de MAIN.
7. **Hecho.** **La 4 y el mapa se explican con tiempo** (decisión del usuario: son lo primero que va a querer saber el profesor):
   - la 4 pasa a tener cámara: los bloques 4 y 5 son más bajos y la flecha de entrada y salida termina antes de la esquina; no se sacó nada;
   - la voz de la 4 recorre los cinco bloques con lo que muestra cada uno (unos 47 s, con cara);
   - el mapa sigue sin cara y se queda con el tope: unos 25 s;
   - para hacer lugar: la portada dice solo el grupo y el título; la 3 ya no cuenta los lags que no pasaron Holm; el cuadro (21) nombra juntas las seis que no se adoptaron.
