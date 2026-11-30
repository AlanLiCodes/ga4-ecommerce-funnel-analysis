-- Acquisition channel quality: volume vs. value.
-- Unit = user, keyed to first-touch medium (traffic_source.medium).
-- Only users whose first touch is in the window AND at least 14 days before the window ends are kept,
-- so every user has a full observable "week 1" (days 7-13 after first touch).

WITH events AS (
  SELECT
    user_pseudo_id,
    traffic_source.medium AS channel,
    DATE(TIMESTAMP_MICROS(user_first_touch_timestamp)) AS first_touch_date,
    PARSE_DATE('%Y%m%d', event_date) AS event_dt,
    event_name,
    ecommerce.purchase_revenue_in_usd AS purchase_revenue_usd
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
    AND user_first_touch_timestamp IS NOT NULL
),
users AS (
  SELECT
    user_pseudo_id,
    ANY_VALUE(channel) AS channel,
    MIN(first_touch_date) AS first_touch_date,
    MAX(IF(event_name = 'purchase', 1, 0)) AS purchased,
    SUM(IF(event_name = 'purchase', IFNULL(purchase_revenue_usd, 0), 0)) AS revenue_usd,
    MAX(IF(DATE_DIFF(event_dt, first_touch_date, DAY) BETWEEN 7 AND 13, 1, 0)) AS active_week_1
  FROM events
  GROUP BY user_pseudo_id
)
SELECT
  IFNULL(channel, '(unknown)') AS channel,
  COUNT(*) AS users,
  SUM(purchased) AS purchasers,
  SUM(revenue_usd) AS revenue_usd,
  SUM(active_week_1) AS week_1_returners
FROM users
WHERE first_touch_date BETWEEN DATE '2020-11-01' AND DATE '2021-01-17'
GROUP BY channel
ORDER BY users DESC;
