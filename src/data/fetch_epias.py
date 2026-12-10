"""Download hourly real-time generation by fuel type from EPİAŞ Transparency Platform.

Data is fetched in monthly chunks (cached per month so reruns skip finished months)
and merged into a single Parquet file.

Usage:
    python -m src.data.fetch_epias
    python -m src.data.fetch_epias --start 2023-01-01 --end 2025-12-31
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import pandas as pd
import yaml
from eptr2 import EPTR2

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / "config" / "config.yaml"


def month_ranges(start: str, end: str) -> list[tuple[str, str]]:
    """Split [start, end] into (first_day, last_day) monthly windows."""
    start_ts, end_ts = pd.Timestamp(start), pd.Timestamp(end)
    ranges = []
    for month_start in pd.date_range(start_ts.replace(day=1), end_ts, freq="MS"):
        chunk_start = max(month_start, start_ts)
        chunk_end = min(month_start + pd.offsets.MonthEnd(0), end_ts)
        ranges.append((chunk_start.strftime("%Y-%m-%d"), chunk_end.strftime("%Y-%m-%d")))
    return ranges


def fetch_chunk(client: EPTR2, start: str, end: str, retries: int = 3) -> pd.DataFrame:
    for attempt in range(1, retries + 1):
        try:
            return client.call("rt-gen", start_date=start, end_date=end)
        except Exception as exc:  # network / rate-limit errors
            if attempt == retries:
                raise
            wait = 5 * attempt
            print(f"  ! {start}..{end} failed ({exc}); retrying in {wait}s")
            time.sleep(wait)
    raise RuntimeError("unreachable")


def main() -> None:
    config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", default=config["data"]["date_range"]["start_date"])
    parser.add_argument("--end", default=config["data"]["date_range"]["end_date"])
    args = parser.parse_args()

    out_dir = ROOT / config["data"]["epias_dir"]
    chunk_dir = out_dir / "monthly"
    chunk_dir.mkdir(parents=True, exist_ok=True)

    client = EPTR2(use_dotenv=True, recycle_tgt=True)

    for start, end in month_ranges(args.start, args.end):
        chunk_path = chunk_dir / f"rt_gen_{start[:7]}.parquet"
        if chunk_path.exists():
            print(f"= {start[:7]} cached")
            continue
        df = fetch_chunk(client, start, end)
        df.to_parquet(chunk_path, index=False)
        print(f"+ {start[:7]}: {len(df)} rows")
        time.sleep(1)  # be polite to the API

    frames = [pd.read_parquet(p) for p in sorted(chunk_dir.glob("rt_gen_*.parquet"))]
    data = pd.concat(frames, ignore_index=True)
    data["date"] = pd.to_datetime(data["date"])
    data = data[(data["date"] >= pd.Timestamp(args.start, tz="Europe/Istanbul"))
                & (data["date"] < pd.Timestamp(args.end, tz="Europe/Istanbul") + pd.Timedelta(days=1))]
    data = data.drop_duplicates(subset="date").sort_values("date").reset_index(drop=True)

    out_path = out_dir / f"epias_rt_generation_{args.start}_{args.end}.parquet"
    data.to_parquet(out_path, index=False)

    expected = pd.date_range(args.start, pd.Timestamp(args.end) + pd.Timedelta(hours=23), freq="h")
    print(f"\nSaved {len(data)} rows -> {out_path.relative_to(ROOT)}")
    print(f"Expected hourly rows: {len(expected)} | Missing: {len(expected) - len(data)}")


if __name__ == "__main__":
    main()
