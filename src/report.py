"""Write the findings report, the one-page PM memo, and the README "Key findings" block.

All numbers are computed from data/processed/*.csv, so re-running the pipeline keeps the
write-up in sync with the data.
"""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from .analysis import Summary

START, END = "<!-- FINDINGS:START -->", "<!-- FINDINGS:END -->"


# ---------------------------------------------------------------- formatting helpers

def n(v) -> str:
    return f"{v:,.0f}"


def p(v, d: int = 1) -> str:
    return "n/a" if v is None or (isinstance(v, float) and np.isnan(v)) else f"{v:.{d}%}"


def usd(v, d: int = 0) -> str:
    return f"${v:,.{d}f}"


def fmt_p(v) -> str:
    return "p < 0.001" if v < 0.001 else f"p = {v:.3f}"


def table(df: pd.DataFrame, cols: dict[str, tuple[str, callable]]) -> str:
    """Render selected columns as a GitHub markdown table. cols = {column: (header, formatter)}."""
    headers = [h for h, _ in cols.values()]
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for _, row in df.iterrows():
        lines.append("| " + " | ".join(fmt(row[c]) for c, (_, fmt) in cols.items()) + " |")
    return "\n".join(lines)


# ---------------------------------------------------------------- derived facts

def facts(s: Summary) -> dict:
    o = s.overview
    f = s.funnel.set_index("step")
    sessions = f.loc["Session", "sessions"]
    view_rate = f.loc["View item", "pct_of_start"]

    named_channels = s.channels[(~s.channels["is_placeholder"]) & (s.channels["share_of_users"] >= 0.02)]
    best_channel = named_channels.loc[named_channels["revenue_per_user"].idxmax()] if len(named_channels) else None
    biggest_channel = named_channels.iloc[0] if len(named_channels) else None
    avg_rpu = s.channels["revenue_usd"].sum() / s.channels["users"].sum()

    checkout_inner = s.checkout.iloc[1:]
    weakest_checkout = checkout_inner.loc[checkout_inner["step_rate"].idxmin()]

    m = s.monthly
    peak_day = s.daily.loc[s.daily["revenue_usd"].idxmax()]
    w1m = s.week1_by_month
    w1_overall = s.week1["retained"].sum() / s.week1["size"].sum() if len(s.week1) else np.nan

    strict = s.strict.set_index("step")
    return {
        "sessions": sessions,
        "conversion": f.loc["Purchase", "pct_of_start"],
        "view_rate": view_rate,
        "no_view_sessions": sessions * (1 - view_rate),
        "leak": s.leak,
        "leak_lost": s.leak["lost"],
        "test": s.device_test,
        "strict_purchase_share": strict.loc["Purchase", "strict_share"],
        "missing_step_share": s.strict.attrs["purchases_missing_a_step"] / strict.loc["Purchase", "loose"]
        if strict.loc["Purchase", "loose"] else np.nan,
        "weakest_checkout": weakest_checkout,
        "best_month": m["revenue_per_day"].idxmax(),
        "worst_month": m["revenue_per_day"].idxmin(),
        "month_ratio": m["revenue_per_day"].max() / m["revenue_per_day"].min() if m["revenue_per_day"].min() else np.nan,
        "peak_day": peak_day,
        "w1_overall": w1_overall,
        "w1_first": (w1m.index[0], w1m.iloc[0]) if len(w1m) else None,
        "w1_last": (w1m.index[-1], w1m.iloc[-1]) if len(w1m) else None,
        "best_channel": best_channel,
        "biggest_channel": biggest_channel,
        "avg_rpu": avg_rpu,
        "aov": o["revenue_usd"] / o["transactions"] if o["transactions"] else np.nan,
    }


def device_sentence(t) -> str:
    if t is None:
        return "Not enough device segments to compare."
    a, b = t.labels
    verdict = "a statistically significant gap" if t.significant else "not a statistically significant gap"
    return (f"{a.title()} sessions convert at {p(t.rate_a, 2)} vs. {p(t.rate_b, 2)} on {b} "
            f"(difference {t.diff * 100:+.2f} pp, 95% CI {t.diff_ci[0] * 100:+.2f} to {t.diff_ci[1] * 100:+.2f} pp, "
            f"{fmt_p(t.p_value)}): {verdict}.")


def key_findings(s: Summary, F: dict) -> list[str]:
    leak = F["leak"]
    out = [
        f"**{p(F['conversion'], 2)} of sessions end in a purchase.** {p(1 - F['view_rate'], 0)} of sessions "
        f"never open a product page, so most traffic is browsing, not shopping.",
        f"**The weakest step after product discovery is “{leak['step']}”:** only {p(leak['step_rate'], 0)} of "
        f"sessions that reach the previous step continue, losing {n(F['leak_lost'])} sessions over the quarter.",
        f"**Device:** {device_sentence(F['test'])}",
        f"**Inside checkout, the biggest drop is at “{F['weakest_checkout']['step']}”** "
        f"({p(F['weakest_checkout']['step_rate'], 0)} of the previous step continue).",
        f"**Seasonality:** revenue per day was {F['month_ratio']:.1f}× higher in {F['best_month']} than in "
        f"{F['worst_month']}; the single biggest day was {F['peak_day']['date']:%b %d} "
        f"({usd(F['peak_day']['revenue_usd'])}).",
    ]
    if F["w1_first"] and F["w1_last"]:
        (m1, r1), (m2, r2) = F["w1_first"], F["w1_last"]
        out.append(f"**Retention:** {p(F['w1_overall'])} of new users come back in their second week "
                   f"({m1} cohorts: {p(r1['retention'])}; {m2} cohorts: {p(r2['retention'])}).")
    if F["best_channel"] is not None:
        b, big = F["best_channel"], F["biggest_channel"]
        out.append(f"**Channels:** “{b['channel']}” brings the most valuable users "
                   f"({usd(b['revenue_per_user'], 2)} revenue per user vs. {usd(F['avg_rpu'], 2)} overall), while the "
                   f"largest channel, “{big['channel']}” ({p(big['share_of_users'], 0)} of new users), earns "
                   f"{usd(big['revenue_per_user'], 2)} per user.")
    return out


def recommendations(s: Summary, F: dict) -> list[str]:
    leak, t = F["leak"], F["test"]
    recs = [
        f"**Fix the “{leak['step']}” step first.** It is the weakest high-intent transition "
        f"({p(leak['step_rate'], 0)} pass-through). Lifting it by 5 percentage points would recover roughly "
        f"{n(0.05 * (leak['sessions'] + leak['lost']))} sessions a quarter. Next step: session recordings and an A/B "
        f"test on that page (e.g., clearer pricing/shipping info, fewer distractions).",
    ]
    if t is not None and t.significant and t.diff > 0:
        recs.append(f"**Prioritize the {t.labels[1]} experience.** {t.labels[1].title()} converts "
                    f"{abs(t.relative_lift):.0%} lower than {t.labels[0]}; audit {t.labels[1]} cart and checkout "
                    f"(form length, payment options like wallets, page speed).")
    elif t is not None and t.significant and t.diff < 0:
        recs.append(f"**Study why {t.labels[1]} outperforms {t.labels[0]}** and carry what works across.")
    wc = F["weakest_checkout"]
    recs.append(f"**Simplify checkout at “{wc['step']}”.** Only {p(wc['step_rate'], 0)} continue; test guest "
                "checkout, address autofill, showing shipping costs earlier, and express payment.")
    if F["best_channel"] is not None:
        b = F["best_channel"]
        recs.append(f"**Shift acquisition spend toward “{b['channel']}”** (highest revenue per user among "
                    "sizeable channels) and audit the cost per user of high-volume, low-value channels.")
    browse = s.products["browse_not_buy"]
    if len(browse):
        names = ", ".join(f"“{x}”" for x in browse["item_name"].head(3))
        recs.append(f"**Review the product pages of popular items that rarely get carted** ({names}): check price, "
                    "imagery, size/stock availability and reviews.")
    if F["w1_first"] and F["w1_last"] and F["w1_last"][1]["retention"] < F["w1_first"][1]["retention"]:
        recs.append("**Plan a post-holiday re-engagement campaign.** Later cohorts return less often than earlier "
                    "ones, consistent with one-time gift shoppers; email or remarketing could recover some.")
    return recs


# ---------------------------------------------------------------- documents

def findings_md(s: Summary, F: dict) -> str:
    o = s.overview
    fig = "figures"
    lines = [
        "# Findings: Google Merchandise Store funnel analysis",
        "",
        f"_Generated by `make build` on {date.today():%Y-%m-%d} from `data/processed/`. Do not edit by hand; "
        "edit `src/report.py` instead._",
        "",
        "**Business question:** Where is the store losing buyers, and what should the product team fix first?",
        "",
        "## Key findings",
        "",
        *[f"{i}. {x}" for i, x in enumerate(key_findings(s, F), 1)],
        "",
        "## 1. Dataset",
        "",
        f"- Window: {o['first_date']} to {o['last_date']} ({n(o['days'])} days)",
        f"- {n(o['events'])} events · {n(o['users'])} users · {n(o['sessions'])} sessions",
        f"- {n(o['purchasers'])} purchasers · {n(o['transactions'])} transactions · {usd(o['revenue_usd'])} revenue "
        f"· AOV {usd(F['aov'], 2)}",
        "",
        "## 2. Purchase funnel",
        "",
        f"![Funnel]({fig}/01_funnel_overall.png)",
        "",
        table(s.funnel, {
            "step": ("Step", str), "sessions": ("Sessions", n), "pct_of_start": ("% of sessions", p),
            "step_rate": ("From previous step", lambda v: "" if np.isnan(v) else p(v)),
            "lost": ("Lost at this step", lambda v: "" if np.isnan(v) else n(v)),
        }),
        "",
        f"{n(F['no_view_sessions'])} sessions ({p(1 - F['view_rate'], 0)}) never view a product. That is a "
        "merchandising/landing-page question rather than a checkout one, so it is reported separately from the "
        "high-intent steps below.",
        "",
        "## 3. Device",
        "",
        f"![Device funnel]({fig}/02_funnel_by_device.png)",
        "",
        table(s.devices, {
            "segment_value": ("Device", str), "sessions": ("Sessions", n), "share_of_sessions": ("Share", p),
            "cart_rate": ("View→Cart", p), "checkout_rate": ("Cart→Checkout", p),
            "purchase_rate": ("Checkout→Purchase", p), "conversion": ("Session conv.", lambda v: p(v, 2)),
            "ci_low": ("95% CI low", lambda v: p(v, 2)), "ci_high": ("95% CI high", lambda v: p(v, 2)),
        }),
        "",
        device_sentence(F["test"]),
        "",
        "## 4. Strict vs. loose funnel",
        "",
        f"![Strict vs loose]({fig}/03_strict_vs_loose.png)",
        "",
        table(s.strict, {"step": ("Step", str), "loose": ("Loose", n), "strict": ("Strict (ordered)", n),
                         "strict_share": ("Strict / loose", p)}),
        "",
        f"{p(F['strict_purchase_share'], 0)} of purchasing sessions follow the clean view → cart → checkout → "
        f"purchase order, and {p(F['missing_step_share'], 0)} of purchasing sessions are missing at least one step "
        "entirely. Some of this is real behaviour (buying from a cart saved in an earlier session), and some is "
        "tracking noise in the obfuscated sample. Either way, a loose funnel overstates how many shoppers take "
        "the “standard” path, so the step-to-step rates above should be read as upper bounds on a clean path.",
        "",
        "## 5. Inside checkout",
        "",
        f"![Checkout]({fig}/04_checkout_steps.png)",
        "",
        table(s.checkout, {"step": ("Step", str), "sessions": ("Sessions", n),
                           "pct_of_start": ("% of checkout starts", p),
                           "step_rate": ("From previous step", lambda v: "" if np.isnan(v) else p(v))}),
        "",
        "## 6. Seasonality",
        "",
        f"![Daily trends]({fig}/05_daily_trends.png)",
        "",
        table(s.monthly.reset_index(names="month"), {
            "month": ("Month", str), "sessions": ("Sessions", n), "conversion": ("Conversion", lambda v: p(v, 2)),
            "transactions": ("Transactions", n), "revenue_usd": ("Revenue", usd), "aov": ("AOV", lambda v: usd(v, 2)),
            "revenue_per_day": ("Revenue / day", usd),
        }),
        "",
        "## 7. Retention",
        "",
        f"![Cohorts]({fig}/06_cohort_retention.png)",
        "",
        table(s.week1_by_month.reset_index(names="month"), {
            "month": ("Cohort month", str), "size": ("New users", n), "retained": ("Active in week 1", n),
            "retention": ("Week-1 retention", p), "ci_low": ("95% CI low", p), "ci_high": ("95% CI high", p),
        }),
        "",
        "Cohorts are defined by first-touch week, so users who first visited before November are excluded. "
        "Later cohorts can only be observed for a few weeks (the right edge of the heatmap).",
        "",
        "## 8. Acquisition channels",
        "",
        f"![Channels]({fig}/07_channel_quality.png)",
        "",
        table(s.channels, {
            "channel": ("Channel (first-touch medium)", str), "users": ("New users", n),
            "share_of_users": ("Share of users", p), "conversion": ("User conv.", lambda v: p(v, 2)),
            "revenue_per_user": ("Revenue / user", lambda v: usd(v, 2)),
            "share_of_revenue": ("Share of revenue", p), "week_1_retention": ("Week-1 retention", p),
        }),
        "",
        "`<Other>` and `(data deleted)` are obfuscation placeholders in the public sample, not real channels.",
        "",
        "## 9. Products",
        "",
        f"![Products]({fig}/08_product_dropoff.png)",
        "",
        f"**Popular but rarely added to cart** (median add-to-cart rate across eligible items: "
        f"{p(s.products['median_cart_rate'])}):",
        "",
        table(s.products["browse_not_buy"], {
            "item_name": ("Item", str), "item_category": ("Category", str), "views": ("Views", n),
            "add_to_carts": ("Add to carts", n), "cart_rate": ("Cart rate", p),
        }),
        "",
        "**Added to cart but rarely bought:**",
        "",
        table(s.products["cart_not_buy"], {
            "item_name": ("Item", str), "add_to_carts": ("Add to carts", n),
            "purchase_events": ("Purchases", n), "purchase_per_cart": ("Purchases / cart adds", p),
        }),
        "",
        "## Recommendations (candidates to validate)",
        "",
        *[f"{i}. {x}" for i, x in enumerate(recommendations(s, F), 1)],
        "",
        "## Caveats",
        "",
        "- The data is Google's **obfuscated** sample: some values are placeholders (`<Other>`, `(data deleted)`, "
        "NULL) and internal consistency is limited, so treat exact levels with care and focus on relative patterns.",
        "- `user_pseudo_id` is a browser/device cookie, not a person; cross-device users count more than once.",
        "- Channel = first-touch acquisition medium, not the source of each session.",
        "- Three months that include Black Friday and the holidays are not a typical quarter.",
        "- This is observational data. Differences between segments are associations, not causal effects; "
        "the recommendations are hypotheses to A/B test.",
        "",
    ]
    return "\n".join(lines)


def memo_md(s: Summary, F: dict) -> str:
    o = s.overview
    return "\n".join([
        "# Memo: where we lose buyers, and what to fix first",
        "",
        f"**To:** Product team, Google Merchandise Store  ",
        f"**Re:** Funnel analysis, {o['first_date']} to {o['last_date']}  ",
        f"**Data:** GA4 event export (public obfuscated sample), {n(o['sessions'])} sessions, "
        f"{n(o['transactions'])} orders, {usd(o['revenue_usd'])} revenue",
        "",
        "## Bottom line",
        "",
        f"Only {p(F['conversion'], 2)} of sessions convert. The biggest fixable loss is at "
        f"**{F['leak']['step']}**, where {p(1 - F['leak']['step_rate'], 0)} of shoppers drop out. "
        "Fixing that step and simplifying checkout are the highest-leverage moves.",
        "",
        "## What the data shows",
        "",
        *[f"- {x}" for x in key_findings(s, F)],
        "",
        "## What I recommend",
        "",
        *[f"{i}. {x}" for i, x in enumerate(recommendations(s, F), 1)],
        "",
        "## How to measure success",
        "",
        "- Primary metric: session → purchase conversion.",
        f"- Step metric: pass-through rate at “{F['leak']['step']}”.",
        "- Guardrails: average order value, refund rate, page load time.",
        "",
        "_Full analysis, methods and caveats: [findings.md](findings.md)._",
        "",
    ])


def readme_block(s: Summary, F: dict) -> str:
    return "\n".join([
        START,
        "",
        *[f"{i}. {x}" for i, x in enumerate(key_findings(s, F), 1)],
        "",
        "<p>",
        '  <img src="reports/figures/01_funnel_overall.png" width="49%">',
        '  <img src="reports/figures/06_cohort_retention.png" width="49%">',
        "</p>",
        "",
        "→ Full write-up: [reports/findings.md](reports/findings.md) · One-page PM memo: "
        "[reports/pm_memo.md](reports/pm_memo.md)",
        "",
        END,
    ])


def write_all(s: Summary, reports_dir: Path, readme: Path | None) -> dict[str, Path]:
    F = facts(s)
    reports_dir.mkdir(parents=True, exist_ok=True)
    out = {"findings": reports_dir / "findings.md", "memo": reports_dir / "pm_memo.md"}
    out["findings"].write_text(findings_md(s, F))
    out["memo"].write_text(memo_md(s, F))
    if readme is not None and readme.exists():
        text = readme.read_text()
        pattern = re.compile(re.escape(START) + r".*?" + re.escape(END), re.S)
        if pattern.search(text):
            readme.write_text(pattern.sub(lambda _: readme_block(s, F), text))
            out["readme"] = readme
    return out
