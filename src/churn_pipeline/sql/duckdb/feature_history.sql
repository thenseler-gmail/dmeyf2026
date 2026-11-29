SELECT month, rows, input_sha256, schema_sha256 FROM ops.ingestions
WHERE month <= ? ORDER BY month;
