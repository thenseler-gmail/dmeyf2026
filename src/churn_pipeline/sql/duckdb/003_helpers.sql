-- Persistent SQL macro: round to float32, then promote to DOUBLE for deltas.
-- No connection-local Python UDF is required.
CREATE MACRO util.f32_v1(x) AS
    CASE
        WHEN x IS NULL THEN CAST(NULL AS DOUBLE)
        WHEN TRY_CAST(x AS DOUBLE) IS NULL OR NOT isfinite(TRY_CAST(x AS DOUBLE))
            THEN error('Non-finite feature before float32 conversion')
        WHEN TRY_CAST(x AS FLOAT) IS NULL OR NOT isfinite(TRY_CAST(x AS FLOAT))
            THEN error('Feature overflows float32')
        ELSE CAST(CAST(x AS FLOAT) AS DOUBLE)
    END;
