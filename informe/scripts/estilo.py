"""Estilo común de las figuras del informe.

La paleta es la del diagrama "El mapa completo" de la cátedra
(referencias/pipeline-competencia-2.html, tema claro):
- azul: datos guardados;
- ámbar: entrenamiento (offline);
- verde azulado: producción (batch);
- gris: lo que llega de afuera o sale para afuera.
Lo que agregó el grupo lleva borde grueso y la etiqueta de su etapa.
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

# Colores de la cátedra (tema claro)
AZUL = "#0B4C8C"
AZUL_SUAVE = "#DCEAF6"
AMBAR = "#8A4400"
AMBAR_SUAVE = "#F5E1C4"
VERDE = "#0B6B4E"
VERDE_SUAVE = "#CFEFE0"
TINTA = "#0A0A0A"
TINTA_SUAVE = "#262626"
TINTA_TENUE = "#6B7280"
LINEA = "#C7CCD4"
LINEA_FUERTE = "#8D95A1"
FLECHA = "#565F6E"
BLANCO = "#FFFFFF"

# Colores de los gráficos (derivados de la misma paleta)
OFICIAL = VERDE
ALTERNATIVA = AMBAR
COMPARACION = "#7A8794"
ROTO = "#B23A2E"          # rojo ladrillo: escenario roto
LIMPIO = "#5B7A99"        # gris azulado: escenario limpio
NO_ADOPTADA = "#A7AFB9"

# Los dos procesos que corren en paralelo dentro del mes (mapa completo)
REENTRENA = "#5B3F8C"       # 3a Reentrenamiento: violeta
REENTRENA_SUAVE = "#E9E3F5"
FEATURES = "#A3245A"        # 3b Features SQL: frambuesa
FEATURES_SUAVE = "#F7DFEA"

FUENTE = "Arial"          # la cátedra usa Roboto, con Arial de respaldo
MONO = "Menlo"

CARPETA_INFORME = Path(__file__).resolve().parents[1]
CARPETA_FIGURAS = CARPETA_INFORME / "figuras"


def aplicar():
    plt.rcParams.update({
        "font.family": FUENTE,
        "font.size": 10.5,
        "axes.edgecolor": LINEA_FUERTE,
        "axes.labelcolor": TINTA_SUAVE,
        "axes.titlesize": 12.5,
        "axes.titleweight": "bold",
        "axes.titlecolor": TINTA,
        "axes.titlelocation": "left",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.color": "#E6E9EE",
        "grid.linewidth": 0.8,
        "xtick.color": TINTA_SUAVE,
        "ytick.color": TINTA_SUAVE,
        "legend.frameon": False,
        "figure.dpi": 110,
        "savefig.dpi": 200,
        "savefig.bbox": "tight",
        "savefig.facecolor": BLANCO,
    })


def guardar(fig, nombre, svg=False):
    CARPETA_FIGURAS.mkdir(parents=True, exist_ok=True)
    ruta = CARPETA_FIGURAS / f"{nombre}.png"
    fig.savefig(ruta)
    if svg:
        fig.savefig(CARPETA_FIGURAS / f"{nombre}.svg")
    plt.close(fig)
    print(f"  {ruta.relative_to(CARPETA_INFORME)}")
    return ruta


def titulo_figura(fig, texto, sub=None):
    """Título con la barra azul a la izquierda, como los títulos de la cátedra."""
    from matplotlib.patches import Rectangle
    fig.patches.append(Rectangle((0.014, 0.948), 0.005, 0.04, transform=fig.transFigure,
                                 facecolor=AZUL, edgecolor="none", figure=fig))
    fig.text(0.035, 0.982, texto, fontsize=15, fontweight="bold", color=TINTA, va="top")
    if sub:
        fig.text(0.035, 0.935, sub, fontsize=10, color=TINTA_TENUE, va="top", family=MONO)


# ---------- ayudas para diagramas (coordenadas de datos, ejes sin marco) ----------

ESTILOS_CAJA = {
    "guardado": (AZUL_SUAVE, AZUL),
    "entrenamiento": (AMBAR_SUAVE, AMBAR),
    "produccion": (VERDE_SUAVE, VERDE),
    "afuera": (BLANCO, LINEA_FUERTE),
    "pendiente": (BLANCO, VERDE),
    "reentrena": (REENTRENA_SUAVE, REENTRENA),
    "features": (FEATURES_SUAVE, FEATURES),
}


def lienzo(ancho, alto, figsize):
    fig = plt.figure(figsize=figsize)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, ancho)
    ax.set_ylim(alto, 0)          # y crece hacia abajo, como en SVG
    ax.axis("off")
    return fig, ax


def caja(ax, x, y, w, h, tipo, titulo=None, tag=None, lineas=(), etapa=None,
         nuevo=False, tam_titulo=10.5, tam_linea=8.2, punteada=False, radio=0.6, bloque=None):
    relleno, borde = ESTILOS_CAJA[tipo]
    grosor = 2.6 if nuevo else 1.4
    estilo = (0, (4, 3)) if (punteada or tipo == "pendiente") else "solid"
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={radio}",
                                facecolor=relleno, edgecolor=borde, linewidth=grosor,
                                linestyle=estilo, zorder=3))
    filas = []
    if tag:
        filas.append(("tag", tag))
    if titulo:
        for t in titulo.split("\n"):
            filas.append(("titulo", t))
    for l in lineas:
        filas.append(("linea", l))
    alto_fila = {"tag": 1.55, "titulo": 1.75, "linea": 1.45}
    total = sum(alto_fila[k] for k, _ in filas)
    cy = y + h / 2 - total / 2
    for k, t in filas:
        cy += alto_fila[k] / 2
        if k == "tag":
            ax.text(x + w / 2, cy, t, ha="center", va="center", fontsize=tam_linea, family=MONO,
                    color=TINTA_SUAVE, fontweight="bold", zorder=4)
        elif k == "titulo":
            ax.text(x + w / 2, cy, t, ha="center", va="center", fontsize=tam_titulo,
                    fontweight="bold", color=TINTA, zorder=4)
        else:
            ax.text(x + w / 2, cy, t, ha="center", va="center", fontsize=tam_linea, family=MONO,
                    color=TINTA_SUAVE, zorder=4)
        cy += alto_fila[k] / 2
    if bloque:
        ax.text(x + 0.35, y + 0.3, bloque, ha="left", va="top", fontsize=7.4, family=MONO,
                color=borde, fontweight="bold", zorder=5,
                bbox=dict(boxstyle="round,pad=0.2", facecolor=BLANCO, edgecolor=borde, linewidth=1.0))
    if etapa:
        ax.text(x + w - 0.35, y + 0.3, etapa, ha="right", va="top", fontsize=6.6, family=MONO,
                color=BLANCO, zorder=5,
                bbox=dict(boxstyle="round,pad=0.18", facecolor=borde, edgecolor="none"))


def carril(ax, x, y, w, h, titulo, nota):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.0",
                                facecolor="none", edgecolor=LINEA_FUERTE, linewidth=1.6,
                                linestyle=(0, (5, 4)), zorder=1))
    ax.text(x + 1.2, y + 1.6, titulo, fontsize=11, fontweight="bold", color=TINTA, va="center")
    ax.text(x + w - 1.2, y + 1.6, nota, fontsize=8.5, family=MONO, color=TINTA_SUAVE,
            va="center", ha="right")


def flecha(ax, puntos, texto=None, pos_texto=None, color=FLECHA, punteada=False, ancho=1.4,
           tam=8.2, ha="left"):
    xs = [p[0] for p in puntos]
    ys = [p[1] for p in puntos]
    estilo = (0, (4, 3)) if punteada else "solid"
    ax.plot(xs[:-1] + [xs[-1]], ys[:-1] + [ys[-1]], color=color, lw=ancho, ls=estilo, zorder=2,
            solid_capstyle="butt")
    ax.annotate("", xy=puntos[-1], xytext=puntos[-2],
                arrowprops=dict(arrowstyle="-|>", color=color, lw=ancho, mutation_scale=11,
                                shrinkA=0, shrinkB=0), zorder=2)
    if texto:
        px, py = pos_texto
        ax.text(px, py, texto, fontsize=tam, family=MONO, color=TINTA_SUAVE, fontweight="bold",
                ha=ha, va="center", zorder=6,
                bbox=dict(boxstyle="round,pad=0.15", facecolor=BLANCO, edgecolor="none"))


def leyenda_mapa(ax, x, y, items):
    cx = x
    for color, texto, *opc in items:
        borde = opc[0] if opc else color
        ax.add_patch(FancyBboxPatch((cx, y - 0.45), 0.9, 0.9, boxstyle="round,pad=0,rounding_size=0.1",
                                    facecolor=color, edgecolor=borde, linewidth=1.2))
        ax.text(cx + 1.3, y, texto, fontsize=8.6, family=MONO, color=TINTA_SUAVE, va="center")
        cx += 1.5 + 0.62 * len(texto)
