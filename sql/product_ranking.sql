-- Inputs: non-postage product_lines with revenue in thousandths of a pound,
-- and reviewed code_aliases derived from overlapping descriptions.
WITH canonical AS (
    SELECT COALESCE(a.canonical_code, l.stock_code) AS stock_code,
           l.description, l.quantity, l.revenue_mills
    FROM product_lines AS l
    LEFT JOIN code_aliases AS a ON a.stock_code = l.stock_code
), totals AS (
    SELECT stock_code, SUM(quantity) AS quantity, SUM(revenue_mills) AS revenue_mills
    FROM canonical
    GROUP BY stock_code
), names AS (
    SELECT stock_code, description,
           ROW_NUMBER() OVER (
               PARTITION BY stock_code ORDER BY COUNT(*) DESC, description ASC
           ) AS name_rank
    FROM canonical
    WHERE description <> ''
    GROUP BY stock_code, description
)
SELECT t.stock_code, COALESCE(n.description, '') AS description, t.quantity, t.revenue_mills
FROM totals AS t
LEFT JOIN names AS n ON n.stock_code = t.stock_code AND n.name_rank = 1
ORDER BY t.revenue_mills DESC, t.stock_code ASC;
