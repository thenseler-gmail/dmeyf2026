"""DuckDB composition: SQL features -> scoring fixture -> persistence -> recovery."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import duckdb

from churn_pipeline.cli import main
from churn_pipeline.database import install_catalog
from churn_pipeline.features import load_plan


class ScoringPersistenceTests(unittest.TestCase):
    def test_cli_persists_then_recovers_without_loading_models(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); project=Path(__file__).resolve().parents[1]
            path=root/'state/churn.duckdb'
            install_catalog(path,code_revision='test')
            plan_path=project/'config/features_b0.json'; plan=load_plan(plan_path)
            fixture=json.loads((project/'tests/fixtures/features_b0_golden.json').read_text(encoding='utf-8'))
            rows=[r for r in fixture['input_rows'] if r['foto_mes'] in (201911,201912,202001)]
            with duckdb.connect(str(path)) as db:
                columns=list(rows[0]); quoted=','.join('"'+c+'"' for c in columns)
                db.executemany(f'INSERT INTO core.clientes_mes({quoted}) VALUES('+','.join('?' for _ in columns)+')',
                               [tuple(r[c] for c in columns) for r in rows])
                for month in (201911,201912,202001):
                    count=sum(r['foto_mes']==month for r in rows)
                    db.execute("INSERT INTO ops.ingestions VALUES (?,'test','input','meta','schema','code','config',?,'now')",[month,count])
            class FixturePredictor:
                plan_sha256=plan.sha256
                manifest_sha256='a'*64
                manifest=dict(release_id='synthetic-v1',strategy='synthetic',models=[{}],
                    target={'score_semantics':'weighted_binary_score_not_calibrated_baja2_probability'})
                def predict(self,values): return [0.25]*len(values)
            out,err=io.StringIO(),io.StringIO()
            with patch('churn_pipeline.cli.NativeEnsemble',return_value=FixturePredictor()),redirect_stdout(out),redirect_stderr(err):
                code=main(['puntuar','202001','--root',str(root),'--release','synthetic',
                           '--plan',str(plan_path),'--batch-size','2'])
            self.assertEqual(code,0,err.getvalue())
            report=json.loads(out.getvalue())
            self.assertEqual(report['persistence']['status'],'STORED')
            out,err=io.StringIO(),io.StringIO()
            with patch('churn_pipeline.cli.NativeEnsemble',side_effect=AssertionError('Must not load models')),redirect_stdout(out),redirect_stderr(err):
                code=main(['persistir-scores','--root',str(root),'--report',report['report_path']])
            self.assertEqual(code,0,err.getvalue())
            self.assertEqual(json.loads(out.getvalue())['status'],'ALREADY_STORED')
            with duckdb.connect(str(path),read_only=True) as db:
                self.assertEqual(db.execute('SELECT count(*) FROM core.score_batches').fetchone()[0],1)
                self.assertEqual(db.execute('SELECT count(*) FROM core.scores').fetchone()[0],3)
                self.assertEqual(db.execute("SELECT count(*) FROM ops.validation_runs WHERE node='07_PERSISTENCIA_SCORES'").fetchone()[0],2)
                self.assertEqual(db.execute('SELECT count(*) FROM ops.publications').fetchone()[0],0)


if __name__=='__main__': unittest.main()
