CREATE TABLE core.campaign_batches (
    campaign_id VARCHAR PRIMARY KEY,
    score_batch_id VARCHAR NOT NULL REFERENCES core.score_batches(score_batch_id),
    policy_id VARCHAR NOT NULL,
    policy_sha256 VARCHAR NOT NULL,
    policy_json JSON NOT NULL,
    rows BIGINT NOT NULL CHECK(rows > 0),
    sends BIGINT NOT NULL CHECK(sends >= 0 AND sends <= rows),
    created_at TIMESTAMPTZ NOT NULL DEFAULT current_timestamp,
    UNIQUE(score_batch_id,policy_sha256)
);
CREATE TABLE core.campaign_decisions (
    campaign_id VARCHAR NOT NULL REFERENCES core.campaign_batches(campaign_id),
    numero_de_cliente BIGINT NOT NULL,
    probabilidad DOUBLE NOT NULL CHECK(isfinite(probabilidad) AND probabilidad BETWEEN 0 AND 1),
    enviar INTEGER NOT NULL CHECK(enviar IN (0,1)),
    score_rank BIGINT NOT NULL CHECK(score_rank > 0),
    PRIMARY KEY(campaign_id,numero_de_cliente)
);
CREATE VIEW marts.campaign_summary AS
SELECT s.month,s.strategy,s.release_id,c.campaign_id,c.score_batch_id,
       c.policy_id,c.policy_sha256,c.policy_json,c.rows AS clients,c.sends,
       min(d.probabilidad) AS minimum,max(d.probabilidad) AS maximum,
       avg(d.probabilidad) AS mean_score,
       avg(d.probabilidad) FILTER(WHERE d.enviar=1) AS mean_selected_score,
       r.score_semantics
FROM core.campaign_batches c JOIN core.score_batches s USING(score_batch_id)
JOIN core.model_releases r USING(release_id)
JOIN core.campaign_decisions d USING(campaign_id)
GROUP BY ALL;
