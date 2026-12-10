"""Figura 1: el mapa completo de la cátedra, con todos los componentes del pipeline del grupo.

Misma estructura que la diapositiva "El mapa completo" (referencias/pipeline-competencia-2.html):
datos guardados a la izquierda, entrenamiento arriba, producción abajo, salidas a la derecha.
Lo que agregó el grupo lleva borde grueso y la etiqueta de su etapa.
"""
import estilo as e

AZ, AM, VE, GR = "guardado", "entrenamiento", "produccion", "afuera"


def dibujar():
    e.aplicar()
    W, H = 150, 84
    fig, ax = e.lienzo(W, H, figsize=(21, 11.78))
    e.titulo_figura(fig, "El mapa completo del pipeline del grupo",
                    "mismo mapa de la cátedra · cada caja nombra su archivo y la etapa que la agregó")

    # ---------------- datos guardados y lo que llega de afuera ----------------
    e.caja(ax, 1.5, 22, 19, 25, AZ, tag="Storage · DuckDB", titulo="state/churn.duckdb",
           lineas=["historia cruda", "201901 → último mes", "columnas guardadas", "puntajes · campañas",
                   "evaluación t+2 · avisos"], tam_titulo=10)
    e.caja(ax, 1.5, 56, 19, 12, GR, tag="Llega de afuera", titulo="input/<yyyymm>.csv",
           lineas=["coma, encabezado,", "sin clase"], tam_titulo=9.6)

    # ---------------- carril de entrenamiento (offline) ----------------
    e.carril(ax, 24, 9, 97, 25, "Entrenamiento", "offline · solo 2019 · horas en una VM")
    y0, h0 = 14, 17
    # tres piezas que se arman una vez con 2019 ...
    e.caja(ax, 26, y0, 17, h0, AM, titulo="Rangos y familias\nde la guardia", nuevo=True,
           etapa="06 · 07 · 21", lineas=["rangos: 201901–07", "19 familias", "de columnas"],
           tam_titulo=9.8)
    e.caja(ax, 45, y0, 17, h0, AM, titulo="MAIN (PAQ_P3)", etapa="Exp. Colab.",
           lineas=["1.653 columnas", "20 semillas", "201903 → 201910", "BAJA+2 con peso 3"])
    e.caja(ax, 64, y0, 17, h0, AM, titulo="modelo_roturas", nuevo=True, etapa="27",
           lineas=["5 roturas por mes", "entre las 60 que más", "pesan · 3 semillas", "201903 → 201910"])
    # ... y cada cambio pasa por el banco antes de entrar
    e.caja(ax, 83, y0, 17, h0, AM, titulo="Banco de 2019", nuevo=True, etapa="01 · 04",
           lineas=["simula producción", "201908 → 201910", "escenario limpio", "y roto a propósito"])
    e.caja(ax, 102, y0, 17, h0, AM, titulo="Veredicto", nuevo=True, etapa="05 → 30",
           lineas=["ganancia esperada", "75 % roto · 25 % limpio", "> 0 · < 900 s", "· pruebas OK → merge"])
    e.flecha(ax, [(81, y0 + h0 / 2), (83, y0 + h0 / 2)])
    e.flecha(ax, [(100, y0 + h0 / 2), (102, y0 + h0 / 2)])
    ax.text(53.5, y0 + h0 + 1.6, "piezas que se arman una vez con 2019", fontsize=7.6, family=e.MONO,
            color=e.TINTA_SUAVE, ha="center", va="center")

    # catálogo
    e.caja(ax, 126, 9.5, 22.5, 24, AZ, tag="Entregable · en git", titulo="Catálogo",
           nuevo=True, etapa="16 · 20",
           lineas=["artifacts/models/releases/", "main-opt27 · roturas", "config/", "e2e_trial.json",
                   "guard_ranges · families", "exploracion.json"], tam_titulo=10.5)
    e.flecha(ax, [(121, 21.5), (126, 21.5)])

    # ---------------- carril de producción (batch, 15 minutos) ----------------
    e.carril(ax, 24, 37, 97, 42, "Producción", "batch · un mes · un solo reloj: ≤ 900 s, los últimos 90 s para el cierre")
    bw, bh = 17, 9.5
    # fila A: entrada
    ya = 41.5
    xs = [26, 45, 64, 83, 102]
    e.caja(ax, xs[0], ya, bw, bh, VE, titulo="01 Recepción\n+ saneado", nuevo=True, etapa="25 · 30", bloque="1",
           lineas=["arregla formato,", "conserva al cliente"], tam_titulo=9.6)
    e.caja(ax, xs[1], ya, bw, bh, VE, titulo="02 Validación raw", bloque="1", lineas=["esquema, tipos", "avisos"],
           tam_titulo=9.6)
    e.caja(ax, xs[2], ya, bw, bh, VE, titulo="03 Ingesta", bloque="1", lineas=["append a la", "historia"],
           tam_titulo=9.6)
    e.caja(ax, xs[3], ya, bw, bh, VE, titulo="03A Guardia", nuevo=True, bloque="2", etapa="09·12·21·26",
           lineas=["detecta y repara", "columnas rotas"], tam_titulo=9.6)
    e.caja(ax, xs[4], ya, bw, bh, VE, titulo="03B Imputación", bloque="2", lineas=["los deja pasar", "(sin imputar)"],
           tam_titulo=9.6)
    for x in xs[:-1]:
        e.flecha(ax, [(x + bw, ya + bh / 2), (x + bw + 2, ya + bh / 2)])

    # fila B: dos procesos en paralelo
    yb = 54
    e.caja(ax, 26, yb, 36, bh, "reentrena", titulo="04_REFRESCO · Reentrenar MAIN", bloque="3a", nuevo=True, etapa="03 · 22 · 24 · 30",
           lineas=["clase madura: t−5 → t−2 · 3 semillas", "tope: el reloj del mes",
                   "sin meses con bajas falsas"], tam_titulo=9.8)
    e.caja(ax, 64, yb, bw, bh, "features", titulo="04 Features SQL\n05 Validación matriz", nuevo=True, etapa="22", bloque="3b",
           lineas=["1.653 columnas, una vez"], tam_titulo=9.0)
    e.caja(ax, 83, yb, bw, bh, "features", titulo="06P Provisorio", nuevo=True, etapa="23", bloque="3b",
           lineas=["lista temprana", "en output/"], tam_titulo=9.6)
    e.caja(ax, 102, yb, bw, bh, "features", titulo="06 Scoring\nalternativa", nuevo=True, etapa="27", bloque="3b",
           lineas=["modelo_roturas"], tam_titulo=9.4)
    e.flecha(ax, [(81, yb + bh / 2), (83, yb + bh / 2)], color=e.FEATURES)
    e.flecha(ax, [(100, yb + bh / 2), (102, yb + bh / 2)], color=e.FEATURES)
    ax.text(63, yb - 0.9, "dos procesos en paralelo", fontsize=7.4, ha="center", va="center", color=e.VERDE,
            fontweight="bold", family=e.MONO)
    # bajada desde la fila A
    ax.plot([110.5, 110.5, 44], [ya + bh, ya + bh + 1.2, ya + bh + 1.2], color=e.FLECHA, lw=1.4, zorder=2)
    e.flecha(ax, [(44, ya + bh + 1.2), (44, yb)], color=e.REENTRENA, ancho=1.8)
    e.flecha(ax, [(72.5, ya + bh + 1.2), (72.5, yb)], color=e.FEATURES, ancho=1.8)

    # fila C: puntaje oficial y salidas
    yc = 66.5
    e.caja(ax, 26, yc, bw, bh, VE, titulo="06 Scoring\noficial", nuevo=True, etapa="23", bloque="4",
           lineas=["cadena de respaldo"], tam_titulo=9.4)
    e.caja(ax, 45, yc, bw, bh, VE, titulo="07 Persistir scores\n08 Estrategia de envío", bloque="4", lineas=["4.500 con mayor", "puntaje"],
           tam_titulo=9.4)
    e.caja(ax, 64, yc, bw, bh, VE, titulo="EVAL\nEvaluación t+2", bloque="5", lineas=["campaña de t−2:", "ganancia real"],
           tam_titulo=9.6)
    e.caja(ax, 83, yc, bw, bh, VE, titulo="09 CSV y\nreportes", nuevo=True, etapa="28 · 29", bloque="5",
           lineas=["Negocio · DS", "Exploración"], tam_titulo=9.4)
    e.caja(ax, 102, yc, bw, bh, VE, titulo="09C Cierre\nPUB Publicación", nuevo=True, etapa="24", bloque="5",
           lineas=["90 s reservados", "recibo · .ready.json"], tam_titulo=9.6)
    for x in (26, 45, 64, 83):
        e.flecha(ax, [(x + bw, yc + bh / 2), (x + bw + 2, yc + bh / 2)])
    e.flecha(ax, [(34.5, yb + bh), (34.5, yc)], color=e.REENTRENA, ancho=1.8)
    e.flecha(ax, [(91.5, yb + bh), (91.5, yb + bh + 1.3), (40, yb + bh + 1.3), (40, yc)],
             punteada=True, color=e.FEATURES, ancho=1.8)
    ax.text(66, yb + bh + 2.1, "tabla del mes y provisorio", fontsize=7.6, family=e.MONO,
            color=e.TINTA_SUAVE, ha="center", va="center")

    # salidas
    e.caja(ax, 126, 47, 22.5, 27, GR, tag="Para afuera", titulo="output/",
           lineas=["churn_<yyyymm>.csv", "numero_de_cliente,", "probabilidad, enviar", "",
                   "+ el provisorio (06P)", "", "dashboards/", "negocio · data_science", "+ avisos con texto", "", ".ready.json"],
           tam_titulo=10.5)
    e.flecha(ax, [(119, yc + bh / 2), (126, yc + bh / 2)])

    # ---------------- conexiones entre carriles ----------------
    # historia 2019 → entrenamiento
    e.flecha(ax, [(20.5, 27), (22.5, 27), (22.5, 22.5), (26, 22.5)], texto="2019",
             pos_texto=(21.0, 24.8), tam=7.4)
    # CSV → recepción
    e.flecha(ax, [(20.5, 62), (22.5, 62), (22.5, 46.25), (26, 46.25)])
    # ingesta → storage (append)
    e.flecha(ax, [(72.5, ya), (72.5, 35.6), (20.5, 35.6)], texto="append",
             pos_texto=(40, 35.6), tam=7.6)
    # storage → reentrenar (clase madura)
    e.flecha(ax, [(14, 47), (14, 52.6), (30, 52.6), (30, yb)], texto="clase de t−2",
             pos_texto=(13.3, 50.3), tam=7.6, ha="right")
    # catálogo → producción (carga modelos)
    e.flecha(ax, [(137, 33.5), (137, 35.5), (122.5, 35.5), (122.5, 53.1), (115, 53.1), (115, 54)],
             texto="carga modelos", pos_texto=(124, 34.5), tam=7.8)

    # leyenda
    e.leyenda_mapa(ax, 2, 79.5, [
        (e.AZUL_SUAVE, "Datos guardados", e.AZUL),
        (e.AMBAR_SUAVE, "Entrenamiento (offline)", e.AMBAR),
        (e.VERDE_SUAVE, "Producción (batch)", e.VERDE),
        (e.REENTRENA_SUAVE, "3a Reentrenamiento", e.REENTRENA),
        (e.FEATURES_SUAVE, "3b Features SQL", e.FEATURES),
        (e.BLANCO, "De afuera / para afuera", e.LINEA_FUERTE),
    ])
    ax.text(2, 82, "bloques del mes (esquina de cada caja):  1 Recepción e ingesta  ·  2 Guardia e imputación  ·  "
            "3a Reentrenamiento y 3b Features SQL, en paralelo  ·  4 Scoring oficial y envíos  ·  5 Cierre",
            fontsize=8.6, family=e.MONO, color=e.TINTA_SUAVE, va="center")
    ax.text(112, 79.5, "borde grueso + etiqueta = lo agregó el grupo (número de etapa)",
            fontsize=8.4, family=e.MONO, color=e.TINTA_SUAVE, va="center")
    return fig


if __name__ == "__main__":
    e.guardar(dibujar(), "01_mapa_completo", svg=True)
