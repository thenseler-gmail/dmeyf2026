INSERT INTO core.campaign_decisions
SELECT ?,numero_de_cliente,score,CASE WHEN score_rank<=? THEN 1 ELSE 0 END,score_rank
FROM (
    SELECT numero_de_cliente,score,
           row_number() OVER(ORDER BY score DESC,numero_de_cliente ASC) AS score_rank
    FROM core.scores WHERE score_batch_id=?
);
