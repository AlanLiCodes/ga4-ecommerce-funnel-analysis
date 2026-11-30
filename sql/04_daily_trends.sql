-- Daily traffic, conversion and revenue. Used to look at holiday seasonality
-- (the window spans Black Friday, Cyber Monday, December holidays and January).

WITH events AS (
  SELECT
    PARSE_DATE('%Y%m%d', event_date) AS date,
    user_pseudo_id,
    (SELECT value.int_value FROM UNNEST(event_params) WHERE key = 'ga_session_id') AS session_id,
    event_name,
    ecommerce.transaction_id AS transaction_id,
    ecommerce.purchase_revenue_in_usd AS purchase_revenue_usd
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
)
SELECT
  date,
  COUNT(DISTINCT user_pseudo_id) AS users,
  COUNT(DISTINCT IF(session_id IS NOT NULL, CONCAT(user_pseudo_id, '-', CAST(session_id AS STRING)), NULL)) AS sessions,
  COUNT(DISTINCT IF(event_name = 'purchase' AND session_id IS NOT NULL,
                    CONCAT(user_pseudo_id, '-', CAST(session_id AS STRING)), NULL)) AS purchase_sessions,
  COUNT(DISTINCT IF(event_name = 'purchase', transaction_id, NULL)) AS transactions,
  SUM(IF(event_name = 'purchase', purchase_revenue_usd, 0)) AS revenue_usd
FROM events
GROUP BY date
ORDER BY date;
