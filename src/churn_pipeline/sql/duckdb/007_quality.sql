CREATE SEQUENCE ops.validation_order START 1;
CREATE TABLE ops.validation_runs (
    run_id VARCHAR PRIMARY KEY,
    run_order BIGINT NOT NULL UNIQUE DEFAULT nextval('ops.validation_order'),
    month INTEGER NOT NULL,
    node VARCHAR NOT NULL,
    attempt_id VARCHAR,
    contract_sha256 VARCHAR NOT NULL,
    code_version VARCHAR NOT NULL,
    status VARCHAR NOT NULL CHECK(status IN ('VALID','VALID_WITH_WARNINGS','INVALID','ERROR')),
    recorded_at VARCHAR NOT NULL,
    report_path VARCHAR,
    report_sha256 VARCHAR NOT NULL,
    report_json JSON NOT NULL
);
CREATE TABLE ops.validation_issues (
    run_id VARCHAR NOT NULL REFERENCES ops.validation_runs(run_id),
    issue_no INTEGER NOT NULL,
    code VARCHAR NOT NULL,
    severity VARCHAR NOT NULL CHECK(severity IN ('WARNING','ERROR')),
    column_name VARCHAR,
    occurrence_count BIGINT NOT NULL CHECK(occurrence_count > 0),
    PRIMARY KEY(run_id, issue_no)
);
CREATE VIEW marts.validation_runs_latest AS
SELECT * EXCLUDE (latest_order) FROM (
    SELECT *, row_number() OVER (
        PARTITION BY month,node,contract_sha256 ORDER BY run_order DESC
    ) AS latest_order FROM ops.validation_runs
) WHERE latest_order=1;
CREATE VIEW marts.validation_issues_latest AS
SELECT r.run_id,r.month,r.node,r.attempt_id,r.contract_sha256,r.code_version,
       r.status,r.recorded_at,i.code,i.severity,i.column_name,i.occurrence_count
FROM marts.validation_runs_latest r JOIN ops.validation_issues i USING(run_id);
