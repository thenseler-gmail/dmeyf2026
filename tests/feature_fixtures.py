"""Fixtures sintéticas de BD para aislar el lector SQL de features."""

from contextlib import closing
import json
import sqlite3

from churn_pipeline.ingestion.sqlite import quoted


def create_feature_database(path, plan, rows):
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE ingestion_schema(id INTEGER PRIMARY KEY, columns_json TEXT)")
        db.execute("INSERT INTO ingestion_schema VALUES(1,?)", (json.dumps(plan.raw_columns),))
        db.execute("CREATE TABLE ingestions(month INTEGER PRIMARY KEY,rows INTEGER,input_sha256 TEXT,schema_sha256 TEXT)")
        definitions = ",".join(quoted(c) + " REAL" for c in plan.raw_columns)
        db.execute(f"CREATE TABLE clientes_mes(foto_mes INTEGER,numero_de_cliente INTEGER,{definitions},PRIMARY KEY(foto_mes,numero_de_cliente))")
        for month in sorted({row['foto_mes'] for row in rows}):
            count = sum(row['foto_mes'] == month for row in rows)
            db.execute("INSERT INTO ingestions VALUES(?,?,?,?)", (month, count, "synthetic-input", "synthetic-schema"))
        columns = ["foto_mes", "numero_de_cliente", *plan.raw_columns]
        sql = "INSERT INTO clientes_mes VALUES(" + ",".join("?" for _ in columns) + ")"
        db.executemany(sql, [tuple(row.get(column) for column in columns) for row in rows])
