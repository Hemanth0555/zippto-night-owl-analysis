-- Tables: orders (clean delivered), store_nights, raw (orders.csv), assignment
-- name: Q1 | Delivered orders after cleaning (16 weeks)
SELECT COUNT(*) AS delivered_orders FROM orders;
-- name: Q2 | Net GMV by city since launch, ranked
SELECT RANK() OVER (ORDER BY SUM(gmv-refund) DESC) AS rnk, city, ROUND(SUM(gmv-refund),2) AS net_gmv FROM orders WHERE since_launch GROUP BY city ORDER BY rnk;
-- name: Q3 | Night share of orders since launch (%)
SELECT ROUND(100.0*AVG(is_night::INT),2) AS night_share_pct FROM orders WHERE since_launch;
-- name: Q4 | AOV (GMV) night vs day since launch
SELECT IF(is_night,'night','day') AS period, ROUND(AVG(gmv),2) AS aov FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- name: Q5 | On-time % night vs day since launch
SELECT IF(is_night,'night','day') AS period, ROUND(100.0*AVG(on_time::INT),2) AS on_time_pct FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- name: Q6 | Contribution margin per order night vs day since launch
WITH o AS (SELECT IF(is_night,'night','day') AS period, COUNT(*) AS n, SUM(net_revenue-rider_cost-packaging) AS before_store FROM orders WHERE since_launch GROUP BY 1),
s AS (SELECT SUM(cost) AS store_cost FROM store_nights)
SELECT period, ROUND((before_store - IF(period='night',store_cost,0))/n,2) AS cm_per_order FROM o, s ORDER BY period DESC;
-- name: Q7 | City with most negative CM per night order
WITH o AS (SELECT city, COUNT(*) AS n, SUM(net_revenue-rider_cost-packaging) AS before_store FROM orders WHERE since_launch AND is_night GROUP BY city),
s AS (SELECT city, SUM(cost) AS store_cost FROM store_nights GROUP BY city)
SELECT city, ROUND((before_store-store_cost)/n,2) AS cm_per_night_order FROM o JOIN s USING(city) ORDER BY 2;
-- name: Q8 | Night repeat rate (%)
WITH c AS (SELECT customer_id, COUNT(*) AS n FROM orders WHERE since_launch AND is_night GROUP BY 1)
SELECT ROUND(100.0*AVG((n>=2)::INT),2) AS night_repeat_pct, COUNT(*) AS night_customers FROM c;
-- name: Q9 | Refund rate (% of GMV) night vs day since launch
SELECT IF(is_night,'night','day') AS period, ROUND(100*SUM(refund)/SUM(gmv),3) AS refund_rate_pct FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- name: Q10 | Duplicate order rows removed
SELECT COUNT(*)-COUNT(DISTINCT order_id) AS duplicate_rows FROM raw;
-- name: Q11 | Raw rows stamped in UTC
SELECT COUNT(*) AS utc_rows FROM raw WHERE source_system='legacy_pos';
-- name: Q12 | Night orders per assigned user since launch, and lift
WITH u AS (SELECT a.customer_id, a.experiment_group, COUNT(o.order_id) AS n FROM assignment a
  LEFT JOIN orders o ON o.customer_id=a.customer_id AND o.is_night AND o.since_launch GROUP BY 1,2),
g AS (SELECT experiment_group, COUNT(*) AS users, AVG(n) AS per_user FROM u GROUP BY 1)
SELECT experiment_group, users, ROUND(per_user,4) AS night_orders_per_user,
  ROUND(100*(per_user/MAX(per_user) FILTER (WHERE experiment_group='control') OVER ()-1),2) AS lift_pct FROM g ORDER BY 1;
