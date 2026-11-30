from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SQL_DIR = ROOT / "sql"
DATA_DIR = ROOT / "data" / "processed"
REPORTS_DIR = ROOT / "reports"
DOCS_DIR = ROOT / "docs"
README = ROOT / "README.md"

DATASET = "bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*"

# Main purchase funnel: (column in 01_funnel_by_segment.csv, display label)
FUNNEL_STEPS = [
    ("sessions", "Session"),
    ("view_item_sessions", "View item"),
    ("add_to_cart_sessions", "Add to cart"),
    ("begin_checkout_sessions", "Begin checkout"),
    ("purchase_sessions", "Purchase"),
]

CHECKOUT_STEPS = [
    ("begin_checkout_sessions", "Begin checkout"),
    ("add_shipping_info_sessions", "Add shipping"),
    ("add_payment_info_sessions", "Add payment"),
    ("purchase_sessions", "Purchase"),
]

# Retail calendar markers for the trend chart
EVENTS = {
    "2020-11-27": "Black Friday",
    "2020-11-30": "Cyber Monday",
    "2020-12-25": "Christmas",
}

# Shared palette for figures and the dashboard
COLORS = {
    "primary": "#2563eb",
    "secondary": "#f59e0b",
    "muted": "#94a3b8",
    "bad": "#dc2626",
    "good": "#16a34a",
    "ink": "#0f172a",
}
DEVICE_COLORS = {"desktop": "#2563eb", "mobile": "#f59e0b", "tablet": "#16a34a"}
