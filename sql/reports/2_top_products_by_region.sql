-- Which 5 products sell most in each region?
WITH ranked AS (
    SELECT l.region, f.product_id, SUM(f.sale_amount) AS sales,
           ROW_NUMBER() OVER (PARTITION BY l.region ORDER BY SUM(f.sale_amount) DESC, f.product_id) AS position
    FROM fact_orders f
    JOIN dim_location l ON l.location_key = f.location_key
    GROUP BY l.region, f.product_id
)
SELECT region, position, product_id, sales
FROM ranked
WHERE position <= 5
ORDER BY region, position;
