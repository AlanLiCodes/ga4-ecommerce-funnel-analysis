# Optional: rebuild the dashboard in Looker Studio

`docs/index.html` is the self-contained dashboard (published with GitHub Pages). If you'd rather
have a live BI version, Looker Studio connects to BigQuery directly and is free.

## Data sources

In Looker Studio: **Create → Data source → BigQuery → Custom query**, choose your billing project,
and paste a query from `sql/`. Create one data source per chart:

| Data source | Query file |
|---|---|
| Funnel by segment | `sql/01_funnel_by_segment.sql` |
| Checkout steps | `sql/03_checkout_steps.sql` |
| Daily trends | `sql/04_daily_trends.sql` |
| Cohort retention | `sql/05_cohort_retention.sql` |
| Channel quality | `sql/06_channel_quality.sql` |
| Products | `sql/07_product_dropoff.sql` |

Turn on **data freshness = 12 hours** so viewers don't re-run the queries on every load.

## Calculated fields

- Session conversion: `SUM(purchase_sessions) / SUM(sessions)`
- Add-to-cart rate: `SUM(add_to_cart_sessions) / SUM(view_item_sessions)`
- Conversion (daily): `SUM(purchase_sessions) / SUM(sessions)`
- AOV: `SUM(revenue_usd) / SUM(transactions)`
- Revenue per user (channels): `SUM(revenue_usd) / SUM(users)`
- Week-1 retention (channels): `SUM(week_1_returners) / SUM(users)`
- Product cart rate: `SUM(add_to_carts) / SUM(views)`

## Layout

1. **KPI row** (scorecards from Daily trends): sessions, conversion, revenue, AOV.
2. **Funnel**: bar chart on Funnel by segment, filtered to `segment_type = overall`; add a drop-down
   control on `segment_value` with a second chart filtered to `segment_type = device`.
3. **Daily trends**: time series of revenue (bars) and conversion (line, right axis).
4. **Cohort heatmap**: pivot table with `cohort_week` rows, `weeks_since` columns, `retention_rate`
   metric, heatmap styling.
5. **Channel table**: table with conditional formatting on revenue per user and week-1 retention.
6. **Product scatter**: views (x, log) vs. product cart rate (y), filter `views >= 200`.
