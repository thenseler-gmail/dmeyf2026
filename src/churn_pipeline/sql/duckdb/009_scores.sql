-- Immutable model identities and complete per-month scoring batches.
CREATE TABLE core.model_releases (
    release_id VARCHAR PRIMARY KEY,
    strategy VARCHAR NOT NULL,
    manifest_sha256 VARCHAR NOT NULL,
    plan_sha256 VARCHAR NOT NULL,
    score_semantics VARCHAR NOT NULL,
    model_count INTEGER NOT NULL CHECK(model_count > 0)
);
CREATE TABLE core.score_batches (
    score_batch_id VARCHAR PRIMARY KEY,
    month INTEGER NOT NULL,
    strategy VARCHAR NOT NULL,
    release_id VARCHAR NOT NULL REFERENCES core.model_releases(release_id),
    source_sha256 VARCHAR NOT NULL,
    source_json JSON NOT NULL,
    artifact_sha256 VARCHAR NOT NULL,
    client_sha256 VARCHAR NOT NULL,
    rows BIGINT NOT NULL CHECK(rows > 0),
    code_version VARCHAR NOT NULL,
    stored_at TIMESTAMPTZ NOT NULL DEFAULT current_timestamp,
    UNIQUE(month,strategy,release_id)
);
CREATE TABLE core.scores (
    score_batch_id VARCHAR NOT NULL REFERENCES core.score_batches(score_batch_id),
    numero_de_cliente BIGINT NOT NULL CHECK(numero_de_cliente >= 0),
    score DOUBLE NOT NULL CHECK(isfinite(score) AND score BETWEEN 0 AND 1),
    PRIMARY KEY(score_batch_id,numero_de_cliente)
);
CREATE VIEW marts.scores AS
SELECT b.month,b.strategy,b.release_id,r.manifest_sha256,r.plan_sha256,
       r.score_semantics,b.score_batch_id,s.numero_de_cliente,s.score
FROM core.scores s JOIN core.score_batches b USING(score_batch_id)
JOIN core.model_releases r USING(release_id);
CREATE VIEW marts.score_summary AS
SELECT month,strategy,release_id,score_batch_id,count(*) AS clients,
       min(score) AS minimum,max(score) AS maximum,avg(score) AS mean
FROM marts.scores GROUP BY month,strategy,release_id,score_batch_id;
