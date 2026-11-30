-- Granular checkout funnel: begin_checkout -> add_shipping_info -> add_payment_info -> purchase.
-- Session-level (loose) counts, by device. Isolates where inside checkout buyers abandon.

WITH events AS (
  SELECT
    user_pseudo_id,
    (SELECT value.int_value FROM UNNEST(event_params) WHERE key = 'ga_session_id') AS session_id,
    event_name,
    device.category AS device
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
    AND event_name IN ('begin_checkout', 'add_shipping_info', 'add_payment_info', 'purchase')
),
sessions AS (
  SELECT
    user_pseudo_id,
    session_id,
    ANY_VALUE(device) AS device,
    MAX(IF(event_name = 'begin_checkout', 1, 0)) AS began_checkout,
    MAX(IF(event_name = 'add_shipping_info', 1, 0)) AS added_shipping,
    MAX(IF(event_name = 'add_payment_info', 1, 0)) AS added_payment,
    MAX(IF(event_name = 'purchase', 1, 0)) AS purchased
  FROM events
  WHERE session_id IS NOT NULL
  GROUP BY user_pseudo_id, session_id
),
by_device AS (
  SELECT 'all' AS device, * EXCEPT (device) FROM sessions
  UNION ALL
  SELECT IFNULL(device, '(unknown)'), * EXCEPT (device) FROM sessions
)
SELECT
  device,
  SUM(began_checkout) AS begin_checkout_sessions,
  SUM(added_shipping) AS add_shipping_info_sessions,
  SUM(added_payment) AS add_payment_info_sessions,
  SUM(purchased) AS purchase_sessions
FROM by_device
GROUP BY device
ORDER BY begin_checkout_sessions DESC;
