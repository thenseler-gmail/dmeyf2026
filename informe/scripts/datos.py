"""Lectura de los resultados del repositorio, solo lectura.

Cada número de las figuras sale de un archivo versionado del repositorio
(config/ y experimentos/NN_*/resultados/). Nada se escribe fuera de informe/figuras/.
Los controles (assert) cortan si un número no coincide con lo publicado en cada etapa.

La raíz del repositorio es la carpeta que contiene informe/. Para leer otra copia,
se define la variable de entorno INFORME_REPO.
"""
import json
import os
from pathlib import Path

INFORME = Path(__file__).resolve().parents[1]
REPO = Path(os.environ.get("INFORME_REPO", INFORME.parent)).resolve()
EXP = REPO / "experimentos"

# Fuentes de la figura 3: corridas locales del banco (runs/ no se versiona)
BANCO_26 = REPO / "runs/vm_c2-antiguedad-guardia/runs"
BASE_2019 = REPO / "runs/fuente_main/data/base_2019.parquet"


def hay_curvas_banco():
    """La figura 3 necesita las bases del banco de la etapa 26 y la clase de 2019."""
    bases = [BANCO_26 / c / "state/churn.duckdb"
             for c in ("banco_2019_limpio_antiguedad", "banco_2019_roto_antiguedad")]
    return BASE_2019.exists() and all(b.exists() for b in bases)

GANANCIA_BAJA2 = 1_072_500
COSTO_OTRO = 27_500
ENVIOS = 4_500


def leer(ruta):
    return json.loads((REPO / ruta).read_text(encoding="utf-8"))


def exploracion():
    return leer("config/exploracion.json")


def ensayo_2020():
    return leer("experimentos/15_ensayo_2020/resultados/ensayo.json")


def costo_meses_rotos():
    return leer("experimentos/05_costo_meses_rotos/resultados/costo_meses_rotos.json")


def ganancia_esperada(etapa):
    carpeta = {9: "09_reparar_ceros", 21: "21_familias_guardia", 26: "26_antiguedad_guardia",
               27: "27_modelo_roturas"}[etapa]
    return leer(f"experimentos/{carpeta}/resultados/ganancia_esperada.json")


def promedio(xs):
    xs = list(xs)
    return sum(xs) / len(xs)


def escalera_guardia():
    """Ganancia promedio por mes de la oficial en el banco, roto y limpio, etapa por etapa.

    Devuelve una lista de (rótulo, roto_M, limpio_M).
    """
    c05 = costo_meses_rotos()["estrategias"]["oficial"]["meses"]
    filas = [("Sin defensa\n(etapa 05)", promedio(m["rota_M"] for m in c05),
              promedio(m["limpia_M"] for m in c05))]
    claves = {9: "reparada_M", 21: "familias_M", 26: "limite_M"}
    rotulos = {9: "+ reparar ceros\n(etapa 09)", 21: "+ familias\n(etapa 21)",
               26: "+ antigüedad k=2\n(etapa 26)"}
    for etapa in (9, 21, 26):
        o = ganancia_esperada(etapa)["estrategias"]["oficial"]
        filas.append((rotulos[etapa], promedio(m[claves[etapa]] for m in o["rota"]["meses"]),
                      promedio(m[claves[etapa]] for m in o["limpia"]["meses"])))
    # Controles contra lo publicado en las etapas 05, 09, 21 y 26
    assert round(filas[1][1] - filas[0][1], 2) == 8.07, filas
    assert round(filas[2][1] - filas[1][1], 2) == 15.77, filas
    assert round(filas[3][1] - filas[2][1], 2) == 1.47, filas
    assert round(promedio(m["diferencia_M"] for m in c05), 2) == -34.83
    return filas


def ideas_con_dinero():
    """Las ideas de exploracion.json que tienen un número en M por mes."""
    ideas = [i for i in exploracion()["ideas"] if i.get("diferencia_M") is not None]
    esperado = {3: 8.07, 5: -34.83, 9: 6.33, 10: -1.93, 11: 0.0, 21: 11.46, 26: 1.1, 27: 0.55,
                13: -0.27, 17: -7.99, 18: -0.46, 19: -0.73}
    assert {i["etapa"]: i["diferencia_M"] for i in ideas} == esperado, ideas
    return ideas


def curvas_banco():
    """Ganancia acumulada por envío, del banco de la etapa 26 (201908–201910).

    Usa los puntajes guardados en las bases del banco y la clase de base_2019.parquet.
    Devuelve {escenario: {estrategia: {mes: array de ganancia acumulada en M}}}.
    """
    import duckdb
    import numpy as np

    con_clase = duckdb.connect()
    clase = con_clase.execute(
        f"select foto_mes, numero_de_cliente::BIGINT as c, clase_ternaria "
        f"from read_parquet('{BASE_2019}') where foto_mes in (201908, 201909, 201910)"
    ).fetchall()
    con_clase.close()
    es_baja2 = {(m, c): (k == "BAJA+2") for m, c, k in clase}

    salida = {}
    for escenario, carpeta in (("limpio", "banco_2019_limpio_antiguedad"),
                               ("roto", "banco_2019_roto_antiguedad")):
        con = duckdb.connect(str(BANCO_26 / carpeta / "state/churn.duckdb"), read_only=True)
        lotes = con.execute(
            "select score_batch_id, month, strategy from core.score_batches order by month, strategy"
        ).fetchall()
        salida[escenario] = {}
        for lote, mes, estrategia in lotes:
            filas = con.execute(
                "select numero_de_cliente::BIGINT, score from core.scores where score_batch_id = ? "
                "order by score desc, numero_de_cliente",
                [lote],
            ).fetchall()
            pagos = np.array([GANANCIA_BAJA2 if es_baja2.get((mes, c), False) else -COSTO_OTRO
                              for c, _ in filas], dtype=float)
            salida[escenario].setdefault(estrategia, {})[mes] = np.cumsum(pagos) / 1e6
        con.close()

    # Control: a 4.500 envíos tiene que dar lo publicado por el banco (etapa 26)
    publicado = {"roto": [201.85, 259.05, 295.35], "limpio": [211.75, 267.85, 304.15]}
    for esc, valores in publicado.items():
        for mes, v in zip((201908, 201909, 201910), valores):
            calc = salida[esc]["tp_main_optuna27"][mes][ENVIOS - 1]
            assert abs(calc - v) < 0.01, (esc, mes, calc, v)
    return salida


def tope_900():
    """Etapa 24: el 202007 sintético en la VM, sin demoras y con cuatro demoras forzadas.

    Devuelve una lista de corridas, en el orden de la tabla del informe.
    """
    peor = leer("experimentos/24_tope_900/resultados/peor_mes_vm.json")
    c = peor["corridas"]
    avisos = {"hoy": None, "nuevo": None}
    for clave, archivo in (("reentrenamiento", "reentrenamiento_vm"), ("armado", "armado_vm"),
                           ("quarto", "quarto_vm"), ("ingesta", "ingesta_vm")):
        avisos[clave] = leer(f"experimentos/24_tope_900/resultados/{archivo}.json")["espera"][0]
    nombres = {"hoy": "código anterior (tope fijo de 700 s)", "nuevo": "etapa 24, sin demoras",
               "reentrenamiento": "reentrenamiento demorado",
               "armado": "armado y comparación demorados", "quarto": "Quarto colgado",
               "ingesta": "ingesta demorada 300 s"}
    corridas = []
    for clave in ("hoy", "nuevo", "reentrenamiento", "armado", "quarto", "ingesta"):
        r = c[clave]
        corridas.append({
            "clave": clave, "nombre": nombres[clave], "segundos": r["segundos"],
            "origen": r["reentrenamiento"]["origen"],
            "reentrenamiento_termina_s": r["reentrenamiento"]["termina_en_s"],
            "reentrenamiento_cortado": r["reentrenamiento"]["error"] == "TimeoutError",
            "provisorio_s": r["provisorio_en_s"], "comparacion": r["comparacion"],
            "presentacion": r["presentacion"], "cierre_s": r["cierre_s"], "aviso": avisos[clave],
        })
    # Controles contra el resultado publicado de la etapa 24 (experimentos/24_tope_900/README.md)
    assert [x["segundos"] for x in corridas] == [626.9, 628.4, 827.2, 815.3, 890.9, 829.0], corridas
    assert round(c["nuevo"]["reentrenamiento"]["tope_s"], 1) == 771.7
    assert all(x["segundos"] <= 900 for x in corridas)
    return corridas


def clientes_faltantes():
    """Etapa 30: tasas de positivos de 2019 y el escenario de clientes faltantes (Mac, 1 semilla)."""
    tasas = leer("experimentos/30_clientes_faltantes/resultados/tasas_2019.json")
    esc = {}
    for fraccion, archivo in ((0.05, "escenario_2019"), (0.25, "escenario_2019_25")):
        r = leer(f"experimentos/30_clientes_faltantes/resultados/{archivo}.json")
        rotos = [m["positive_rate"] for m in r["control_clase_rota"] if m["month"] in (201907, 201908)]
        esc[fraccion] = {
            "limpio": r["variantes"]["limpio"]["ganancia_m"],
            "roto": r["variantes"]["roto"]["ganancia_m"],
            "control": r["variantes"]["control"]["ganancia_m"],
            "tasa_rota": rotos,
            "clientes_que_faltan": r["escenario"]["clientes_que_faltan"],
        }
    # Controles contra la etapa 30 (experimentos/30_clientes_faltantes/README.md) y exploracion.json
    assert tasas["umbral"] == 0.0176 and round(tasas["maximo"], 4) == 0.0117
    assert (esc[0.05]["limpio"], esc[0.05]["roto"], esc[0.05]["control"]) == (295.35, 290.95, 282.15)
    assert (esc[0.25]["limpio"], esc[0.25]["roto"], esc[0.25]["control"]) == (295.35, 274.45, 282.15)
    assert round(esc[0.05]["control"] - esc[0.05]["roto"], 1) == -8.8
    assert round(esc[0.25]["control"] - esc[0.25]["roto"], 1) == 7.7
    return tasas, esc
