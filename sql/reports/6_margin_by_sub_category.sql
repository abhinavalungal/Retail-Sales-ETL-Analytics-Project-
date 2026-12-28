-- Where does the discount leave the least profit, and how many orders end up below cost?
SELECT p.sub_category, SUM(f.sale_amount) AS sales, SUM(f.profit) AS profit,
       CAST(100 * SUM(f.profit) / SUM(f.sale_amount) AS DECIMAL(9,1)) AS margin_pct,
       COUNT(*) AS orders,
       COUNT(CASE WHEN f.profit < 0 THEN 1 END) AS orders_below_cost
FROM fact_orders f
JOIN dim_product p ON p.product_id = f.product_id
GROUP BY p.sub_category
ORDER BY margin_pct, p.sub_category;
