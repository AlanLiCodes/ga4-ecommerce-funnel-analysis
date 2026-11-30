"""Build every output from the extracted CSVs: figures, findings report, PM memo, README block, dashboard.

Usage:  python -m src.build
"""
from __future__ import annotations

import argparse
from pathlib import Path

from . import dashboard, figures, report
from .analysis import load, summarize
from .config import DATA_DIR, DOCS_DIR, README, REPORTS_DIR


def run(data_dir: Path = DATA_DIR, reports_dir: Path = REPORTS_DIR, docs_dir: Path = DOCS_DIR,
        readme: Path | None = README) -> dict:
    summary = summarize(load(data_dir))
    figs = figures.make_all(summary, reports_dir / "figures")
    docs = report.write_all(summary, reports_dir, readme)
    dash = dashboard.build(summary, docs_dir)
    return {"figures": figs, "dashboard": dash, **docs}


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", type=Path, default=DATA_DIR)
    ap.add_argument("--reports", type=Path, default=REPORTS_DIR)
    ap.add_argument("--docs", type=Path, default=DOCS_DIR)
    ap.add_argument("--no-readme", action="store_true", help="Don't update the README findings block")
    args = ap.parse_args(argv)
    out = run(args.data, args.reports, args.docs, None if args.no_readme else README)
    print(f"Wrote {len(out['figures'])} figures, {out['findings'].name}, {out['memo'].name}, {out['dashboard']}")
    if "readme" in out:
        print("Updated README key findings.")


if __name__ == "__main__":
    main()
