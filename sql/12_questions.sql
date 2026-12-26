-- Zippto Night Owl: All 12 Business Questions (SQLite / Standard SQL)

-- Q01: How many delivered orders are there after cleaning (all 16 weeks)?
SELECT COUNT(*) AS delivered_orders
FROM clean_delivered_orders;

-- Q02: What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.
SELECT
    city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_gmv), 2) AS refunded_gmv,
    ROUND(SUM(net_gmv), 2) AS net_gmv,
    RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank
FROM clean_delivered_orders
WHERE since_launch = 1
GROUP BY city
ORDER BY net_gmv DESC;

-- Q03: What share of orders since launch are night orders (%)?
SELECT
    COUNT(*) AS total_orders,
    SUM(is_night) AS night_orders,
    ROUND(100.0 * SUM(is_night) / COUNT(*), 2) AS night_share_pct
FROM clean_delivered_orders
WHERE since_launch = 1;

-- Q04: What is the average order value (GMV) of night orders and of day orders since launch?
SELECT
    day_part,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS aov_gmv
FROM clean_delivered_orders
WHERE since_launch = 1
GROUP BY day_part
ORDER BY day_part DESC;

-- Q05: What is the on-time % (delivered within promised minutes) for night and day orders since launch?
SELECT
    day_part,
    COUNT(*) AS orders,
    SUM(is_on_time) AS on_time_orders,
    ROUND(100.0 * SUM(is_on_time) / COUNT(*), 2) AS on_time_pct
FROM clean_delivered_orders
WHERE since_launch = 1
GROUP BY day_part
ORDER BY day_part DESC;

-- Q06: What is the contribution margin per order for night and day orders since launch?
WITH order_rollup AS (
    SELECT
        day_part,
        COUNT(*) AS orders,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost
    FROM clean_delivered_orders
    WHERE since_launch = 1
    GROUP BY day_part
),
store_cost AS (
    SELECT SUM(fixed_cost_inr) AS total_night_store_cost
    FROM night_store_nights
)
SELECT
    o.day_part,
    o.orders,
    ROUND(o.net_revenue / o.orders, 2) AS net_revenue_per_order,
    ROUND(o.rider_cost / o.orders, 2) AS rider_cost_per_order,
    ROUND(o.packaging_cost / o.orders, 2) AS packaging_cost_per_order,
    ROUND(CASE WHEN o.day_part = 'Night' THEN s.total_night_store_cost / o.orders ELSE 0.0 END, 2) AS night_store_cost_per_order,
    ROUND((o.net_revenue - o.rider_cost - o.packaging_cost -
           CASE WHEN o.day_part = 'Night' THEN s.total_night_store_cost ELSE 0.0 END) / o.orders, 2) AS contribution_margin_per_order
FROM order_rollup o
CROSS JOIN store_cost s
ORDER BY o.day_part DESC;

-- Q07: Which city has the most negative contribution margin per night order?
WITH city_orders AS (
    SELECT
        city,
        COUNT(*) AS night_orders,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost
    FROM clean_delivered_orders
    WHERE since_launch = 1 AND is_night = 1
    GROUP BY city
),
city_store_cost AS (
    SELECT city, SUM(fixed_cost_inr) AS night_store_cost
    FROM night_store_nights
    GROUP BY city
)
SELECT
    o.city,
    o.night_orders,
    ROUND((o.net_revenue - o.rider_cost - o.packaging_cost - s.night_store_cost) / o.night_orders, 2) AS cm_per_night_order,
    ROUND(o.net_revenue - o.rider_cost - o.packaging_cost - s.night_store_cost, 2) AS total_night_cm
FROM city_orders o
JOIN city_store_cost s ON o.city = s.city
ORDER BY cm_per_night_order ASC;

-- Q08: What is the night repeat rate: of customers with >=1 night order since launch, what % placed 2+?
WITH cust_night AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM clean_delivered_orders
    WHERE since_launch = 1 AND is_night = 1
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
    ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_repeat_rate_pct
FROM cust_night;

-- Q09: What is the refund rate (refunded GMV as % of GMV) for night and day orders since launch?
SELECT
    day_part,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_gmv), 2) AS refunded_gmv,
    ROUND(100.0 * SUM(refund_gmv) / SUM(gmv), 2) AS refund_rate_pct
FROM clean_delivered_orders
WHERE since_launch = 1
GROUP BY day_part
ORDER BY day_part DESC;

-- Q10: How many duplicate order rows did you remove?
SELECT
    COUNT(*) - COUNT(DISTINCT order_id || '|' || status) AS duplicate_rows_removed,
    (SELECT COUNT(*) FROM (SELECT * FROM raw_orders GROUP BY 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15 HAVING COUNT(*) > 1)) AS exact_dup_groups
FROM raw_orders;

-- Q11: How many raw rows have timestamps stamped in UTC?
SELECT
    COUNT(*) AS utc_raw_rows,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM raw_orders), 2) AS pct_of_raw_rows
FROM raw_orders
WHERE created_at LIKE '%Z' AND source_system = 'legacy_pos';

-- Q12: Experiment: night orders per assigned user in free_delivery vs control since launch, and % lift.
WITH night_by_user AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM clean_delivered_orders
    WHERE since_launch = 1 AND is_night = 1
    GROUP BY customer_id
),
user_level AS (
    SELECT
        e.customer_id,
        e.experiment_group,
        COALESCE(n.night_orders, 0) AS night_orders
    FROM experiment_assignment e
    LEFT JOIN night_by_user n ON e.customer_id = n.customer_id
),
agg AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        SUM(night_orders) AS total_night_orders,
        AVG(night_orders) AS night_orders_per_user
    FROM user_level
    GROUP BY experiment_group
)
SELECT
    experiment_group,
    assigned_users,
    total_night_orders,
    ROUND(night_orders_per_user, 4) AS night_orders_per_user,
    ROUND(100.0 * (
        MAX(CASE WHEN experiment_group = 'free_delivery' THEN night_orders_per_user END) OVER ()
        - MAX(CASE WHEN experiment_group = 'control' THEN night_orders_per_user END) OVER ()
    ) / MAX(CASE WHEN experiment_group = 'control' THEN night_orders_per_user END) OVER (), 2) AS lift_pct
FROM agg
ORDER BY experiment_group DESC;
