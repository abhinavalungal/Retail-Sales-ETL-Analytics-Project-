-- Which 10 products bring in the most sales?
SELECT TOP 10 f.product_id, p.sub_category, SUM(f.sale_amount) AS sales
FROM fact_orders f
JOIN dim_product p ON p.product_id = f.product_id
GROUP BY f.product_id, p.sub_category
ORDER BY sales DESC, f.product_id;
