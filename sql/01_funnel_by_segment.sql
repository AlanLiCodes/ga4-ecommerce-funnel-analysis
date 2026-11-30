-- Session-level (loose) funnel, broken out by segment.
-- A session "reaches" a step if it fired that event at any point, regardless of order.
-- Output (long format): segment_type, segment_value, sessions, and session counts per step.
-- segment_type is one of: overall, device, channel, country.
-- channel = the user's first-touch acquisition medium (traffic_source.medium), not the session's source.

WITH events AS (
  SELECT
    user_pseudo_id,
    (SELECT value.int_value FROM UNNEST(event_params) WHERE key = 'ga_session_id') AS session_id,
    event_name,
    device.category AS device,
    traffic_source.medium AS channel,
    geo.country AS country
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
),
sessions AS (
  SELECT
    user_pseudo_id,
    session_id,
    ANY_VALUE(device) AS device,
    ANY_VALUE(channel) AS channel,
    ANY_VALUE(country) AS country,
    MAX(IF(event_name = 'view_item', 1, 0)) AS viewed_item,
    MAX(IF(event_name = 'add_to_cart', 1, 0)) AS added_to_cart,
    MAX(IF(event_name = 'begin_checkout', 1, 0)) AS began_checkout,
    MAX(IF(event_name = 'purchase', 1, 0)) AS purchased
  FROM events
  WHERE session_id IS NOT NULL
  GROUP BY user_pseudo_id, session_id
),
long AS (
  SELECT 'overall' AS segment_type, 'all' AS segment_value, * EXCEPT (device, channel, country) FROM sessions
  UNION ALL
  SELECT 'device', IFNULL(device, '(unknown)'), * EXCEPT (device, channel, country) FROM sessions
  UNION ALL
  SELECT 'channel', IFNULL(channel, '(unknown)'), * EXCEPT (device, channel, country) FROM sessions
  UNION ALL
  SELECT 'country', IFNULL(country, '(unknown)'), * EXCEPT (device, channel, country) FROM sessions
)
SELECT
  segment_type,
  segment_value,
  COUNT(*) AS sessions,
  SUM(viewed_item) AS view_item_sessions,
  SUM(added_to_cart) AS add_to_cart_sessions,
  SUM(began_checkout) AS begin_checkout_sessions,
  SUM(purchased) AS purchase_sessions
FROM long
GROUP BY segment_type, segment_value
ORDER BY segment_type, sessions DESC;
