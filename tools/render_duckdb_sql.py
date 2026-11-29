"""Generate initial DuckDB B0 SQL from the frozen plan and concrete projection."""

import hashlib
import json
from pathlib import Path


root = Path(__file__).resolve().parents[1]
folder = root / 'src/churn_pipeline/sql/duckdb'
plan = json.loads((root / 'config/features_b0.json').read_text(encoding='utf-8'))
source = root / 'src/churn_pipeline/sql/sqlite/features_b0.sql'
sql = source.read_text(encoding='utf-8')
columns = plan['raw_columns']
quoted = lambda value: '"' + value.replace('"', '""') + '"'
definitions = ',\n    '.join(quoted(column) + ' DOUBLE' for column in columns)
ddl = ('-- Raw values remain DOUBLE; float32 conversion happens in feature macros.\n'
       'CREATE TABLE core.clientes_mes (\n'
       '    foto_mes INTEGER NOT NULL CHECK(foto_mes % 100 BETWEEN 1 AND 12),\n'
       '    numero_de_cliente BIGINT NOT NULL CHECK(numero_de_cliente BETWEEN 0 AND 9000000000000),\n'
       f'    {definitions},\n'
       '    PRIMARY KEY(foto_mes, numero_de_cliente)\n);\n')
(folder / '002_clientes_mes.sql').write_text(ddl, encoding='utf-8', newline='\n')
projection = sql[sql.index('SELECT\n    c.numero_de_cliente'):].rstrip().removesuffix(';')
projection = projection.replace('churn_f32(', 'util.f32_v1(').replace('JOIN clientes_mes', 'JOIN core.clientes_mes')
periods = ['        CAST(p_month AS INTEGER) AS month_0']
for lag in range(1, 6):
    periods.append(f"        CAST(strftime(CAST(strptime(CAST(p_month AS VARCHAR), '%Y%m') AS DATE) - INTERVAL '{lag} month', '%Y%m') AS INTEGER) AS month_{lag}")
macro = (sql.splitlines()[0] + '\n-- SQLite projection source SHA256: '
         + hashlib.sha256(source.read_bytes()).hexdigest() + '\n'
         'CREATE MACRO features.b0_v1(p_month) AS TABLE (\n'
         'WITH periods AS (\n    SELECT\n' + ',\n'.join(periods) + '\n)\n'
         + projection + '\n);\n')
(folder / '004_features_b0_v1.sql').write_text(macro, encoding='utf-8', newline='\n')
print('DuckDB DDL and 634-column table macro generated')
