-- Freeze each monthly decision before provisional and final campaigns.
CREATE TABLE core.send_policy_resolutions (
    month INTEGER NOT NULL,
    strategy VARCHAR NOT NULL,
    policy_sha256 VARCHAR NOT NULL,
    rows BIGINT NOT NULL CHECK(rows > 0),
    contact_limit BIGINT NOT NULL CHECK(contact_limit >= 0 AND contact_limit <= rows),
    decision_json JSON NOT NULL,
    PRIMARY KEY(month,strategy,policy_sha256)
);
