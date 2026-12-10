#!/usr/bin/env bash
# Convierte informe_tecnico.md a PDF con pandoc + xelatex.
# Se corre desde cualquier lugar: el script se mueve a la carpeta informe/
# para que las rutas figuras/NN_*.png se resuelvan.
#
#   bash informe/hacer_pdf.sh    -> informe/informe_tecnico.pdf
set -euo pipefail

cd "$(dirname "$0")"

PANDOC="${PANDOC:-pandoc}"
command -v "$PANDOC" >/dev/null || PANDOC=/opt/homebrew/bin/pandoc
command -v xelatex >/dev/null || export PATH="/usr/local/bin:/Library/TeX/texbin:$PATH"

echo "  informe_tecnico.md -> informe_tecnico.pdf"
"$PANDOC" informe_tecnico.md \
  --from=markdown+pipe_tables+implicit_figures \
  --pdf-engine=xelatex \
  --resource-path=. \
  -V mainfont="Arial" \
  -V monofont="Menlo" \
  -V fontsize=11pt \
  -V geometry:a4paper \
  -V geometry:margin=2.2cm \
  -V colorlinks=true \
  -V linkcolor="[HTML]{0B4C8C}" \
  -V urlcolor="[HTML]{0B4C8C}" \
  -V header-includes='\usepackage{float}\floatplacement{figure}{H}\let\origfigure\figure\let\endorigfigure\endfigure\renewenvironment{figure}[1][2] {\origfigure[H]}{\endorigfigure}' \
  -V toc-title="Contenido" \
  -V header-includes='\usepackage{caption}\captionsetup[figure]{labelformat=empty}\def\UrlBreaks{\do\/\do\_\do\-\do\.}' \
  -V header-includes='\usepackage{lscape}' \
  -V tables=true \
  --include-in-header=tablas.tex \
  --lua-filter=codigo_partible.lua \
  --lua-filter=mapa_apaisado.lua \
  --lua-filter=filas_separadas.lua \
  --toc --toc-depth=2 \
  -o informe_tecnico.pdf
echo "Listo."
