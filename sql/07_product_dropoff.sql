-- Product-level funnel: which items get looked at but not added, or added but not bought?
-- Counts item-level events from the items array. Revenue falls back to price * quantity
-- when item_revenue_in_usd is missing.

WITH item_events AS (
  SELECT
    e.event_name,
    i.item_id,
    i.item_name,
    i.item_category,
    i.quantity,
    COALESCE(i.item_revenue_in_usd, i.price_in_usd * i.quantity) AS item_revenue_usd
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*` AS e,
    UNNEST(e.items) AS i
  WHERE e._TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
    AND e.event_name IN ('view_item', 'add_to_cart', 'purchase')
    AND i.item_name IS NOT NULL
    AND i.item_name NOT IN ('(not set)', '<Other>')
)
SELECT
  item_name,
  ANY_VALUE(item_category) AS item_category,
  COUNTIF(event_name = 'view_item') AS views,
  COUNTIF(event_name = 'add_to_cart') AS add_to_carts,
  COUNTIF(event_name = 'purchase') AS purchase_events,
  SUM(IF(event_name = 'purchase', IFNULL(quantity, 0), 0)) AS units_sold,
  SUM(IF(event_name = 'purchase', IFNULL(item_revenue_usd, 0), 0)) AS revenue_usd
FROM item_events
GROUP BY item_name
ORDER BY views DESC;
