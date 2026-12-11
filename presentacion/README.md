# Diapositivas del oral: competencia 2

Las diapositivas de la presentación del pipeline mensual de bajas: 22 diapositivas de apoyo visual. Primero el problema, el mapa de los cinco bloques, el mapa completo del pipeline (una figura del informe a pantalla completa) y cómo corre el mes en 900 s; después, los bloques en el orden en que corren; al final, cómo se decidió, qué ganó y qué no se puede afirmar.

## Cómo se miran

Abrir `diapositivas.html` en cualquier navegador. No necesita internet: las imágenes van adentro del archivo.

- ← y → (o la barra espaciadora) para avanzar y retroceder; también se puede hacer clic en la mitad derecha o izquierda;
- **N** muestra u oculta las notas de cada diapositiva, con lo que se dice en el oral;
- **F** pasa a pantalla completa;
- `diapositivas.html#5` abre directo la diapositiva 5.

## Qué hace falta instalar para rearmarlas

- [Quarto](https://quarto.org/docs/get-started/).
- TinyTeX, la distribución de LaTeX que usa Quarto: `quarto install tinytex`. La primera vez que se arman las diapositivas, Quarto baja solo los paquetes de LaTeX que falten.
- Python 3, sin paquetes extra.
- Un conversor de páginas a imagen:
  - **macOS:** nada más (se usa `swift`, que viene con las herramientas de línea de comandos de Xcode);
  - **Linux:** `poppler-utils` (por ejemplo, `sudo apt install poppler-utils`);
  - **Windows:** poppler, con su carpeta `bin` en el PATH.

Las fuentes (Nunito Sans y JetBrains Mono) vienen en `fuentes/` y se leen desde ahí: no hace falta instalarlas.

## Cómo se arman

Desde la raíz del repositorio:

```bash
cd presentacion
quarto render diapositivas.qmd
```

El comando arma `diapositivas.html`. Si falta el conversor de páginas a imagen, avisa qué instalar y no toca el HTML anterior.

Cada cambio en las diapositivas rehace el HTML entero, de unos 5 MB.

Por dentro: los dibujos están hechos en LaTeX, así que LaTeX arma primero cada diapositiva como página y `herramientas/armar_html.py` las pasa a imagen, arma el HTML con las notas y borra ese archivo intermedio.

## Cómo se edita una diapositiva

Todo el contenido está en `diapositivas.qmd`. Cada diapositiva empieza con una línea `##`:

```markdown
## Reentrenar MAIN cada mes {frameoptions="color=azul,rotulo={bloque 3a · 04_REFRESCO},detalle={al entrar 202007}"}
```

- El texto después de `##` es el título grande.
- `rotulo` es el rótulo en mayúsculas de arriba, en color; `detalle`, la parte gris que sigue después de la barra. Los dos son opcionales.
- `color` es el color del rótulo y de las cifras destacadas; sin `color`, es azul. Los colores disponibles están en `estilo.tex`: `azul`, `verde`, `ambar`, `rojo`, `violeta`, `gris`, `tinta`.
- Los dibujos están hechos en TikZ, dentro de bloques ```` ```{=latex} ````.
- Las notas para el que habla van en un bloque `::: notes ... :::` al final de cada diapositiva. No salen en la diapositiva; en el HTML se ven con la tecla **N**.

`estilo.tex` tiene la identidad visual: el papel plano, las tarjetas, los rótulos, las barras en relieve, los colores, las fuentes y las macros (`\nota`, `\etapa`, `\cod`, `\enorme`, `\dato`, `\cifra`).

**Colores.** La paleta es 264653 (`azul`), 2a9d8f (`verde`), f4a261 (`ambar`), e76f51 (`rojo`) y e9c46a (`violeta`, la alternativa). El naranja y el amarillo no se leen como letra sobre el fondo claro, así que cada color tiene tres versiones:

- el nombre solo (`verde`) para rellenos, barras y líneas;
- `verdetx` para letra en color sobre el fondo claro;
- `verdecf` para cifras grandes (de 11 pt o más).

Sobre un relleno de color, la letra es blanca, salvo sobre `ambar` y `violeta`, que llevan `ambarsobre` y `violetasobre` (azul oscuro).

## De dónde salen los números

- **Todas las cifras** salen de `../informe/informe_tecnico.md`, tal cual. Un número que no está en el informe no va en las diapositivas.
- **Los pasos intermedios de la guardia** (27,87 y 10,63 M, en la diapositiva de cuánto recupera la guardia) y **las curvas de ganancia** (la diapositiva de los 4.500 envíos) salen de los mismos datos que la figura 05 del informe: `../informe/scripts/datos.py`.
- Las curvas están guardadas en `datos/curva_<limpio|roto>_<mes>.dat` (miles de envíos y ganancia acumulada en M). Para volver a generarlas hacen falta las corridas locales del banco de 2019 en `runs/`, que no se versionan. Desde la raíz del repositorio:

  ```bash
  .venv/bin/python -I presentacion/herramientas/extraer_curvas.py
  ```

## Archivos

| Archivo | Qué es |
|---|---|
| `diapositivas.qmd` | El contenido y las notas |
| `estilo.tex` | La identidad visual y las macros |
| `diapositivas.html` | Las diapositivas armadas, con notas |
| `_quarto.yml` | Le indica a Quarto que corra `armar_html.py` al terminar |
| `herramientas/armar_html.py` | Arma el HTML con las imágenes y las notas |
| `herramientas/pdf_a_imagenes.swift` | Pasa cada página a imagen en macOS |
| `herramientas/extraer_curvas.py` | Genera las curvas de `datos/` |
| `datos/` | Las curvas de ganancia de la diapositiva de los 4.500 envíos |
| `fuentes/` | Nunito Sans y JetBrains Mono, con sus licencias (SIL Open Font License) |
