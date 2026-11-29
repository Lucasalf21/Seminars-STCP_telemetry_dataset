#!/usr/bin/env python3
"""
merge_snapshots.py

Merge gzip-compressed NDJSON snapshot files from a date range into a
single NDJSON file ready for analysis with Pandas / DuckDB / Spark.

Run this on the VM or after scp-ing the data directory locally.

Usage:
    python3 scripts/merge_snapshots.py \
        --data-dir /opt/stcp-ingestion/data \
        --start 2026-10-15 --end 2026-10-29 \
        --output stcp_merged.ndjson
"""

import argparse
import gzip
from datetime import datetime, timedelta
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(
        description="Merge STCP bus telemetry snapshots into a single NDJSON file"
    )
    parser.add_argument(
        "--data-dir", required=True, help="Root data directory (contains raw/)"
    )
    parser.add_argument("--start", required=True, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end", required=True, help="End date inclusive (YYYY-MM-DD)")
    parser.add_argument(
        "--output", default="stcp_merged.ndjson", help="Output file path"
    )
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    start = datetime.strptime(args.start, "%Y-%m-%d")
    end = datetime.strptime(args.end, "%Y-%m-%d")
    out_path = Path(args.output)

    total_files = 0
    total_lines = 0

    with open(out_path, "w") as out:
        current = start
        while current <= end:
            day_dir = (
                data_dir
                / "raw"
                / f"year={current.year}"
                / f"month={current.month:02d}"
                / f"day={current.day:02d}"
            )

            if day_dir.exists():
                gz_files = sorted(day_dir.rglob("*.ndjson.gz"))
                print(f"  {current.date()}  →  {len(gz_files)} files")

                for gz_file in gz_files:
                    with gzip.open(gz_file, "rt", encoding="utf-8") as f:
                        for line in f:
                            line = line.rstrip("\n")
                            if line:
                                out.write(line + "\n")
                                total_lines += 1
                    total_files += 1
            else:
                print(f"  {current.date()}  →  (no data)")

            current += timedelta(days=1)

    size_mb = out_path.stat().st_size / (1024 * 1024)

    print()
    print(f"Done!")
    print(f"  Output:  {out_path}")
    print(f"  Files:   {total_files}")
    print(f"  Records: {total_lines}")
    print(f"  Size:    {size_mb:.1f} MB")


if __name__ == "__main__":
    main()
