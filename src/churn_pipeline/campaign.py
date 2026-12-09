"""Apply a versioned send policy, independently from model inference."""
import hashlib
import json
import os
from pathlib import Path
import re
import uuid

from .database import require_catalog
from .ingestion.duckdb import read_duckdb_sql
from .releases import canonical, digest


def load_policy(path):
    policy=json.loads(Path(path).read_text(encoding='utf-8'))
    validate_policy(policy)
    return policy


def validate_policy(policy):
    if (not isinstance(policy,dict) or
            not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,99}',policy.get('policy_id','')) or
            policy.get('kind') not in ('top_k','adaptive_percentage') or policy.get('tie_break')!='numero_de_cliente_asc' or
            policy.get('status')!='PROVISIONAL_FOR_END_TO_END_TRIAL' or
            not policy.get('source') or not policy.get('final_group_decision')):
        raise ValueError('Política de envíos inválida o no soportada')
    if policy['kind']=='top_k':
        if type(policy.get('contact_limit')) is not int or policy['contact_limit']<1:
            raise ValueError('Cupo fijo inválido')
    else:
        from .adaptive_send import validate_adaptive
        validate_adaptive(policy)


def policy_hash(policy):
    validate_policy(policy)
    return hashlib.sha256(canonical(policy).encode()).hexdigest()


class CampaignStore:
    def __init__(self,path): self.path=Path(path).resolve()

    def prepare_adaptive(self,month,strategy,policy):
        """Caller holds operation.lock; freeze before starting concurrent readers."""
        import duckdb
        from .adaptive_send import resolve
        with duckdb.connect(str(self.path)) as db:
            db.execute('BEGIN TRANSACTION'); require_catalog(db)
            rows=db.execute('SELECT count(*) FROM core.clientes_mes WHERE foto_mes=?',[month]).fetchone()[0]
            if not rows: raise ValueError('Mes actual sin población')
            decision=resolve(db,month,strategy,rows,policy,policy_hash(policy))
            db.execute('COMMIT')
            return decision

    def apply(self,score_batch_id,policy,output):
        """Caller holds operation.lock. Decisions commit together; CSV is retryable."""
        import duckdb
        policy_sha=policy_hash(policy)
        campaign_id=hashlib.sha256(canonical(dict(score_batch_id=score_batch_id,policy_sha256=policy_sha)).encode()).hexdigest()
        output=Path(output).resolve()
        if output==self.path or not self.path.is_file():
            raise ValueError('Inicializar BD y usar salida separada')
        temporary=output.with_name('.'+output.name+'.'+uuid.uuid4().hex+'.tmp')
        db=duckdb.connect(str(self.path))
        db.execute('SET enable_progress_bar=false')
        try:
            db.execute('BEGIN TRANSACTION'); require_catalog(db)
            batch=db.execute('SELECT b.month,b.strategy,b.release_id,b.rows,r.score_semantics FROM core.score_batches b JOIN core.model_releases r USING(release_id) WHERE score_batch_id=?',[score_batch_id]).fetchone()
            if batch is None: raise ValueError('Lote de scores no persistido')
            actual=db.execute('SELECT count(*) FROM core.scores WHERE score_batch_id=?',[score_batch_id]).fetchone()[0]
            if actual!=batch[3]: raise ValueError('Lote de scores incompleto')
            existing=db.execute('SELECT rows,sends,policy_json FROM core.campaign_batches WHERE campaign_id=?',[campaign_id]).fetchone()
            decision=None
            if policy['kind']=='adaptive_percentage':
                from .adaptive_send import resolve
                decision=resolve(db,batch[0],batch[1],actual,policy,policy_sha)
                limit=decision['contact_limit']
            else: limit=policy['contact_limit']
            sends=min(limit,actual)
            if existing:
                if existing!=(actual,sends,canonical(policy)): raise ValueError('Conflicto de política persistida')
                status='ALREADY_DECIDED'
            else:
                db.execute('INSERT INTO core.campaign_batches(campaign_id,score_batch_id,policy_id,policy_sha256,policy_json,rows,sends) VALUES(?,?,?,?,?,?,?)',
                    [campaign_id,score_batch_id,policy['policy_id'],policy_sha,canonical(policy),actual,sends])
                db.execute(read_duckdb_sql('apply_send_policy.sql'),[campaign_id,limit,score_batch_id])
                status='DECIDED'
            count,selected=db.execute('SELECT count(*),coalesce(sum(enviar),0) FROM core.campaign_decisions WHERE campaign_id=?',[campaign_id]).fetchone()
            mismatch=db.execute('''SELECT count(*) FROM core.campaign_decisions d
                JOIN (SELECT numero_de_cliente,score,row_number() OVER(ORDER BY score DESC,numero_de_cliente ASC) AS rank
                      FROM core.scores WHERE score_batch_id=?) s USING(numero_de_cliente)
                WHERE d.campaign_id=? AND (d.probabilidad<>s.score OR d.score_rank<>s.rank OR
                      d.enviar<>CASE WHEN s.rank<=? THEN 1 ELSE 0 END)''',
                [score_batch_id,campaign_id,limit]).fetchone()[0]
            if count!=actual or selected!=sends or mismatch: raise ValueError('Cobertura o decisiones inválidas')
            output.parent.mkdir(parents=True,exist_ok=True)
            query=db.sql('SELECT numero_de_cliente,probabilidad,enviar FROM core.campaign_decisions WHERE campaign_id=? ORDER BY numero_de_cliente',params=[campaign_id])
            query.write_csv(str(temporary),header=True)
            db.execute('COMMIT')
            os.replace(temporary,output)
            return dict(status=status,campaign_id=campaign_id,score_batch_id=score_batch_id,
                month=batch[0],strategy=batch[1],release_id=batch[2],rows=actual,sends=sends,
                policy=policy,policy_sha256=policy_sha,output=str(output),output_sha256=digest(output),
                score_semantics=batch[4],
                campaign_generated=True,production_approved=False,adaptive_decision=decision)
        except BaseException:
            try: db.execute('ROLLBACK')
            except duckdb.Error: pass
            raise
        finally:
            db.close(); temporary.unlink(missing_ok=True)
