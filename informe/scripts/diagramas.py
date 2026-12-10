"""Diagramas sin datos: qué mes se usa para qué, la cadena de respaldo, la guardia por dentro
y el flujo de trabajo de cada etapa. Mismo estilo que el mapa (figura 1)."""
from matplotlib.patches import FancyBboxPatch

import estilo as e

AZ, AM, VE, GR = "guardado", "entrenamiento", "produccion", "afuera"


# ---------------------------------------------------------------- figura 2
def meses():
    meses = [f"2019{m:02d}" for m in range(1, 13)] + [f"2020{m:02d}" for m in range(1, 10)]
    W, H = 22 + 2.2 * len(meses) + 21, 34
    fig, ax = e.lienzo(W, H, figsize=(17, 6.6))
    e.titulo_figura(fig, "Qué mes se usa para qué",
                    "cada fila es un uso · la clase de un mes se conoce dos meses después (t+2)")
    x0, cw = 21, 2.2

    def celda(fila_y, mes, color, borde, texto="", hatch=None, txt_color=e.TINTA):
        i = meses.index(mes)
        ax.add_patch(FancyBboxPatch((x0 + i * cw + 0.08, fila_y), cw - 0.16, 2.6,
                                    boxstyle="round,pad=0,rounding_size=0.25", facecolor=color,
                                    edgecolor=borde, linewidth=1.1, hatch=hatch, zorder=3))
        if texto:
            ax.text(x0 + i * cw + cw / 2, fila_y + 1.3, texto, ha="center", va="center",
                    fontsize=7, family=e.MONO, color=txt_color, zorder=4)

    def tramo(fila_y, desde, hasta, color, borde, texto, txt_color=e.TINTA, hatch=None):
        for m in meses[meses.index(desde):meses.index(hasta) + 1]:
            celda(fila_y, m, color, borde, hatch=hatch)
        i, j = meses.index(desde), meses.index(hasta)
        fondo = color if color != e.VERDE else e.VERDE
        ax.text(x0 + (i + j + 1) * cw / 2, fila_y + 1.3, texto, ha="center", va="center",
                fontsize=7.6, family=e.MONO, color=txt_color, fontweight="bold", zorder=5,
                bbox=dict(boxstyle="round,pad=0.2", facecolor=fondo, edgecolor="none"))

    # cabecera de meses
    for i, m in enumerate(meses):
        ax.text(x0 + i * cw + cw / 2, 9.2, m[2:4] + "\n" + m[4:], ha="center", va="center",
                fontsize=7.2, family=e.MONO, color=e.TINTA_SUAVE)
    ax.text(x0 + 6 * cw, 7.0, "2019", ha="center", fontsize=9, fontweight="bold", color=e.TINTA)
    ax.text(x0 + 16.5 * cw, 7.0, "2020", ha="center", fontsize=9, fontweight="bold", color=e.TINTA)
    ax.plot([x0 + 12 * cw] * 2, [8, 31.5], color=e.LINEA_FUERTE, lw=1, ls=(0, (3, 3)))

    filas = [
        ("Datos para decidir", 11.5),
        ("Banco de 2019", 15.0),
        ("Ensayo de producción", 18.5),
        ("En la clase", 22.0),
        ("Reentreno al entrar 202007", 25.5),
    ]
    for nombre, y in filas:
        ax.text(x0 - 1, y + 1.3, nombre, ha="right", va="center", fontsize=9.4, fontweight="bold",
                color=e.TINTA)

    tramo(11.5, "201901", "201910", e.AMBAR_SUAVE, e.AMBAR, "con clase: hasta 201910")
    tramo(11.5, "201911", "201912", e.BLANCO, e.LINEA_FUERTE, "sin clase", e.TINTA_TENUE)
    tramo(15.0, "201901", "201902", e.AZUL_SUAVE, e.AZUL, "historia")
    tramo(15.0, "201903", "201906", e.AMBAR_SUAVE, e.AMBAR, "entrena")
    celda(15.0, "201907", e.AZUL_SUAVE, e.ROTO, "hist.")
    tramo(15.0, "201908", "201910", e.VERDE_SUAVE, e.VERDE, "se evalúan")
    tramo(18.5, "202001", "202005", e.VERDE_SUAVE, e.VERDE, "202001 → 202006, de a uno")
    celda(18.5, "202006", e.VERDE_SUAVE, e.ROTO, "roto")
    tramo(22.0, "202007", "202009", e.VERDE, e.VERDE, "rotos a propósito", e.BLANCO)
    tramo(25.5, "202002", "202005", e.AMBAR_SUAVE, e.AMBAR, "t−5 … t−2")
    celda(25.5, "202006", e.BLANCO, e.LINEA_FUERTE, "t−1", txt_color=e.TINTA_TENUE)
    celda(25.5, "202007", e.VERDE, e.VERDE, "t", txt_color=e.BLANCO)

    # notas a la derecha
    xn = x0 + len(meses) * cw + 1.2
    notas = [
        (11.5, "elegir estrategias y reglas"),
        (15.0, "201907 roto a propósito en el escenario"),
        (18.5, "202006 llega con columnas en cero"),
        (22.0, "uno por vez, con el tutor"),
        (25.5, "t−1 todavía no tiene clase"),
    ]
    for y, t in notas:
        ax.text(xn, y + 1.3, t, fontsize=8, family=e.MONO, color=e.TINTA_SUAVE, va="center")
    # flecha t → t+2
    i = meses.index("202005")
    e.flecha(ax, [(x0 + i * cw + cw / 2, 29.4), (x0 + i * cw + cw / 2, 30.6),
                  (x0 + (i + 2) * cw + cw / 2, 30.6), (x0 + (i + 2) * cw + cw / 2, 28.2)],
             texto="la clase de 202005 se conoce al entrar 202007",
             pos_texto=(x0 + (i + 3) * cw, 30.6), tam=7.6)
    ax.text(x0 - 1, 32.6, "Rojo en el borde = mes roto. La ganancia de 2020 es seguimiento: "
            "no se usa para elegir.", ha="left", fontsize=8.4, family=e.MONO, color=e.TINTA_SUAVE)
    return fig


# ---------------------------------------------------------------- figura 7
def cadena():
    W, H = 100, 63
    fig, ax = e.lienzo(W, H, figsize=(13, 8.19))
    e.titulo_figura(fig, "La cadena de respaldo: siempre hay una lista",
                    "nodo 06 Scoring de MAIN (bloque 4) · qué publica según lo que falle · "
                    "regla escrita antes (etapas 19 y 23)")
    pasos = [
        ("1 · MAIN reentrenado del mes", ["sale de 3a (04_REFRESCO) · t−5 → t−2 · 3 semillas",
                                          "tope: el reloj del mes (etapa 24)",
                                          "sin meses con bajas falsas (etapa 30)"], True, "reentrena"),
        ("2 · MAIN reentrenado del mes anterior", ["ventana t−6 → t−3 · es el provisorio",
                                                   "(06P_PROVISORIO de 3b), ya en output/"], True, "features"),
        ("3 · MAIN fijo", ["201903 → 201910 · 20 semillas", "nueve a once meses de atraso"], False, VE),
        ("4 · modelo_roturas (la alternativa)", ["su propia campaña, puntuada en 3b", "último escalón"], True,
         "features"),
    ]
    condiciones = [
        "si falla o el reloj del mes lo corta",
        "si no hay reentrenado anterior o no puntúa",
        "si MAIN no puntúa",
    ]
    y = 11
    for k, (tit, lineas, nuevo, tipo) in enumerate(pasos):
        e.caja(ax, 6, y, 44, 8.5, tipo, titulo=tit, lineas=lineas, nuevo=nuevo, tam_titulo=10.5,
               etapa={0: "03·22·24·30", 1: "23", 2: "", 3: "27"}[k] or None)
        if k < 3:
            e.flecha(ax, [(28, y + 8.5), (28, y + 12)], texto=condiciones[k],
                     pos_texto=(30, y + 10.25), tam=8)
        y += 12
    e.caja(ax, 58, 11, 38, 20, GR, tag="Siempre", titulo="CSV + reporte + aviso",
           lineas=["el que publica se registra", "como oficial y se evalúa a t+2", "",
                   "cada escalón deja un aviso", "con texto en palabras comunes"], tam_titulo=11)
    e.caja(ax, 58, 35, 38, 11.5, VE, tag="Antes de la cadena", titulo="02 Validación raw", nuevo=True, etapa="25",
           lineas=["CSV con formato inválido:", "se publica una copia saneada"], tam_titulo=10.5)
    e.caja(ax, 58, 49.5, 38, 9, VE, titulo="09C_CIERRE: cierre por reloj", nuevo=True, etapa="24",
           lineas=["90 s reservados para cerrar el mes;", "sin tiempo: sin comparación o sin",
                   "Quarto, siempre con lista y aviso"], tam_titulo=10)
    e.leyenda_mapa(ax, 6, 61.3, [
        (e.REENTRENA_SUAVE, "modelo entrenado en 3a; se puntúa en 4", e.REENTRENA),
        (e.FEATURES_SUAVE, "puntaje ya hecho en 3b: se reusa", e.FEATURES),
        (e.VERDE_SUAVE, "modelo fijo; se puntúa en 4", e.VERDE),
    ])
    return fig


# ---------------------------------------------------------------- figura 8a
def guardia():
    W, H = 120, 52
    fig, ax = e.lienzo(W, H, figsize=(16, 7))
    e.titulo_figura(fig, "La guardia por dentro (nodo 03A, unos 1,5 s por mes)",
                    "detecta, decide y repara antes de armar columnas · reglas fijadas con 2019")
    e.caja(ax, 2, 14, 21, 22, AZ, tag="Entra", titulo="El mes nuevo",
           lineas=["152 columnas", "", "cada cliente contra", "su mes de referencia",
                   "(el último sano)"], tam_titulo=10.5)
    e.caja(ax, 28, 14, 25, 22, VE, titulo="Detectar", nuevo=True, etapa="06 · 07",
           lineas=["5 señales por columna:", "ceros · vacíos ·", "correlación · iguales ·",
                   "cociente", "", "contra su rango normal", "según la distancia (1–4 m)"])
    e.flecha(ax, [(23, 25), (28, 25)])
    e.flecha(ax, [(53, 25), (58, 25)])
    # decisiones
    filas = [
        ("en cero", "reparar con el último valor sano del cliente", "09 · 12", True),
        ("mezcla, ruido o escala,\nsola en su familia", "reparar con el último valor sano", "21", True),
        ("mezcla, ruido o escala,\ncon su familia", "no tocar: puede ser un cambio real", "21", False),
        ("referencia de más\nde 2 meses", "aceptar: ese mes pasa a ser la referencia", "26", False),
        ("columna ausente", "reparar con el último valor sano", "25", True),
        ("media columna vacía", "no se repara (medido: 0,00 M)", "11", False),
    ]
    y = 8.5
    for marca, accion, etapa, repara in filas:
        e.caja(ax, 58, y, 22, 5.6, "afuera", titulo=marca, tam_titulo=8.6)
        e.caja(ax, 84, y, 34, 5.6, VE if repara else "afuera", lineas=[accion], etapa=etapa,
               nuevo=repara, tam_linea=8.2)
        e.flecha(ax, [(80, y + 2.8), (84, y + 2.8)])
        y += 6.6
    ax.text(58, 6.6, "MARCA", fontsize=8.4, family=e.MONO, color=e.AZUL, fontweight="bold")
    ax.text(84, 6.6, "QUÉ HACE", fontsize=8.4, family=e.MONO, color=e.AZUL, fontweight="bold")
    ax.text(2, 49.5, "Lo reparado queda en la base como historia del mes. Cada marca deja un aviso "
            "en el reporte. Si la guardia falla, el mes sigue como llegó, con aviso.",
            fontsize=8.6, family=e.MONO, color=e.TINTA_SUAVE)
    return fig


# ---------------------------------------------------------------- figura 10
def flujo():
    W, H = 120, 30
    fig, ax = e.lienzo(W, H, figsize=(16, 4.3))
    e.titulo_figura(fig, "Cómo entra un cambio al pipeline",
                    "una pregunta por etapa · 30 etapas · la rama tp3-pipeline es la de producción")
    pasos = [
        ("Pregunta", ["idea y criterio", "fijados antes de medir"], AM),
        ("Branch propio", ["ezequiel/<nombre>", "desde tp3-pipeline"], AM),
        ("Medir en el banco", ["2019 · VM o Mac", "roto y limpio"], AM),
        ("Veredicto", ["ganancia > 0 · < 900 s", "· pruebas OK"], AM),
        ("Merge", ["a tp3-pipeline", "+ README del experimento"], VE),
    ]
    x = 2
    for k, (t, l, tipo) in enumerate(pasos):
        e.caja(ax, x, 9, 19.5, 11, tipo, titulo=t, lineas=l, tam_titulo=10.5)
        if k < len(pasos) - 1:
            e.flecha(ax, [(x + 19.5, 14.5), (x + 23.5, 14.5)])
        x += 23.5
    e.flecha(ax, [(84.5, 20), (84.5, 25), (60, 25)], texto="no gana: queda en su branch con su README",
             pos_texto=(61, 25), tam=8, punteada=True)
    ax.text(2, 27.8, "Todo resultado queda en config/exploracion.json y se ve en el reporte (Exploración).",
            fontsize=8.4, family=e.MONO, color=e.TINTA_SUAVE)
    return fig


def generar():
    e.aplicar()
    e.guardar(meses(), "02_meses")
    e.guardar(cadena(), "07_cadena_respaldo")
    e.guardar(guardia(), "08a_guardia")
    e.guardar(flujo(), "10_flujo_de_trabajo")


if __name__ == "__main__":
    generar()
