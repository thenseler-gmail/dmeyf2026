"""Etapa 30, paso 1: la tasa mensual de positivos (BAJA+1 y BAJA+2) de 2019, que fija el umbral.

La clase sale de la presencia del cliente en los dos meses siguientes, la misma regla que usa el
reentrenamiento (`refresh.labels`). Solo hasta 201908: su clase usa 201909 y 201910, el último mes
con clase. El umbral es 1,5 veces el máximo.

Desde dmeyf2026/ (o el worktree), con el .venv del repo:
  .venv/bin/python experimentos/30_clientes_faltantes/01_tasas_2019.py \
      --dataset ../dataset/competencia_02_crudo.csv
"""
import argparse
import json
from pathlib import Path

AQUI = Path(__file__).resolve().parent
FACTOR = 1.5


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--dataset', required=True, help='el CSV crudo de la competencia')
    ap.add_argument('--salida', default=str(AQUI / 'resultados' / 'tasas_2019.json'))
    a = ap.parse_args()
    import duckdb
    db = duckdb.connect()
    db.execute('''CREATE TABLE p AS SELECT DISTINCT foto_mes::INTEGER AS m, numero_de_cliente::BIGINT AS c
        FROM read_csv(?, header=true, types={'numero_de_cliente': 'BIGINT', 'foto_mes': 'INTEGER'})
        WHERE foto_mes BETWEEN 201901 AND 201910''', [a.dataset])
    filas = db.execute('''SELECT a.m, count(*),
            count(*) FILTER (WHERE b.c IS NULL),
            count(*) FILTER (WHERE b.c IS NOT NULL AND d.c IS NULL)
        FROM p a
        LEFT JOIN p b ON b.m = a.m + 1 AND b.c = a.c
        LEFT JOIN p d ON d.m = a.m + 2 AND d.c = a.c
        WHERE a.m <= 201908 GROUP BY a.m ORDER BY a.m''').fetchall()   # 201901..201908: m+2 no cambia de año
    meses = [dict(mes=m, filas=n, baja1=b1, baja2=b2, tasa_positivos=round((b1 + b2) / n, 6))
             for m, n, b1, b2 in filas]
    maximo = max(x['tasa_positivos'] for x in meses)
    salida = dict(regla='presencia en m+1 y m+2 (refresh.labels)', meses=meses, maximo=maximo,
                  factor=FACTOR, umbral=round(FACTOR * maximo, 4))
    Path(a.salida).parent.mkdir(parents=True, exist_ok=True)
    Path(a.salida).write_text(json.dumps(salida, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    for x in meses:
        print(x['mes'], f"{100 * x['tasa_positivos']:.2f} %")
    print('umbral', f"{100 * salida['umbral']:.2f} %")


if __name__ == '__main__':
    main()
