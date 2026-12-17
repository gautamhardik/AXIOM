-- Derived analytics tables, rebuilt from the raw tables by backend.db.loader.
--
-- fact_orders: exactly one row per order. Item, payment and review figures are
--              pre-aggregated per order, so joins never multiply rows.
-- fact_items:  exactly one row per order item, with the English category name and
--              seller location resolved.

DROP TABLE IF EXISTS fact_items;
DROP TABLE IF EXISTS fact_orders;

CREATE TABLE fact_orders AS
WITH items AS (
    SELECT order_id,
           COUNT(*)                  AS items,
           SUM(price)                AS revenue,
           SUM(freight_value)        AS freight,
           COUNT(DISTINCT seller_id) AS sellers
    FROM order_items GROUP BY order_id
),
pays AS (
    SELECT order_id, SUM(payment_value) AS payment_value, MAX(payment_installments) AS installments
    FROM order_payments GROUP BY order_id
),
revs AS (
    SELECT order_id, AVG(review_score) AS review_score
    FROM order_reviews WHERE review_score IS NOT NULL GROUP BY order_id
)
SELECT
    o.order_id,
    c.customer_unique_id,
    c.customer_state,
    c.customer_city,
    o.order_status                                   AS status,
    o.order_purchase_timestamp                       AS purchase_ts,
    substr(o.order_purchase_timestamp, 1, 10)        AS purchase_date,
    substr(o.order_purchase_timestamp, 1, 7)         AS purchase_month,
    o.order_delivered_customer_date                  AS delivered_ts,
    o.order_estimated_delivery_date                  AS estimated_ts,
    CASE WHEN o.order_delivered_customer_date IS NOT NULL
         THEN julianday(o.order_delivered_customer_date) - julianday(o.order_purchase_timestamp) END AS delivery_days,
    CASE WHEN o.order_delivered_customer_date IS NOT NULL AND o.order_estimated_delivery_date IS NOT NULL
         THEN julianday(date(o.order_delivered_customer_date)) - julianday(date(o.order_estimated_delivery_date)) END AS days_late,
    CASE WHEN o.order_delivered_customer_date IS NOT NULL AND o.order_estimated_delivery_date IS NOT NULL
         THEN (date(o.order_delivered_customer_date) > date(o.order_estimated_delivery_date)) END AS is_late,
    COALESCE(i.items, 0)            AS items,
    COALESCE(i.revenue, 0.0)        AS revenue,
    COALESCE(i.freight, 0.0)        AS freight,
    COALESCE(i.sellers, 0)          AS sellers,
    p.payment_value,
    p.installments,
    r.review_score
FROM orders o
LEFT JOIN customers c ON c.customer_id = o.customer_id
LEFT JOIN items i ON i.order_id = o.order_id
LEFT JOIN pays  p ON p.order_id = o.order_id
LEFT JOIN revs  r ON r.order_id = o.order_id;

CREATE UNIQUE INDEX idx_fact_orders_id ON fact_orders(order_id);
CREATE INDEX idx_fact_orders_status_date ON fact_orders(status, purchase_date);
CREATE INDEX idx_fact_orders_state ON fact_orders(customer_state);
CREATE INDEX idx_fact_orders_customer ON fact_orders(customer_unique_id);

CREATE TABLE fact_items AS
SELECT
    oi.order_id,
    oi.order_item_id,
    oi.product_id,
    COALESCE(t.product_category_name_english, p.product_category_name, 'uncategorized') AS category,
    oi.seller_id,
    s.seller_state,
    s.seller_city,
    oi.price,
    oi.freight_value AS freight
FROM order_items oi
LEFT JOIN products p ON p.product_id = oi.product_id
LEFT JOIN product_category_name_translation t ON t.product_category_name = p.product_category_name
LEFT JOIN sellers s ON s.seller_id = oi.seller_id;

CREATE INDEX idx_fact_items_order ON fact_items(order_id);
CREATE INDEX idx_fact_items_category ON fact_items(category, order_id);
CREATE INDEX idx_fact_items_seller ON fact_items(seller_id, order_id);

CREATE TABLE IF NOT EXISTS dataset_info (key TEXT PRIMARY KEY, value TEXT);
