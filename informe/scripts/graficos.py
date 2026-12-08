"""Figuras con datos: curva de ganancia, ideas por etapa, meses rotos, reloj del mes,
detector de la guardia, seguimiento de 2020, demoras de la etapa 24 y clientes faltantes (etapa 30). Cada número sale de datos.py."""
import matplotlib.pyplot as plt
import numpy as np

import datos as d
import estilo as e

MESES_BANCO = (201908, 201909, 201910)


def fmt_m(x, signo=True):
    s = f"{x:+.2f}" if signo else f"{x:.2f}"
    return s.replace(".", ",").replace("-", "−")


# ---------------------------------------------------------------- figura 3
def curva_ganancia():
    curvas = d.curvas_banco()
    fig, axs = plt.subplots(1, 3, figsize=(15, 5.2), sharey=False)
    fig.subplots_adjust(top=0.78, wspace=0.22)
    e.titulo_figura(fig, "Curva de ganancia en el banco de 2019",
                    "ganancia acumulada (M) según cuántos clientes reciben el estímulo · "
                    "puntajes del banco de la etapa 26")
    x = np.arange(1, 12001)
    for ax, mes in zip(axs, MESES_BANCO):
        series = [
            ("Oficial · limpio", curvas["limpio"]["tp_main_optuna27"][mes], e.OFICIAL, "-", 2.2),
            ("Oficial · roto", curvas["roto"]["tp_main_optuna27"][mes], e.ROTO, "-", 1.8),
            ("Comparación del banco (control_sin90) · limpio",
             curvas["limpio"]["control_sin90"][mes], e.COMPARACION, "--", 1.4),
        ]
        for nombre, y, color, ls, lw in series:
            ax.plot(x, y[:12000], color=color, ls=ls, lw=lw, label=nombre)
        ax.axvline(d.ENVIOS, color=e.AZUL, lw=1.1, ls=(0, (3, 3)))
        of = curvas["limpio"]["tp_main_optuna27"][mes]
        ax.annotate(f"4.500 envíos\n{fmt_m(of[d.ENVIOS - 1], False)} M (limpio)",
                    xy=(d.ENVIOS, of[d.ENVIOS - 1]), xytext=(6400, of[d.ENVIOS - 1] * 0.55),
                    fontsize=8.5, family=e.MONO, color=e.AZUL,
                    arrowprops=dict(arrowstyle="-", color=e.AZUL, lw=0.8))
        ax.set_title(f"{mes}", loc="left")
        ax.set_xlim(0, 12000)
        ax.set_ylim(bottom=0)
        ax.set_xlabel("envíos (clientes ordenados por puntaje)")
        ax.xaxis.set_major_formatter(lambda v, _: f"{int(v):,}".replace(",", "."))
    axs[0].set_ylabel("ganancia acumulada (M)")
    axs[0].legend(loc="lower right", fontsize=8.3)
    return fig


# ---------------------------------------------------------------- figura 4
NOMBRES_CORTOS = {
    3: "Reentrenar MAIN cada mes (4 meses, 3 semillas)",
    9: "Reparar columnas en cero (último valor sano)",
    10: "Ver columnas que ya eran casi todo ceros",
    11: "Llenar la media columna vacía",
    21: "Reparar la columna que se movió sola en su familia",
    26: "Límite de antigüedad del valor de reemplazo (k = 2)",
    27: "Alternativa: modelo entrenado con columnas rotas",
    13: "Promediar los puntajes de los dos modelos",
    17: "Enviar si la probabilidad calibrada pasa 2,5 %",
    18: "Reordenar con un modelo BAJA+2 contra BAJA+1",
    19: "Cambiar de modelo según una regla (router)",
}
PROBLEMAS = {"modelo_viejo": "El modelo queda viejo", "columnas_rotas": "Columnas que llegan rotas",
             "a_quien_enviar": "A quién enviar el estímulo", "entregar_siempre": "Entregar siempre"}


def ideas_por_etapa():
    ideas = [i for i in d.ideas_con_dinero() if i["etapa"] != 5]   # la 05 es una medición
    orden = ["modelo_viejo", "columnas_rotas", "a_quien_enviar", "entregar_siempre"]
    ideas.sort(key=lambda i: (orden.index(i["problema"]), -i["diferencia_M"]))
    fig, ax = plt.subplots(figsize=(13, 7.4))
    fig.subplots_adjust(top=0.86, left=0.36, right=0.96)
    e.titulo_figura(fig, "Qué se probó y cuánto dio",
                    "diferencia de ganancia esperada en M por mes contra lo vigente · "
                    "barra = intervalo del 95 % (bootstrap de clientes)")
    y = 0
    ticks, rotulos = [], []
    problema_ant = None
    for i in ideas:
        if i["problema"] != problema_ant:
            if problema_ant is not None:
                y += 0.6
            ax.text(-0.012, y - 0.15, PROBLEMAS[i["problema"]].upper(), fontsize=8.6, family=e.MONO,
                    color=e.AZUL, fontweight="bold", va="center", ha="right", clip_on=False,
                    transform=ax.get_yaxis_transform())
            y += 0.9
            problema_ant = i["problema"]
        dec = i["decision"]
        color = {"mergeada": e.OFICIAL, "alternativa": e.ALTERNATIVA}.get(dec, e.NO_ADOPTADA)
        v = i["diferencia_M"]
        ax.barh(y, v, color=color, height=0.62, zorder=3)
        if i.get("ic95_M"):
            lo, hi = i["ic95_M"]
            ax.plot([lo, hi], [y, y], color=e.TINTA_SUAVE, lw=1.1, zorder=4)
            ax.plot([lo, lo], [y - 0.14, y + 0.14], color=e.TINTA_SUAVE, lw=1.1, zorder=4)
            ax.plot([hi, hi], [y - 0.14, y + 0.14], color=e.TINTA_SUAVE, lw=1.1, zorder=4)
            xt = max(hi, v, 0) + 0.35
        else:
            xt = max(v, 0) + 0.35
        etiqueta = {"mergeada": "mergeada", "alternativa": "alternativa", "cerrada": "no se adopta"}[dec]
        ax.text(xt, y, f"{fmt_m(v)}  ·  {etiqueta}", va="center", fontsize=8.6, family=e.MONO,
                color=e.TINTA_SUAVE)
        ticks.append(y)
        rotulos.append(f"etapa {i['etapa']:02d} · {NOMBRES_CORTOS[i['etapa']]}")
        y += 1
    ax.set_yticks(ticks, rotulos, fontsize=9.2)
    ax.invert_yaxis()
    ax.axvline(0, color=e.TINTA_SUAVE, lw=0.9)
    ax.set_xlim(-15, 27)
    ax.spines["left"].set_visible(False)
    ax.set_xlabel("M por mes (75 % escenario roto · 25 % limpio desde la etapa 09)")
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)
    return fig


# ---------------------------------------------------------------- figura 5
def escalera_guardia():
    filas = d.escalera_guardia()
    fig, ax = plt.subplots(figsize=(11.5, 5.6))
    fig.subplots_adjust(top=0.83)
    e.titulo_figura(fig, "Cuánto cuestan los meses rotos y cuánto recupera la guardia",
                    "ganancia promedio por mes de la oficial en el banco (201908–201910), M")
    xs = np.arange(len(filas))
    w = 0.36
    roto = [f[1] for f in filas]
    limpio = [f[2] for f in filas]
    ax.bar(xs - w / 2, limpio, w, color=e.LIMPIO, label="escenario limpio", zorder=3)
    ax.bar(xs + w / 2, roto, w, color=e.ROTO, label="escenario roto", zorder=3)
    for x, r, l in zip(xs, roto, limpio):
        ax.text(x - w / 2, l + 1.5, fmt_m(l, False), ha="center", fontsize=8.6, family=e.MONO)
        ax.text(x + w / 2, r + 1.5, fmt_m(r, False), ha="center", fontsize=8.6, family=e.MONO)
        ax.annotate("", xy=(x + w + 0.05, r), xytext=(x + w + 0.05, l),
                    arrowprops=dict(arrowstyle="<->", color=e.TINTA_SUAVE, lw=0.9))
        ax.text(x + w + 0.08, (r + l) / 2, fmt_m(l - r, False), fontsize=8.4, rotation=90,
                family=e.MONO, color=e.TINTA_SUAVE, va="center", ha="left", fontweight="bold")
    ax.set_xticks(xs, [f[0] for f in filas])
    ax.set_ylim(180, 280)
    ax.set_xlim(-0.6, len(filas) - 0.2)
    ax.set_ylabel("M por mes")
    ax.legend(loc="upper left", ncol=2)
    ax.text(0.99, 0.97, "↕ distancia entre limpio y roto (M por mes)", transform=ax.transAxes,
            ha="right", va="top", fontsize=8.6, family=e.MONO, color=e.TINTA_SUAVE)
    ax.grid(axis="x", visible=False)
    return fig


# ---------------------------------------------------------------- figura 6
def reloj_del_mes():
    ens = d.ensayo_2020()
    meses = ens["meses"] + [ens["sintetico"]]
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(15, 5.8), gridspec_kw=dict(width_ratios=[1.35, 1]))
    fig.subplots_adjust(top=0.8, wspace=0.42)
    e.titulo_figura(fig, "El reloj del mes: siempre debajo de 900 s",
                    "izquierda: ensayo 202001–06 desde cero (etapa 15) · "
                    "derecha: el 202007 sintético a medida que entraron las etapas (sin demoras)")
    partes = [("ingesta", "ingesta", e.LINEA_FUERTE), ("guardia", "guardia", e.AZUL),
              ("reentrenamiento", "reentrenamiento", e.AMBAR),
              ("puntaje", "puntaje (2 modelos en paralelo)", e.VERDE),
              ("resto", "reporte y publicación", "#B9C2CC")]
    etiquetas = []
    for k, m in enumerate(meses):
        n = m["nodos_s"]
        punt = max(n["puntajes_tp_main_optuna27"], n["puntajes_control_sin90"])
        tot = m["segundos_procesar"]
        valores = {"ingesta": n["ingesta"], "guardia": n["guardia"],
                   "reentrenamiento": n["reentrenamiento"], "puntaje": punt}
        valores["resto"] = max(tot - sum(valores.values()), 0)
        izq = 0
        for clave, nombre, color in partes:
            ax.barh(k, valores[clave], left=izq, color=color, height=0.62, zorder=3,
                    label=nombre if k == 0 else None)
            izq += valores[clave]
        ax.text(tot + 8, k, f"{tot:.0f} s".replace(".", ","), va="center", fontsize=8.8,
                family=e.MONO)
        extra = " sintético" if m is ens["sintetico"] else (" MAIN fijo" if m["mes"] < 202003 else "")
        etiquetas.append(f"{m['mes']}{extra}")
    ax.set_yticks(range(len(meses)), etiquetas, family=e.MONO, fontsize=9)
    ax.invert_yaxis()
    ax.axvline(900, color=e.ROTO, lw=1.6)
    ax.text(895, -0.75, "900 s", color=e.ROTO, ha="right", fontsize=9, family=e.MONO,
            fontweight="bold")
    ax.set_xlim(0, 960)
    ax.set_xlabel("segundos desde que entra el CSV")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=3, fontsize=8.5)
    ax.grid(axis="y", visible=False)

    # derecha: 202007 sintético, etapa por etapa
    s22 = d.leer("experimentos/22_columnas_una_vez/resultados/sintetico_vm_2.json")["meses"]["202007"]
    s23 = d.leer("experimentos/23_provisorio_cadena/resultados/sintetico_vm_1.json")["meses"]["202007"]
    s27 = d.leer("experimentos/27_modelo_roturas/resultados/sintetico_vm.json")["meses"]["202007"]
    s25 = d.leer("experimentos/25_sanear_entrada/resultados/formato_vm.json")["segundos"]
    t24 = next(x for x in d.tope_900() if x["clave"] == "nuevo")
    puntos = [
        ("etapa 15 · ensayo", ens["sintetico"]["segundos_procesar"], None),
        ("etapa 22 · antes", s22["hoy"]["segundos"], None),
        ("etapa 22 · columnas una vez", s22["nuevo"]["segundos"], None),
        ("etapa 23 · provisorio", s23["nuevo"]["segundos"], s23["nuevo"]["provisorio"]["escrito_en_s"]),
        ("etapa 27 · alternativa nueva", s27["nuevo"]["segundos"],
         s27["nuevo"]["provisorio"]["escrito_en_s"]),
        ("etapa 25 · CSV válido", s25["limpio"], None),
        ("etapa 25 · formato roto", s25["roto"], None),
        ("etapa 24 · un solo reloj", t24["segundos"], t24["provisorio_s"]),
    ]
    for k, (nombre, seg, prov) in enumerate(puntos):
        ax2.barh(k, seg, color=e.VERDE if k != 1 else e.NO_ADOPTADA, height=0.6, zorder=3)
        ax2.text(seg - 8, k, f"{seg:.1f} s".replace(".", ","), va="center", ha="right", fontsize=8.6,
                 family=e.MONO, color=e.BLANCO if k != 1 else e.TINTA, fontweight="bold", zorder=6)
        if prov:
            ax2.plot([prov], [k], marker="v", color=e.AZUL, ms=8, zorder=5)
    ax2.plot([], [], marker="v", color=e.AZUL, ls="none", label="lista provisoria escrita")
    ax2.set_yticks(range(len(puntos)), [p[0] for p in puntos], fontsize=8.8)
    k = len(puntos) - 1
    ax2.invert_yaxis()
    ax2.axvline(900, color=e.ROTO, lw=1.6)
    ax2.set_xlim(0, 960)
    ax2.set_ylim(k + 0.7, -0.95)
    ax2.axvline(810, color=e.ROTO, lw=1, ls=(0, (3, 3)))
    ax2.text(805, -0.62, "reserva de 90 s", color=e.ROTO, ha="right", va="center",
             fontsize=7.6, family=e.MONO)
    ax2.set_xlabel("segundos del mes (VM c2d-highmem-8)")
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), fontsize=8.5)
    ax2.grid(axis="y", visible=False)
    return fig


# ---------------------------------------------------------------- figura 8 (panel de datos)
def detector():
    p = d.leer("experimentos/06_detector_columnas/resultados/medicion_detector.json")["pruebas"]
    tipos = ["cero", "media_columna", "mezcla", "ruido", "escala"]
    nombres = ["en cero", "media\ncolumna", "mezcla", "ruido", "escala"]
    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    fig.subplots_adjust(top=0.78)
    e.titulo_figura(fig, "Qué ve el detector de la guardia",
                    "roturas encontradas sobre roturas simuladas, por tipo (etapa 06)")
    xs = np.arange(len(tipos))
    w = 0.36
    for desp, clave, nombre, color in ((-w / 2, "A_escenario_clase", "escenario de la clase", e.VERDE),
                                       (w / 2, "B_confirmacion", "confirmación (suave, otra semilla)",
                                        e.AMBAR)):
        pt = p[clave]["sinteticas"]["por_tipo"]
        enc = [pt[t]["encontradas"] for t in tipos]
        tot = [pt[t]["roturas"] for t in tipos]
        ax.bar(xs + desp, [a / b for a, b in zip(enc, tot)], w, color=color, label=nombre, zorder=3)
        for x, a, b in zip(xs + desp, enc, tot):
            ax.text(x, a / b + 0.02, f"{a}/{b}", ha="center", fontsize=8.6, family=e.MONO)
    fa = p["C_meses_sanos"]["falsas_alarmas"]
    ax.text(0.99, 1.04, f"falsas alarmas en meses sanos: {fa['cantidad']} de {fa['celdas_sanas']}",
            transform=ax.transAxes, ha="right", fontsize=9, family=e.MONO, color=e.TINTA_SUAVE)
    ax.set_xticks(xs, nombres)
    ax.set_ylim(0, 1.12)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax.set_ylabel("encontradas")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=2, fontsize=8.5)
    ax.grid(axis="x", visible=False)
    return fig


# ---------------------------------------------------------------- figura 9
def seguimiento_2020():
    ev = d.ensayo_2020()["evaluaciones"]
    meses = sorted({x["mes"] for x in ev})
    fig, ax = plt.subplots(figsize=(10, 4.8))
    fig.subplots_adjust(top=0.78)
    e.titulo_figura(fig, "Seguimiento 2020 (no se usa para decidir)",
                    "ganancia evaluada a t+2 en el ensayo 202001–06, M por mes · etapa 15")
    xs = np.arange(len(meses))
    w = 0.36
    for desp, estr, nombre, color in ((-w / 2, "tp_main_optuna27", "oficial", e.OFICIAL),
                                      (w / 2, "control_sin90", "comparación de entonces (control_sin90)",
                                       e.COMPARACION)):
        vals = [next(x["ganancia_m"] for x in ev if x["mes"] == m and x["estrategia"] == estr)
                for m in meses]
        ax.bar(xs + desp, vals, w, color=color, label=nombre, zorder=3)
        for x, v in zip(xs + desp, vals):
            ax.text(x, v + 4, fmt_m(v, False), ha="center", fontsize=8.6, family=e.MONO)
    ax.set_xticks(xs, [f"{m}" + ("\nMAIN fijo" if m < 202003 else "\nreentrenado") for m in meses],
                  family=e.MONO)
    ax.set_ylabel("M")
    ax.legend(loc="upper right", fontsize=8.5)
    ax.grid(axis="x", visible=False)
    return fig


# ---------------------------------------------------------------- figura 11
def demoras_etapa24():
    corridas = d.tope_900()
    fig, ax = plt.subplots(figsize=(13, 5.6))
    fig.subplots_adjust(top=0.8, left=0.27, right=0.8, bottom=0.2)
    e.titulo_figura(fig, "Etapa 24: el mes termina dentro de 900 s aunque algo se demore",
                    "202007 sintético en la VM c2d-highmem-8 · demoras forzadas a propósito · "
                    "un solo reloj desde que arranca procesar")
    colores = {"REFRESHED": e.VERDE, "PREVIOUS_REFRESH": e.AMBAR}
    for k, c in enumerate(corridas):
        color = e.NO_ADOPTADA if c["clave"] == "hoy" else colores[c["origen"]]
        ax.barh(k, c["segundos"], color=color, height=0.6, zorder=3)
        ax.text(10, k, f"mes: {c['segundos']:.1f} s".replace(".", ","), va="center",
                ha="left", fontsize=8.8, family=e.MONO, color=e.BLANCO, fontweight="bold", zorder=6)
        ax.plot([c["provisorio_s"]], [k], marker="v", color=e.AZUL, ms=8, zorder=5)
        fin = c["reentrenamiento_termina_s"]
        ax.plot([fin], [k], marker="|" if not c["reentrenamiento_cortado"] else "x",
                color=e.TINTA, ms=11 if not c["reentrenamiento_cortado"] else 8, mew=2, zorder=5)
        if c["aviso"]:
            ax.text(1.01, k, c["aviso"], transform=ax.get_yaxis_transform(), va="center",
                    fontsize=8, family=e.MONO, color=e.TINTA_SUAVE, clip_on=False)
    ax.set_yticks(range(len(corridas)), [c["nombre"] for c in corridas], fontsize=9.2)
    ax.invert_yaxis()
    ax.axvline(900, color=e.ROTO, lw=1.6)
    ax.axvline(810, color=e.ROTO, lw=1, ls=(0, (3, 3)))
    ax.text(906, -0.75, "900 s", color=e.ROTO, ha="left", fontsize=9, family=e.MONO,
            fontweight="bold", va="center")
    ax.text(804, -0.75, "quedan 90 s", color=e.ROTO, ha="right", fontsize=8, family=e.MONO,
            va="center")
    ax.text(1.01, -0.75, "aviso en el reporte", transform=ax.get_yaxis_transform(), fontsize=8,
            family=e.MONO, color=e.TINTA_SUAVE, fontweight="bold", clip_on=False, va="center")
    ax.set_xlim(0, 960)
    ax.set_ylim(len(corridas) - 0.4, -1.1)
    ax.set_xlabel("segundos del mes")
    ax.grid(axis="y", visible=False)
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    manijas = [Patch(color=e.VERDE, label="publica el reentrenado del mes"),
               Patch(color=e.AMBAR, label="publica el reentrenado anterior (respaldo)"),
               Patch(color=e.NO_ADOPTADA, label="código anterior"),
               Line2D([], [], marker="v", color=e.AZUL, ls="none", ms=8, label="lista provisoria escrita"),
               Line2D([], [], marker="|", color=e.TINTA, ls="none", ms=11, mew=2,
                      label="fin del reentrenamiento"),
               Line2D([], [], marker="x", color=e.TINTA, ls="none", ms=8, mew=2,
                      label="el reloj corta el reentrenamiento")]
    ax.legend(handles=manijas, loc="upper center", bbox_to_anchor=(0.55, -0.13), ncol=3, fontsize=8.4)
    return fig


# ---------------------------------------------------------------- figura 12
def clientes_faltantes():
    tasas, esc = d.clientes_faltantes()
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(14, 5.4), gridspec_kw=dict(width_ratios=[1, 1.15]))
    fig.subplots_adjust(top=0.8, wspace=0.42, bottom=0.17)
    e.titulo_figura(fig, "Etapa 30: un cliente que falta no es una baja",
                    "un cliente que no aparece en m+1 o m+2 cuenta como baja · "
                    "escenario de 2019 en la Mac, 1 semilla, 4.500 envíos")
    # izquierda: tasa de positivos por mes (escala log)
    filas = [(str(m["mes"]), m["tasa_positivos"], e.LIMPIO) for m in tasas["meses"]]
    filas += [("201907–08\nfaltan 5 %", min(esc[0.05]["tasa_rota"]), e.ROTO),
              ("201907–08\nfaltan 25 %", min(esc[0.25]["tasa_rota"]), e.ROTO)]
    for k, (nombre, t, color) in enumerate(filas):
        ax.bar(k, t * 100, color=color, width=0.65, zorder=3)
        ax.text(k, t * 100 * 1.06, f"{t * 100:.2f}".replace(".", ","), ha="center", fontsize=7,
                family=e.MONO, va="bottom")
    ax.set_yscale("log")
    ax.set_ylim(0.5, 80)
    ax.set_yticks([0.5, 1, 2, 5, 10, 20, 50], ["0,5", "1", "2", "5", "10", "20", "50"])
    ax.set_xticks(range(len(filas)), [f[0] for f in filas], fontsize=7.6, rotation=90)
    for v, texto in ((1.76, "1,76 %: aviso"), (16.5, "16,5 %: el mes sale del reentrenamiento")):
        ax.axhline(v, color=e.AMBAR, lw=1.2, ls=(0, (4, 3)))
        ax.text(-0.4, v * 1.1, texto, color=e.AMBAR, fontsize=8, family=e.MONO, va="bottom")
    ax.set_ylabel("positivos (BAJA+1 y BAJA+2) sobre filas, %")
    ax.set_title("La tasa de bajas de cada mes del entrenamiento", fontsize=11)
    ax.grid(axis="x", visible=False)
    # derecha: ganancia en 201910 con cada modelo
    variantes = [("limpio", "clase verdadera", e.LIMPIO, "o"), ("roto", "con las bajas falsas", e.ROTO, "s"),
                 ("control", "sin los meses sospechosos", e.VERDE, "D")]
    for k, fr in enumerate((0.05, 0.25)):
        for clave, nombre, color, marca in variantes:
            v = esc[fr][clave]
            ax2.plot([v], [k], marker=marca, color=color, ms=10, ls="none", zorder=4,
                     label=nombre if k == 0 else None)
            ax2.text(v, k - 0.2, f"{v:.2f}".replace(".", ","), ha="center", fontsize=8, family=e.MONO)
        dif = esc[fr]["control"] - esc[fr]["roto"]
        ax2.text(300, k, f"sacar el mes:\n{dif:+.1f} M".replace(".", ",").replace("-", "−"),
                 va="center", fontsize=8.6, family=e.MONO, fontweight="bold",
                 color=e.VERDE if dif > 0 else e.ROTO)
    ax2.set_yticks([0, 1], ["faltan 5 % de\nlos clientes de 201909", "faltan 25 % de\nlos clientes de 201909"],
                   fontsize=9)
    ax2.set_ylim(1.6, -0.6)
    ax2.set_xlim(268, 314)
    ax2.set_xlabel("ganancia de 201910 con 4.500 envíos (M)")
    ax2.set_title("Qué conviene: entrenar igual o sacar el mes", fontsize=11)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.45, -0.15), ncol=3, fontsize=8.4)
    ax2.grid(axis="y", visible=False)
    return fig


def generar():
    e.aplicar()
    if d.hay_curvas_banco():
        e.guardar(curva_ganancia(), "03_curva_ganancia")
    else:
        print("  figuras/03_curva_ganancia.png: se conserva la versionada "
              "(faltan las corridas locales del banco en runs/)")
    e.guardar(ideas_por_etapa(), "04_ideas_por_etapa")
    e.guardar(escalera_guardia(), "05_meses_rotos_guardia")
    e.guardar(reloj_del_mes(), "06_reloj_del_mes")
    e.guardar(detector(), "08b_detector")
    e.guardar(seguimiento_2020(), "09_seguimiento_2020")
    e.guardar(demoras_etapa24(), "11_etapa24_demoras")
    e.guardar(clientes_faltantes(), "12_etapa30_clientes_faltantes")


if __name__ == "__main__":
    generar()
