"""B0 table macro reader; shares summary and atomic CSV export with SQLite."""

from contextlib import contextmanager

from ..database import require_catalog
from ..ingestion.duckdb import read_duckdb_sql
from ..validation import SchemaError
from .plan import previous_month
from .reader import FeatureReader, HistoryMissing
from .validation import client_digest


class DuckDBFeatureReader(FeatureReader):
    def __init__(self,path,*,threads=None,memory_limit_gb=None,imputation_cache=None):
        super().__init__(path)
        if threads is not None and (type(threads) is not int or not 1<=threads<=64):
            raise ValueError('threads inválido')
        if memory_limit_gb is not None and (type(memory_limit_gb) is not int or not 1<=memory_limit_gb<=256):
            raise ValueError('memory_limit_gb inválido')
        self.threads,self.memory_limit_gb=threads,memory_limit_gb
        self.imputation_cache=imputation_cache

    @contextmanager
    def rows(self, month, plan, *, allow_missing_history=False):
        import duckdb

        previous_month(month, 0)
        paq = getattr(plan, 'recipe', None) == 'PAQ_MAIN'
        macro_file = '008_features_paq_main.sql' if paq else '004_features_b0_v1.sql'
        call_file = 'features_paq_call.sql' if paq else 'features_b0_call.sql'
        macro = read_duckdb_sql(macro_file)
        if not macro.startswith(f'-- plan_sha256: {plan.sha256}\n'):
            raise SchemaError('El plan no coincide con la receta SQL instalada; instalar otra receta explícitamente')
        db = duckdb.connect(str(self.path), read_only=True)
        db.execute('SET enable_progress_bar=false')
        try:
            if self.threads is not None: db.execute(f'SET threads={self.threads}')
            if self.memory_limit_gb is not None: db.execute(f"SET memory_limit='{self.memory_limit_gb}GB'")
            db.execute('BEGIN TRANSACTION')
            require_catalog(db)
            physical = db.execute(read_duckdb_sql('raw_schema.sql')).fetchall()
            if tuple(row[0] for row in physical[2:]) != plan.raw_columns:
                raise SchemaError('El plan no coincide con el esquema de datos cargado')
            required = [previous_month(month, lag) for lag in range(plan.max_lag + 1)]
            records = db.execute(read_duckdb_sql('feature_history.sql'), [month]).fetchall()
            months = {row[0]: row[1] for row in records}
            if month not in months:
                raise HistoryMissing('El mes actual no está cargado')
            missing = [past for past in required[1:] if past not in months]
            if missing and not allow_missing_history:
                raise HistoryMissing('Cargar primero los meses históricos: ' + ', '.join(map(str, missing)))
            count = db.execute(read_duckdb_sql('feature_count.sql'), [month]).fetchone()[0]
            if count < 1 or count != months[month]:
                raise ValueError('Conteo del mes no coincide con la ingesta')
            db.execute(read_duckdb_sql('client_ids.sql'), [month])
            def source_clients():
                while batch := db.fetchmany(2048):
                    yield from batch
            expected_clients = client_digest(source_clients())
            if self.imputation_cache is not None:
                cache=self.imputation_cache
                if not paq or cache['base_plan_sha256']!=plan.sha256:
                    raise SchemaError('Imputation plan mismatch')
                cache_path=str(cache['path']).replace("'","''")
                db.execute("ATTACH '"+cache_path+"' AS ridge_cache (READ_ONLY)")
                cached={r[0]:r[1:] for r in db.execute('SELECT month,rows,input_sha256 FROM ridge_cache.batches').fetchall()}
                for m,n,sha,schema in records:
                    if m in required and cached.get(m)!=(n,sha):
                        raise SchemaError('Imputation cache coverage/source mismatch')
                db.execute('CREATE TEMP VIEW _ridge_values AS SELECT * FROM ridge_cache.imputed_values')
                db.execute(read_duckdb_sql('features_paq_main_imputed.sql'))
                db.execute('SELECT * FROM paq_main_ridge_v1(?)',[month])
            else:
                db.execute(read_duckdb_sql(call_file), [month])
            if [column[0] for column in db.description] != ['numero_de_cliente', *plan.columns]:
                raise SchemaError('La macro instalada no devuelve las columnas esperadas')

            columns = [column[0] for column in db.description]
            def rows():
                while batch := db.fetchmany(2048):
                    yield from batch

            yield rows(), {'matrix_columns': columns, 'expected_client_sha256': expected_clients, 'rows': count, 'required_months': required,
                           'missing_history_months': missing,
                           'partial_history_allowed': allow_missing_history,
                           'input_treatment': ({'mode':'ridge','artifact_sha256':self.imputation_cache['artifact_sha256']} if self.imputation_cache else {'mode':'native_missing'}),
                           'source_ingestions': [dict(zip(('month', 'rows', 'input_sha256', 'schema_sha256'), row))
                                                 for row in records if row[0] in required]}
        finally:
            db.close()
