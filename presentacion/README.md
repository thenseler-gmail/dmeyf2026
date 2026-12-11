# Diapositivas del oral: competencia 2

Las diapositivas de la presentación del pipeline mensual de bajas: 21 diapositivas de apoyo visual. Primero el problema, el mapa de los cinco bloques y cómo corre el mes en 900 s; después, los bloques en el orden en que corren; al final, cómo se decidió, qué ganó y qué no se puede afirmar.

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
- Para pasar cada página a imagen y armar el HTML:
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

Primero se arma `diapositivas.pdf` con LaTeX (beamer, 16:9) y después `herramientas/armar_html.py` pasa cada página a imagen y arma `diapositivas.html` con las notas. El PDF es un paso intermedio: no se versiona. Si no está el conversor de páginas a imagen, el comando avisa qué instalar y termina sin error, con el PDF solo.

Cada cambio en las diapositivas rehace el HTML entero, de unos 5 MB.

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

`estilo.tex` tiene la identidad visual: el papel con grilla de puntos, las tarjetas, los rótulos, las barras en relieve, los colores, las fuentes y las macros (`\nota`, `\etapa`, `\cod`, `\enorme`, `\dato`, `\cifra`).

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
| `_quarto.yml` | Le indica a Quarto que arme el HTML después del PDF |
| `herramientas/armar_html.py` | Arma el HTML desde el PDF y las notas |
| `herramientas/pdf_a_imagenes.swift` | Pasa cada página del PDF a imagen en macOS |
| `herramientas/extraer_curvas.py` | Genera las curvas de `datos/` |
| `datos/` | Las curvas de ganancia de la diapositiva de los 4.500 envíos |
| `fuentes/` | Nunito Sans y JetBrains Mono, con sus licencias (SIL Open Font License) |
