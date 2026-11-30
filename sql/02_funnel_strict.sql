-- Strict (ordered) funnel vs loose funnel, by device.
-- Strict: each step must first occur AFTER the first occurrence of the previous step in the same session.
-- Also counts purchase sessions that skipped steps, which shows how much the loose funnel overstates
-- a clean path (or reveals tracking gaps in the obfuscated sample).

WITH events AS (
  SELECT
    user_pseudo_id,
    (SELECT value.int_value FROM UNNEST(event_params) WHERE key = 'ga_session_id') AS session_id,
    event_name,
    event_timestamp,
    device.category AS device
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
    AND event_name IN ('session_start', 'page_view', 'view_item', 'add_to_cart', 'begin_checkout', 'purchase')
),
sessions AS (
  SELECT
    user_pseudo_id,
    session_id,
    ANY_VALUE(device) AS device,
    MIN(IF(event_name = 'view_item', event_timestamp, NULL)) AS t_view,
    MIN(IF(event_name = 'add_to_cart', event_timestamp, NULL)) AS t_cart,
    MIN(IF(event_name = 'begin_checkout', event_timestamp, NULL)) AS t_checkout,
    MIN(IF(event_name = 'purchase', event_timestamp, NULL)) AS t_purchase
  FROM events
  WHERE session_id IS NOT NULL
  GROUP BY user_pseudo_id, session_id
),
flags AS (
  SELECT
    device,
    t_view IS NOT NULL AS loose_view,
    t_cart IS NOT NULL AS loose_cart,
    t_checkout IS NOT NULL AS loose_checkout,
    t_purchase IS NOT NULL AS loose_purchase,
    t_view IS NOT NULL AS strict_view,
    t_view IS NOT NULL AND t_cart >= t_view AS strict_cart,
    t_view IS NOT NULL AND t_cart >= t_view AND t_checkout >= t_cart AS strict_checkout,
    t_view IS NOT NULL AND t_cart >= t_view AND t_checkout >= t_cart AND t_purchase >= t_checkout AS strict_purchase,
    t_purchase IS NOT NULL AND (t_view IS NULL OR t_cart IS NULL OR t_checkout IS NULL) AS purchase_missing_step
  FROM sessions
),
by_device AS (
  SELECT 'all' AS device, * EXCEPT (device) FROM flags
  UNION ALL
  SELECT IFNULL(device, '(unknown)'), * EXCEPT (device) FROM flags
)
SELECT
  device,
  COUNT(*) AS sessions,
  COUNTIF(loose_view) AS loose_view_item,
  COUNTIF(loose_cart) AS loose_add_to_cart,
  COUNTIF(loose_checkout) AS loose_begin_checkout,
  COUNTIF(loose_purchase) AS loose_purchase,
  COUNTIF(strict_view) AS strict_view_item,
  COUNTIF(IFNULL(strict_cart, FALSE)) AS strict_add_to_cart,
  COUNTIF(IFNULL(strict_checkout, FALSE)) AS strict_begin_checkout,
  COUNTIF(IFNULL(strict_purchase, FALSE)) AS strict_purchase,
  COUNTIF(purchase_missing_step) AS purchases_missing_a_step
FROM by_device
GROUP BY device
ORDER BY sessions DESC;
