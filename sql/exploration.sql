-- Optional PostgreSQL exploration using the original retail.sales schema.

SELECT
    invoice,
    stock_code,
    quantity,
    unit_price,
    revenue
FROM retail.sales
ORDER BY sales_line_id
LIMIT 10;

SELECT
    COUNT(*) AS transaction_lines,
    ROUND(SUM(revenue), 2) AS net_revenue
FROM retail.sales;

SELECT
    DATE_TRUNC('month', invoice_date)::date AS month,
    ROUND(SUM(revenue), 2) AS net_revenue
FROM retail.sales
GROUP BY month
ORDER BY month;

WITH monthly AS (
    SELECT
        DATE_TRUNC('month', invoice_date)::date AS month,
        SUM(revenue) AS net_revenue
    FROM retail.sales
    GROUP BY month
),
comparison AS (
    SELECT
        month,
        net_revenue,
        LAG(net_revenue) OVER (
            ORDER BY month
        ) AS previous_month_revenue
    FROM monthly
)
SELECT
    month,
    ROUND(net_revenue, 2) AS net_revenue,
    ROUND(previous_month_revenue, 2) AS previous_month_revenue,
    CASE WHEN month + INTERVAL '1 month' - INTERVAL '1 day' <= (SELECT MAX(invoice_date)::date FROM retail.sales) THEN ROUND(
        100.0 * (net_revenue - previous_month_revenue)
        / NULLIF(previous_month_revenue, 0),
        2
    ) END AS growth_pct
FROM comparison
ORDER BY month;

SELECT
    country,
    COUNT(DISTINCT invoice)
        FILTER (WHERE NOT is_cancellation) AS purchase_orders,
    ROUND(SUM(revenue), 2) AS net_revenue
FROM retail.sales
GROUP BY country
ORDER BY net_revenue DESC
LIMIT 10;
