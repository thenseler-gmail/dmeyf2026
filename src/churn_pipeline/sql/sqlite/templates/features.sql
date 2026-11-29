WITH periods AS (
    SELECT
        CAST(:month AS INTEGER) AS month_0,
        CAST(strftime('%Y%m', date(printf('%04d-%02d-01', CAST(:month / 100 AS INTEGER), :month % 100), '-1 month')) AS INTEGER) AS month_1,
        CAST(strftime('%Y%m', date(printf('%04d-%02d-01', CAST(:month / 100 AS INTEGER), :month % 100), '-2 month')) AS INTEGER) AS month_2,
        CAST(strftime('%Y%m', date(printf('%04d-%02d-01', CAST(:month / 100 AS INTEGER), :month % 100), '-3 month')) AS INTEGER) AS month_3,
        CAST(strftime('%Y%m', date(printf('%04d-%02d-01', CAST(:month / 100 AS INTEGER), :month % 100), '-4 month')) AS INTEGER) AS month_4,
        CAST(strftime('%Y%m', date(printf('%04d-%02d-01', CAST(:month / 100 AS INTEGER), :month % 100), '-5 month')) AS INTEGER) AS month_5
)
SELECT
    c.numero_de_cliente,
    $projections
FROM periods p
JOIN clientes_mes c ON c.foto_mes = p.month_0
$joins
ORDER BY c.numero_de_cliente;
