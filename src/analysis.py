"""Turn the extracted query results into analysis tables and headline metrics.

Everything here is pure pandas on the CSVs in data/processed/, so it runs offline and is testable.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from .config import CHECKOUT_STEPS, FUNNEL_STEPS
from .stats import ProportionTest, two_proportion_ztest, wilson_ci

REQUIRED = [
    "00_dataset_overview",
    "01_funnel_by_segment",
    "02_funnel_strict",
    "03_checkout_steps",
    "04_daily_trends",
    "05_cohort_retention",
    "06_channel_quality",
    "07_product_dropoff",
]

# Placeholder values the obfuscated sample uses; kept in tables but excluded from "best/worst" callouts.
PLACEHOLDERS = {"<Other>", "(data deleted)", "(not set)", "(unknown)", "(none)", ""}


def load(data_dir: Path) -> dict[str, pd.DataFrame]:
    missing = [name for name in REQUIRED if not (data_dir / f"{name}.csv").exists()]
    if missing:
        raise FileNotFoundError(
            f"Missing query results in {data_dir}: {', '.join(missing)}.\n"
            "Run `make extract` first (see README > Reproduce)."
        )
    return {name: pd.read_csv(data_dir / f"{name}.csv") for name in REQUIRED}


# ---------------------------------------------------------------- funnels

def funnel_steps(row: pd.Series, steps=FUNNEL_STEPS) -> pd.DataFrame:
    """One segment's funnel as a step table: count, % of first step, step-to-step rate, sessions lost."""
    counts = [float(row[col]) for col, _ in steps]
    out = pd.DataFrame({"step": [label for _, label in steps], "sessions": counts})
    out["pct_of_start"] = out["sessions"] / counts[0] if counts[0] else np.nan
    prev = out["sessions"].shift(1)
    out["step_rate"] = out["sessions"] / prev
    out["lost"] = prev - out["sessions"]
    return out


def segment_conversion(seg: pd.DataFrame, segment_type: str, min_share: float = 0.01) -> pd.DataFrame:
    """Session conversion (purchase sessions / sessions) per segment with 95% Wilson CIs."""
    df = seg[seg["segment_type"] == segment_type].copy()
    total = df["sessions"].sum()
    df = df[df["sessions"] >= min_share * total]
    df["conversion"] = df["purchase_sessions"] / df["sessions"]
    df["ci_low"], df["ci_high"] = wilson_ci(df["purchase_sessions"], df["sessions"])
    df["cart_rate"] = df["add_to_cart_sessions"] / df["view_item_sessions"].replace(0, np.nan)
    df["checkout_rate"] = df["begin_checkout_sessions"] / df["add_to_cart_sessions"].replace(0, np.nan)
    df["purchase_rate"] = df["purchase_sessions"] / df["begin_checkout_sessions"].replace(0, np.nan)
    df["share_of_sessions"] = df["sessions"] / total
    return df.sort_values("sessions", ascending=False).reset_index(drop=True)


def biggest_leak(funnel: pd.DataFrame) -> pd.Series:
    """Weakest transition once a shopper has shown purchase intent (from 'View item' onward).
    Session -> View item is reported separately because most sessions are browsing, not shopping."""
    intent = funnel.iloc[2:]  # transitions into Add to cart, Begin checkout, Purchase
    return intent.loc[intent["step_rate"].idxmin()]


def device_test(devices: pd.DataFrame) -> ProportionTest | None:
    """Desktop vs mobile session conversion (falls back to the two largest devices)."""
    d = devices.set_index("segment_value")
    pair = ["desktop", "mobile"] if {"desktop", "mobile"} <= set(d.index) else list(d.index[:2])
    if len(pair) < 2:
        return None
    a, b = d.loc[pair[0]], d.loc[pair[1]]
    test = two_proportion_ztest(a["purchase_sessions"], a["sessions"], b["purchase_sessions"], b["sessions"])
    test.labels = tuple(pair)
    return test


def strict_vs_loose(strict: pd.DataFrame, device: str = "all") -> pd.DataFrame:
    row = strict[strict["device"] == device].iloc[0]
    labels = ["View item", "Add to cart", "Begin checkout", "Purchase"]
    keys = ["view_item", "add_to_cart", "begin_checkout", "purchase"]
    out = pd.DataFrame({
        "step": labels,
        "loose": [row[f"loose_{k}"] for k in keys],
        "strict": [row[f"strict_{k}"] for k in keys],
    })
    out["strict_share"] = out["strict"] / out["loose"].replace(0, np.nan)
    out.attrs["sessions"] = row["sessions"]
    out.attrs["purchases_missing_a_step"] = row["purchases_missing_a_step"]
    return out


# ---------------------------------------------------------------- trends

def daily(trends: pd.DataFrame) -> pd.DataFrame:
    df = trends.copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date")
    df["conversion"] = df["purchase_sessions"] / df["sessions"]
    df["aov"] = df["revenue_usd"] / df["transactions"].replace(0, np.nan)
    for col in ["sessions", "conversion", "revenue_usd"]:
        df[f"{col}_7d"] = df[col].rolling(7, min_periods=1).mean()
    return df.reset_index(drop=True)


def monthly(daily_df: pd.DataFrame) -> pd.DataFrame:
    m = daily_df.groupby(daily_df["date"].dt.to_period("M")).agg(
        days=("date", "count"),
        sessions=("sessions", "sum"),
        purchase_sessions=("purchase_sessions", "sum"),
        transactions=("transactions", "sum"),
        revenue_usd=("revenue_usd", "sum"),
    )
    m["conversion"] = m["purchase_sessions"] / m["sessions"]
    m["aov"] = m["revenue_usd"] / m["transactions"].replace(0, np.nan)
    m["revenue_per_day"] = m["revenue_usd"] / m["days"]
    m.index = m.index.strftime("%b %Y")
    return m


# ---------------------------------------------------------------- retention

def retention_matrix(cohorts: pd.DataFrame) -> pd.DataFrame:
    df = cohorts.copy()
    df["cohort_week"] = pd.to_datetime(df["cohort_week"]).dt.strftime("%Y-%m-%d")
    return df.pivot(index="cohort_week", columns="weeks_since", values="retention_rate").sort_index()


def cohort_sizes(cohorts: pd.DataFrame) -> pd.Series:
    df = cohorts[cohorts["weeks_since"] == 0].copy()
    df["cohort_week"] = pd.to_datetime(df["cohort_week"]).dt.strftime("%Y-%m-%d")
    return df.set_index("cohort_week")["active_users"].sort_index()


def week_n_retention(cohorts: pd.DataFrame, n: int = 1) -> pd.DataFrame:
    """Week-n retention per cohort, only for cohorts observable at week n."""
    base = cohorts[cohorts["weeks_since"] == 0][["cohort_week", "active_users"]].rename(columns={"active_users": "size"})
    wk = cohorts[cohorts["weeks_since"] == n][["cohort_week", "active_users"]].rename(columns={"active_users": "retained"})
    out = base.merge(wk, on="cohort_week", how="inner")
    out["cohort_week"] = pd.to_datetime(out["cohort_week"])
    out["retention"] = out["retained"] / out["size"]
    out["month"] = out["cohort_week"].dt.strftime("%b %Y")
    return out.sort_values("cohort_week").reset_index(drop=True)


def retention_by_month(week1: pd.DataFrame) -> pd.DataFrame:
    g = week1.groupby("month", sort=False).agg(size=("size", "sum"), retained=("retained", "sum"))
    g["retention"] = g["retained"] / g["size"]
    g["ci_low"], g["ci_high"] = wilson_ci(g["retained"], g["size"])
    return g


# ---------------------------------------------------------------- channels & products

def channel_quality(ch: pd.DataFrame) -> pd.DataFrame:
    df = ch.copy()
    df["conversion"] = df["purchasers"] / df["users"]
    df["ci_low"], df["ci_high"] = wilson_ci(df["purchasers"], df["users"])
    df["revenue_per_user"] = df["revenue_usd"] / df["users"]
    df["week_1_retention"] = df["week_1_returners"] / df["users"]
    df["share_of_users"] = df["users"] / df["users"].sum()
    df["share_of_revenue"] = df["revenue_usd"] / df["revenue_usd"].sum() if df["revenue_usd"].sum() else np.nan
    df["is_placeholder"] = df["channel"].isin(PLACEHOLDERS)
    return df.sort_values("users", ascending=False).reset_index(drop=True)


def product_dropoff(prod: pd.DataFrame, min_views: int = 200, min_carts: int = 50) -> dict[str, pd.DataFrame]:
    df = prod.copy()
    df["cart_rate"] = df["add_to_carts"] / df["views"].replace(0, np.nan)
    df["purchase_per_cart"] = df["purchase_events"] / df["add_to_carts"].replace(0, np.nan)

    eligible = df[df["views"] >= min_views]
    if len(eligible) < 10:  # small data: relax threshold to the median item
        eligible = df[df["views"] >= df["views"].median()]
    median_cart = eligible["cart_rate"].median()
    popular = eligible[eligible["views"] >= eligible["views"].quantile(0.5)]
    browse_not_buy = popular.nsmallest(8, "cart_rate").copy()
    browse_not_buy["views_lost_vs_median"] = (median_cart - browse_not_buy["cart_rate"]) * browse_not_buy["views"]

    carted = df[df["add_to_carts"] >= min_carts]
    if len(carted) < 10:
        carted = df[df["add_to_carts"] >= df["add_to_carts"].median()]
    cart_not_buy = carted.nsmallest(8, "purchase_per_cart")

    return {
        "all": df.sort_values("views", ascending=False).reset_index(drop=True),
        "eligible": eligible,
        "median_cart_rate": median_cart,
        "browse_not_buy": browse_not_buy.reset_index(drop=True),
        "cart_not_buy": cart_not_buy.reset_index(drop=True),
        "top_revenue": df.nlargest(10, "revenue_usd").reset_index(drop=True),
    }


# ---------------------------------------------------------------- summary

@dataclass
class Summary:
    overview: pd.Series
    funnel: pd.DataFrame
    leak: pd.Series
    devices: pd.DataFrame
    device_funnels: dict[str, pd.DataFrame]
    device_test: ProportionTest | None
    channels_sessions: pd.DataFrame
    countries: pd.DataFrame
    strict: pd.DataFrame
    checkout: pd.DataFrame
    daily: pd.DataFrame
    monthly: pd.DataFrame
    retention: pd.DataFrame
    cohort_sizes: pd.Series
    week1: pd.DataFrame
    week1_by_month: pd.DataFrame
    channels: pd.DataFrame
    products: dict = field(default_factory=dict)


def summarize(data: dict[str, pd.DataFrame]) -> Summary:
    seg = data["01_funnel_by_segment"]
    overall_row = seg[seg["segment_type"] == "overall"].iloc[0]
    funnel = funnel_steps(overall_row)
    devices = segment_conversion(seg, "device")
    device_funnels = {r["segment_value"]: funnel_steps(r) for _, r in devices.iterrows()}

    checkout_row = data["03_checkout_steps"].query("device == 'all'").iloc[0]
    d = daily(data["04_daily_trends"])
    w1 = week_n_retention(data["05_cohort_retention"], 1)

    return Summary(
        overview=data["00_dataset_overview"].iloc[0],
        funnel=funnel,
        leak=biggest_leak(funnel),
        devices=devices,
        device_funnels=device_funnels,
        device_test=device_test(devices),
        channels_sessions=segment_conversion(seg, "channel"),
        countries=segment_conversion(seg, "country").head(10),
        strict=strict_vs_loose(data["02_funnel_strict"]),
        checkout=funnel_steps(checkout_row, CHECKOUT_STEPS),
        daily=d,
        monthly=monthly(d),
        retention=retention_matrix(data["05_cohort_retention"]),
        cohort_sizes=cohort_sizes(data["05_cohort_retention"]),
        week1=w1,
        week1_by_month=retention_by_month(w1),
        channels=channel_quality(data["06_channel_quality"]),
        products=product_dropoff(data["07_product_dropoff"]),
    )
