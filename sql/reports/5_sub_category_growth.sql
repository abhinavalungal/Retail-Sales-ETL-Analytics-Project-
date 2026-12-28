-- Which sub-categories grew most between the last two years in the data?
WITH yearly AS (
    SELECT p.sub_category, d.year, SUM(f.sale_amount) AS sales
    FROM fact_orders f
    JOIN dim_product p ON p.product_id = f.product_id
    JOIN dim_date d ON d.order_date = f.order_date
    GROUP BY p.sub_category, d.year
), latest AS (
    SELECT MAX(year) AS year FROM yearly
)
SELECT y.sub_category,
       SUM(CASE WHEN y.year = l.year - 1 THEN y.sales ELSE 0 END) AS sales_before,
       SUM(CASE WHEN y.year = l.year THEN y.sales ELSE 0 END) AS sales_latest,
       SUM(CASE WHEN y.year = l.year THEN y.sales WHEN y.year = l.year - 1 THEN -y.sales ELSE 0 END) AS growth
FROM yearly y
CROSS JOIN latest l
GROUP BY y.sub_category
ORDER BY growth DESC, y.sub_category;
