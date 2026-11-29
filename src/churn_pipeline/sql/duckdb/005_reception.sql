-- Explicit order replaces SQLite rowid. Gaps after rollback are harmless.
CREATE SEQUENCE ops.attempt_order START 1;
CREATE TABLE ops.attempts (
    attempt_id VARCHAR PRIMARY KEY,
    attempt_order BIGINT NOT NULL UNIQUE DEFAULT nextval('ops.attempt_order'),
    month INTEGER,
    status VARCHAR NOT NULL CHECK(status IN (
        'RECEIVING','RECEIVED','INGESTED','ALREADY_PUBLISHED','CONFLICT',
        'REJECTED','FAILED','RECONCILIATION_REQUIRED','PUBLISHED')),
    started_at VARCHAR NOT NULL,
    first_arrival_at VARCHAR NOT NULL,
    updated_at VARCHAR NOT NULL,
    previous_attempt_id VARCHAR,
    code_version VARCHAR NOT NULL,
    config_version VARCHAR NOT NULL,
    metadata_sha256 VARCHAR,
    sha256 VARCHAR,
    size_bytes BIGINT CHECK(size_bytes >= 0),
    original_path VARCHAR,
    input_path VARCHAR,
    error VARCHAR
);
CREATE INDEX attempts_month ON ops.attempts(month);
-- References to mutable attempts are checked by the transactional adapter.
CREATE TABLE ops.publications (
    month INTEGER PRIMARY KEY,
    attempt_id VARCHAR NOT NULL UNIQUE,
    sha256 VARCHAR NOT NULL,
    metadata_sha256 VARCHAR NOT NULL,
    first_arrival_at VARCHAR NOT NULL,
    published_at VARCHAR NOT NULL,
    reference VARCHAR NOT NULL
);
