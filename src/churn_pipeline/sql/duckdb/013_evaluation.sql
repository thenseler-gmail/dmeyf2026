CREATE TABLE core.delivery_campaigns (
    month INTEGER NOT NULL,
    strategy VARCHAR NOT NULL,
    campaign_id VARCHAR NOT NULL UNIQUE REFERENCES core.campaign_batches(campaign_id),
    is_official BOOLEAN NOT NULL,
    PRIMARY KEY(month,strategy)
);
CREATE TABLE core.feedback_batches (
    feedback_id VARCHAR PRIMARY KEY,
    month INTEGER NOT NULL,
    label_as_of INTEGER NOT NULL,
    labels_sha256 VARCHAR NOT NULL,
    source_json JSON NOT NULL,
    rows BIGINT NOT NULL CHECK(rows > 0),
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
);
CREATE TABLE core.feedback_labels (
    feedback_id VARCHAR NOT NULL REFERENCES core.feedback_batches(feedback_id),
    numero_de_cliente BIGINT NOT NULL,
    clase_ternaria VARCHAR NOT NULL CHECK(clase_ternaria IN ('BAJA+1','BAJA+2','CONTINUA')),
    PRIMARY KEY(feedback_id,numero_de_cliente)
);
CREATE SEQUENCE ops.evaluation_order START 1;
CREATE TABLE core.campaign_evaluations (
    evaluation_id VARCHAR PRIMARY KEY,
    evaluation_order BIGINT NOT NULL UNIQUE DEFAULT nextval('ops.evaluation_order'),
    campaign_id VARCHAR NOT NULL REFERENCES core.campaign_batches(campaign_id),
    feedback_id VARCHAR NOT NULL REFERENCES core.feedback_batches(feedback_id),
    economics_sha256 VARCHAR NOT NULL,
    economics_json JSON NOT NULL,
    rows BIGINT NOT NULL,
    positives BIGINT NOT NULL,
    negatives BIGINT NOT NULL,
    auc DOUBLE CHECK(auc IS NULL OR auc BETWEEN 0 AND 1),
    month_gain BIGINT NOT NULL,
    contacted_positives BIGINT NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT current_timestamp,
    UNIQUE(campaign_id,feedback_id,economics_sha256)
);
CREATE VIEW marts.campaign_performance AS
SELECT c.*,d.is_official,e.auc,e.month_gain,e.contacted_positives,e.positives,e.negatives,
       f.label_as_of,f.source_json AS feedback_source,e.economics_json,
       CASE WHEN e.evaluation_id IS NULL THEN 'PENDING_TARGET_T_PLUS_2'
            WHEN e.auc IS NULL THEN 'AVAILABLE_AUC_UNDEFINED_SINGLE_CLASS'
            ELSE 'AVAILABLE' END AS evaluation_status
FROM marts.campaign_summary c JOIN core.delivery_campaigns d USING(campaign_id)
LEFT JOIN LATERAL (
    SELECT * FROM core.campaign_evaluations ev WHERE ev.campaign_id=c.campaign_id
    ORDER BY ev.evaluation_order DESC LIMIT 1
) e ON true
LEFT JOIN core.feedback_batches f USING(feedback_id);
