-- How does each month compare with the same month a year earlier?
WITH monthly AS (
    SELECT d.month_start, SUM(f.sale_amount) AS sales
    FROM fact_orders f
    JOIN dim_date d ON d.order_date = f.order_date
    GROUP BY d.month_start
)
SELECT m.month_start, m.sales, y.sales AS sales_year_before,
       CAST(100 * (m.sales - y.sales) / y.sales AS DECIMAL(9,1)) AS growth_pct
FROM monthly m
JOIN monthly y ON y.month_start = DATEADD(YEAR, -1, m.month_start)
ORDER BY m.month_start;
