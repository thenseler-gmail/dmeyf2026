"""Extrae la curva de ganancia del banco de 2019 (figura 3 del informe) para dibujarla en TikZ.

Usa la función curvas_banco() de informe/scripts/datos.py, sin escribir nada fuera de presentacion/datos/.
Escribe presentacion/datos/curva_<escenario>_<mes>.dat: miles de envíos y ganancia acumulada en M, cada 100 envíos,
sin encabezado, como lo lee `plot file` de TikZ.
Necesita las corridas locales del banco de 2019 en runs/, que no se versionan.
Correr desde la raíz del repositorio, con el Python del pipeline:
    .venv/bin/python -I presentacion/herramientas/extraer_curvas.py
"""
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI.parent / "informe/scripts"))
import datos as d  # noqa: E402

curvas = d.curvas_banco()
salida = AQUI / "datos"
salida.mkdir(exist_ok=True)
for esc in ("limpio", "roto"):
    for mes, serie in curvas[esc]["tp_main_optuna27"].items():
        filas = []
        for n in range(0, min(len(serie), 12000) + 1, 100):
            filas.append(f"{n / 1000:.1f} {0.0 if n == 0 else serie[n - 1]:.3f}")
        (salida / f"curva_{esc}_{mes}.dat").write_text("\n".join(filas) + "\n", encoding="utf-8")
        mejor = int(serie[:12000].argmax()) + 1
        print(esc, mes, "a 4.500:", round(serie[4499], 2), "mejor corte:", mejor, round(serie[mejor - 1], 2))
