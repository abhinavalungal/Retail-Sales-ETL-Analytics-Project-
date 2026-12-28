-- Move stg_orders into the star schema. Running the same file twice changes nothing.
SET NOCOUNT ON;

INSERT INTO dim_date (order_date, year, month, month_start)
SELECT DISTINCT order_date, YEAR(order_date), MONTH(order_date), DATEFROMPARTS(YEAR(order_date), MONTH(order_date), 1)
FROM stg_orders s
WHERE NOT EXISTS (SELECT 1 FROM dim_date d WHERE d.order_date = s.order_date);

MERGE dim_product AS t
USING (SELECT DISTINCT product_id, category, sub_category FROM stg_orders) AS s
ON t.product_id = s.product_id
WHEN MATCHED AND (t.category <> s.category OR t.sub_category <> s.sub_category)
    THEN UPDATE SET category = s.category, sub_category = s.sub_category
WHEN NOT MATCHED
    THEN INSERT (product_id, category, sub_category) VALUES (s.product_id, s.category, s.sub_category);

MERGE dim_location AS t
USING (SELECT DISTINCT postal_code, city, state, region FROM stg_orders) AS s
ON t.postal_code = s.postal_code AND t.city = s.city
WHEN MATCHED AND (t.state <> s.state OR t.region <> s.region)
    THEN UPDATE SET state = s.state, region = s.region
WHEN NOT MATCHED
    THEN INSERT (postal_code, city, state, region) VALUES (s.postal_code, s.city, s.state, s.region);

DECLARE @changes TABLE (action NVARCHAR(10));

MERGE fact_orders AS t
USING (
    SELECT s.*, l.location_key
    FROM stg_orders s
    JOIN dim_location l ON l.postal_code = s.postal_code AND l.city = s.city
) AS s
ON t.order_id = s.order_id
-- EXCEPT compares every column at once and treats two NULL ship modes as equal
WHEN MATCHED AND EXISTS (
    SELECT s.order_date, s.product_id, s.location_key, s.segment, s.ship_mode, s.quantity,
           s.list_price, s.discount_amount, s.sale_amount, s.cost_price, s.profit
    EXCEPT
    SELECT t.order_date, t.product_id, t.location_key, t.segment, t.ship_mode, t.quantity,
           t.list_price, t.discount_amount, t.sale_amount, t.cost_price, t.profit)
    THEN UPDATE SET
        order_date = s.order_date, product_id = s.product_id, location_key = s.location_key,
        segment = s.segment, ship_mode = s.ship_mode, quantity = s.quantity, list_price = s.list_price,
        discount_amount = s.discount_amount, sale_amount = s.sale_amount, cost_price = s.cost_price, profit = s.profit
WHEN NOT MATCHED
    THEN INSERT (order_id, order_date, product_id, location_key, segment, ship_mode, quantity,
                 list_price, discount_amount, sale_amount, cost_price, profit)
         VALUES (s.order_id, s.order_date, s.product_id, s.location_key, s.segment, s.ship_mode, s.quantity,
                 s.list_price, s.discount_amount, s.sale_amount, s.cost_price, s.profit)
OUTPUT $action INTO @changes;

-- An order that was set aside earlier and has now loaded is no longer a problem
DELETE r FROM rejected_orders r WHERE EXISTS (SELECT 1 FROM stg_orders s WHERE s.order_id = r.order_id);

-- Reconcile: every staged order must be in the fact table with the same amount, or the whole load is undone
IF EXISTS (SELECT order_id, sale_amount FROM stg_orders EXCEPT SELECT order_id, sale_amount FROM fact_orders)
    THROW 50001, 'fact_orders does not match the staged file', 1;

SELECT COUNT(CASE WHEN action = 'INSERT' THEN 1 END) AS inserted,
       COUNT(CASE WHEN action = 'UPDATE' THEN 1 END) AS updated
FROM @changes;
