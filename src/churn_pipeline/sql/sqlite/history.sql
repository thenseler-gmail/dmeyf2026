SELECT month, rows, input_sha256, schema_sha256
FROM ingestions
WHERE month <= :month;
