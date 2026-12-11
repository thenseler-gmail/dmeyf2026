# Guion para el ensayo y la grabación

Es el texto de `guion.md`, corrido, con la diapositiva que va en pantalla. Sirve para leer en voz alta con cronómetro y para pasar las diapositivas en `diapositivas.html`. Si cambia el texto de `guion.md`, se cambia también acá.

- **En negrita**, la palabra en la que se pasa a la diapositiva siguiente; el número es el de esa diapositiva, el mismo que se ve abajo a la izquierda.
- Se pasa con la flecha derecha o la barra espaciadora. Cada diapositiva es un solo toque: 21 en total.
- Antes de hablar, la **portada** (1) en pantalla.
- Cada tramo lo lee un locutor, que también pasa sus diapositivas. El primer toque de cada tramo lo hace el locutor que entra.
- **SIN CARA**: solo el mapa (5) va sin cámara, 25 s. El tope es 28 s.
- Los tiempos son a 140 palabras por minuto. El límite es 10:00.

## A. Lo que está en juego · 0:00–0:31

Locutor: ___

Michelina: Tomás Henseler, Clara Rodríguez y Ezequiel Abregú. Pipeline mensual de bajas.

**Cada mes** `2` entra un archivo y salen los 4.500 clientes con estímulo. Tres cosas lo hacen difícil. MAIN, nuestro modelo, aprendió con 2019 y en clase puntuó con 9 a 11 meses de atraso. Los meses llegaron rotos a propósito: sin defensa, uno roto gana 34,83 millones menos por mes. Y todo entra en 900 segundos. ¿Cómo se gana dinero así?

## B. Las reglas del juego · 0:31–2:45

Locutor: ___

**Primero** `3`, cómo decidimos. La consigna obliga a usar solo 2019, así que armamos el banco: una simulación de producción. Su MAIN se entrena con 201903 a 201906, y el pipeline real procesa 201908, 201909 y 201910 como meses nuevos, de a uno. 2020 es solo seguimiento. Un cambio entra si gana más dinero esperado, si el mes sigue debajo de 900 segundos y si pasan las pruebas. El dinero esperado pesa 75 % un mes roto y 25 % uno limpio: un supuesto, fijado antes de medir.

**El mes corre** `4` en cinco bloques. Entra el CSV del mes. El bloque 1, recepción e ingesta, toma la huella del archivo, lo valida contra el contrato y lo carga en la base. El bloque 2, guardia e imputación, detecta y repara columnas rotas. Después, dos caminos a la vez: 3a reentrena MAIN con los meses t−5 a t−2; 3b arma las 1.653 columnas, una lista provisoria y la alternativa. El bloque 4 puntúa con MAIN, guarda los puntajes y elige los 4.500 envíos, con una cadena de respaldo. El bloque 5 cierra: la ganancia de t−2, el tablero y el recibo. Sale la lista del mes y el reporte.

**SIN CARA** · **El mapa completo** `5`. Arriba, en ámbar, lo que se arma una sola vez con 2019: rangos y familias, MAIN, la alternativa, el banco y el veredicto. Abajo, en verde, lo que corre cada mes; violeta, el reentrenamiento; frambuesa, las columnas. En azul, la historia en DuckDB y el catálogo. Cada borde grueso es una pieza nuestra, con su etapa.

**Un solo reloj** `6` arranca con el archivo. A los 38 segundos arrancan a la vez 3a, el reentrenamiento, que termina a los 605, y 3b, Features SQL, que arma las columnas. A los 431 ya hay una lista provisoria; a los 628,4 cierra el mes, con 271,6 de margen. Desde el 810, el reloj queda reservado para el cierre.

## C1. Primer obstáculo: los datos rotos · 2:45–5:11

Locutor: ___

**Primer obstáculo** `7`: los datos. El bloque 1 registra el archivo con su huella sha256, para no procesarlo dos veces, lo valida contra el contrato y lo carga en DuckDB, en una sola transacción. Si el formato viene roto, entra saneado, en 10,4 segundos más.

**El bloque 2** `8` es la guardia: detecta y repara columnas rotas. Sin defensa, un mes roto pierde 34,83 millones por mes. Reparar los ceros achica la pérdida a 27,87; la columna sola, a 10,63; el límite de antigüedad, a 9,17. En el mes roto, la oficial sube de 226,78 a 252,08.

**La guardia compara** `9` las 152 columnas con su mes de referencia: el anterior o el último mes sano, solo con los clientes que están en los dos. Mira cinco señales —ceros, vacíos, correlación, valores iguales y cociente—, cada una con su rango normal de 2019. Encuentra 23 de 25 roturas; no ve los cambios suaves de escala, y el detector más fino no se adoptó.

**Para separar una rotura** `10` de un cambio real, las 152 columnas van en 19 familias por producto, armadas por nombre con el diccionario de la cátedra: un supuesto, fijado antes de medir. Visa y Master tienen 25 cada una; Canales tiene a ctrx_quarter, la que más pesa en MAIN.

**En el esquema** `11`, la familia Visa. Si una columna se mueve sola, es una rotura: se repara con el último valor sano de cada cliente. Si se mueve la familia entera, puede ser un cambio real, como el aguinaldo: queda un aviso. Reparar la columna sola gana 11,46 millones por mes; en un mes sano pierde 1,47, porque repara el aguinaldo.

**Reparar es copiar** `12` a cada cliente su valor de t−1, o el de t−2 si también estaba rota; si el último mes sano está más lejos, el mes se acepta como nueva referencia, para no congelar la columna en un valor viejo. Los ceros dieron 6,33 millones; el límite de 2 meses, 1,10. Lo que no funcionó: llenar la media vacía, 0,00; reparar las columnas casi en cero, menos 1,93.

## C2. Segundo obstáculo: el modelo viejo · 5:11–6:01

Locutor: ___

**Segundo obstáculo** `13`: el modelo viejo. La oficial entrena MAIN otra vez cada mes, con 3 semillas y los 4 meses más recientes con clase: al entrar 202007, de 202002 a 202005; 202006 todavía no tiene clase. Gana 8,07 millones por mes, de 2,77 a 13,56. En 201908 perdió 1,10; gana cuando la ventana avanza: 16,50 en 201909 y 8,80 en 201910.

**La clase se arma** `14` por presencia: si al archivo le faltan clientes, parecen bajas en los dos meses anteriores, que entran al reentrenamiento. El máximo de positivos de 2019 fue 1,17 %. Desde 1,76 %, el pipeline avisa y entrena igual; desde 16,5 %, el mes sale. Un cliente que falta no es una baja.

## C3. La segunda estrategia · 6:01–6:31

Locutor: ___

**La segunda estrategia** `15` va por el lado opuesto: la oficial arregla el dato; la alternativa aprende a vivir sin él. Es un modelo fijo, de 201903 a 201910, entrenado con 5 columnas rotas por mes, una de cada tipo: en cero, media vacía, mezcla, ruido y escala. Puntúa en 20,3 segundos, sin alargar el mes, y empata: 0,55 millones, de menos 2,45 a 3,55. Promediar los dos perdió 0,27.

## C4. Siempre una lista, siempre a tiempo · 6:31–8:06

Locutor: ___

**Tercer obstáculo** `16`: el reloj. Reentrenar y armar columnas a la vez, sin ajustes, fue peor que en serie: 749,1 segundos contra 726,7. Con tres ajustes —las columnas con nice 10 y 2 hilos; el reentrenamiento con 8 hilos que esperan dormidos— bajó a 616,0: 110,7 menos, con los mismos puntajes byte a byte.

**La cadena de respaldo** `17` garantiza 4.500 envíos. Publica MAIN reentrenado este mes; si falla o el reloj lo corta, el del mes anterior, la lista provisoria; si no hay, MAIN fijo de 2019; si ningún MAIN puntuó, la alternativa. Lo que no funcionó: cambiar de modelo cuando el mes viene roto perdió 8,80 millones en 201910.

**¿A cuántos enviar?** `18` En el banco, limpio o roto, la ganancia es casi plana entre 3.000 y 6.000 envíos. Elegimos 4.500, el centro: una decisión operativa, porque el mejor corte cambia cada mes, 3.771, 3.546 y 3.737, y no se sabe antes. Calibrar y enviar desde 2,5 % perdió 7,99 millones por mes; reordenar BAJA+2 contra BAJA+1, 0,46.

**Y el reloj manda** `19`: los últimos 90 segundos son del cierre. Un mes normal, 628,4. Si el reentrenamiento se demora, el reloj lo corta y el mes cierra en 827,2, con el escalón 2; el peor caso medido, 890,9. Lista y reporte salen siempre antes de 900, con un aviso si algo se cortó.

## D. El jueves · 8:06–8:52

Locutor: ___

**El jueves llegó 202007** `20`, el mes con el que la cátedra mide la competencia. Según el tablero, la guardia reparó una columna en cero, ccajas_transacciones; se publicó MAIN reentrenado ese mes, el escalón 1 de la cadena, sin aviso de tiempo. Al entrar 202009, el tablero evaluó julio: sobre 154.772 clientes y 4.500 envíos, MAIN, la oficial, ganó 199,65 millones; modelo_roturas, la alternativa que en 2019 empataba con 0,55 más, ganó 160,05: 39,60 menos. No es mérito de una sola pieza: la oficial reentrena con 2020 y la alternativa quedó fija en 2019. Pero en el mes que cuenta, la estrategia elegida con 2019 fue la mejor.

## E. El cuadro de alternativas · 8:52–9:25

Locutor: ___

**El cuadro** `21`, en millones por mes contra lo vigente, en el banco de 2019. Mergeadas: la columna sola, 11,46; reentrenar, 8,07; los ceros, 6,33; el límite de antigüedad, 1,10. La alternativa, 0,55, queda como alternativa. Las otras seis no se adoptaron; la que más perdió, calibrar, 7,99. Las tres primeras y calibrar tienen un intervalo que no toca el cero. En rentabilidad: un mes sin lista pierde unos 250 millones; la cadena y el reloj lo evitan.

## F. Lo que no podemos afirmar · 9:25–9:55

Locutor: ___

**Lo que no podemos afirmar** `22`: que valga igual en 2020, porque el banco tiene 3 meses sin pandemia y su modelo envejece 2 a 4 meses, no 9 a 11; que la guardia vea todo; que 4.500 sea el mejor corte; ni cuánto aporta cada pieza de MAIN. Lo que traemos no es un patrón: es una lista que llega cada mes, a tiempo, con la cuenta de cuánto gana.

---

## Para anotar el ensayo

| Diapositiva | Título | Empieza en | Medido |
|---:|---|---|---|
| 1 | Portada | 0:00 | |
| 2 | Lo que está en juego | 0:05 | |
| 3 | Todo se decidió con 2019 | 0:31 | |
| 4 | El pipeline en cinco bloques | 1:08 | |
| 5 | Mapa completo | 1:55 | |
| 6 | Cómo corre el mes en 900 s | 2:20 | |
| 7 | Recepción e ingesta | 2:45 | |
| 8 | Cuánto recupera la guardia | 3:04 | |
| 9 | Cinco señales contra el mes de referencia | 3:26 | |
| 10 | Las 19 familias | 3:54 | |
| 11 | Una columna sola se repara; la familia entera, no | 4:15 | |
| 12 | Se repara con el último valor sano | 4:41 | |
| 13 | Reentrenar MAIN cada mes | 5:11 | |
| 14 | Un cliente que falta no es una baja | 5:37 | |
| 15 | La alternativa aprende con columnas rotas | 6:01 | |
| 16 | 3a y 3b comparten la máquina | 6:31 | |
| 17 | Siempre hay una lista | 6:54 | |
| 18 | 4.500 envíos, en la zona plana de la curva | 7:18 | |
| 19 | Un solo reloj para el mes | 7:43 | |
| 20 | El jueves llegó 202007 | 8:06 | |
| 21 | Qué ganó y qué no | 8:52 | |
| 22 | Lo que no podemos afirmar | 9:25 | |
| | **Final** | **9:55** | |
