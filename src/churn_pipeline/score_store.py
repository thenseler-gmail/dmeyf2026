"""Atomic, immutable persistence of complete scoring artifacts in DuckDB.

Caller holds operation.lock. No campaign publication or inference occurs here.
"""
import csv
import hashlib
import json
from pathlib import Path
import re

from .database import require_catalog
from .features.validation import client_digest
from .reception.domain import parse_month
from .releases import canonical, digest


class ScoreConflict(ValueError):
    pass


def identity(summary):
    parse_month(f"{summary['month']}.csv")
    for name in ('manifest_sha256','plan_sha256','output_sha256'):
        if not re.fullmatch('[0-9a-f]{64}',summary[name]):
            raise ValueError('Hash de scoring inválido')
    for name in ('strategy','release_id'):
        if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,99}',summary[name]):
            raise ValueError('Identificador de scoring inválido')
    validation=summary['validation']
    verified = (validation.get('model_contract_status')=='VERIFIED' or
                (summary.get('comparison_only') is True and validation.get('model_contract_status')=='VERIFIED_ARTIFACTS_COMPARISON_ONLY'
                 and summary.get('score_semantics')=='opaque_binary_score_target_unverified'))
    if (validation.get('passed') is not True or validation.get('history_complete') is not True
            or not verified
            or validation.get('client_sha256')!=validation.get('expected_client_sha256')
            or type(summary['rows']) is not int or summary['rows']<1
            or validation.get('rows')!=summary['rows']
            or validation.get('expected_rows')!=summary['rows']
            or type(summary['model_count']) is not int or summary['model_count']<1
            or not isinstance(summary['score_semantics'],str) or not summary['score_semantics']
            or not isinstance(summary['code_version'],str) or not summary['code_version']):
        raise ValueError('Dictamen de scoring incompleto o no aprobado')
    sources=sorted(summary['source_ingestions'],key=lambda r:r['month'])
    months=[r['month'] for r in sources]
    if (not sources or len(months)!=len(set(months)) or summary['month'] not in months
            or any(type(m) is not int or m>summary['month'] for m in months)):
        raise ValueError('Fuentes de scoring inválidas')
    source_json=canonical(sources)
    source_sha=hashlib.sha256(source_json.encode()).hexdigest()
    logical={k:summary[k] for k in ('month','strategy','release_id','manifest_sha256','plan_sha256')}
    batch_id=hashlib.sha256(canonical(dict(logical,source_sha256=source_sha)).encode()).hexdigest()
    return batch_id,source_sha,source_json,sources


class ScoreStore:
    def __init__(self,path):
        self.path=Path(path).resolve()

    def persist(self,summary):
        try:
            return self._persist(summary)
        except (KeyError,TypeError,AttributeError) as error:
            raise ValueError('Reporte de scoring incompleto') from error

    def _persist(self,s):
        import duckdb

        batch_id,source_sha,source_json,sources=identity(s)
        artifact=Path(s['output']).resolve()
        if artifact==self.path or not self.path.is_file():
            raise ValueError('Inicializar la base y usar un artefacto separado')
        if digest(artifact)!=s['output_sha256']:
            raise ValueError('Artefacto de scores alterado')
        with artifact.open(encoding='utf-8',newline='') as handle:
            if next(csv.reader(handle),None)!=['numero_de_cliente','score']:
                raise ValueError('Cabecera de scores inválida')
        db=duckdb.connect(str(self.path))
        db.execute('SET enable_progress_bar=false')
        try:
            db.execute('BEGIN TRANSACTION')
            require_catalog(db)
            for record in sources:
                row=db.execute('SELECT rows,input_sha256,schema_sha256 FROM ops.ingestions WHERE month=?',
                               [record['month']]).fetchone()
                if row!=(record['rows'],record['input_sha256'],record['schema_sha256']):
                    raise ScoreConflict('Las ingestas fuente no coinciden con el scoring')
            release=(s['strategy'],s['manifest_sha256'],s['plan_sha256'],s['score_semantics'],s['model_count'])
            existing=db.execute('SELECT strategy,manifest_sha256,plan_sha256,score_semantics,model_count '
                                'FROM core.model_releases WHERE release_id=?',[s['release_id']]).fetchone()
            if existing and existing!=release:
                raise ScoreConflict('Release ya registrado con otro contrato')
            db.read_csv(str(artifact),header=True,columns={'numero_de_cliente':'VARCHAR','score':'VARCHAR'},
                        auto_detect=False,strict_mode=True).create_view('_score_csv')
            db.execute('CREATE TEMP TABLE staged_scores AS SELECT * FROM _score_csv')
            bad=db.execute("""SELECT count(*) FROM staged_scores
                WHERE numero_de_cliente IS NULL OR NOT regexp_full_match(numero_de_cliente,'0|[1-9][0-9]*')
                  OR try_cast(numero_de_cliente AS BIGINT) IS NULL
                  OR score IS NULL OR try_cast(score AS DOUBLE) IS NULL
                  OR NOT isfinite(try_cast(score AS DOUBLE))
                  OR try_cast(score AS DOUBLE) NOT BETWEEN 0 AND 1""").fetchone()[0]
            count,unique=db.execute('SELECT count(*),count(DISTINCT numero_de_cliente) FROM staged_scores').fetchone()
            if bad or count!=s['rows'] or unique!=count:
                raise ValueError('Valores, duplicados o cobertura de scores inválidos')
            missing=db.execute('''SELECT count(*) FROM (
                (SELECT cast(numero_de_cliente AS BIGINT) AS id FROM staged_scores
                 EXCEPT SELECT numero_de_cliente FROM core.clientes_mes WHERE foto_mes=?)
                UNION ALL
                (SELECT numero_de_cliente FROM core.clientes_mes WHERE foto_mes=?
                 EXCEPT SELECT cast(numero_de_cliente AS BIGINT) FROM staged_scores))''',
                [s['month'],s['month']]).fetchone()[0]
            db.execute('SELECT cast(numero_de_cliente AS BIGINT) FROM staged_scores ORDER BY 1')
            def client_rows():
                while batch := db.fetchmany(4096):
                    yield from batch
            clients=client_digest(client_rows())
            if missing or clients!=s['validation']['client_sha256']:
                raise ScoreConflict('Población de scores distinta de la ingesta')
            if digest(artifact)!=s['output_sha256']:
                raise ValueError('Artefacto cambiado durante la carga')
            previous=db.execute('SELECT score_batch_id,artifact_sha256,rows FROM core.score_batches '
                'WHERE month=? AND strategy=? AND release_id=?',
                [s['month'],s['strategy'],s['release_id']]).fetchone()
            if previous:
                if previous!=(batch_id,s['output_sha256'],count):
                    raise ScoreConflict('El mes/modelo ya tiene otro resultado; no se reemplaza')
                changed=db.execute('''SELECT count(*) FROM (
                    (SELECT cast(numero_de_cliente AS BIGINT),cast(score AS DOUBLE) FROM staged_scores
                     EXCEPT SELECT numero_de_cliente,score FROM core.scores WHERE score_batch_id=?)
                    UNION ALL
                    (SELECT numero_de_cliente,score FROM core.scores WHERE score_batch_id=?
                     EXCEPT SELECT cast(numero_de_cliente AS BIGINT),cast(score AS DOUBLE) FROM staged_scores))''',
                    [batch_id,batch_id]).fetchone()[0]
                if changed: raise ScoreConflict('Los scores persistidos no coinciden con el artefacto')
                status='ALREADY_STORED'
            else:
                if not existing:
                    db.execute('INSERT INTO core.model_releases VALUES (?,?,?,?,?,?)',[s['release_id'],*release])
                db.execute('''INSERT INTO core.score_batches
                    (score_batch_id,month,strategy,release_id,source_sha256,source_json,
                     artifact_sha256,client_sha256,rows,code_version) VALUES (?,?,?,?,?,?,?,?,?,?)''',
                    [batch_id,s['month'],s['strategy'],s['release_id'],source_sha,source_json,
                     s['output_sha256'],clients,count,s['code_version']])
                db.execute('INSERT INTO core.scores SELECT ?,cast(numero_de_cliente AS BIGINT),'
                           'cast(score AS DOUBLE) FROM staged_scores',[batch_id])
                status='STORED'
            db.execute('COMMIT')
        except BaseException:
            db.execute('ROLLBACK')
            raise
        finally:
            db.close()
        return dict(status=status,score_batch_id=batch_id,rows=count,month=s['month'],
                    strategy=s['strategy'],release_id=s['release_id'],campaign_generated=False)
