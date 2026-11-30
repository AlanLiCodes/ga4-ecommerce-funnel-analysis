# Where is the Google Merchandise Store losing buyers?

A product analytics case study on three months of real GA4 e-commerce event data (Nov 2020 – Jan 2021)
from Google's public BigQuery sample. It covers the purchase funnel, device and checkout drop-off,
holiday seasonality, cohort retention, acquisition-channel quality and product-level leaks, and ends
in a prioritized set of recommendations for a product team.

**Stack:** BigQuery SQL · Python (pandas, SciPy, matplotlib, Plotly) · pytest

**Deliverables:** [findings report](reports/findings.md) · [one-page PM memo](reports/pm_memo.md) ·
[interactive dashboard](docs/index.html) (GitHub Pages)

## Key findings

<!-- FINDINGS:START -->
_Populated automatically from the query results by `make build`._
<!-- FINDINGS:END -->

## Business question

> Where in the shopping journey does the store lose the most potential buyers, and what should the
> product team fix first?

Broken into sub-questions, each answered by one query in [`sql/`](sql):

| # | Question | Query | Unit |
|---|---|---|---|
| 0 | How big is the dataset? | `00_dataset_overview.sql` | — |
| 1 | Where do sessions drop out of the funnel, and does it differ by device, channel or country? | `01_funnel_by_segment.sql` | session |
| 2 | How many shoppers actually take the path in order, rather than just firing each event? | `02_funnel_strict.sql` | session |
| 3 | Where inside checkout do started orders get abandoned? | `03_checkout_steps.sql` | session |
| 4 | How did traffic, conversion and revenue move through Black Friday and the holidays? | `04_daily_trends.sql` | day |
| 5 | Do new users come back? Are holiday cohorts different? | `05_cohort_retention.sql` | user × week |
| 6 | Which acquisition channels bring valuable users, not just many users? | `06_channel_quality.sql` | user |
| 7 | Which products get viewed but not carted, or carted but not bought? | `07_product_dropoff.sql` | item |

## Method notes

- **Sessions** are `user_pseudo_id` + the `ga_session_id` event parameter (GA4 has no session table).
- **Loose vs. strict funnel.** The loose funnel counts a session at a step if the event fired at all.
  The strict funnel also requires each step to happen after the previous one. The gap between them
  shows how much a loose funnel overstates the clean path.
- **Uncertainty.** Conversion rates carry 95% Wilson intervals, and the desktop vs. mobile gap is
  tested with a two-proportion z-test ([`src/stats.py`](src/stats.py)).
- **Cohorts** use first-touch week (`user_first_touch_timestamp`), so users who first visited before
  November aren't miscounted as new. The window's last partial week is dropped, and late cohorts are
  right-censored.
- **Channel quality** is measured per user on first-touch medium. It only includes users acquired at
  least 14 days before the window ends, so everyone has an observable week 1.
- **Cost control.** Every query filters `_TABLE_SUFFIX` to the dataset window, and `src/extract.py`
  dry-runs each query and caps bytes billed. The whole pipeline fits easily in the free BigQuery sandbox.

## Reproduce

You need a Google Cloud project. The free [BigQuery sandbox](https://cloud.google.com/bigquery/docs/sandbox)
works and doesn't need a credit card.

```bash
git clone https://github.com/AlanLiCodes/ga4-ecommerce-funnel-analysis.git
cd ga4-ecommerce-funnel-analysis
python -m venv .venv && source .venv/bin/activate
make install
make auth                                   # gcloud auth application-default login
make dry-run GCP_PROJECT=your-project-id    # check bytes scanned
make all     GCP_PROJECT=your-project-id    # query BigQuery, then build every output
```

`make all` writes the query results to `data/processed/` and figures to `reports/figures/`. It
regenerates `reports/findings.md`, `reports/pm_memo.md` and `docs/index.html`, and refreshes the
**Key findings** section above. Every number in the write-up comes from the data, so the text and
the data can't drift apart.

To publish the dashboard, go to **Settings → Pages**, deploy from branch `main`, folder `/docs`.
To build it in Looker Studio instead, see [`dashboard/looker_studio.md`](dashboard/looker_studio.md).

Tests run offline against synthetic tables with the same shape as the query outputs:

```bash
make test
```

## Project structure

```
sql/                  one BigQuery query per analysis question
src/
  extract.py          runs sql/ on BigQuery -> data/processed/*.csv (with dry-run + cost cap)
  analysis.py         funnels, device test, seasonality, retention, channels, products
  stats.py            Wilson intervals, two-proportion z-test
  figures.py          static charts for the report
  report.py           findings.md, pm_memo.md and the README findings block
  dashboard.py        interactive Plotly dashboard -> docs/index.html
  build.py            runs everything after extraction
data/processed/       query results (small aggregates)
reports/              findings, PM memo, figures
docs/                 dashboard (GitHub Pages)
dashboard/            Looker Studio build guide
tests/                unit + end-to-end tests on synthetic fixtures
```

## Caveats

- Google **obfuscated** this sample: some fields hold placeholders (`<Other>`, `(data deleted)`,
  NULL), and internal consistency is limited. Read relative patterns, not exact levels.
- `user_pseudo_id` identifies a browser or device, not a person.
- Three months that include Black Friday and the holidays aren't a typical quarter.
- The data is observational, so the recommendations are hypotheses to A/B test, not proven effects.

## Data

[`bigquery-public-data.ga4_obfuscated_sample_ecommerce`](https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset),
Google Merchandise Store, 2020-11-01 to 2021-01-31.
