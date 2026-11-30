"""Static figures (PNG) for the README and findings report."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker as mtick  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from .analysis import Summary  # noqa: E402
from .config import COLORS, DEVICE_COLORS, EVENTS  # noqa: E402

plt.rcParams.update({
    "figure.dpi": 110,
    "savefig.dpi": 160,
    "savefig.bbox": "tight",
    "font.size": 10,
    "axes.titlesize": 12,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": "#cbd5e1",
    "axes.labelcolor": COLORS["ink"],
    "xtick.color": "#475569",
    "ytick.color": "#475569",
    "legend.frameon": False,
})

pct = mtick.PercentFormatter(1.0, decimals=0)
pct1 = mtick.PercentFormatter(1.0, decimals=1)


def _save(fig, out_dir: Path, name: str) -> Path:
    path = out_dir / f"{name}.png"
    fig.savefig(path)
    plt.close(fig)
    return path


def funnel_overall(s: Summary, out_dir: Path) -> Path:
    f = s.funnel
    fig, ax = plt.subplots(figsize=(8, 3.8))
    y = np.arange(len(f))[::-1]
    leak_step = s.leak["step"]
    colors = [COLORS["bad"] if step == leak_step else COLORS["primary"] for step in f["step"]]
    ax.barh(y, f["pct_of_start"], color=colors, height=0.62)
    for yi, (_, r) in zip(y, f.iterrows()):
        label = f"{r['sessions']:,.0f}  ({r['pct_of_start']:.1%})"
        if not np.isnan(r["step_rate"]):
            label += f"   ← {r['step_rate']:.0%} of prior step"
        ax.text(r["pct_of_start"] + 0.01, yi, label, va="center", fontsize=9, color=COLORS["ink"])
    ax.set_yticks(y, f["step"])
    ax.set_xlim(0, 1.45)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.xaxis.set_major_formatter(pct)
    ax.set_xlabel("Share of all sessions")
    ax.set_title("Purchase funnel (sessions reaching each step)")
    ax.text(0, -0.22, f"Red = weakest step after a shopper views a product ({leak_step}).",
            transform=ax.transAxes, fontsize=8.5, color="#475569")
    return _save(fig, out_dir, "01_funnel_overall")


def funnel_by_device(s: Summary, out_dir: Path) -> Path:
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8), gridspec_kw={"width_ratios": [1.3, 1]})
    ax = axes[0]
    steps = ["Add to cart", "Begin checkout", "Purchase"]
    x = np.arange(len(steps))
    devs = [d for d in s.device_funnels if d in DEVICE_COLORS] or list(s.device_funnels)
    w = 0.8 / max(len(devs), 1)
    for i, dev in enumerate(devs):
        f = s.device_funnels[dev].set_index("step")
        rates = [f.loc[st, "step_rate"] for st in steps]
        ax.bar(x + i * w - 0.4 + w / 2, rates, w, label=dev, color=DEVICE_COLORS.get(dev, COLORS["muted"]))
    ax.set_xticks(x, [f"→ {st}" for st in steps])
    ax.yaxis.set_major_formatter(pct)
    ax.set_title("Step-to-step conversion by device")
    ax.legend()

    ax = axes[1]
    d = s.devices
    ypos = np.arange(len(d))[::-1]
    ax.errorbar(d["conversion"], ypos,
                xerr=[d["conversion"] - d["ci_low"], d["ci_high"] - d["conversion"]],
                fmt="o", color=COLORS["ink"], ecolor=COLORS["muted"], capsize=4)
    for yi, (_, r) in zip(ypos, d.iterrows()):
        ax.text(r["ci_high"], yi + 0.18, f" {r['conversion']:.2%}", fontsize=9)
    ax.set_yticks(ypos, d["segment_value"])
    ax.xaxis.set_major_formatter(pct1)
    ax.set_title("Session conversion (95% CI)")
    ax.set_ylim(-0.6, len(d) - 0.4)
    return _save(fig, out_dir, "02_funnel_by_device")


def strict_vs_loose(s: Summary, out_dir: Path) -> Path:
    t = s.strict
    fig, ax = plt.subplots(figsize=(7.5, 3.6))
    x = np.arange(len(t))
    ax.bar(x - 0.2, t["loose"], 0.4, label="Loose (event fired at all)", color=COLORS["muted"])
    ax.bar(x + 0.2, t["strict"], 0.4, label="Strict (in order)", color=COLORS["primary"])
    for xi, (_, r) in zip(x, t.iterrows()):
        ax.text(xi + 0.2, r["strict"], f"{r['strict_share']:.0%}", ha="center", va="bottom", fontsize=9)
    ax.set_xticks(x, t["step"])
    ax.yaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.set_ylabel("Sessions")
    ax.set_title("Loose vs. strict funnel (label = strict as % of loose)")
    ax.legend()
    return _save(fig, out_dir, "03_strict_vs_loose")


def checkout_steps(s: Summary, out_dir: Path) -> Path:
    c = s.checkout
    fig, ax = plt.subplots(figsize=(7.5, 3.4))
    x = np.arange(len(c))
    ax.plot(x, c["pct_of_start"], marker="o", color=COLORS["primary"], lw=2)
    ax.fill_between(x, c["pct_of_start"], color=COLORS["primary"], alpha=0.08)
    for xi, (_, r) in zip(x, c.iterrows()):
        ax.annotate(f"{r['pct_of_start']:.0%}\n({r['sessions']:,.0f})", (xi, r["pct_of_start"]),
                    textcoords="offset points", xytext=(0, 8), ha="center", fontsize=9)
    ax.set_xticks(x, c["step"])
    ax.set_ylim(0, 1.25)
    ax.yaxis.set_major_formatter(pct)
    ax.set_ylabel("% of checkout starts")
    ax.set_title("Inside checkout: where started checkouts are abandoned")
    return _save(fig, out_dir, "04_checkout_steps")


def daily_trends(s: Summary, out_dir: Path) -> Path:
    d = s.daily
    fig, axes = plt.subplots(3, 1, figsize=(10, 7), sharex=True)
    series = [
        ("sessions", "Sessions", lambda v, _: f"{v:,.0f}"),
        ("conversion", "Session conversion", None),
        ("revenue_usd", "Revenue (USD)", lambda v, _: f"${v:,.0f}"),
    ]
    for ax, (col, title, fmt) in zip(axes, series):
        ax.plot(d["date"], d[col], color=COLORS["muted"], lw=1, alpha=0.8, label="Daily")
        ax.plot(d["date"], d[f"{col}_7d"], color=COLORS["primary"], lw=2, label="7-day avg")
        ax.set_title(title, fontsize=10.5)
        ax.yaxis.set_major_formatter(pct1 if col == "conversion" else mtick.FuncFormatter(fmt))
        top = ax.get_ylim()[1]
        for k, (date, name) in enumerate(EVENTS.items()):
            ts = pd.Timestamp(date)
            if d["date"].min() <= ts <= d["date"].max():
                ax.axvline(ts, color=COLORS["secondary"], lw=1, ls="--")
                if ax is axes[0]:  # stagger labels so nearby dates don't collide
                    ax.text(ts, top * (1.0 if k % 2 == 0 else 0.93), f" {name}", fontsize=8,
                            color=COLORS["secondary"], va="top")
    axes[0].legend(loc="upper right")
    fig.suptitle("Daily traffic, conversion and revenue, Nov 2020 – Jan 2021",
                 x=0.01, ha="left", fontweight="bold")
    fig.tight_layout()
    return _save(fig, out_dir, "05_daily_trends")


def cohort_heatmap(s: Summary, out_dir: Path) -> Path:
    m = s.retention.copy()
    m = m[m.drop(columns=[0], errors="ignore").notna().any(axis=1)]  # drop cohorts with no follow-up yet
    sizes = s.cohort_sizes.reindex(m.index)
    shown = m.drop(columns=[0], errors="ignore")
    fig, ax = plt.subplots(figsize=(10, 0.42 * len(m) + 1.6))
    vmax = np.nanpercentile(shown.values, 98) if np.isfinite(shown.values).any() else 0.1
    im = ax.imshow(shown.values, aspect="auto", cmap="Blues", vmin=0, vmax=vmax)
    for i in range(shown.shape[0]):
        for j in range(shown.shape[1]):
            v = shown.values[i, j]
            if np.isfinite(v):
                ax.text(j, i, f"{v:.1%}", ha="center", va="center", fontsize=7.5,
                        color="white" if v > vmax * 0.6 else COLORS["ink"])
    ax.set_xticks(range(shown.shape[1]), [f"W{c}" for c in shown.columns])
    ax.set_yticks(range(len(m)), [f"{w}  (n={n:,.0f})" for w, n in zip(m.index, sizes)])
    ax.set_xlabel("Weeks since first visit")
    ax.set_title("Weekly cohort retention (share of cohort active again)")
    fig.colorbar(im, ax=ax, format=pct1, shrink=0.8)
    return _save(fig, out_dir, "06_cohort_retention")


def channel_quality(s: Summary, out_dir: Path) -> Path:
    c = s.channels[s.channels["share_of_users"] >= 0.005]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    ax = axes[0]
    size = 2000 * c["share_of_revenue"].fillna(0) + 40
    colors = [COLORS["muted"] if p else COLORS["primary"] for p in c["is_placeholder"]]
    ax.scatter(c["share_of_users"], c["revenue_per_user"], s=size, c=colors, alpha=0.7, edgecolor="white")
    for _, r in c.iterrows():
        ax.annotate(r["channel"], (r["share_of_users"], r["revenue_per_user"]),
                    textcoords="offset points", xytext=(6, 4), fontsize=8.5)
    ax.xaxis.set_major_formatter(pct)
    ax.yaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: f"${v:.2f}"))
    ax.set_xlabel("Share of new users")
    ax.set_ylabel("Revenue per user")
    ax.set_title("Channel volume vs. value (bubble = revenue share)")

    ax = axes[1]
    ypos = np.arange(len(c))[::-1]
    ax.barh(ypos, c["week_1_retention"], color=colors)
    for yi, v in zip(ypos, c["week_1_retention"]):
        ax.text(v, yi, f" {v:.1%}", va="center", fontsize=8.5)
    ax.set_yticks(ypos, c["channel"])
    ax.xaxis.set_major_formatter(pct1)
    ax.set_title("Week-1 retention by channel")
    return _save(fig, out_dir, "07_channel_quality")


def product_dropoff(s: Summary, out_dir: Path) -> Path:
    p = s.products
    e = p["eligible"]
    fig, ax = plt.subplots(figsize=(9, 4.8))
    ax.scatter(e["views"], e["cart_rate"], s=12 + 300 * e["revenue_usd"] / max(e["revenue_usd"].max(), 1),
               color=COLORS["muted"], alpha=0.55, edgecolor="white")
    flag = p["browse_not_buy"]
    ax.scatter(flag["views"], flag["cart_rate"], color=COLORS["bad"], s=40, zorder=3)
    # number the flagged points and list names beside the chart (names collide when points cluster)
    legend_lines = []
    for k, (_, r) in enumerate(flag.head(6).iterrows(), 1):
        ax.annotate(str(k), (r["views"], r["cart_rate"]), textcoords="offset points", xytext=(4, 4),
                    fontsize=8, fontweight="bold", color=COLORS["bad"])
        legend_lines.append(f"{k}. {str(r['item_name'])[:34]} ({r['cart_rate']:.0%})")
    ax.text(1.02, 0.98, "Flagged items\n" + "\n".join(legend_lines), transform=ax.transAxes, va="top",
            fontsize=8, color=COLORS["ink"], linespacing=1.5)
    ax.axhline(p["median_cart_rate"], color=COLORS["primary"], ls="--", lw=1)
    ax.text(ax.get_xlim()[1], p["median_cart_rate"], " median", color=COLORS["primary"], fontsize=8, va="bottom", ha="right")
    ax.set_xscale("log")
    ax.yaxis.set_major_formatter(pct)
    ax.set_xlabel("Item views (log scale)")
    ax.set_ylabel("Add-to-cart rate")
    ax.set_title("Products: popular but rarely added to cart (red)")
    return _save(fig, out_dir, "08_product_dropoff")


ALL = [funnel_overall, funnel_by_device, strict_vs_loose, checkout_steps,
       daily_trends, cohort_heatmap, channel_quality, product_dropoff]


def make_all(s: Summary, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    return [fn(s, out_dir) for fn in ALL]
