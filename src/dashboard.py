"""Interactive single-page dashboard (docs/index.html), publishable with GitHub Pages."""
from __future__ import annotations

import html
from pathlib import Path

import numpy as np
import plotly.graph_objects as go

from .analysis import Summary
from .config import COLORS, DEVICE_COLORS, EVENTS

LAYOUT = dict(
    template="plotly_white",
    font=dict(family="Inter, -apple-system, Segoe UI, sans-serif", size=12, color=COLORS["ink"]),
    margin=dict(l=40, r=20, t=50, b=40),
    height=380,
)


def _funnel(s: Summary) -> go.Figure:
    fig = go.Figure()
    segments = {"All sessions": s.funnel, **{k: v for k, v in s.device_funnels.items()}}
    for i, (name, f) in enumerate(segments.items()):
        fig.add_trace(go.Funnel(
            y=f["step"], x=f["sessions"], name=name, visible=(i == 0),
            textinfo="value+percent initial+percent previous",
            marker=dict(color=DEVICE_COLORS.get(name, COLORS["primary"])),
        ))
    buttons = [dict(label=name, method="update",
                    args=[{"visible": [j == i for j in range(len(segments))]}])
               for i, name in enumerate(segments)]
    fig.update_layout(**LAYOUT, title="Purchase funnel",
                      updatemenus=[dict(buttons=buttons, x=1, xanchor="right", y=1.15, yanchor="top")])
    return fig


def _checkout(s: Summary) -> go.Figure:
    c = s.checkout
    fig = go.Figure(go.Funnel(y=c["step"], x=c["sessions"], textinfo="value+percent initial",
                              marker=dict(color=COLORS["secondary"])))
    fig.update_layout(**LAYOUT, title="Inside checkout")
    return fig


def _trends(s: Summary) -> go.Figure:
    d = s.daily
    fig = go.Figure()
    fig.add_trace(go.Bar(x=d["date"], y=d["revenue_usd"], name="Revenue (USD)", marker_color="#bfdbfe", yaxis="y"))
    fig.add_trace(go.Scatter(x=d["date"], y=d["conversion_7d"], name="Conversion (7-day avg)",
                             line=dict(color=COLORS["primary"], width=2.5), yaxis="y2"))
    for day, name in EVENTS.items():
        fig.add_vline(x=day, line_dash="dash", line_color=COLORS["secondary"])
        fig.add_annotation(x=day, y=1.02, yref="paper", text=name, showarrow=False,
                           font=dict(size=10, color=COLORS["secondary"]))
    fig.update_layout(**LAYOUT, title="Daily revenue and conversion",
                      yaxis=dict(title="Revenue", tickprefix="$"),
                      yaxis2=dict(title="Conversion", overlaying="y", side="right", tickformat=".1%"),
                      legend=dict(orientation="h", y=-0.2))
    return fig


def _cohorts(s: Summary) -> go.Figure:
    m = s.retention.drop(columns=[0], errors="ignore")
    z = m.values
    text = np.where(np.isfinite(z), np.vectorize(lambda v: f"{v:.1%}")(np.nan_to_num(z)), "")
    fig = go.Figure(go.Heatmap(z=z, x=[f"W{c}" for c in m.columns], y=list(m.index), colorscale="Blues",
                               text=text, texttemplate="%{text}", hovertemplate="%{y} %{x}: %{z:.2%}<extra></extra>",
                               colorbar=dict(tickformat=".0%")))
    fig.update_layout(**{**LAYOUT, "height": 460}, title="Weekly cohort retention",
                      yaxis=dict(autorange="reversed", title="First-visit week"), xaxis=dict(title="Weeks since"))
    return fig


def _channels(s: Summary) -> go.Figure:
    c = s.channels[s.channels["share_of_users"] >= 0.005]
    fig = go.Figure(go.Scatter(
        x=c["share_of_users"], y=c["revenue_per_user"], mode="markers+text", text=c["channel"],
        textposition="top center",
        marker=dict(size=12 + 60 * c["share_of_revenue"].fillna(0),
                    color=[COLORS["muted"] if ph else COLORS["primary"] for ph in c["is_placeholder"]], opacity=0.75),
        customdata=np.stack([c["users"], c["conversion"], c["week_1_retention"]], axis=-1),
        hovertemplate=("<b>%{text}</b><br>Users: %{customdata[0]:,}<br>Conversion: %{customdata[1]:.2%}"
                       "<br>Revenue/user: $%{y:.2f}<br>Week-1 retention: %{customdata[2]:.1%}<extra></extra>"),
    ))
    fig.update_layout(**LAYOUT, title="Channel volume vs. value",
                      xaxis=dict(title="Share of new users", tickformat=".0%"),
                      yaxis=dict(title="Revenue per user", tickprefix="$"))
    return fig


def _products(s: Summary) -> go.Figure:
    e = s.products["eligible"]
    flagged = set(s.products["browse_not_buy"]["item_name"])
    fig = go.Figure(go.Scatter(
        x=e["views"], y=e["cart_rate"], mode="markers", text=e["item_name"],
        marker=dict(size=7, color=[COLORS["bad"] if x in flagged else COLORS["muted"] for x in e["item_name"]],
                    opacity=0.75),
        customdata=np.stack([e["add_to_carts"], e["revenue_usd"]], axis=-1),
        hovertemplate=("<b>%{text}</b><br>Views: %{x:,}<br>Add-to-cart rate: %{y:.1%}"
                       "<br>Revenue: $%{customdata[1]:,.0f}<extra></extra>"),
    ))
    fig.add_hline(y=s.products["median_cart_rate"], line_dash="dash", line_color=COLORS["primary"],
                  annotation_text="median")
    fig.update_layout(**LAYOUT, title="Products: views vs. add-to-cart rate (red = flagged)",
                      xaxis=dict(title="Views", type="log"), yaxis=dict(title="Add-to-cart rate", tickformat=".0%"))
    return fig


def _kpis(s: Summary) -> str:
    o = s.overview
    conv = s.funnel.iloc[-1]["pct_of_start"]
    cards = [
        ("Sessions", f"{o['sessions']:,.0f}"),
        ("Users", f"{o['users']:,.0f}"),
        ("Session conversion", f"{conv:.2%}"),
        ("Revenue", f"${o['revenue_usd']:,.0f}"),
        ("Orders", f"{o['transactions']:,.0f}"),
        ("Avg. order value", f"${o['revenue_usd'] / max(o['transactions'], 1):,.2f}"),
    ]
    return "".join(f'<div class="kpi"><div class="v">{html.escape(v)}</div><div class="l">{html.escape(l)}</div></div>'
                   for l, v in cards)


def build(s: Summary, docs_dir: Path) -> Path:
    docs_dir.mkdir(parents=True, exist_ok=True)
    figs = [_funnel(s), _checkout(s), _trends(s), _cohorts(s), _channels(s), _products(s)]
    blocks = [f.to_html(full_html=False, include_plotlyjs="cdn" if i == 0 else False, config={"displaylogo": False})
              for i, f in enumerate(figs)]
    o = s.overview
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Google Merchandise Store: Funnel Dashboard</title>
<style>
  body {{ font-family: Inter, -apple-system, "Segoe UI", sans-serif; margin: 0; background: #f8fafc; color: #0f172a; }}
  header {{ padding: 28px 32px 8px; }}
  h1 {{ margin: 0 0 4px; font-size: 24px; }}
  .sub {{ color: #475569; font-size: 14px; }}
  .kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; padding: 16px 32px; }}
  .kpi {{ background: white; border: 1px solid #e2e8f0; border-radius: 10px; padding: 14px 16px; }}
  .kpi .v {{ font-size: 22px; font-weight: 700; }}
  .kpi .l {{ font-size: 12px; color: #64748b; margin-top: 2px; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(520px, 1fr)); gap: 16px; padding: 8px 32px 32px; }}
  .card {{ background: white; border: 1px solid #e2e8f0; border-radius: 10px; padding: 8px; }}
  footer {{ padding: 0 32px 32px; color: #64748b; font-size: 12px; }}
  a {{ color: #2563eb; }}
</style></head>
<body>
<header>
  <h1>Where is the Google Merchandise Store losing buyers?</h1>
  <div class="sub">GA4 public obfuscated sample · {html.escape(str(o['first_date']))} to {html.escape(str(o['last_date']))}</div>
</header>
<section class="kpis">{_kpis(s)}</section>
<section class="grid">
  {''.join(f'<div class="card">{b}</div>' for b in blocks)}
</section>
<footer>Data: <code>bigquery-public-data.ga4_obfuscated_sample_ecommerce</code>. Values are obfuscated by Google;
read patterns, not exact levels. Full write-up in the repository's <code>reports/findings.md</code>.</footer>
</body></html>
"""
    path = docs_dir / "index.html"
    path.write_text(page)
    return path
