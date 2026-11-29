CREATE TABLE ops.ingestions (
    month INTEGER PRIMARY KEY,
    attempt_id VARCHAR NOT NULL,
    input_sha256 VARCHAR NOT NULL,
    metadata_sha256 VARCHAR NOT NULL,
    schema_sha256 VARCHAR NOT NULL,
    code_version VARCHAR NOT NULL,
    config_version VARCHAR NOT NULL,
    rows BIGINT NOT NULL CHECK(rows > 0),
    ingested_at VARCHAR NOT NULL
);
