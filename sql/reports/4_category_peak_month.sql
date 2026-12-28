-- In which month did each category sell most?
WITH ranked AS (
    SELECT p.category, d.month_start, SUM(f.sale_amount) AS sales,
           ROW_NUMBER() OVER (PARTITION BY p.category ORDER BY SUM(f.sale_amount) DESC, d.month_start) AS position
    FROM fact_orders f
    JOIN dim_product p ON p.product_id = f.product_id
    JOIN dim_date d ON d.order_date = f.order_date
    GROUP BY p.category, d.month_start
)
SELECT category, month_start AS peak_month, sales
FROM ranked
WHERE position = 1
ORDER BY category;
