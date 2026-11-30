"""Synthetic fixtures shaped exactly like the BigQuery query outputs.

These are random test data only, used so the pipeline can be tested without GCP access.
They are never written to data/processed/.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest


def _funnel_counts(rng, sessions, rates):
    out = [sessions]
    for r in rates:
        out.append(int(rng.binomial(out[-1], r)))
    return out


@pytest.fixture
def synthetic_data_dir(tmp_path):
    rng = np.random.default_rng(7)
    d = tmp_path / "processed"
    d.mkdir()

    # 01 funnel by segment
    rows = []
    segs = {
        "device": {"desktop": (200_000, [0.30, 0.25, 0.45, 0.55]),
                   "mobile": (140_000, [0.28, 0.20, 0.38, 0.45]),
                   "tablet": (8_000, [0.27, 0.22, 0.40, 0.50])},
        "channel": {"organic": (120_000, [0.29, 0.23, 0.42, 0.52]), "(none)": (90_000, [0.30, 0.24, 0.43, 0.50]),
                    "referral": (60_000, [0.33, 0.27, 0.46, 0.55]), "cpc": (20_000, [0.25, 0.19, 0.40, 0.45]),
                    "<Other>": (50_000, [0.28, 0.22, 0.40, 0.50]), "(data deleted)": (8_000, [0.28, 0.22, 0.4, 0.5])},
        "country": {c: (int(rng.integers(3_000, 150_000)), [0.29, 0.23, 0.42, 0.5])
                    for c in ["United States", "India", "Canada", "United Kingdom", "France", "Germany",
                              "Spain", "Taiwan", "Japan", "China", "Turkey", "Singapore"]},
    }
    for st, values in segs.items():
        for name, (n, rates) in values.items():
            rows.append([st, name, *_funnel_counts(rng, n, rates)])
    dev = [r for r in rows if r[0] == "device"]
    rows.insert(0, ["overall", "all", *[sum(r[i] for r in dev) for i in range(2, 7)]])
    pd.DataFrame(rows, columns=["segment_type", "segment_value", "sessions", "view_item_sessions",
                                "add_to_cart_sessions", "begin_checkout_sessions", "purchase_sessions"]
                 ).to_csv(d / "01_funnel_by_segment.csv", index=False)

    # 00 overview
    overall = rows[0]
    pd.DataFrame([{
        "first_date": "2020-11-01", "last_date": "2021-01-31", "days": 92, "events": 4_295_584,
        "users": 270_000, "sessions": overall[2], "purchasers": 4_400, "transactions": 5_200,
        "revenue_usd": 362_000.0,
    }]).to_csv(d / "00_dataset_overview.csv", index=False)

    # 02 strict funnel
    strict = []
    for dev_name, r in [("all", overall)] + [(x[1], x) for x in dev]:
        loose = r[3:7]
        strict.append({"device": dev_name, "sessions": r[2],
                       "loose_view_item": loose[0], "loose_add_to_cart": loose[1],
                       "loose_begin_checkout": loose[2], "loose_purchase": loose[3],
                       "strict_view_item": loose[0], "strict_add_to_cart": int(loose[1] * 0.92),
                       "strict_begin_checkout": int(loose[2] * 0.8), "strict_purchase": int(loose[3] * 0.6),
                       "purchases_missing_a_step": int(loose[3] * 0.3)})
    pd.DataFrame(strict).to_csv(d / "02_funnel_strict.csv", index=False)

    # 03 checkout steps
    co = []
    for dev_name, r in [("all", overall)] + [(x[1], x) for x in dev]:
        c = _funnel_counts(rng, r[5], [0.7, 0.75])
        co.append({"device": dev_name, "begin_checkout_sessions": c[0], "add_shipping_info_sessions": c[1],
                   "add_payment_info_sessions": c[2], "purchase_sessions": min(r[6], c[2])})
    pd.DataFrame(co).to_csv(d / "03_checkout_steps.csv", index=False)

    # 04 daily trends
    dates = pd.date_range("2020-11-01", "2021-01-31")
    season = np.where(dates.month == 12, 1.5, np.where(dates.month == 1, 0.7, 1.0))
    sessions = (3_500 * season * rng.uniform(0.85, 1.15, len(dates))).astype(int)
    purchase_sessions = rng.binomial(sessions, 0.014 * season)
    tx = (purchase_sessions * 1.1).astype(int)
    pd.DataFrame({"date": dates.strftime("%Y-%m-%d"), "users": (sessions * 0.8).astype(int), "sessions": sessions,
                  "purchase_sessions": purchase_sessions, "transactions": tx,
                  "revenue_usd": tx * rng.uniform(55, 80, len(dates))}).to_csv(d / "04_daily_trends.csv", index=False)

    # 05 cohort retention
    weeks = pd.date_range("2020-11-01", "2021-01-24", freq="7D")
    last = pd.Timestamp("2021-01-24")
    coh = []
    for w in weeks:
        size = int(rng.integers(12_000, 25_000))
        max_k = (last - w).days // 7
        for k in range(max_k + 1):
            active = size if k == 0 else int(size * 0.05 * (0.75 ** (k - 1)) * rng.uniform(0.8, 1.2))
            coh.append({"cohort_week": w.strftime("%Y-%m-%d"), "weeks_since": k,
                        "active_users": active, "retention_rate": active / size})
    pd.DataFrame(coh).to_csv(d / "05_cohort_retention.csv", index=False)

    # 06 channel quality
    ch = []
    for name, users, conv, rpu in [("organic", 90_000, 0.015, 1.1), ("(none)", 60_000, 0.017, 1.3),
                                   ("referral", 40_000, 0.03, 2.4), ("cpc", 8_000, 0.012, 0.8),
                                   ("<Other>", 30_000, 0.016, 1.2), ("(data deleted)", 5_000, 0.015, 1.0)]:
        ch.append({"channel": name, "users": users, "purchasers": int(users * conv),
                   "revenue_usd": users * rpu, "week_1_returners": int(users * rng.uniform(0.03, 0.07))})
    pd.DataFrame(ch).to_csv(d / "06_channel_quality.csv", index=False)

    # 07 products
    items = []
    for i in range(300):
        views = int(rng.lognormal(6, 1.2))
        carts = int(rng.binomial(views, rng.uniform(0.05, 0.4)))
        purchases = int(rng.binomial(carts, rng.uniform(0.1, 0.6)))
        items.append({"item_name": f"Google Item {i:03d}", "item_category": rng.choice(["Apparel", "Bags", "Drinkware"]),
                      "views": views, "add_to_carts": carts, "purchase_events": purchases,
                      "units_sold": purchases + int(rng.integers(0, 3)), "revenue_usd": purchases * rng.uniform(5, 60)})
    pd.DataFrame(items).sort_values("views", ascending=False).to_csv(d / "07_product_dropoff.csv", index=False)
    return d
