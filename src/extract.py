"""Run every query in sql/ against BigQuery and save each result to data/processed/<query>.csv.

Usage:
    python -m src.extract --project YOUR_GCP_PROJECT            # run everything
    python -m src.extract --project YOUR_GCP_PROJECT --dry-run  # only report bytes scanned
    python -m src.extract --project YOUR_GCP_PROJECT --only 05  # run queries whose name contains "05"

The project is only used for billing/quotas; the BigQuery sandbox (free, no credit card) is enough.
Authenticate first with:  gcloud auth application-default login
"""
from __future__ import annotations

import argparse
import os
import sys

from .config import DATA_DIR, ROOT, SQL_DIR


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project", default=os.environ.get("GCP_PROJECT"), help="GCP project ID (or set GCP_PROJECT)")
    parser.add_argument("--dry-run", action="store_true", help="Estimate bytes scanned without running")
    parser.add_argument("--only", help="Run only queries whose filename contains this text")
    parser.add_argument("--max-gb", type=float, default=10.0, help="Per-query safety cap on bytes billed (GB)")
    args = parser.parse_args(argv)

    if not args.project:
        sys.exit("No GCP project. Pass --project or set GCP_PROJECT (see README > Reproduce).")

    try:
        from google.cloud import bigquery
    except ImportError:
        sys.exit("google-cloud-bigquery is not installed. Run: pip install -r requirements.txt")

    client = bigquery.Client(project=args.project)
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    queries = sorted(SQL_DIR.glob("*.sql"))
    if args.only:
        queries = [q for q in queries if args.only in q.stem]
    if not queries:
        sys.exit("No matching queries in sql/.")

    total_gb = 0.0
    for path in queries:
        sql = path.read_text()
        dry = client.query(sql, job_config=bigquery.QueryJobConfig(dry_run=True, use_query_cache=False))
        gb = (dry.total_bytes_processed or 0) / 1e9
        total_gb += gb
        print(f"{path.stem:<28} {gb:7.3f} GB")
        if args.dry_run:
            continue

        job = client.query(sql, job_config=bigquery.QueryJobConfig(maximum_bytes_billed=int(args.max_gb * 1e9)))
        df = job.to_dataframe()
        out = DATA_DIR / f"{path.stem}.csv"
        df.to_csv(out, index=False)
        print(f"{'':<28} -> {out.relative_to(ROOT)} ({len(df):,} rows)")

    print(f"\nTotal scanned: {total_gb:.3f} GB")


if __name__ == "__main__":
    main()
