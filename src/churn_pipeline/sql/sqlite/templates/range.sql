CASE
    WHEN ($v0) IS NULL OR ($v1) IS NULL OR ($v2) IS NULL
      OR ($v3) IS NULL OR ($v4) IS NULL OR ($v5) IS NULL
    THEN NULL
    ELSE churn_f32(max($v0, $v1, $v2, $v3, $v4, $v5) - min($v0, $v1, $v2, $v3, $v4, $v5))
END
