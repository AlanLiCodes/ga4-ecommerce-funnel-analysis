-- Weekly acquisition-cohort retention.
-- Cohort = the week of the user's first touch (user_first_touch_timestamp), limited to users whose
-- first touch falls inside the window. Using first touch instead of "first seen in the export"
-- avoids counting returning pre-November users as new (left-censoring).
-- Weeks start on Sunday; 2020-11-01 is a Sunday. The final partial week (2021-01-31, one day) is dropped.
-- Note: cohorts near the end of the window can only be observed for a few weeks (right-censoring).

WITH activity AS (
  SELECT DISTINCT
    user_pseudo_id,
    DATE_TRUNC(DATE(TIMESTAMP_MICROS(user_first_touch_timestamp)), WEEK) AS cohort_week,
    DATE_TRUNC(PARSE_DATE('%Y%m%d', event_date), WEEK) AS activity_week
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210130'
    AND user_first_touch_timestamp IS NOT NULL
),
scoped AS (
  SELECT *
  FROM activity
  WHERE cohort_week BETWEEN DATE '2020-11-01' AND DATE '2021-01-24'
    AND activity_week >= cohort_week
),
counts AS (
  SELECT
    cohort_week,
    DATE_DIFF(activity_week, cohort_week, WEEK) AS weeks_since,
    COUNT(DISTINCT user_pseudo_id) AS active_users
  FROM scoped
  GROUP BY cohort_week, weeks_since
)
SELECT
  cohort_week,
  weeks_since,
  active_users,
  SAFE_DIVIDE(
    active_users,
    FIRST_VALUE(active_users) OVER (PARTITION BY cohort_week ORDER BY weeks_since)
  ) AS retention_rate
FROM counts
ORDER BY cohort_week, weeks_since;
