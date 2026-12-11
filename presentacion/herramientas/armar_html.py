"""Arma diapositivas.html, el único producto de las diapositivas.

Quarto lo corre solo al terminar `quarto render diapositivas.qmd` (ver _quarto.yml). LaTeX deja un
diapositivas.pdf intermedio; este script pasa cada página a imagen, arma el HTML con las notas de
diapositivas.qmd (ocultas, se muestran con la tecla N) y borra el PDF. El HTML sale autocontenido:
se abre en cualquier navegador sin internet.

Para pasar cada página a imagen usa swift con PDFKit en macOS, o pdftoppm (de poppler) en Linux y
Windows. Si no hay ninguno, avisa qué instalar y termina sin error, sin tocar el HTML anterior.
"""

from __future__ import annotations

import base64
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

CARPETA = Path(__file__).resolve().parent.parent
QMD = CARPETA / "diapositivas.qmd"
PDF = CARPETA / "diapositivas.pdf"
HTML_SALIDA = CARPETA / "diapositivas.html"
CONVERSOR = CARPETA / "herramientas" / "pdf_a_imagenes.swift"
ESCALA = "4.25"  # 160 mm de ancho a 4,25 = 1.928 px: llena una pantalla de 1920 sin estirarse


def hay_que_armar() -> bool:
    """Solo se rearma el HTML si Quarto acaba de armar diapositivas.pdf."""
    salidas = os.environ.get("QUARTO_PROJECT_OUTPUT_FILES")
    if salidas is None:
        return True
    return any(Path(s).name == PDF.name for s in salidas.splitlines())


def leer_qmd() -> tuple[str, list[dict]]:
    texto = QMD.read_text(encoding="utf-8")
    titulo = re.search(r'^title:\s*"(.*)"', texto, re.M).group(1)
    subtitulo = re.search(r'^subtitle:\s*"(.*)"', texto, re.M)
    cuerpo = texto.split("\n---\n", 1)[1]

    diapositivas = [{"titulo": titulo + (f": {subtitulo.group(1)}" if subtitulo else ""), "notas": ""}]
    en_notas = False
    notas: list[str] = []
    for linea in cuerpo.splitlines():
        if linea.startswith("## "):
            nombre = re.sub(r"\s*\{.*\}\s*$", "", linea[3:]).strip()
            diapositivas.append({"titulo": nombre, "notas": ""})
            if re.search(r"frameoptions=\"[^\"]*\bsincamara\b", linea):
                diapositivas[-1]["sin_camara"] = True
            continue
        if not diapositivas[-1]["titulo"]:
            divisoria = re.search(r"\\divisoria\{([^{}]*)\}", linea)
            if divisoria:
                diapositivas[-1]["titulo"] = divisoria.group(1)
            elif "\\figuracompleta" in linea:
                diapositivas[-1]["titulo"] = "Mapa completo del pipeline"
        if "\\figuracompleta" in linea:
            diapositivas[-1]["sin_camara"] = True
        if linea.startswith("::: notes"):
            en_notas, notas = True, []
            continue
        if en_notas and linea.startswith(":::"):
            en_notas = False
            diapositivas[-1]["notas"] = "\n".join(notas).strip()
            continue
        if en_notas:
            notas.append(linea)
    for i, d in enumerate(diapositivas):
        d["titulo"] = d["titulo"].replace(" ", " ") or f"Diapositiva {i + 1}"
    return titulo, diapositivas


def markdown_simple(texto: str) -> str:
    parrafos = [p.strip() for p in re.split(r"\n\s*\n", texto) if p.strip()]
    salida = []
    for p in parrafos:
        p = html.escape(" ".join(p.split()))
        p = re.sub(r"`([^`]+)`", r"<code>\1</code>", p)
        p = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", p)
        p = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", p)
        salida.append(f"<p>{p}</p>")
    return "\n".join(salida)


def comando_conversor(carpeta: str) -> list[str] | None:
    """En macOS usa swift con PDFKit; en otro sistema, pdftoppm (de poppler). None si no hay ninguno."""
    if sys.platform == "darwin" and shutil.which("swift"):
        return ["swift", str(CONVERSOR), str(PDF), carpeta, ESCALA, "png"]
    if shutil.which("pdftoppm"):
        return ["pdftoppm", "-png", "-r", str(round(72 * float(ESCALA))), str(PDF), str(Path(carpeta) / "p")]
    return None


def paginas_en_png() -> list[str] | None:
    with tempfile.TemporaryDirectory() as tmp:
        comando = comando_conversor(tmp)
        if comando is None:
            return None
        subprocess.run(comando, check=True, capture_output=True)
        archivos = sorted(Path(tmp).glob("p*.png"))
        return [base64.b64encode(a.read_bytes()).decode("ascii") for a in archivos]


PLANTILLA = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITULO__</title>
<style>
  :root { --texto: #2B2F36; --papel: #FCFBF8; --azul: #264653; --gris: #6B7280; }
  * { box-sizing: border-box; }
  html, body { margin: 0; height: 100%; background: var(--papel); overflow: hidden;
    font-family: Arial, Helvetica, sans-serif; }
  /* La diapositiva ocupa todo lo que permite la ventana, sin deformarse; el sobrante es del mismo papel. */
  #escena { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center;
    container-type: size; }
  body.con-notas #escena { bottom: 32vh; }
  #lienzo { position: relative; width: min(100cqw, calc(100cqh * 16 / 9)); aspect-ratio: 16 / 9; }
  .diapositiva { display: none; width: 100%; height: 100%; }
  .diapositiva.actual { display: block; }
  #notas { position: absolute; left: 0; right: 0; bottom: 0; height: 32vh; display: none;
    background: var(--papel); color: var(--texto); border-top: 3px solid var(--azul);
    padding: 14px 28px 18px; overflow-y: auto; font-size: 18px; line-height: 1.45; }
  body.con-notas #notas { display: block; }
  #notas h2 { margin: 0 0 6px; font-size: 15px; color: var(--azul);
    font-family: Menlo, Consolas, monospace; font-weight: bold; }
  #notas p { margin: 0 0 8px; max-width: 70em; }
  #notas code { font-family: Menlo, Consolas, monospace; font-size: .9em; }
  #notas .vacias { color: var(--gris); }
  /* Lugar de la cámara del locutor: 640×360 en 1920×1080, a 40 del borde de abajo y del de la derecha.
     La tecla C muestra la guía punteada; las figuras a pantalla completa no dejan ese lugar. */
  #camara { position: absolute; display: none; pointer-events: none;
    right: calc(100% * 40 / 1920); bottom: calc(100% * 40 / 1080);
    width: calc(100% * 640 / 1920); height: calc(100% * 360 / 1080);
    border: 2px dashed rgba(231, 111, 81, .85); border-radius: 6px; background: rgba(231, 111, 81, .06); }
  body.guia-camara #camara { display: block; }
  body.guia-camara #lienzo.sin-camara #camara { display: none; }
  #ayuda { position: absolute; right: 14px; top: 10px; color: #C9CDD3; font-size: 13px;
    font-family: Menlo, Consolas, monospace; background: rgba(0,0,0,.35); padding: 6px 10px;
    border-radius: 3px; transition: opacity .6s; pointer-events: none; }
  #ayuda.oculta { opacity: 0; }
  @media print {
    html, body { overflow: visible; height: auto; background: #fff; }
    #escena { position: static; display: block; }
    #lienzo { width: 100%; aspect-ratio: auto; }
    .diapositiva { display: block; width: 100%; height: auto; page-break-after: always; }
    #notas, #ayuda, #camara { display: none !important; }
  }
</style>
</head>
<body>
<div id="escena"><div id="lienzo">
__IMAGENES__
<div id="camara"></div>
</div></div>
<section id="notas" aria-live="polite"></section>
<div id="ayuda">&larr; &rarr; avanzar &middot; N notas &middot; C cámara &middot; F pantalla completa</div>
<script type="application/json" id="datos">__DATOS__</script>
<script>
(function () {
  var datos = JSON.parse(document.getElementById('datos').textContent);
  var imgs = document.querySelectorAll('.diapositiva');
  var notas = document.getElementById('notas');
  var ayuda = document.getElementById('ayuda');
  var lienzo = document.getElementById('lienzo');
  var n = imgs.length, actual = 0;

  function mostrar(i) {
    actual = Math.max(0, Math.min(n - 1, i));
    imgs.forEach(function (img, k) { img.classList.toggle('actual', k === actual); });
    var d = datos[actual];
    lienzo.classList.toggle('sin-camara', !!d.sin_camara);
    notas.innerHTML = '<h2>' + (actual + 1) + ' / ' + n + ' · ' + d.titulo + '</h2>' +
      (d.notas || '<p class="vacias">Esta diapositiva no tiene notas.</p>');
    document.title = d.titulo;
    if (location.hash !== '#' + (actual + 1)) history.replaceState(null, '', '#' + (actual + 1));
  }
  function desdeHash() {
    var k = parseInt(location.hash.slice(1), 10);
    mostrar(isNaN(k) ? 0 : k - 1);
  }
  document.addEventListener('keydown', function (e) {
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    var k = e.key;
    if (k === 'ArrowRight' || k === 'PageDown' || k === ' ' || k === 'ArrowDown') { mostrar(actual + 1); }
    else if (k === 'ArrowLeft' || k === 'PageUp' || k === 'ArrowUp' || k === 'Backspace') { mostrar(actual - 1); }
    else if (k === 'Home') { mostrar(0); }
    else if (k === 'End') { mostrar(n - 1); }
    else if (k === 'n' || k === 'N') { document.body.classList.toggle('con-notas'); }
    else if (k === 'c' || k === 'C') { document.body.classList.toggle('guia-camara'); }
    else if (k === 'f' || k === 'F') {
      if (document.fullscreenElement) document.exitFullscreen(); else document.documentElement.requestFullscreen();
    } else { return; }
    e.preventDefault();
  });
  document.getElementById('escena').addEventListener('click', function (e) {
    mostrar(e.clientX > window.innerWidth / 2 ? actual + 1 : actual - 1);
  });
  window.addEventListener('hashchange', desdeHash);
  setTimeout(function () { ayuda.classList.add('oculta'); }, 4000);
  desdeHash();
})();
</script>
</body>
</html>
"""


def main() -> None:
    if not hay_que_armar():
        return
    if not PDF.exists():
        sys.exit(f"No está {PDF.name}: primero `quarto render diapositivas.qmd`.")
    titulo, diapositivas = leer_qmd()
    paginas = paginas_en_png()
    if paginas is None:
        print("Aviso: no se armó diapositivas.html porque falta el conversor de páginas a imagen. "
              "En Linux: instalar poppler-utils (trae pdftoppm). En Windows: instalar poppler y sumar "
              "su carpeta bin al PATH. Después, volver a correr quarto render.", file=sys.stderr)
        return
    if len(paginas) != len(diapositivas):
        print(f"Aviso: salieron {len(paginas)} diapositivas y el .qmd tiene {len(diapositivas)}; "
              "las notas pueden quedar corridas.", file=sys.stderr)
    while len(diapositivas) < len(paginas):
        diapositivas.append({"titulo": f"Diapositiva {len(diapositivas) + 1}", "notas": ""})

    imagenes = "\n".join(
        f'<img class="diapositiva" alt="{html.escape(d["titulo"], quote=True)}" '
        f'src="data:image/png;base64,{b64}">'
        for d, b64 in zip(diapositivas, paginas)
    )
    import json
    datos = json.dumps(
        [{"titulo": html.escape(d["titulo"]), "notas": markdown_simple(d["notas"]),
          **({"sin_camara": True} if d.get("sin_camara") else {})} for d in diapositivas[:len(paginas)]],
        ensure_ascii=False,
    ).replace("</", "<\\/")
    contenido = (PLANTILLA.replace("__TITULO__", html.escape(titulo))
                 .replace("__IMAGENES__", imagenes)
                 .replace("__DATOS__", datos))
    HTML_SALIDA.write_text(contenido, encoding="utf-8")
    PDF.unlink()
    print(f"HTML: {HTML_SALIDA.name} ({len(paginas)} diapositivas, {HTML_SALIDA.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
